"""cpi_u_fetch.py - fetch CPI-U annual averages and check them before use

PURPOSE   Fetches BLS CPI-U annual averages for a stated year and checks that
          the value is the one BLS publishes for that year; --verify checks
          data/reference/cpi_u_reference.csv row by row.
INPUTS    the BLS bulk file (downloaded, or a saved copy with --file PATH);
          data/reference/cpi_u_reference.csv
OUTPUTS   none by default (prints); with --append, the missing --year rows are
          appended to data/reference/cpi_u_reference.csv, and only if every
          row already there reproduces exactly from the bulk file
RUN       python scripts/cpi_u_fetch.py --year YYYY | --verify [--file PATH] -
          before a CPI row is added and before 13/15 are re-run;
          python scripts/cpi_u_fetch.py --file PATH --append --year YYYY ... -
          adds the missing years (CL-4.12: folds in the author's one-off
          cpi_append_from_bulk.py)
REGISTER  CL-4.11; F-116; CL-4.12

PURPOSE
-------
`data/reference/cpi_u_reference.csv` is the version-controlled deflator table.
`core_io.load_cpi_u()` validates that FILE — series, duplicates, positivity,
required years — but it never sees BLS output, so nothing in the pipeline checks
that a row's value is the value BLS publishes FOR THAT YEAR. This script is
where that check lives.

THE INCIDENT THIS EXISTS FOR (2026-08-25)
-----------------------------------------
Fetching the 2022 annual average through the unauthenticated JSON API:

    https://api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0
        ?startyear=2022&endyear=2022

returned `status: REQUEST_SUCCEEDED` and an `Annual` observation of **321.943**.
That is not the 2022 annual average — it is the **2025** one. The v1 endpoint
SILENTLY IGNORES `startyear`/`endyear` and serves only the most recent years;
the reply contained 2024, 2025 and 2026 and no 2022 row at all.

Nothing about that answer looks wrong. The series id is right, the magnitude is
right, the status says success. Written into the reference table it would have
deflated every 2022 dollar figure in the thesis by a 2025 index, and the only
visible symptom would have been numbers that were slightly too small.

What caught it was a shape check, not a value check: thirty-one monthly
observations came back for what was supposed to be one year.

THE RULE
--------
Every observation carries its OWN year field. A fetch is only usable if the
year we asked for equals the year the observation says it is. That is what
`select_annual_average()` enforces, and it is the check the API reply above
fails. The source of record is therefore the BULK FILE

    https://download.bls.gov/pub/time.series/cu/cu.data.1.AllItems

which is the complete series, one row per (series, year, period), and which
cannot silently substitute a different year because every row is labelled.

VERIFICATION, NOT TRUST
-----------------------
`--verify` re-derives EVERY row already in the reference CSV from the bulk file
and reports any disagreement. On 2026-08-25 all four pre-existing rows —
1994, 2016, 2023, 2024 — reproduced exactly, which is what establishes that the
bulk file and the table are the same series measured the same way. A new row is
only as trustworthy as that agreement.

RUN
---
  python scripts/cpi_u_fetch.py --verify
  python scripts/cpi_u_fetch.py --year 2022
  python scripts/cpi_u_fetch.py --file C:/cl1_runs/cu.data.1.AllItems --verify
  python scripts/cpi_u_fetch.py --file C:/cl1_runs/cu.data.1.AllItems --append --year 2025

--file reads a locally saved copy of the bulk file instead of downloading it
(BLS throttles the download; F-116). --append writes the --year rows the
reference CSV does not yet hold, copying the newest row's other columns, with
source_url = the bulk file and retrieval_date = today (UTC); it writes NOTHING
unless every row already in the CSV reproduces exactly from the same bulk file.
"""

from __future__ import annotations

import argparse
import csv
import os
import urllib.request
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime

BULK_URL: str = "https://download.bls.gov/pub/time.series/cu/cu.data.1.AllItems"
SERIES_ID: str = "CUUR0000SA0"
#: BLS codes the ANNUAL AVERAGE as period M13. The published annual average is
#: NOT the mean of the twelve monthly values — they differ in the last digit and
#: only the published one is citable — so the period code is what is selected,
#: never a computed mean.
ANNUAL_PERIOD: str = "M13"

#: BLS asks for a descriptive user-agent and throttles hard: a bulk fetch that
#: succeeded once may 403 for a while afterwards, and every user-agent tried
#: 403s during that window, so a 403 is a RATE LIMIT and not a header problem.
#: `fetch_bulk()` therefore backs off rather than varying the header.
#:
#: BLS also asks for a contact address. It is NOT hard-coded here: a personal
#: address does not belong in a tracked source file, and sending one to a third
#: party is the author's decision, not this script's. Set BLS_CONTACT to add it.
USER_AGENT_BASE: str = ("flood-insurance-affordability research "
                        "(ETH Zurich masters thesis)")


def user_agent() -> str:
    """The request User-Agent, with BLS_CONTACT appended when it is set."""
    contact = (os.environ.get("BLS_CONTACT") or "").strip()
    return f"{USER_AGENT_BASE}; contact {contact}" if contact else USER_AGENT_BASE

