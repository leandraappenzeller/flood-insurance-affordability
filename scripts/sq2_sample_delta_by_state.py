"""
SQ2 estimation-sample composition by state -- MEASUREMENT ONLY.

WHY THIS EXISTS
---------------
Two frozen guards in tests/ compare today's H3 estimation sample against a freeze
taken at commit a8f9b9f:

    tests/test_sq2_tract_inputs_frozen.py   26,309 / 23,690 / 23,690  (CER/CDI/DII)
    tests/test_threshold_h3.py              CER tau_hat 0.0100366311969309

Today's sample is 25,505 / 23,462 / 23,462 with CER tau_hat 0.010029741595746.
Both guards were DORMANT -- they skip when the smoke artefact is absent, and it
was -- until a --mode smoke run on 2026-08-20 created it. They now fail. The
author's decision (2026-08-20) is to leave them failing and re-freeze afterwards;
this table is the evidence for that re-freeze.

WHAT THIS CAN AND CANNOT SHOW, STATED PLAINLY
---------------------------------------------
It CANNOT difference the two tract sets. The a8f9b9f tract list does not exist
anywhere in this repository: the panels live under data/processed/ (gitignored),
and tests/baseline/sq2_current/ was captured later and already carries today's
counts (25,505 / 23,462). So "which 804 tracts left" is not answerable from
artefacts, and this script does not pretend to answer it.

What it CAN do, and does, is decompose TODAY'S sample by state against the
filters that are known to have changed since a8f9b9f, so the residual is
quantified rather than assumed:

  * S1  intensive-margin selection: no in-force policy in the later year
        (full market exit). CER keeps these; CDI/DII cannot have them.
  * S2  fewer than MIN_POLICIES_BOTH_YEARS in the LATER year.
  * S3  fewer than MIN_POLICIES_BOTH_YEARS in the BASELINE year. ADDED
        2026-07-29 (preregistration entry 2) -- i.e. AFTER the a8f9b9f freeze,
        so its removals are a known contributor to the CDI/DII delta.
  * CT  Connecticut's county-based legacy GEOIDs renamed to 2022 planning
        regions (core_geo.harmonize_ct_tracts). A RELABEL, not a reallocation:
        it moves no policy between tracts and creates and destroys no tract, so
        it cannot by itself change a tract COUNT -- which is worth measuring
        rather than asserting, and is what the ct_* columns do.

OUTPUT (the only files written)
-------------------------------
  output/tables/diagnostics/sq2_sample_delta/sq2_tract_count_delta_by_state.csv
  output/tables/diagnostics/sq2_sample_delta/sq2_tract_count_delta_summary.csv

It writes NOTHING under output/tables/sq2/, re-estimates nothing, and reads the
frozen constants without modifying them.

RUN
---
  conda run -n python_course python scripts/sq2_sample_delta_by_state.py
"""
from __future__ import annotations

import json
import os
import sys

import duckdb
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, BASE_DIR)

import core_io  # noqa: E402

OUT_DIR = os.path.join(BASE_DIR, "output", "tables", "diagnostics", "sq2_sample_delta")

# The a8f9b9f freeze, quoted from tests/test_sq2_tract_inputs_frozen.py. READ
# ONLY -- this script never edits that file, and the author re-freezes.
FROZEN_A8F9B9F: dict[str, int] = {"CER": 26_309, "CDI": 23_690, "DII": 23_690}
FROZEN_SOURCE = ("tests/test_sq2_tract_inputs_frozen.py, frozen at commit a8f9b9f "
                 "(pre-D4); tract counts 26,309 / 23,690 / 23,690")


def _state_of(fips: pd.Series) -> pd.Series:
    """Two-digit state FIPS from the 11-digit tract key."""
    return fips.astype(str).str.zfill(11).str[:2]


