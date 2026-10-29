"""Tests for the download loop of 04_acs_data_load.py with a fake client.

A national ACS table is saved only when it is complete. A complete
download is saved and reports no missing state; one failed state stops
the run before the table is written; allow_missing_states=True saves the
table and returns the missing states, which main() records in the
manifest.

Notes
-----
Synthetic data only, written to tmp_path. No network: the fake client
answers every state except the ones it is told to fail.
"""
from __future__ import annotations

import importlib.util
import os
import sys

import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO, "src")
sys.path[:0] = [_SRC, _REPO]

TABLE = "B19013"


@pytest.fixture(scope="module")
def acs():
    """Load 04_acs_data_load.py once for the module.

    Returns
    -------
    module
        The stage module.
    """
    spec = importlib.util.spec_from_file_location(
        "_acs_data_load_under_test", os.path.join(_SRC, "04_acs_data_load.py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules["_acs_data_load_under_test"] = m
    spec.loader.exec_module(m)
    return m


class _Dataset:
    """Fake acs5 dataset that returns two tracts per state or fails.

    Parameters
    ----------
    fail : set of str
        State FIPS codes whose request raises ConnectionError.
    """

    def __init__(self, fail: set[str]):
        self.fail = fail

    def get(self, variables, geo, year):
        fips = geo["in"].split(":")[1]
        if fips in self.fail:
            raise ConnectionError(f"state {fips} timed out")
        rows = []
        for t in range(2):
            row = {v: ("Tract" if v == "NAME" else "50000") for v in variables}
            row.update({"state": fips, "county": "001", "tract": f"00010{t}"})
            rows.append(row)
        return rows


class FakeCensus:
    """Fake Census client whose acs5 dataset fails the given states.

    Parameters
    ----------
    fail : set of str, optional
        State FIPS codes whose request raises ConnectionError.
    """

    def __init__(self, fail: set[str] = frozenset()):
        """Build the fake acs5 dataset.

        Parameters
        ----------
        fail : set of str, optional
            State FIPS codes whose request raises ConnectionError.
        """
        self.acs5 = _Dataset(set(fail))


def _written(out_dir):
    """Return the table files written to a directory.

    Parameters
    ----------
    out_dir : str or pathlib.Path
        Directory the download loop wrote to.

    Returns
    -------
    list of str
        Sorted names of the files of the tested table.
    """
    return sorted(f for f in os.listdir(out_dir) if f.startswith(f"acs_{TABLE}_"))


def test_a_complete_download_is_saved_and_reports_nothing_missing(acs, tmp_path):
    missing = acs.run_downloads(FakeCensus(), str(tmp_path), (TABLE,))
    assert missing == {}
    assert _written(tmp_path)


def test_one_failed_state_stops_the_run_before_the_table_is_written(acs, tmp_path):
    wy = next(s for s in acs.ALL_STATES if s.abbr == "WY")
    with pytest.raises(SystemExit, match="refusing to save .*WY"):
        acs.run_downloads(FakeCensus({wy.fips}), str(tmp_path), (TABLE,))
    assert _written(tmp_path) == []


def _recording_fetch(acs, monkeypatch):
    """Replace the state fetch by a recorder that calls the real one.

    The recorder passes through to the real function with the fake client,
    so the frames are the ones the stage would build.

    Parameters
    ----------
    acs : module
        The stage module from the `acs` fixture.
    monkeypatch : pytest.MonkeyPatch
        Fixture used to replace the function.

    Returns
    -------
    list of tuple
        Recorded calls as (table, state abbreviation, analysis year,
        ACS vintage), filled as the loop runs.
    """
    calls = []
    real = acs.fetch_state_table

    def fake(dataset, state, table_def, analysis_year, acs_vintage):
        table = next(t for t, d in acs.TABLE_DEFINITIONS.items() if d is table_def)
        calls.append((table, state.abbr, analysis_year, acs_vintage))
        return real(dataset, state, table_def, analysis_year, acs_vintage)

    monkeypatch.setattr(acs, "fetch_state_table", fake)
    return calls


def test_run_downloads_calls_every_year_table_and_state_in_order(acs, tmp_path,
                                                                 monkeypatch):
    """Check the fetch order (year, then table, then state) and the files."""
    calls = _recording_fetch(acs, monkeypatch)
    missing = acs.run_downloads(FakeCensus(), str(tmp_path))
    years = acs.acs_download_years(acs.YEARS)
    assert missing == {}
    assert calls == [(t, s.abbr, y, acs.acs_vintage_for(y))
                     for y in years for t in acs.TABLE_DEFINITIONS
                     for s in acs.ALL_STATES]
    assert sorted(os.listdir(tmp_path)) == sorted(
        f"acs_{t}_{y}.parquet" for y in years for t in acs.TABLE_DEFINITIONS)


def test_download_table_for_vintage_needs_no_registered_year(acs, tmp_path,
                                                             monkeypatch):
    """Check that a year outside ACS_VINTAGE downloads with the given vintage.

    The file goes to the named path, is stamped with that vintage, and
    nothing is reported missing.
    """
    calls = _recording_fetch(acs, monkeypatch)
    out = tmp_path / "any_name.parquet"
    two = acs.ALL_STATES[:2]
    missing = acs.download_table_for_vintage(
        TABLE, 2020, two, str(out), dataset=FakeCensus().acs5)
    assert missing == []
    assert calls == [(TABLE, s.abbr, 2020, 2020) for s in two]
    assert os.listdir(tmp_path) == ["any_name.parquet"]
    import pandas as pd
    df = pd.read_parquet(out)
    assert set(df["acs_vintage"]) == {2020} and set(df["analysis_year"]) == {2020}
    assert len(df) == 2 * len(two)


def test_allow_missing_states_saves_and_returns_the_missing_states(acs, tmp_path):
    wy = next(s for s in acs.ALL_STATES if s.abbr == "WY")
    missing = acs.run_downloads(FakeCensus({wy.fips}), str(tmp_path), (TABLE,),
                                allow_missing_states=True)
    assert missing and all(v == ["WY"] for v in missing.values())
    assert all(k.startswith(f"{TABLE} ") for k in missing)
    assert len(_written(tmp_path)) == len(missing)