REPO_ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFERENCE_CSV: str = os.path.join("data", "reference", "cpi_u_reference.csv")


class YearMismatch(ValueError):
    """Raised when an observation's own year is not the year that was asked for."""


# =============================================================
# PURE HELPERS — what the tests exercise
# =============================================================

def parse_bulk(lines: Iterable[str], series_id: str = SERIES_ID
               ) -> list[dict[str, str]]:
    """Rows of the BLS bulk file for one series, as dicts.

    The file is tab-separated with a header and generous padding, so fields are
    stripped. Rows for other series are dropped here rather than filtered by the
    caller, because a mixed-series table is the other way this deflator could go
    silently wrong.
    """
    out: list[dict[str, str]] = []
    for raw in lines:
        parts = [p.strip() for p in raw.split("\t")]
        if len(parts) < 4 or parts[0] == "series_id":
            continue
        if parts[0] != series_id:
            continue
        out.append({"series_id": parts[0], "year": parts[1],
                    "period": parts[2], "value": parts[3]})
    return out


def select_annual_average(rows: Sequence[dict[str, str]], year: int,
                          series_id: str = SERIES_ID) -> float:
    """The published annual average for *year*, or raise.

    THE YEAR CHECK. Every candidate row is required to carry `year` equal to the
    year requested. An endpoint that ignores a year filter and answers with a
    different year — which is exactly what the v1 JSON API does — fails here
    instead of being written into the reference table.

    Raises `YearMismatch` when rows came back but none is for *year*, so the
    caller can tell "the source served the wrong year" apart from "the source
    has no data at all".
    """
    if not rows:
        raise ValueError(f"no rows at all for series {series_id}")

    wrong_series = {r["series_id"] for r in rows} - {series_id}
    if wrong_series:
        raise ValueError(
            f"rows for other series present: {sorted(wrong_series)}. Mixing "
            f"series would deflate different years with different indices.")

    annual = [r for r in rows if r["period"] == ANNUAL_PERIOD]
    if not annual:
        raise ValueError(
            f"no {ANNUAL_PERIOD} (annual average) row for series {series_id}. "
            f"The annual average is NOT the mean of the monthly values; refusing "
            f"to compute one.")

    matching = [r for r in annual if r["year"] == str(year)]
    if not matching:
        served = sorted({r["year"] for r in annual})
        raise YearMismatch(
            f"asked for the {year} annual average of {series_id}, but the "
            f"source served years {served} and none of them is {year}. This is "
            f"the failure the v1 JSON API produces: it ignores startyear/endyear "
            f"and answers with recent years under a success status. Use the bulk "
            f"file ({BULK_URL}).")
    if len(matching) > 1:
        raise ValueError(
            f"{len(matching)} annual rows for {series_id} {year}; expected one.")

    value = float(matching[0]["value"])
    if not value > 0:
        raise ValueError(f"non-positive index value {value!r} for {year}")
    return value


def read_bulk_file(path: str) -> list[str]:
    """The lines of a locally saved bulk file, or raise if it is not one."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    if not lines or not lines[0].lower().startswith("series_id"):
        raise ValueError(f"{path} is not a BLS bulk file (no series_id header line)")
    return lines


def annual_values(rows: Sequence[dict[str, str]]) -> dict[int, str]:
    """{year: the annual-average value AS PUBLISHED (text)} for the series."""
    return {int(r["year"]): r["value"] for r in rows if r["period"] == ANNUAL_PERIOD}


def append_years(path: str, published: dict[int, str], years: Iterable[int],
                 today: str) -> list[dict[str, str]]:
    """Append the *years* the reference CSV at *path* lacks, from *published*.

    Writes NOTHING unless every row already in the CSV reproduces exactly from
    *published* (the --verify rule): a bulk file that disagrees with the table
    is not a source to extend it from. A year already present is left as it is;
    a year the file does not publish is skipped. Each new row copies the newest
    row's other columns, with source_url = BULK_URL and retrieval_date = *today*.
    Returns the rows written.
    """
    table = compare(read_reference(path), {y: float(v) for y, v in published.items()})
    bad = [r for r in table if r["verdict"] != "MATCH"]
    if bad:
        raise ValueError(
            "nothing written: " + ", ".join(f"{r['year']} {r['verdict']}" for r in bad)
            + " - every existing row must reproduce from the bulk file first")
    with open(path, encoding="utf-8", newline="") as fh:
        raw = fh.read()
    fields = list(csv.DictReader(raw.splitlines()).fieldnames or [])
    existing = {int(r["year"]): r for r in csv.DictReader(raw.splitlines())}
    template = existing[max(existing)]
    added = []
    for y in sorted(set(years)):
        if y in existing:
            print(f"  {y}: already present ({existing[y]['index_value']}), unchanged")
        elif y not in published:
            print(f"  {y}: not in the bulk file (not published) - skipped")
        else:
            added.append({**template, "year": str(y), "index_value": published[y],
                          "source_url": BULK_URL, "retrieval_date": today})
    if added:
        nl = "\r\n" if "\r\n" in raw else "\n"
        with open(path, "a", encoding="utf-8", newline="") as fh:
            if raw and not raw.endswith(("\n", "\r")):
                fh.write(nl)
            w = csv.DictWriter(fh, fieldnames=fields, lineterminator=nl)
            for row in added:
                w.writerow(row)
                print(f"  added {row['year']} = {row['index_value']}")
    return added


def read_reference(path: str) -> dict[int, float]:
    """The reference CSV as {year: index_value}."""
    with open(path, encoding="utf-8", newline="") as fh:
        return {int(r["year"]): float(r["index_value"])
                for r in csv.DictReader(fh)
                if r["series_id"].strip() == SERIES_ID}


def compare(reference: dict[int, float], published: dict[int, float]
            ) -> list[dict[str, object]]:
    """One row per reference year: the table's value against the published one."""
    rows: list[dict[str, object]] = []
    for year in sorted(reference):
        have = reference[year]
        want = published.get(year)
        rows.append({
            "year": year,
            "reference_csv": have,
            "bls_bulk_file": want,
            "verdict": ("MISSING FROM BULK FILE" if want is None
                        else "MATCH" if want == have else "DIFFERS"),
        })
    return rows


