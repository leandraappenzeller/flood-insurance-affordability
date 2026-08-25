"""
TEST_CPI_U_FETCH.PY — the deflator cannot be fetched for the wrong year
============================================================================
PURPOSE
-------
`core_io.load_cpi_u()` validates the reference CSV but never sees BLS output, so
it cannot know whether a row's value is the value BLS publishes FOR THAT YEAR.
`scripts/cpi_u_fetch.py` is where that check lives, and this is where the check
is held to its job.

THE CASE THIS IS BUILT ON (2026-08-25)
--------------------------------------
The unauthenticated v1 JSON API, asked for `startyear=2022&endyear=2022`,
answered `REQUEST_SUCCEEDED` with an `Annual` value of 321.943 — the **2025**
annual average — and no 2022 row at all. Right series, right magnitude, success
status, wrong year. `test_the_v1_api_shaped_reply_is_rejected` replays that
reply verbatim from the recorded response and requires it to raise.

No network anywhere here: every fixture is a literal, so the tests keep working
when BLS is throttling, which it does aggressively.
"""

from __future__ import annotations

import importlib.util
import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO_ROOT, "scripts", "cpi_u_fetch.py")


def _load():
    spec = importlib.util.spec_from_file_location("cpi_u_fetch", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cpi_u_fetch"] = mod
    spec.loader.exec_module(mod)
    return mod


cpi = _load()

#: Bulk-file lines, in the real tab-separated layout, trimmed to what is read.
BULK = [
    "series_id\tyear\tperiod\tvalue\tfootnote_codes",
    "CUUR0000SA0\t2022\tM11\t297.711\t",
    "CUUR0000SA0\t2022\tM12\t296.797\t",
    "CUUR0000SA0\t2022\tM13\t292.655\t",
    "CUUR0000SA0\t2023\tM13\t304.702\t",
    "CUUR0000SA0\t2024\tM13\t313.689\t",
    "CUUR0000SA0\t2025\tM13\t321.943\t",
    "CUUR0000SA0S\t2022\tM13\t999.999\t",     # a DIFFERENT series, same year
]


class TestParseBulk:

    def test_the_header_and_other_series_are_dropped(self):
        rows = cpi.parse_bulk(BULK)
        assert {r["series_id"] for r in rows} == {"CUUR0000SA0"}
        assert all(r["year"] != "series_id" for r in rows)
        assert len(rows) == 6

    def test_fields_are_stripped(self):
        rows = cpi.parse_bulk(["CUUR0000SA0 \t 2022 \t M13 \t 292.655 \t"])
        assert rows == [{"series_id": "CUUR0000SA0", "year": "2022",
                         "period": "M13", "value": "292.655"}]

    def test_a_short_line_is_ignored_rather_than_crashing(self):
        assert cpi.parse_bulk(["CUUR0000SA0\t2022"]) == []


class TestTheYearCheck:
    """The property the whole script exists for."""

    def test_the_right_year_is_returned(self):
        rows = cpi.parse_bulk(BULK)
        assert cpi.select_annual_average(rows, 2022) == 292.655
        assert cpi.select_annual_average(rows, 2024) == 313.689

    def test_the_v1_api_shaped_reply_is_rejected(self):
        """The recorded incident: asked for 2022, served 2024–2026.

        Values verbatim from the 2026-08-25 response.
        """
        served = cpi.parse_bulk([
            "CUUR0000SA0\t2024\tM13\t313.689\t",
            "CUUR0000SA0\t2025\tM13\t321.943\t",
        ])
        with pytest.raises(cpi.YearMismatch) as exc:
            cpi.select_annual_average(served, 2022)
        msg = str(exc.value)
        assert "2022" in msg and "['2024', '2025']" in msg
        assert "ignores startyear/endyear" in msg

    def test_the_mismatch_is_its_own_exception_type(self):
        """'served the wrong year' must be distinguishable from 'no data'."""
        assert issubclass(cpi.YearMismatch, ValueError)
        with pytest.raises(ValueError, match="no rows at all"):
            cpi.select_annual_average([], 2022)

    @pytest.mark.parametrize("year", [2019, 2021, 2026, 2030])
    def test_a_year_absent_from_the_file_raises(self, year):
        with pytest.raises(cpi.YearMismatch):
            cpi.select_annual_average(cpi.parse_bulk(BULK), year)

    def test_a_monthly_value_is_never_returned_as_the_annual_average(self):
        """M11/M12 for 2022 are present and must not be mistaken for M13."""
        assert cpi.select_annual_average(cpi.parse_bulk(BULK), 2022) == 292.655

    def test_a_file_without_an_annual_row_refuses_to_compute_one(self):
        """The published annual average is not the mean of the months."""
        monthly = cpi.parse_bulk(["CUUR0000SA0\t2022\tM11\t297.711\t",
                                  "CUUR0000SA0\t2022\tM12\t296.797\t"])
        with pytest.raises(ValueError, match="refusing to compute"):
            cpi.select_annual_average(monthly, 2022)

    def test_a_mixed_series_table_is_rejected(self):
        mixed = [{"series_id": "CUUR0000SA0", "year": "2022",
                  "period": "M13", "value": "292.655"},
                 {"series_id": "CUUR0000SA0S", "year": "2022",
                  "period": "M13", "value": "999.999"}]
        with pytest.raises(ValueError, match="other series"):
            cpi.select_annual_average(mixed, 2022)

    def test_two_annual_rows_for_one_year_are_rejected(self):
        dup = cpi.parse_bulk(["CUUR0000SA0\t2022\tM13\t292.655\t",
                              "CUUR0000SA0\t2022\tM13\t292.656\t"])
        with pytest.raises(ValueError, match="expected one"):
            cpi.select_annual_average(dup, 2022)

    def test_a_non_positive_value_is_rejected(self):
        bad = cpi.parse_bulk(["CUUR0000SA0\t2022\tM13\t0.0\t"])
        with pytest.raises(ValueError, match="non-positive"):
            cpi.select_annual_average(bad, 2022)


class TestCompareAgainstTheReferenceTable:

    def test_matching_rows_report_match(self):
        rows = cpi.compare({2023: 304.702, 2024: 313.689},
                           {2023: 304.702, 2024: 313.689})
        assert [r["verdict"] for r in rows] == ["MATCH", "MATCH"]

    def test_a_changed_value_reports_differs(self):
        rows = cpi.compare({2024: 313.689}, {2024: 321.943})
        assert rows[0]["verdict"] == "DIFFERS"
        assert rows[0]["reference_csv"] == 313.689
        assert rows[0]["bls_bulk_file"] == 321.943

    def test_a_year_absent_upstream_is_reported_not_skipped(self):
        rows = cpi.compare({1994: 148.2}, {2024: 313.689})
        assert rows[0]["verdict"] == "MISSING FROM BULK FILE"

    def test_the_live_reference_table_parses_and_carries_2022(self):
        table = cpi.read_reference(
            os.path.join(REPO_ROOT, cpi.REFERENCE_CSV))
        assert table[2022] == 292.655
        # the four rows that pre-date 2026-08-25, unchanged
        assert table[1994] == 148.2
        assert table[2016] == 240.007
        assert table[2023] == 304.702
        assert table[2024] == 313.689


class TestContactAddress:

    def test_no_personal_address_is_hard_coded(self):
        """A contact address is the author's to give, not this script's.

        Matched as a PATTERN rather than against one known address: naming the
        address here would put it in a tracked file to forbid it, and would miss
        the next one. The example domains the docstrings use are excluded.
        """
        import re as _re
        source = open(SCRIPT, encoding="utf-8").read()
        assert "@" not in cpi.USER_AGENT_BASE
        found = [a for a in _re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", source)
                 if not a.endswith((".invalid", ".example"))]
        assert found == [], f"an e-mail address is hard-coded: {found}"

    def test_the_contact_is_added_only_when_configured(self, monkeypatch):
        monkeypatch.delenv("BLS_CONTACT", raising=False)
        assert cpi.user_agent() == cpi.USER_AGENT_BASE
        monkeypatch.setenv("BLS_CONTACT", "someone@example.invalid")
        assert cpi.user_agent().endswith("contact someone@example.invalid")

    def test_a_blank_contact_is_not_appended(self, monkeypatch):
        monkeypatch.setenv("BLS_CONTACT", "   ")
        assert cpi.user_agent() == cpi.USER_AGENT_BASE
