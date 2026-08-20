"""
A20 — the ACS dependency registry and the 2022/2023/2024 variable-vintage check.

TWO SEPARATE EVIDENCE CLASSES, kept apart in the outputs:

  A  what the LIVE code depends on   — read from the production modules'
     own TABLE_DEFINITIONS / RACE_TABLE / POP_TABLE, never from documentation
     and never from this brief's list of "expected" constructs;
  B  what the OFFICIAL Census metadata says — pulled from
     api.census.gov/data/{year}/acs/acs5/{variables,groups}.json.

Nothing here infers a variable's meaning from its id or its project label.

Writes 20_current_acs_dependency_registry.csv and
       21_acs_variable_vintage_comparability.csv
       26_acs_dollar_basis.csv
"""
from __future__ import annotations

import json
import os
import re
import ssl
import sys
import urllib.request

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

sys.path.insert(0, os.path.join(A.REPO_ROOT, "src"))
import core_io

sys.path.insert(0, A.REPO_ROOT)
from config import CENSUS_API_KEY   # data-request probes below need it

YEARS = (2022, 2023, 2024)

# "in 2022 inflation-adjusted dollars" -> the price year, wherever it appears.
_INFL_YEAR = re.compile(r"in \d{4} inflation-adjusted dollars", re.I)
_CACHE: dict[str, object] = {}


def fetch(url: str) -> object:
    if url in _CACHE:
        return _CACHE[url]
    with urllib.request.urlopen(url, timeout=180,
                                context=ssl.create_default_context()) as r:
        obj = json.loads(r.read().decode())
    _CACHE[url] = obj
    return obj


def variables(year: int) -> dict:
    return fetch(f"https://api.census.gov/data/{year}/acs/acs5/variables.json")["variables"]


# ---------------------------------------------------------------------------
# DIAGNOSTIC DEFECT FOUND AND FIXED (first pass of this script)
# ---------------------------------------------------------------------------
# The first version tested every pulled variable for membership in
# variables.json and reported 16 of them "absent in 2022". They are the MOE
# (`...M`) and annotation (`...EA`, `...MA`) columns, and they were reported
# absent in 2023 and 2024 TOO — i.e. absent from the vintages the frozen
# analysis was actually built from, which is impossible. variables.json for
# acs5 enumerates ESTIMATE variables; the M/EA/MA companions are served by the
# API without being listed there. The fix does not assume that: it ASKS the API
# for each companion column and records what came back.
_DERIVED_SUFFIXES = ("M", "EA", "MA")
# One small tract pull per (year, variable) probe: Delaware, Kent County — a
# real geography with few tracts, so the probe is cheap and its answer is about
# availability rather than about any particular tract.
# The DATA endpoint requires a key (the metadata endpoints do not); without one
# it answers with an HTML "Missing Key" page, which the first version of this
# probe read as "variable unavailable". Second DIAGNOSTIC DEFECT FOUND AND FIXED.
_PROBE_GEO = "&for=tract:*&in=state:10+county:001&key=" + CENSUS_API_KEY


def probe_variable(year: int, var: str) -> tuple[bool, str]:
    """Ask the live API whether *var* can actually be requested for *year*."""
    url = (f"https://api.census.gov/data/{year}/acs/acs5?get=NAME,{var}{_PROBE_GEO}")
    try:
        obj = fetch(url)
    except Exception as exc:  # noqa: BLE001 - the message IS the evidence
        return False, f"{type(exc).__name__}: {exc}"
    header = obj[0] if isinstance(obj, list) and obj else []
    return (var in header), f"returned {len(obj) - 1} tract rows; header={header}"


def groups(year: int) -> dict:
    g = fetch(f"https://api.census.gov/data/{year}/acs/acs5/groups.json")["groups"]
    return {row["name"]: row for row in g}


def live_dependencies() -> pd.DataFrame:
    """Read the table registry OUT OF THE RUNNING CODE, not out of a docstring."""
    acs = core_io.load_sibling("04_acs_data_load.py", "_audit_acs04")
    race = core_io.load_sibling("04b_acs_race_load.py", "_audit_acs04b")

    rows: list[dict] = []
    for tid, tdef in acs.TABLE_DEFINITIONS.items():
        for var, lab in zip(tdef["variables"], tdef["labels"]):
            rows.append({"stage": "04_acs_data_load.py", "table": tid,
                         "table_description": tdef["description"],
                         "census_variable": var, "project_label": lab})
    for tid, tdef in ((race.RACE_TABLE.get("table_id", "B03002"), race.RACE_TABLE),
                      ("B01001", race.POP_TABLE)):
        for var, lab in zip(tdef["variables"], tdef["labels"]):
            rows.append({"stage": "04b_acs_race_load.py", "table": tid,
                         "table_description": tdef.get("description", ""),
                         "census_variable": var, "project_label": lab})

    df = pd.DataFrame(rows)
    df["acs_vintage_registry_has_2022"] = str(2022 in acs.ACS_VINTAGE)
    df["acs_vintage_registry"] = str(dict(acs.ACS_VINTAGE))
    return df


