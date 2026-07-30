"""
Unit tests for the pure helpers in src/11_SQ3_coastal_inland.py (SQ3 PART 2, the
coastal-vs-inland cut) and the two shared coastal helpers it borrows from
src/11_SQ3_statecomparison.py:

  * _coastal_states_from_nri / _coastal_state_fips_from_nri — the grouping rule
    (a state is coastal iff >=1 census tract has CFLD_EALT > 0), read from
    08_NRI.py's prepared per-tract index.
  * compute_coastal_inland_comparison — the PART 2B policy-weighted P50 gap, on a
    constructed two-group sample whose gap is known in closed form.
  * describe_coastal_inland_grouping — the grouping writer's column contract.
  * the role="descriptive" stamp required by author decision D-E2.

The heavier arms (the 5,000-draw bootstrap, the dynamic-indicator rollups) are
integration-scale and depend on processed data files, so they are exercised by
running the script, not here.

Run standalone (no pytest required):
    python tests/test_sq3_coastal_inland.py
or, if pytest is installed:
    pytest tests/test_sq3_coastal_inland.py
"""
import importlib.util
import os
import tempfile

import numpy as np
import pandas as pd

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MOD_PATH = os.path.join(_ROOT, "src", "11_SQ3_coastal_inland.py")
_spec = importlib.util.spec_from_file_location("sq3_coastal_inland", _MOD_PATH)
ci = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ci)

# The shared state module, reached through the coastal module's own binding.
sq3 = ci._SQ3


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _write_mini_nri_tract(proc_dir: str, rows: list[dict]) -> None:
    """
    Write a miniature stand-in for 08_NRI.py's nri_flood_index_tract.parquet.

    Mirrors 08's real contract: the file is ALREADY restricted to the 51 analysis
    states (STATEFIPS <= 56) and a NULL hazard EAL is ALREADY coalesced to 0. The
    SQ3 helpers rely on both, which is why they do no filtering of their own.
    """
    pd.DataFrame(rows).to_parquet(
        os.path.join(proc_dir, sq3.NRI_TRACT_INDEX_FILENAME), index=False)


_MINI_NRI = [
    # FL: two tracts, one with positive coastal-flood EAL -> COASTAL
    {"fips11": "12000000001", "state_fips": "12", "STATEABBRV": "FL", "CFLD_EALT": 1_000.0},
    {"fips11": "12000000002", "state_fips": "12", "STATEABBRV": "FL", "CFLD_EALT": 0.0},
    # AZ: every tract exactly zero -> INLAND
    {"fips11": "04000000001", "state_fips": "04", "STATEABBRV": "AZ", "CFLD_EALT": 0.0},
    {"fips11": "04000000002", "state_fips": "04", "STATEABBRV": "AZ", "CFLD_EALT": 0.0},
    # IL: a single Great-Lakes tract with a tiny positive EAL -> COASTAL (D-E1)
    {"fips11": "17000000001", "state_fips": "17", "STATEABBRV": "IL", "CFLD_EALT": 0.01},
    {"fips11": "17000000002", "state_fips": "17", "STATEABBRV": "IL", "CFLD_EALT": 0.0},
    # WY: NaN rather than 0 -> must NOT count as coastal (NaN > 0 is False)
    {"fips11": "56000000001", "state_fips": "56", "STATEABBRV": "WY", "CFLD_EALT": np.nan},
]


# --------------------------------------------------------------------------- #
# _coastal_states_from_nri / _coastal_state_fips_from_nri
# --------------------------------------------------------------------------- #
def test_coastal_states_rule_positive_zero_and_nan():
    with tempfile.TemporaryDirectory() as d:
        _write_mini_nri_tract(d, _MINI_NRI)
        coastal = sq3._coastal_states_from_nri(d)
    # any tract with CFLD_EALT > 0 makes the state coastal, however small
    assert coastal == {"FL", "IL"}
    # an all-zero state is inland; a NaN EAL is not "> 0" and must not sneak in
    assert "AZ" not in coastal and "WY" not in coastal


def test_coastal_state_fips_matches_abbreviation_helper():
    with tempfile.TemporaryDirectory() as d:
        _write_mini_nri_tract(d, _MINI_NRI)
        fips = sq3._coastal_state_fips_from_nri(d)
        abbr = sq3._coastal_states_from_nri(d)
    # FIPS-keyed companion must select exactly the same states, zero-padded
    assert fips == frozenset({"12", "17"})
    assert len(fips) == len(abbr)
    assert all(len(f) == 2 for f in fips)


