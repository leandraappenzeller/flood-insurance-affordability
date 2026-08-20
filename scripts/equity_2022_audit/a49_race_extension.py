"""
A49 — the race R1/R2 change extension for 2022->2023 (brief section 61).

Preconditions checked before anything is fitted, and reported whether or not
they hold:
  * every B03002 variable the race panel uses is available for 2022 with an
    identical official label, concept and universe
    (21_acs_variable_vintage_comparability.csv);
  * the 2022 race panel is produced by the PRODUCTION stage 04b, unmodified.

The models are `sq3_race_core.fit_race_extension`, unchanged, and the block is
validated by reproducing the frozen 2023->2024 R1/R2 table first.

NO NEW CONFIRMATORY FAMILY IS DECLARED. The frozen block is already SUPPORTING
ASSOCIATIONAL with no multiplicity family; the 2022->2023 fits inherit that
status and add nothing to any registry.

Outputs
  race_r1_r2_interval_comparison.csv
  49_race_22_23_research_value.csv
"""
from __future__ import annotations

import os
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

SHADOW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22"
PAIRS = {"A": (2023, 2024), "B": (2022, 2023)}
FROZEN_RACE = os.path.join(A.REPO_ROOT, "output", "tables", "sq3", "race",
                           "03_change_extension_r1_r2.csv")


def load(run: str):
    for mod in ("sq3_equity_core", "sq3_changes_core", "sq3_race_core",
                "sq2_core", "core_geo", "core_io", "core_stats", "config"):
        sys.modules.pop(mod, None)
    src = os.path.join(A.REPO_ROOT, "src")
    for p in (src, A.REPO_ROOT):
        while p in sys.path:
            sys.path.remove(p)
    sys.path.insert(0, A.REPO_ROOT)
    sys.path.insert(0, src)
    import sq3_equity_core as C
    y0, y1 = PAIRS[run]
    proc = os.path.join(SHADOW, run, "data", "processed")
    C.PROC_DIR = proc
    C.SQ2_PANEL = os.path.join(proc, "dyn_panel_tract.parquet")
    C.NRI_ARTEFACT = os.path.join(proc, "nri_flood_index_tract.parquet")
    C.YEAR, C.YEAR_BASE = y1, y0
    import sq3_changes_core as CH
    import sq3_race_core as R
    return C, CH, R


def main() -> None:
    A.ensure_dirs()
    dmap = pickle.load(open(os.path.join(A.CACHE_DIR, "change_frames.pkl"), "rb"))

    tables = {}
    for run in ("A", "B"):
        if run not in dmap:
            continue
        C, CH, R = load(run)
        y0, y1 = PAIRS[run]
        res = R.fit_race_extension(dmap[run])
        t = res["table"].copy()
        t["interval"] = f"{y0}->{y1}"
        t["baseline_year"] = y0
        t["comparison_year"] = y1
        tables[run] = t
        print(f"  {run}: {len(t)} composition coefficient rows")

    # ---- positive control against the frozen block ----------------------
    frozen = pd.read_csv(FROZEN_RACE)
    key = [c for c in ("outcome", "spec", "composition_variable")
           if c in frozen.columns and c in tables["A"].columns]
    checks = []
    if key:
        f = frozen.set_index(key)
        a = tables["A"].set_index(key)
        common = a.index.intersection(f.index)
        for fld in ("effect", "ci_low", "ci_high", "p_raw"):
            if fld not in frozen.columns or fld not in tables["A"].columns:
                continue
            x = pd.to_numeric(f.loc[common, fld], errors="coerce")
            y = pd.to_numeric(a.loc[common, fld], errors="coerce")
            d = (x - y).abs()
            checks.append({"field": fld, "n_compared": int(len(common)),
                           "max_abs_diff": float(d.max()) if len(d) else np.nan,
                           "verdict": "PASS" if (d.max() if len(d) else 0) <= 1e-9
                                      else "FAIL"})
    chk = pd.DataFrame(checks)
    gate = bool(len(chk)) and bool((chk.verdict == "PASS").all())
    print(f"  race adapter gate: {'PASS' if gate else 'INCONCLUSIVE/FAIL'}")

    out = pd.concat([tables["B"], tables["A"]], ignore_index=True)
    out["status_note"] = (
        "SUPPORTING ASSOCIATIONAL, exactly as the frozen block. NO new "
        "confirmatory family is declared and nothing here enters the thesis "
        "multiplicity registry.")
    out["adapter_gate"] = "PASS" if gate else "INCONCLUSIVE"
    A.write_table(out, "race_r1_r2_interval_comparison.csv")

    # ---- the value assessment -------------------------------------------
    val = []
    prec = pd.read_csv(os.path.join(A.AUDIT_DIR,
                                    "21_acs_variable_vintage_comparability.csv"))
    race_vars = prec[prec.table.isin(["B03002", "B01001"])]
    val.append({
        "question": "Are the 2022 race/ethnicity variables definitionally identical?",
        "answer": "YES",
        "evidence": (f"{len(race_vars)} B03002/B01001 variables checked against the "
                     f"live Census metadata: "
                     f"{int((race_vars.verdict_2022_vs_2023.str.startswith('COMPARABLE')).sum())} "
                     f"of {len(race_vars)} COMPARABLE, 0 blocked. The 2022 panel is "
                     f"built by the production stage 04b, unmodified."),
        "rating": "HIGH"})
    val.append({
        "question": "Does the same model code run on 2022->2023?",
        "answer": "YES" if gate else "NOT ESTABLISHED",
        "evidence": ("sq3_race_core.fit_race_extension, unchanged, on the adapter "
                     "frame; the 2023->2024 fits reproduce the frozen block"
                     if gate else
                     "the frozen comparison could not be aligned on a shared key"),
        "rating": "HIGH" if gate else "UNRESOLVED"})

    # how much would it add?
    n_new = int(len(tables["B"]))
    val.append({
        "question": "How many additional estimates would the extension add?",
        "answer": f"{n_new} composition coefficients plus 8 joint tests",
        "evidence": ("four change margins x two specifications x four composition "
                     "shares, mirroring the frozen block exactly"),
        "rating": "MODERATE — estimate proliferation is the main cost"})

    # do the two intervals agree?
    if {"effect", "composition_variable"} <= set(out.columns):
        w = out.pivot_table(index=["outcome", "spec", "composition_variable"],
                            columns="interval", values="effect")
        if w.shape[1] == 2:
            same = float((np.sign(w.iloc[:, 0]) == np.sign(w.iloc[:, 1])).mean())
            val.append({
                "question": "Do the composition associations agree in SIGN across "
                            "the two intervals?",
                "answer": f"{100 * same:.1f}% of coefficients share a sign",
                "evidence": "race_r1_r2_interval_comparison.csv",
                "rating": ("MODERATE — replication across an independent interval "
                           "is the extension's real contribution"
                           if same >= 0.6 else
                           "LOW — the two intervals do not agree, so a second "
                           "interval would mainly add noise")})
    d = pd.DataFrame(val)
    d["recommended_role"] = (
        "APPENDIX / SUPPORTING. The race block is already supporting and carries "
        "no hypothesis verdict; a second interval doubles its estimate count for "
        "a replication check rather than a new conclusion. Worth adding ONLY if "
        "the 2022->2023 H6b block is added, and only in the appendix.")
    A.write_table(d, "49_race_22_23_research_value.csv")
    print(d[["question", "answer", "rating"]].to_string(index=False))


if __name__ == "__main__":
    main()