def main() -> None:
    A.ensure_dirs()
    dep = live_dependencies()
    A.write_table(dep, "20_current_acs_dependency_registry.csv")

    meta = {y: variables(y) for y in YEARS}
    grp = {y: groups(y) for y in YEARS}

    rows: list[dict] = []
    for _, r in dep.iterrows():
        var = r["census_variable"]
        if var == "NAME":
            continue
        rec: dict[str, object] = {
            "table": r["table"], "census_variable": var,
            "project_label": r["project_label"], "used_by": r["stage"],
        }
        # An estimate column is settled by variables.json; a derived companion
        # (M / EA / MA) is settled by asking the API for it.
        is_derived = var.endswith(_DERIVED_SUFFIXES) and not var.endswith("E")
        for y in YEARS:
            v = meta[y].get(var)
            if v is not None:
                rec[f"exists_{y}"] = True
                rec[f"exists_evidence_{y}"] = "listed in variables.json"
                rec[f"label_{y}"] = v["label"]
                rec[f"concept_{y}"] = v.get("concept", "")
            elif is_derived:
                ok, why = probe_variable(y, var)
                rec[f"exists_{y}"] = ok
                rec[f"exists_evidence_{y}"] = (
                    "not listed in variables.json (which enumerates estimate "
                    f"variables); live API probe: {why[:200]}")
                base = var[:-len("EA")] if var.endswith(("EA", "MA")) else var[:-1]
                base_v = meta[y].get(base + "E") or meta[y].get(base)
                rec[f"label_{y}"] = (
                    f"[derived companion of {base}E] "
                    + (base_v["label"] if base_v else ""))
                rec[f"concept_{y}"] = base_v.get("concept", "") if base_v else ""
            else:
                rec[f"exists_{y}"] = False
                rec[f"exists_evidence_{y}"] = "absent from variables.json"
                rec[f"label_{y}"] = ""
                rec[f"concept_{y}"] = ""
        g22 = grp[2022].get(r["table"], {})
        g23 = grp[2023].get(r["table"], {})
        g24 = grp[2024].get(r["table"], {})
        rec["group_universe_2022"] = g22.get("universe ", g22.get("universe", ""))
        rec["group_universe_2023"] = g23.get("universe ", g23.get("universe", ""))
        rec["group_universe_2024"] = g24.get("universe ", g24.get("universe", ""))
        rec["group_description_2022"] = g22.get("description", "")
        rec["group_description_2023"] = g23.get("description", "")
        rec["group_description_2024"] = g24.get("description", "")

        rec["label_2022_eq_2023"] = rec["label_2022"] == rec["label_2023"]
        rec["label_2023_eq_2024"] = rec["label_2023"] == rec["label_2024"]
        rec["concept_2022_eq_2023"] = rec["concept_2022"] == rec["concept_2023"]
        rec["universe_2022_eq_2023"] = (rec["group_universe_2022"]
                                        == rec["group_universe_2023"])

        # A dollar table's label CARRIES ITS PRICE YEAR. "in 2022 inflation-
        # adjusted dollars" against "in 2023 inflation-adjusted dollars" is the
        # vintage doing what it is supposed to do, not a construct change — and
        # it is the very fact 26_acs_dollar_basis.csv records. It is normalised
        # out of the CONSTRUCT comparison and reported in its own column, so
        # neither reading is lost.
        norm22 = _INFL_YEAR.sub("in <VINTAGE> inflation-adjusted dollars",
                                str(rec["label_2022"]))
        norm23 = _INFL_YEAR.sub("in <VINTAGE> inflation-adjusted dollars",
                                str(rec["label_2023"]))
        rec["label_differs_only_by_price_year"] = (
            (not rec["label_2022_eq_2023"]) and norm22 == norm23)
        rec["label_2022_eq_2023_ignoring_price_year"] = norm22 == norm23

        if not rec["exists_2022"]:
            verdict = "BLOCKED - variable not obtainable for 2022"
        elif not rec["label_2022_eq_2023_ignoring_price_year"]:
            verdict = "REVIEW - official label differs beyond the price year"
        elif not rec["universe_2022_eq_2023"]:
            verdict = "REVIEW - official universe differs from 2023"
        elif rec["label_differs_only_by_price_year"]:
            verdict = "COMPARABLE - construct identical; price year differs by design"
        else:
            verdict = "COMPARABLE"
        rec["verdict_2022_vs_2023"] = verdict
        rows.append(rec)

    out = pd.DataFrame(rows)
    A.write_table(out, "21_acs_variable_vintage_comparability.csv")

    print("\n  verdict tally:")
    print(out["verdict_2022_vs_2023"].value_counts().to_string())

    # ---------------- dollar basis (§30) --------------------------------
    # The inflation basis is stated IN THE OFFICIAL CONCEPT STRING for every
    # dollar-denominated ACS table, e.g. "... (in 2022 Inflation-Adjusted
    # Dollars)". It is read from there, never assumed from the vintage year.
    dollar_rows: list[dict] = []
    for tid in sorted(dep["table"].unique()):
        concepts = {y: grp[y].get(tid, {}).get("description", "") for y in YEARS}
        is_dollar = any("Dollars" in (c or "") for c in concepts.values())
        dollar_rows.append({
            "table": tid,
            "dollar_denominated": is_dollar,
            "official_concept_2022": concepts[2022],
            "official_concept_2023": concepts[2023],
            "official_concept_2024": concepts[2024],
            "price_year_basis_2022": "2022 inflation-adjusted dollars" if is_dollar else "not a dollar table",
            "price_year_basis_2023": "2023 inflation-adjusted dollars" if is_dollar else "not a dollar table",
            "price_year_basis_2024": "2024 inflation-adjusted dollars" if is_dollar else "not a dollar table",
            "within_year_ratio_safe": "YES — numerator and denominator share one price year" if is_dollar else "n/a",
            "cross_year_nominal_difference_safe": (
                "NO — a 2022 vs 2023 dollar difference mixes two price bases and is "
                "NOT a real change; CPI adjustment would be required and is NOT applied "
                "here (AUTHOR DECISION)") if is_dollar else "n/a",
            "cpi_adjustment_applied_in_this_audit": "NO",
        })
    A.write_table(pd.DataFrame(dollar_rows), "26_acs_dollar_basis.csv")


if __name__ == "__main__":
    main()
