"""Tests for the merged tract units of 07b_tract_units.

A pure split forms one unit whose policies are summed over its codes
(through 07's in-force predicate) and whose income is the median
interpolated from its 2020 members' summed B19001 brackets. A
many-to-many chain forms one connected component, and an unchanged tract
is its own unit and keeps its tract income and FIAR. Further tests pin
byte-identical unit files across runs, sorted aggregates and the written
dtypes.

Notes
-----
Synthetic data only, written to tmp_path.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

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
    """Build a 2010-to-2020 tract relationship table."""
    return pd.DataFrame(pairs, columns=["GEOID_TRACT_10", "GEOID_TRACT_20"])


def _acs(rows):
    """Build an ACS frame with B19001 bracket counts."""
    out = []
    for code, counts, median in rows:
        r = {"fips11": code, "median_hh_income": median,
             **{c: float(v) for c, v in zip(BRACKETS, counts, strict=True)}}
        r["hh_total"] = float(sum(counts))
        out.append(r)
    return pd.DataFrame(out)


def _policies(path, rows):
    """Write a policy parquet with one row per given policy."""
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
    summed = {c: float(b + d) for c, b, d in zip(BRACKETS, b_counts, c_counts, strict=True)}
    assert inc.loc[A, "median_hh_income"] == pytest.approx(
        M07.interpolate_median_from_b19001(summed))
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
    # A rescue code without policies spawns no edge. Without policies in Bb,
    # Bb's edges are not built, so A's unit is {A, X, Y}.
    solo = U.build_units(rel, {A})
    assert set(solo.loc[solo["unit_id"] == A, "code"]) == {A, X, Y}


def test_an_unchanged_tract_is_its_own_unit_and_keeps_its_fiar(tmp_path):
    import duckdb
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
    # The unit's premiums come from 07b's own aggregation of three policies
    # (900, 965, 1,165: median 965, mean 1,010); the tract's are those values
    # written out, so the FIAR comparison runs through the unit code.
    nfip = str(tmp_path / "nfip.parquet")
    _policies(nfip, [(D, *Y23, cost) for cost in (900.0, 965.0, 1_165.0)])
    con = duckdb.connect()
    try:
        agg = U.unit_aggregates(con, nfip, units.assign(nfip_code=units["code"]),
                                2023, CAPS).set_index("unit_id")
    finally:
        con.close()
    tract = pd.DataFrame({"median_premium": [965.0], "mean_premium": [1_010.0],
                          "median_hh_income": [48_250.0]})
    unit = pd.DataFrame({
        "median_premium": [float(agg.loc[D, "median_premium"])],
        "mean_premium": [float(agg.loc[D, "premium_sum"] / agg.loc[D, "n_policies"])],
        "median_hh_income": [inc.loc[D, "median_hh_income"]]})
    f_t = sq1_core.compute_fiar_ratios(tract, core_stats.B19001_MIDPOINTS)
    f_u = sq1_core.compute_fiar_ratios(unit, core_stats.B19001_MIDPOINTS)
    assert f_u["FIAR_median"].item() == f_t["FIAR_median"].item()
    assert f_u["FIAR_mean"].item() == f_t["FIAR_mean"].item()
    loc = U.locate_units(units, pd.Series({D: 12.0, B: 4.0, C: 9.0}))
    assert (loc.loc[D, "state_fips"], loc.loc[D, "county"]) == ("01", "01001")
    assert loc.loc[A, "county"] == "01001" and not bool(loc.loc[A, "cross_state"])
    assert np.isfinite(f_u["FIAR_median"].item())


# =============================================================
# The unit files are reproducible byte for byte
# =============================================================
def _many_policies(path, n_codes=400, per_code=25, seed=11):
    """Write many random policies over many tract codes.

    Float costs and coverages give a GROUP BY and a SUM over DOUBLE
    something to reorder.
    """
    rng = np.random.default_rng(seed)
    codes = [f"0100100{i:04d}" for i in range(n_codes)]
    rows = []
    for c in codes:
        for _ in range(per_code):
            e = "2023-06-01" if rng.random() < 0.5 else "2024-06-01"
            t = "2024-06-01" if e.startswith("2023") else "2025-06-01"
            rows.append({
                "censusTract": c, "policyEffectiveDate": pd.Timestamp(e),
                "policyTerminationDate": pd.Timestamp(t),
                "cancellationDateOfFloodPolicy": pd.NaT,
                "totalBuildingInsuranceCoverage": float(rng.uniform(5e4, 2.5e5)),
                "totalContentsInsuranceCoverage": float(rng.uniform(0, 1e5)),
                "buildingReplacementCost": float(rng.uniform(1e5, 9e5)),
                "ratedFloodZone": "AE" if rng.random() < 0.3 else "X",
                "postFIRMConstructionIndicator": bool(rng.random() < 0.6),
                "policyCost": float(rng.uniform(300, 4000)),
                "buildingDeductibleCode": "F", "contentsDeductibleCode": "F",
            })
    pd.DataFrame(rows).to_parquet(path)
    return codes


def test_aggregation_and_write_are_byte_identical_across_runs(tmp_path):
    """Check that two runs on DuckDB's default threads write equal bytes."""
    import duckdb
    nfip = str(tmp_path / "nfip.parquet")
    codes = _many_policies(nfip)
    code_map = pd.DataFrame({"nfip_code": codes, "unit_id": codes})
    outs = []
    for run in range(2):
        con = duckdb.connect()          # DuckDB's default threads
        try:
            frame = U.unit_aggregates(con, nfip, code_map, 2023, CAPS)
        finally:
            con.close()
        path = str(tmp_path / f"run{run}" / "unit_panel.parquet")
        U.write_unit_file(frame, path)
        outs.append(Path(path).read_bytes())
    assert outs[0] == outs[1]