# =============================================================
# NETWORK
# =============================================================

def fetch_bulk(tries: int = 5) -> list[str]:
    """The bulk file, with backoff.

    A 403 here means throttled, not forbidden: the same request succeeds again
    after a pause. Varying the user-agent does not help and only makes the
    throttle harder to recognise, so the header is held constant on purpose.
    """
    import time  # local: only this path
    delay, last = 20.0, "no attempt made"
    for attempt in range(tries):
        req = urllib.request.Request(
            BULK_URL, headers={"User-Agent": user_agent(), "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                return resp.read().decode("utf-8", "replace").splitlines()
        except Exception as exc:                          # noqa: BLE001
            last = f"{type(exc).__name__} {getattr(exc, 'code', '')}"
            if attempt < tries - 1:
                print(f"  {last} — throttled; retrying in {delay:.0f}s")
                time.sleep(delay)
                delay = min(delay * 2, 300.0)
    raise RuntimeError(
        f"{BULK_URL} failed after {tries} attempts ({last}). BLS throttles bulk "
        f"downloads; wait and re-run. Do NOT substitute the v1 JSON API — it "
        f"ignores startyear/endyear and answers with the wrong years under a "
        f"success status (see this module's docstring).")


def main(argv: Sequence[str] | None = None) -> int:
    """Print, verify or append CPI-U annual averages against the BLS bulk file."""
    ap = argparse.ArgumentParser(
        description="Fetch and verify CPI-U annual averages against BLS.")
    ap.add_argument("--year", type=int, action="append", default=[],
                    help="print the published annual average for this year")
    ap.add_argument("--verify", action="store_true",
                    help="re-derive every row of the reference CSV from BLS")
    ap.add_argument("--repo-root", default=REPO_ROOT)
    ap.add_argument("--file", default=None,
                    help="read this locally saved bulk file instead of downloading it")
    ap.add_argument("--append", action="store_true",
                    help="append the --year rows the reference CSV lacks; writes "
                         "nothing unless every existing row reproduces exactly")
    args = ap.parse_args(argv)
    if args.append and not args.year:
        ap.error("--append needs at least one --year")

    print(f"source of record : {BULK_URL}"
          + (f" (local copy: {args.file})" if args.file else ""))
    print(f"series           : {SERIES_ID} (annual average, period "
          f"{ANNUAL_PERIOD})")
    print(f"fetched (UTC)    : "
          f"{datetime.now(UTC).isoformat(timespec='seconds')}")

    rows = parse_bulk(read_bulk_file(args.file) if args.file else fetch_bulk())
    published = {int(r["year"]): float(r["value"])
                 for r in rows if r["period"] == ANNUAL_PERIOD}
    print(f"annual averages  : {len(published)} years, "
          f"{min(published)}–{max(published)}")

    if args.append:
        path = os.path.join(args.repo_root, REFERENCE_CSV)
        print(f"\nappending to {REFERENCE_CSV.replace(os.sep, '/')}")
        try:
            append_years(path, annual_values(rows), args.year,
                         datetime.now(UTC).strftime("%Y-%m-%d"))
        except ValueError as exc:
            print(f"  {exc}")
            return 1
        return 0

    for year in args.year:
        print(f"\n  {year}: {select_annual_average(rows, year)}")

    if args.verify:
        path = os.path.join(args.repo_root, REFERENCE_CSV)
        table = compare(read_reference(path), published)
        print(f"\nverifying {REFERENCE_CSV.replace(os.sep, '/')} "
              f"({len(table)} rows)")
        for r in table:
            print(f"  {r['year']}  csv={r['reference_csv']:<10} "
                  f"bls={r['bls_bulk_file']!s:<10} {r['verdict']}")
        bad = [r for r in table if r["verdict"] != "MATCH"]
        if bad:
            print(f"\n{len(bad)} row(s) do not reproduce from BLS. The reference "
                  f"table is what the thesis deflates with; investigate before "
                  f"any run.")
            return 1
        print("\nevery row reproduces from the bulk file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
