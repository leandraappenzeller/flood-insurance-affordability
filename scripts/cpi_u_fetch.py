"""Fetch BLS CPI-U annual averages and check them against the year asked.

data/reference/cpi_u_reference.csv is the version-controlled deflator
table. core_io.load_cpi_u validates the file (series, duplicates,
positivity, required years) but never sees BLS output, so this script
checks that each value is the one BLS publishes for that year. It prints
the annual average for a year, verifies every row of the reference CSV,
or appends missing years.

Notes
-----
Run::

    python scripts/cpi_u_fetch.py --year YYYY | --verify [--file PATH]
    python scripts/cpi_u_fetch.py --file PATH --append --year YYYY ...

Run --verify before a CPI row is added and before 09, 09b, 09f or 15 are
re-run.

The unauthenticated v1 JSON API ignores startyear/endyear and serves only
recent years under a success status: asked for 2022, it returned an
Annual value of 321.943, the 2025 annual average, and no 2022 row. The
source of record is therefore the BLS bulk file (BULK_URL), the complete
series with one labelled row per (series, year, period).
select_annual_average requires each observation's own year to equal the
year asked for.

--file reads a saved copy of the bulk file, because BLS throttles the
download. --append copies the newest row's other columns, with
source_url = BULK_URL and retrieval_date = today (UTC), and writes
nothing unless every existing row reproduces exactly from the bulk file.

The script reads the bulk file and the reference CSV. It only prints,
except that --append adds rows to the reference CSV.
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
#: BLS codes the annual average as period M13. The published annual average
#: is not the mean of the twelve monthly values (they differ in the last
#: digit, and only the published one is citable), so the script selects the
#: period code and never computes a mean.
ANNUAL_PERIOD: str = "M13"

#: BLS asks for a descriptive user-agent and a contact address. The address
#: is not hard-coded, because a personal address does not belong in a
#: tracked file and sending it is the author's decision; set BLS_CONTACT to
#: add it.
USER_AGENT_BASE: str = ("flood-insurance-affordability research "
                        "(ETH Zurich masters thesis)")


def user_agent() -> str:
    """Return the request User-Agent, with BLS_CONTACT appended when set.

    Returns
    -------
    str
        USER_AGENT_BASE, followed by "; contact <address>" when the
        environment variable BLS_CONTACT is non-blank.
    """
    contact = (os.environ.get("BLS_CONTACT") or "").strip()
    return f"{USER_AGENT_BASE}; contact {contact}" if contact else USER_AGENT_BASE

REPO_ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFERENCE_CSV: str = os.path.join("data", "reference", "cpi_u_reference.csv")


class YearMismatch(ValueError):
    """Raised when no observation carries the year that was asked for."""


# =============================================================
# PURE HELPERS
# =============================================================

def parse_bulk(lines: Iterable[str], series_id: str = SERIES_ID
               ) -> list[dict[str, str]]:
    """Parse the rows of the BLS bulk file for one series.

    Parameters
    ----------
    lines : Iterable of str
        Lines of the tab-separated bulk file, header included.
    series_id : str, default SERIES_ID
        Series to keep.

    Returns
    -------
    list of dict
        One dict per row with the keys series_id, year, period and value,
        all stripped strings.

    Notes
    -----
    Rows of other series are dropped here rather than by the caller,
    because a mixed-series table would deflate different years with
    different indices. Header lines and lines with fewer than four fields
    are skipped.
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
    """Return the published annual average for one year.

    Parameters
    ----------
    rows : Sequence of dict
        Parsed rows, as from `parse_bulk`.
    year : int
        Year asked for.
    series_id : str, default SERIES_ID
        Series the rows must all belong to.

    Returns
    -------
    float
        The M13 index value whose own year field equals `year`.

    Raises
    ------
    ValueError
        If there are no rows, rows of another series, no M13 row, more
        than one M13 row for `year`, or a non-positive value.
    YearMismatch
        If M13 rows exist but none is for `year`. A separate type lets the
        caller tell a source that served the wrong year from one that has
        no data.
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
    """Read the lines of a locally saved bulk file.

    Parameters
    ----------
    path : str
        Path of the saved bulk file.

    Returns
    -------
    list of str
        The file's lines.

    Raises
    ------
    ValueError
        If the file is empty or its first line is not a series_id header.
    """
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    if not lines or not lines[0].lower().startswith("series_id"):
        raise ValueError(f"{path} is not a BLS bulk file (no series_id header line)")
    return lines


def annual_values(rows: Sequence[dict[str, str]]) -> dict[int, str]:
    """Map each year to its annual-average value as published.

    Parameters
    ----------
    rows : Sequence of dict
        Parsed rows, as from `parse_bulk`.

    Returns
    -------
    dict
        Year (int) mapped to the M13 value as text, so that an appended
        row keeps the published digits.
    """
    return {int(r["year"]): r["value"] for r in rows if r["period"] == ANNUAL_PERIOD}


def append_years(path: str, published: dict[int, str], years: Iterable[int],
                 today: str) -> list[dict[str, str]]:
    """Append the requested years that the reference CSV lacks.

    Parameters
    ----------
    path : str
        Path of the reference CSV.
    published : dict
        Year mapped to the published value as text, as from
        `annual_values`.
    years : Iterable of int
        Years to append.
    today : str
        Retrieval date (YYYY-MM-DD) written to the new rows.

    Returns
    -------
    list of dict
        The rows written.

    Raises
    ------
    ValueError
        If an existing row does not reproduce exactly from `published`;
        then nothing is written.

    Notes
    -----
    A bulk file that disagrees with the table is not a source to extend it
    from. A year already present is left as it is; a year the file does not
    publish is skipped. Each new row copies the newest row's other columns,
    with source_url = BULK_URL and retrieval_date = `today`.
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
    """Read the reference CSV rows of SERIES_ID.

    Parameters
    ----------
    path : str
        Path of the reference CSV.

    Returns
    -------
    dict
        Year (int) mapped to index_value (float).
    """
    with open(path, encoding="utf-8", newline="") as fh:
        return {int(r["year"]): float(r["index_value"])
                for r in csv.DictReader(fh)
                if r["series_id"].strip() == SERIES_ID}