def test_unit_aggregates_come_back_ordered(tmp_path):
    import duckdb
    nfip = str(tmp_path / "nfip.parquet")
    codes = _many_policies(nfip, n_codes=60, per_code=5)
    code_map = pd.DataFrame({"nfip_code": codes, "unit_id": codes})
    con = duckdb.connect()
    try:
        frame = U.unit_aggregates(con, nfip, code_map, 2024, CAPS)
    finally:
        con.close()
    assert frame["unit_id"].is_monotonic_increasing


def test_written_dtypes_are_stated_not_inferred():
    df = pd.DataFrame({"unit_id": ["a", "b"], "n_codes_2010": [1.0, 2.0],
                       "is_merged": [1, 0], "cov_sum_y0": [3, 4],
                       "n_policies_y0": np.array([5, 6], dtype="int64")})
    out = U.with_written_dtypes(df)
    assert str(out["n_codes_2010"].dtype) == "int64"
    assert str(out["is_merged"].dtype) == "bool"
    assert str(out["cov_sum_y0"].dtype) == "float64"
    assert str(out["n_policies_y0"].dtype) == "float64"
    assert out["unit_id"].tolist() == ["a", "b"]


def test_a_missing_value_in_an_int_or_bool_column_raises():
    with pytest.raises(ValueError, match="n_states"):
        U.with_written_dtypes(pd.DataFrame({"n_states": [1.0, np.nan]}))
    with pytest.raises(ValueError, match="cross_state"):
        U.with_written_dtypes(pd.DataFrame({"cross_state": [True, None]}))


def test_the_unit_sums_run_on_one_duckdb_thread():
    """Check that 07b adds its float sums in one fixed order.

    On several threads DuckDB's partial sums depend on the partitioning, and
    ratio_sum differed in the last bit between two runs of the pass on
    identical inputs (decision DUCKDB-THREADS, 2026-11-04). The synthetic
    test above is too small to show it, so this one reads the source.
    """
    import inspect
    assert 'con.execute("SET threads TO 1")' in inspect.getsource(U.build_unit_sums)
