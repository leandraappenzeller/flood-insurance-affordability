"""Tests for the NRI flood risk indicator built by 08_NRI.py.

08 is the project's single source of the NRI flood risk indicator. The
tests check build_tract_index, build_state_rollup and stage_inputs: the
indicator is exactly CFLD + IFLD over the 51-state universe, every column
of the tract index equals a hand-computed frame, and POPULATION is carried
through without being coalesced.

Notes
-----
Synthetic data only. Expected values are computed by hand from a
five-tract NRI table, so they do not depend on the code under test.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile

import duckdb
import pandas as pd
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
_spec = importlib.util.spec_from_file_location("nri_stage",
                                               os.path.join(_SRC, "preprocessing", "08_NRI.py"))
assert _spec is not None and _spec.loader is not None
nri = importlib.util.module_from_spec(_spec)
sys.modules["nri_stage"] = nri
_spec.loader.exec_module(nri)


# =============================================================
# FIXTURE — a five-tract synthetic NRI table
# =============================================================
# TRACTFIPS       STATEFIPS  CFLD  IFLD  TSUN  POPULATION
# 01001000100     1          100   50    0     1000
# 01001000200     1          0     25    10    2000
# 06037000100     6          500   100   40    3000
# 36061000100     36         NULL  75    NULL  4000     <- NaN -> 0 for EALs
# 72001000100     72         900   900   900   9999     <- territory, EXCLUDED
#
# FLOOD_EALT = CFLD + IFLD:      150, 25, 600, 75      (territory dropped)
# tsun_robust = + TSUN:          150, 35, 640, 75

def _fixture_csv(tmp: str) -> str:
    """Write the five-tract synthetic NRI table as a CSV file."""
    rows = [
        ("01001000100", 1, 100.0, 50.0, 0.0, 1000),
        ("01001000200", 1, 0.0, 25.0, 10.0, 2000),
        ("06037000100", 6, 500.0, 100.0, 40.0, 3000),
        ("36061000100", 36, None, 75.0, None, 4000),
        ("72001000100", 72, 900.0, 900.0, 900.0, 9999),
    ]
    df = pd.DataFrame(rows, columns=["TRACTFIPS", "STATEFIPS", "CFLD_EALT",
                                     "IFLD_EALT", "TSUN_EALT", "POPULATION"])
    df["STATEABBRV"] = ["AL", "AL", "CA", "NY", "PR"]
    df["STATE"] = ["Alabama", "Alabama", "California", "New York", "Puerto Rico"]
    path = os.path.join(tmp, "NRI_fixture.csv")
    df.to_csv(path, index=False)
    return path.replace("\\", "/")


def _build(tmp: str) -> pd.DataFrame:
    """Build the tract index from the synthetic table."""
    return nri.build_tract_index(duckdb.connect(), _fixture_csv(tmp))


class TestTractIndex:

    def test_territories_are_excluded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            df = _build(tmp)
        assert len(df) == 4
        assert "72001000100" not in set(df["fips11"])

    def test_indicator_is_coastal_plus_inland(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            df = _build(tmp).set_index("fips11")
        assert df.loc["01001000100", "FLOOD_EALT"] == pytest.approx(150.0)
        assert df.loc["01001000200", "FLOOD_EALT"] == pytest.approx(25.0)
        assert df.loc["06037000100", "FLOOD_EALT"] == pytest.approx(600.0)

    def test_null_components_count_as_zero_in_the_indicator(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            df = _build(tmp).set_index("fips11")
        assert df.loc["36061000100", "CFLD_EALT"] == pytest.approx(0.0)
        assert df.loc["36061000100", "FLOOD_EALT"] == pytest.approx(75.0)

    def test_tsunami_variant_adds_only_tsunami(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            df = _build(tmp).set_index("fips11")
        assert df.loc["01001000200", "FLOOD_EALT_tsun_robust"] == pytest.approx(35.0)
        assert df.loc["06037000100", "FLOOD_EALT_tsun_robust"] == pytest.approx(640.0)

    def test_fips_is_eleven_characters_zero_padded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            df = _build(tmp)
        assert (df["fips11"].str.len() == 11).all()
        assert (df["state_fips"].str.len() == 2).all()

    def test_every_column_matches_the_hand_computed_frame(self) -> None:
        """Check every column except POPULATION against hand-computed values.

        The percentiles are the ranks of 150, 25, 600 and 75 (and of 150, 35,
        640 and 75 for the tsunami variant) among four tracts. The test uses
        assert_frame_equal without a tolerance, so a reordered row or a
        changed dtype fails it.
        """
        expected = pd.DataFrame({
            "fips11": ["01001000100", "01001000200", "06037000100", "36061000100"],
            "state_fips": ["01", "01", "06", "36"],
            "STATEABBRV": ["AL", "AL", "CA", "NY"],
            "STATE": ["Alabama", "Alabama", "California", "New York"],
            "CFLD_EALT": [100.0, 0.0, 500.0, 0.0],
            "IFLD_EALT": [50.0, 25.0, 100.0, 75.0],
            "TSUN_EALT": [0.0, 10.0, 40.0, 0.0],
            "FLOOD_EALT": [150.0, 25.0, 600.0, 75.0],
            "FLOOD_EALT_tsun_robust": [150.0, 35.0, 640.0, 75.0],
            "flood_pctl_national": [75.0, 25.0, 100.0, 50.0],
            "flood_pctl_national_tsun_robust": [75.0, 25.0, 100.0, 50.0],
        })
        with tempfile.TemporaryDirectory() as tmp:
            df = _build(tmp)
        pd.testing.assert_frame_equal(df[list(expected.columns)], expected)


class TestPopulationColumn:
    """Check that POPULATION is carried through and stays out of the state file."""

    def test_population_is_carried_through_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            df = _build(tmp).set_index("fips11")
        assert df.loc["01001000100", "POPULATION"] == 1000
        assert df.loc["36061000100", "POPULATION"] == 4000

    def test_population_is_not_coalesced_to_zero(self) -> None:
        """A NULL population must stay visible, not become a fabricated 0."""
        with tempfile.TemporaryDirectory() as tmp:
            path = _fixture_csv(tmp)
            # dtype=str on the key: pandas would otherwise parse TRACTFIPS as an
            # integer and drop the leading zero, so a string mask would match
            # nothing and the test would pass without testing anything.
            raw = pd.read_csv(path, dtype={"TRACTFIPS": str})
            assert (raw["TRACTFIPS"] == "01001000200").sum() == 1
            raw.loc[raw["TRACTFIPS"] == "01001000200", "POPULATION"] = None
            raw.to_csv(path, index=False)
            df = nri.build_tract_index(duckdb.connect(), path).set_index("fips11")
        assert pd.isna(df.loc["01001000200", "POPULATION"])

    def test_the_state_rollup_does_not_gain_population(self) -> None:
        """Check that the state file has no POPULATION column.

        POPULATION is a tract quantity; no consumer of the state file uses
        a state sum of it.
        """
        with tempfile.TemporaryDirectory() as tmp:
            state = nri.build_state_rollup(_build(tmp))
        assert "POPULATION" not in state.columns


class TestStateRollup:

    def test_state_totals_are_the_tract_sums(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = nri.build_state_rollup(_build(tmp)).set_index("STATEABBRV")
        assert state.loc["AL", "FLOOD_EALT"] == pytest.approx(175.0)   # 150 + 25
        assert state.loc["CA", "FLOOD_EALT"] == pytest.approx(600.0)
        assert state.loc["AL", "n_tracts"] == 2

    def test_dominant_hazard_ignores_tsunami(self) -> None:
        """Check that the dominant hazard is never tsunami.

        Tsunami enters only the robustness variant, and its ten-state
        coverage makes a dominant-tsunami state meaningless. The tract frame
        is built here, with one state whose tsunami EAL exceeds both
        indicator components, so the test fails if tsunami is counted.
        """
        tracts = pd.DataFrame({
            "fips11": ["15001000100", "36061000100"],
            "state_fips": ["15", "36"],
            "STATEABBRV": ["HI", "NY"],
            "STATE": ["Hawaii", "New York"],
            "CFLD_EALT": [10.0, 0.0],
            "IFLD_EALT": [5.0, 75.0],
            "TSUN_EALT": [100.0, 0.0],
            "FLOOD_EALT": [15.0, 75.0],
            "FLOOD_EALT_tsun_robust": [115.0, 75.0],
        })
        state = nri.build_state_rollup(tracts).set_index("STATEABBRV")
        assert state.loc["HI", "dominant_hazard"] == "CFLD"
        assert state.loc["NY", "dominant_hazard"] == "IFLD"

    def test_shares_sum_to_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = nri.build_state_rollup(_build(tmp))
        assert state["flood_us_share"].sum() == pytest.approx(1.0)


class TestProvenance:
    def test_the_stage_declares_the_raw_csv_as_its_only_input(self) -> None:
        base = os.path.dirname(_SRC)
        inputs = nri.stage_inputs(base)
        assert len(inputs) == 1
        assert inputs[0].path.endswith(nri.NRI_CSV_FILENAME)
        # A downloaded release is derived from nothing in the repo.
        assert inputs[0].depends_on == ()
