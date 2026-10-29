"""Tests for the NRI flood risk indicator built by 08_NRI.py.

08 is the project's single source of the NRI flood risk indicator. The
tests check build_tract_index, build_state_rollup and stage_inputs: the
indicator is exactly CFLD + IFLD over the 51-state universe, and the
POPULATION column left every other column byte-for-byte unchanged.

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
                                               os.path.join(_SRC, "08_NRI.py"))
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
    """Write the five-tract synthetic NRI table as a CSV file.

    Parameters
    ----------
    tmp : str
        Directory to write into.

    Returns
    -------
    str
        Path of the CSV file with forward slashes.
    """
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
    """Build the tract index from the synthetic table.

    Parameters
    ----------
    tmp : str
        Directory for the fixture CSV.

    Returns
    -------
    pandas.DataFrame
        The output of build_tract_index.
    """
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


class TestPopulationIsAdditive:
    """Check that adding POPULATION moved no other column."""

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

    def test_every_pre_existing_column_is_byte_stable(self) -> None:
        """Check that the columns other than POPULATION are identical.

        The test compares the frame with one built by the SELECT without
        POPULATION, using assert_frame_equal without a tolerance, so a
        reordered row or a changed dtype fails it.
        """
        pre_existing = ["fips11", "state_fips", "STATEABBRV", "STATE",
                        "CFLD_EALT", "IFLD_EALT", "TSUN_EALT", "FLOOD_EALT",
                        "FLOOD_EALT_tsun_robust", "flood_pctl_national",
                        "flood_pctl_national_tsun_robust"]
        with tempfile.TemporaryDirectory() as tmp:
            path = _fixture_csv(tmp)
            df_new = nri.build_tract_index(duckdb.connect(), path)
            # The SELECT without POPULATION.
            comp = ",\n            ".join(
                f"COALESCE({p}_EALT, 0) AS {p}_EALT"
                for p in nri.FLOOD_COMPONENT_PREFIXES)
            ind = " + ".join(f"COALESCE({p}_EALT, 0)"
                             for p in nri.FLOOD_INDICATOR_PREFIXES)
            rob = " + ".join(f"COALESCE({p}_EALT, 0)"
                             for p in nri.FLOOD_ROBUST_PREFIXES)
            df_old = duckdb.connect().execute(f"""
                SELECT
                    lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips11,
                    lpad(CAST(STATEFIPS AS VARCHAR),  2, '0') AS state_fips,
                    STATEABBRV, STATE,
                    {comp},
                    {ind} AS FLOOD_EALT,
                    {rob} AS FLOOD_EALT_tsun_robust
                FROM read_csv('{path}')
                WHERE CAST(STATEFIPS AS INTEGER) <= {nri.STATEFIPS_MAX}
                ORDER BY fips11
            """).df()
            df_old["flood_pctl_national"] = df_old["FLOOD_EALT"].rank(pct=True) * 100.0
            df_old["flood_pctl_national_tsun_robust"] = (
                df_old["FLOOD_EALT_tsun_robust"].rank(pct=True) * 100.0)
        pd.testing.assert_frame_equal(df_new[pre_existing], df_old[pre_existing])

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
        coverage makes a dominant-tsunami state meaningless.
        """
        with tempfile.TemporaryDirectory() as tmp:
            state = nri.build_state_rollup(_build(tmp))
        assert set(state["dominant_hazard"]) <= set(nri.FLOOD_INDICATOR_PREFIXES)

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