def test_coastal_helpers_raise_a_pointing_error_when_08_has_not_run():
    with tempfile.TemporaryDirectory() as d:
        try:
            sq3._coastal_states_from_nri(d)
            raised = ""
        except FileNotFoundError as exc:
            raised = str(exc)
    assert "08_NRI.py" in raised, "the error must name the stage that produces the input"


# --------------------------------------------------------------------------- #
# describe_coastal_inland_grouping — column contract
# --------------------------------------------------------------------------- #
def test_grouping_writer_column_contract():
    with tempfile.TemporaryDirectory() as d:
        _write_mini_nri_tract(d, _MINI_NRI)
        df = ci.describe_coastal_inland_grouping(d)

    assert list(df.columns) == ["state_abbr", "group"]
    # every one of the 51 analysis units appears exactly once
    assert len(df) == len(sq3.US_STATES_AND_DC)
    assert set(df["state_abbr"]) == set(sq3.US_STATES_AND_DC)
    assert df["state_abbr"].is_unique
    # only the two group labels, and the split follows the rule above
    assert set(df["group"]) <= {"coastal", "inland"}
    g = df.set_index("state_abbr")["group"]
    assert g["FL"] == "coastal" and g["IL"] == "coastal"      # D-E1: IL is coastal
    assert g["AZ"] == "inland" and g["WY"] == "inland"
    # a state absent from the NRI frame entirely must default to inland, not vanish
    assert g["VT"] == "inland"


# --------------------------------------------------------------------------- #
# compute_coastal_inland_comparison — the PART 2B gap
# --------------------------------------------------------------------------- #
def _two_group_fiar() -> pd.DataFrame:
    """
    A constructed sample with a PW-P50 gap that is known by construction.

    Coastal (FL) tracts carry FIAR 0.01 with all the policy weight on 0.01;
    inland (AZ) tracts carry FIAR 0.03 with all the weight on 0.03. The
    policy-weighted median is therefore 0.01 for coastal and 0.03 for inland,
    so the coastal-minus-inland gap is exactly -0.02.
    """
    return pd.DataFrame({
        "propertyState": ["FL", "FL", "FL", "AZ", "AZ", "AZ"],
        "FIAR_median":   [0.01, 0.01, 0.09, 0.03, 0.03, 0.09],
        "n_policies":    [100.0, 100.0, 1.0, 100.0, 100.0, 1.0],
    })


def test_coastal_inland_pw_p50_gap_is_the_constructed_value():
    df = _two_group_fiar()
    with tempfile.TemporaryDirectory() as d:
        _write_mini_nri_tract(d, _MINI_NRI)
        out = ci.compute_coastal_inland_comparison(
            {2023: df}, [2023], d, n_boot=200, seed=0)

    assert len(out) == 1
    r = out.iloc[0]
    assert np.isclose(r["pw_p50_coastal"], 0.01)
    assert np.isclose(r["pw_p50_inland"], 0.03)
    assert np.isclose(r["pw_p50_gap_coastal_minus_inland"], -0.02)
    # group sizes are tract counts, not policy counts
    assert r["n_tracts_coastal"] == 3 and r["n_tracts_inland"] == 3


def test_coastal_inland_comparison_is_stamped_descriptive():
    """D-E2: H5 is descriptive, and the artefact must say so on its own."""
    df = _two_group_fiar()
    with tempfile.TemporaryDirectory() as d:
        _write_mini_nri_tract(d, _MINI_NRI)
        out = ci.compute_coastal_inland_comparison(
            {2023: df}, [2023], d, n_boot=50, seed=0)
    assert "role" in out.columns
    assert set(out["role"]) == {"descriptive"}


def test_coastal_inland_gap_reverses_when_the_groups_swap():
    """Sign convention: the gap is coastal MINUS inland, not the other way round."""
    df = _two_group_fiar()
    swapped = df.copy()
    swapped["propertyState"] = swapped["propertyState"].map({"FL": "AZ", "AZ": "FL"})
    with tempfile.TemporaryDirectory() as d:
        _write_mini_nri_tract(d, _MINI_NRI)
        a = ci.compute_coastal_inland_comparison({2023: df}, [2023], d, n_boot=50, seed=0)
        b = ci.compute_coastal_inland_comparison({2023: swapped}, [2023], d, n_boot=50, seed=0)
    assert np.isclose(a.iloc[0]["pw_p50_gap_coastal_minus_inland"], -0.02)
    assert np.isclose(b.iloc[0]["pw_p50_gap_coastal_minus_inland"], +0.02)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS  {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    raise SystemExit(1 if failed else 0)