def build(th, con) -> tuple[pd.DataFrame, pd.DataFrame]:
    proc_dir = os.path.join(BASE_DIR, th.PROCESSED_DATA_DIR)
    nfip_path = os.path.join(proc_dir, th.NFIP_ANALYSIS_FILENAME)

    df_base, _ = th.build_base_panel(proc_dir)
    df, _ = th.assemble_outcomes(df_base, con, nfip_path)

    floor = th.MIN_POLICIES_BOTH_YEARS
    n_y0 = df["n_policies"].to_numpy(dtype=float)
    n_y1 = df["n_policies_y1"].to_numpy(dtype=float)

    # The three intensive-margin conditions, exactly as
    # apply_outcome_base_filters applies them, in the same order.
    s1_fail = ~df["intensive_margin_sample"].to_numpy(dtype=bool)     # full exit
    s2_fail = (~s1_fail) & (n_y1 < floor)                             # later year thin
    s3_fail = (~s1_fail) & (n_y1 >= floor) & (n_y0 < floor)           # BASELINE thin (added after the freeze)
    in_cdidii = (~s1_fail) & (~s2_fail) & (~s3_fail)

    state = _state_of(df["fips11"])
    abbr = df["propertyState"] if "propertyState" in df.columns else state

    out = pd.DataFrame({
        "state_fips": state,
        "state": abbr,
        "in_cer_panel": 1,
        "in_cdi_dii_panel": in_cdidii.astype(int),
        "removed_S1_full_exit": s1_fail.astype(int),
        "removed_S2_later_year_below_floor": s2_fail.astype(int),
        "removed_S3_baseline_below_floor": s3_fail.astype(int),
    })
    g = out.groupby(["state_fips", "state"], as_index=False).sum(numeric_only=True)

    # Connecticut: how many panel tracts carry a planning-region GEOID (091xx),
    # and how many still carry a legacy county GEOID (090xx). The rename is a
    # bijection, so both counts together are just "CT tracts in the panel" --
    # the split is what shows the harmonisation actually happened.
    ct = state.str.startswith("09")
    g["ct_planning_region_geoid"] = 0
    g["ct_legacy_county_geoid"] = 0
    if bool(ct.any()):
        c3 = df.loc[ct.to_numpy(), "fips11"].astype(str).str[:5]
        planning = int((c3.astype(int) >= 9110).sum())
        legacy = int(len(c3) - planning)
        g.loc[g["state_fips"] == "09", "ct_planning_region_geoid"] = planning
        g.loc[g["state_fips"] == "09", "ct_legacy_county_geoid"] = legacy

    g = g.sort_values("state_fips").reset_index(drop=True)
    g["min_policies_both_years"] = floor

    tot = {
        "CER": int(g["in_cer_panel"].sum()),
        "CDI": int(g["in_cdi_dii_panel"].sum()),
        "DII": int(g["in_cdi_dii_panel"].sum()),
    }
    rows = []
    for outcome in ("CER", "CDI", "DII"):
        frozen = FROZEN_A8F9B9F[outcome]
        current = tot[outcome]
        explained = (int(g["removed_S3_baseline_below_floor"].sum())
                     if outcome != "CER" else 0)
        rows.append({
            "outcome": outcome,
            "frozen_a8f9b9f": frozen,
            "current": current,
            "delta": current - frozen,
            "removed_S1_full_exit": int(g["removed_S1_full_exit"].sum()) if outcome != "CER" else 0,
            "removed_S2_later_year_below_floor": int(g["removed_S2_later_year_below_floor"].sum()) if outcome != "CER" else 0,
            "removed_S3_baseline_below_floor_added_after_freeze": explained,
            "residual_not_attributable_from_artefacts": (current - frozen),
        })
    summary = pd.DataFrame(rows)
    summary["frozen_source"] = FROZEN_SOURCE

    # THE ARITHMETIC DOES NOT CLOSE, AND THAT IS THE FINDING. Recorded, not
    # interpreted: this script measures, and the two facts below are what it
    # measured. Neither is explained here, and no mechanism is proposed.
    s3_total = int(g["removed_S3_baseline_below_floor"].sum())
    notes = []
    for _, r in summary.iterrows():
        if r["outcome"] == "CER":
            notes.append(
                f"delta = {int(r['delta'])}. S1/S2/S3 are ALL ZERO for CER by "
                "construction -- the extensive margin applies none of them (CER keeps "
                "full-exit tracts and takes no policy floor). So the entire CER "
                "movement originates UPSTREAM of 10_SQ2_threshold.py, in the "
                "fiar_tract panel that 07_acs_nfip_match.py writes. Nothing in this "
                "stage can account for any part of it.")
        else:
            gap = int(r["delta"]) + s3_total
            notes.append(
                f"delta = {int(r['delta'])}, but the S3 baseline floor -- the one "
                f"filter added AFTER the a8f9b9f freeze (2026-07-29, preregistration "
                f"entry 2) -- removes {s3_total} tracts. If S3 were the only "
                f"post-freeze change the delta would be {-s3_total}. It is not: "
                f"{int(r['delta'])} - ({-s3_total}) = +{gap} tracts are UNEXPLAINED, "
                "i.e. the current sample contains that many tracts the frozen one did "
                "not, offsetting most of the S3 removal. This component is recorded, "
                "not attributed: the a8f9b9f tract list is not in this repository "
                "(panels are gitignored; tests/baseline/sq2_current was captured later "
                "and already carries the current counts), so no per-tract difference "
                "can be computed and no mechanism is inferred here.")
    summary["note"] = notes
    summary["method_note"] = (
        "The S1/S2/S3 columns describe TODAY'S filters and are NOT a decomposition "
        "of delta. residual_not_attributable_from_artefacts restates delta for that "
        "reason.")
    return g, summary


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    th = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_sample_delta")

    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        by_state, summary = build(th, con)
    finally:
        con.close()

    p1 = os.path.join(OUT_DIR, "sq2_tract_count_delta_by_state.csv")
    p2 = os.path.join(OUT_DIR, "sq2_tract_count_delta_summary.csv")
    by_state.to_csv(p1, index=False)
    summary.to_csv(p2, index=False)

    print("=" * 78)
    print("SQ2 estimation sample vs the a8f9b9f freeze")
    print("=" * 78)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(summary.drop(columns=["frozen_source", "note"]).to_string(index=False))
    print()
    print("  The a8f9b9f tract list is NOT in this repository, so the delta cannot be")
    print("  attributed per state by differencing. The table below is TODAY'S sample")
    print("  composition, which is what a re-freeze needs to describe.")
    print()
    top = by_state.sort_values("in_cer_panel", ascending=False).head(12)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(top.to_string(index=False))
    print()
    print(f"  states: {len(by_state)}   CER panel {int(by_state['in_cer_panel'].sum()):,}   "
          f"CDI/DII panel {int(by_state['in_cdi_dii_panel'].sum()):,}")
    print(f"  removed  S1 {int(by_state['removed_S1_full_exit'].sum()):,}"
          f"   S2 {int(by_state['removed_S2_later_year_below_floor'].sum()):,}"
          f"   S3 {int(by_state['removed_S3_baseline_below_floor'].sum()):,}")
    ctrow = by_state[by_state["state_fips"] == "09"]
    if len(ctrow):
        r = ctrow.iloc[0]
        print(f"  Connecticut: {int(r['ct_planning_region_geoid'])} planning-region GEOIDs, "
              f"{int(r['ct_legacy_county_geoid'])} legacy county GEOIDs "
              f"({int(r['in_cer_panel'])} CT tracts in the CER panel)")
    print()
    for p in (p1, p2):
        print(f"  -> {os.path.relpath(p, BASE_DIR)}")

    manifest = {
        "script": "scripts/sq2_sample_delta_by_state.py",
        "status": ("DIAGNOSTIC -- measurement only; writes nothing under "
                   "output/tables/sq2/ and re-estimates nothing"),
        "environment": core_io.environment_info(),
        "frozen_reference": FROZEN_A8F9B9F,
        "frozen_source": FROZEN_SOURCE,
        "current": {"CER": int(by_state["in_cer_panel"].sum()),
                    "CDI": int(by_state["in_cdi_dii_panel"].sum()),
                    "DII": int(by_state["in_cdi_dii_panel"].sum())},
        "limitation": ("the a8f9b9f tract list is not in this repository, so the delta "
                       "is reported but NOT decomposed per state"),
    }
    with open(os.path.join(OUT_DIR, "sq2_sample_delta_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)


if __name__ == "__main__":
    main()
