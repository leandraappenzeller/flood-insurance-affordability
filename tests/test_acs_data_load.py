"""test_acs_data_load.py - 04's download loop with a fake Census client

COVERS    04_acs_data_load.run_downloads
PINS      -
FIXTURES  acs (the stage module), FakeCensus
DATA      synthetic only; tables written to tmp_path
REGISTER  D4.4

A national ACS table is complete or it is not saved. Before D4.4 a state whose
API call failed was skipped and the remaining states were saved as the
national table. Now:

  * a complete download is saved and returns no missing states;
  * one failed state stops the run before that table is written;
  * --allow-missing-states (allow_missing_states=True) saves the table and
    returns the missing states, which main() records in the manifest.

No network: the client is a fake that answers every state but the ones it is
told to fail.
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
    """04_acs_data_load.py, loaded once for the module."""
    spec = importlib.util.spec_from_file_location(
        "_acs_data_load_under_test", os.path.join(_SRC, "04_acs_data_load.py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules["_acs_data_load_under_test"] = m
    spec.loader.exec_module(m)
    return m


class _Dataset:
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
    def __init__(self, fail: set[str] = frozenset()):
        self.acs5 = _Dataset(set(fail))


def _written(out_dir):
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
    """Replace fetch_state_table by a recorder that passes through to the real
    one (with the fake client), so the frames are what the stage would build."""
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
    """SB-2: the table loop moved into download_table_for_vintage; the fetch
    calls (year, then table, then State) and the files written are unchanged."""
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
    """The vintage is the caller's: a year outside ACS_VINTAGE downloads to the
    named file, stamped with that vintage, and reports nothing missing."""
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
