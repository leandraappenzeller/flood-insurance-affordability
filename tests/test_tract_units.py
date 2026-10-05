"""test_tract_units.py - the C20 unit rule of 07b

COVERS    07_acs_nfip_match._interpolate_median_from_b19001;
          07b_tract_units.{build_units, locate_units, unit_aggregates,
          unit_income}; core_io.load_sibling; core_stats;
          sq1_core.compute_fiar_ratios
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  C20

Three behaviours on synthetic inputs in tmp_path:

  1. a pure split forms ONE unit whose policies are the sum over its codes
     (grouped in SQL through 07's in-force predicate) and whose income is the
     median interpolated from the summed B19001 brackets of its 2020 members;
  2. a many-to-many chain forms ONE connected component;
  3. an unchanged tract is its own unit and keeps its tract income and FIAR.

RUN
---
  python -m pytest tests/test_tract_units.py -v
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "src"))
sys.path.insert(0, REPO_ROOT)

import core_io  # noqa: E402
import core_stats  # noqa: E402
import sq1_core  # noqa: E402

U = core_io.load_sibling("07b_tract_units.py", "_tract_units_under_test")
M07 = core_io.load_sibling("07_acs_nfip_match.py", "_acs_nfip_match_for_unit_test")

A, B, C, D = "01001000100", "01001000201", "01001000202", "01001000300"
BRACKETS = list(core_stats.B19001_COLS)


def _rel(pairs):
    return pd.DataFrame(pairs, columns=["GEOID_TRACT_10", "GEOID_TRACT_20"])


def _acs(rows):
    out = []
    for code, counts, median in rows:
        r = {"fips11": code, "median_hh_income": median,
             **{c: float(v) for c, v in zip(BRACKETS, counts)}}
        r["hh_total"] = float(sum(counts))
        out.append(r)
    return pd.DataFrame(out)


def _policies(path, rows):
    """rows: (code, effective, termination, cost). Everything else in force."""
    pd.DataFrame([{
        "censusTract": code, "policyEffectiveDate": pd.Timestamp(e),
        "policyTerminationDate": pd.Timestamp(t), "cancellationDateOfFloodPolicy": pd.NaT,
        "totalBuildingInsuranceCoverage": 200_000.0, "totalContentsInsuranceCoverage": 0.0,
        "buildingReplacementCost": 250_000.0, "ratedFloodZone": "X",
        "postFIRMConstructionIndicator": True, "policyCost": cost,
        "buildingDeductibleCode": "F", "contentsDeductibleCode": None,
    } for code, e, t, cost in rows]).to_parquet(path)


CAPS = {"building_cap": 250_000.0, "ded_floor": 1_250.0, "ded_ceiling": 10_000.0}
Y23 = ("2023-06-01", "2024-06-01")
Y24 = ("2024-06-01", "2025-06-01")


def test_a_pure_split_is_one_unit_with_summed_policies_and_interpolated_income(tmp_path):
    import duckdb
    rel = _rel([(A, B), (A, C), (D, D)])
    units = U.build_units(rel, {A, B, C, D})
    assert set(units.loc[units["unit_id"] == A, "code"]) == {A, B, C}
    assert units.loc[units["code"] == A, "code_side"].item() == "2010"
    assert bool(units.loc[units["code"] == B, "is_merged"].item())

    nfip = str(tmp_path / "nfip.parquet")
    _policies(nfip, [(A, *Y23, 500.0)] * 6 + [(B, *Y23, 700.0)] * 2
              + [(B, *Y24, 600.0)] * 5 + [(C, *Y24, 800.0)] * 4)
    code_map = units.assign(nfip_code=units["code"])
    con = duckdb.connect()
    try:
        a23 = U.unit_aggregates(con, nfip, code_map, 2023, CAPS).set_index("unit_id")
        a24 = U.unit_aggregates(con, nfip, code_map, 2024, CAPS).set_index("unit_id")
    finally:
        con.close()
    assert a23.loc[A, "n_policies"] == 8 and a24.loc[A, "n_policies"] == 9
    assert a23.loc[A, "median_premium"] == 500.0
    assert a23.loc[A, "premium_sum"] == 6 * 500.0 + 2 * 700.0

    b_counts = [0, 5, 5, 10, 10, 10, 10, 10, 10, 20, 10, 5, 5, 0, 0, 0]
    c_counts = [5, 5, 10, 10, 10, 5, 5, 5, 5, 10, 10, 5, 5, 5, 5, 0]
    acs = _acs([(B, b_counts, 51_000.0), (C, c_counts, 43_000.0)])
    members = units.loc[units["code_side"] != "2010", ["unit_id", "code", "is_merged"]]
    inc = U.unit_income(members, acs).set_index("unit_id")
    summed = {c: float(b + d) for c, b, d in zip(BRACKETS, b_counts, c_counts)}
    assert inc.loc[A, "median_hh_income"] == pytest.approx(
        M07._interpolate_median_from_b19001(summed))
    assert inc.loc[A, "income_method"] == U.INCOME_UNIT
    assert inc.loc[A, "n_member_acs_missing"] == 0


def test_a_many_to_many_chain_is_one_component():
    # A -> X, A -> Y, B -> Y, B -> Z: A and B share Y, so all five are one unit.
    X, Y, Z, Bb = "01001000401", "01001000402", "01001000403", "01001000500"
    rel = _rel([(A, X), (A, Y), (Bb, Y), (Bb, Z), (D, D)])
    units = U.build_units(rel, {A, Bb})
    comp = units[units["unit_id"] == A]
    assert set(comp["code"]) == {A, Bb, X, Y, Z}
    assert comp["n_codes_2010"].unique().tolist() == [2]
    assert comp["n_tracts_2020"].unique().tolist() == [3]
    # A rescue code without policies spawns no edge: Bb alone would not merge A's side.
    solo = U.build_units(rel, {A})
    assert set(solo.loc[solo["unit_id"] == A, "code"]) == {A, X, Y}


def test_an_unchanged_tract_is_its_own_unit_and_keeps_its_fiar():
    rel = _rel([(A, B), (A, C), (D, D)])
    units = U.build_units(rel, {A, D})
    d = units[units["code"] == D].iloc[0]
    assert d["unit_id"] == D and not bool(d["is_merged"]) and d["code_side"] == "both"
    counts = [3, 3, 4, 4, 5, 5, 5, 5, 5, 8, 8, 6, 4, 3, 2, 1]
    acs = _acs([(D, counts, 48_250.0)])
    members = units.loc[units["code"] == D, ["unit_id", "code", "is_merged"]]
    inc = U.unit_income(members, acs).set_index("unit_id")
    assert inc.loc[D, "median_hh_income"] == 48_250.0          # published, not interpolated
    assert inc.loc[D, "income_method"] == U.INCOME_TRACT
    tract = pd.DataFrame({"median_premium": [965.0], "mean_premium": [1_010.0],
                          "median_hh_income": [48_250.0]})
    unit = pd.DataFrame({"median_premium": [965.0], "mean_premium": [1_010.0],
                         "median_hh_income": [inc.loc[D, "median_hh_income"]]})
    f_t = sq1_core.compute_fiar_ratios(tract, core_stats.B19001_MIDPOINTS)
    f_u = sq1_core.compute_fiar_ratios(unit, core_stats.B19001_MIDPOINTS)
    assert f_u["FIAR_median"].item() == f_t["FIAR_median"].item()
    loc = U.locate_units(units, pd.Series({D: 12.0, B: 4.0, C: 9.0}))
    assert (loc.loc[D, "state_fips"], loc.loc[D, "county"]) == ("01", "01001")
    assert loc.loc[A, "county"] == "01001" and not bool(loc.loc[A, "cross_state"])
    assert np.isfinite(f_u["FIAR_median"].item())