def compare(reference: dict[int, float], published: dict[int, float]
            ) -> list[dict[str, object]]:
    """Compare each reference year's value with the published one.

    Parameters
    ----------
    reference : dict
        Year mapped to the reference CSV value.
    published : dict
        Year mapped to the published annual average.

    Returns
    -------
    list of dict
        One row per reference year with year, reference_csv,
        bls_bulk_file and verdict (MATCH, DIFFERS or MISSING FROM BULK
        FILE).
    """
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
    """Download the bulk file, backing off between attempts.

    Parameters
    ----------
    tries : int, default 5
        Number of attempts; the delay starts at 20 s and doubles up to
        300 s.

    Returns
    -------
    list of str
        The file's lines.

    Raises
    ------
    RuntimeError
        If every attempt fails.

    Notes
    -----
    BLS throttles hard: after one successful fetch, every user-agent gets
    403 for a while. A 403 is therefore a rate limit, not a header
    problem, and the header is held constant on purpose.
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
                print(f"  attempt failed ({last}); retrying in {delay:.0f}s")
                time.sleep(delay)
                delay = min(delay * 2, 300.0)
    raise RuntimeError(
        f"{BULK_URL} failed after {tries} attempts ({last}). BLS throttles bulk "
        f"downloads; wait and re-run. Do NOT substitute the v1 JSON API — it "
        f"ignores startyear/endyear and answers with the wrong years under a "
        f"success status (see this module's docstring).")


def main(argv: Sequence[str] | None = None) -> int:
    """Print, verify or append CPI-U annual averages from the bulk file.

    Parameters
    ----------
    argv : Sequence of str or None, optional
        Command-line arguments; sys.argv when None.

    Returns
    -------
    int
        Exit code: 0 on success, 1 if --verify finds a row that does not
        reproduce or --append refuses to write.

    Raises
    ------
    ValueError
        If the bulk file has no annual-average row for SERIES_ID.
    """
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
    if not published:
        raise ValueError(
            f"the bulk file has no {ANNUAL_PERIOD} (annual average) row for "
            f"{SERIES_ID}. The annual average is not the mean of the monthly "
            f"values; refusing to compute one.")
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
