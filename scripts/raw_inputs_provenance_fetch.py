"""Date the small raw inputs and check that they still reproduce.

The script re-fetches the ACS tables, the two Census relationship files
and the NRI archive into a staging directory. It compares each ACS table
with the frozen copy in data/raw/ of the main tree, by the six checks
below, and the sha256 of each other file with the value fixed in this
script (REL_FILES, NRI_MANIFEST_SHA256). It merges retrieval date, URL,
sha256 and size into data/provenance.json through `merge_provenance` of
scripts/nfip_v2_provenance_pull.py, so both scripts write one entry shape,
and rebuilds docs/raw_inputs_provenance.md from the merged entries.

Notes
-----
Run::

    python scripts/raw_inputs_provenance_fetch.py --staging DIR \\
        --main-tree DIR [--only acs,rel,nri] [--compare-only]

The script never writes into data/raw/. A published ACS 5-year vintage
should not change, so a re-pull that differs means a Census revision or a
non-deterministic pull; either is an author decision. An identical file
gets its retrieval date; a differing file gets a report of how it differs
and is not replaced.

The ACS comparison is on values, not file hashes, because parquet metadata,
row order and column order can change while every number stays the same.
It runs six checks:

- column set: a new or missing column changes what stages 05 and 06 read;
- column types: an int that became a float passes a value digest but can
  break a join;
- row count: the coarsest check;
- key set on fips11: which tracts moved, plus duplicate keys, because a
  1:1 join that became 1:many keeps the row count;
- per-column value digest: order-independent, and per column so that a
  difference names its column;
- numeric aggregates: sum, mean, min and max at 1e-9 relative tolerance,
  which separate a rounding-level difference, flagged by the digest too,
  from a real change.

The TIGER boundary files are figure-only inputs and are not re-fetched.
The Census API key comes from `config` and is never printed or written.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import time
import urllib.request
import zipfile
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_HERE)
sys.path.insert(0, os.path.join(_REPO, "src"))

_pull_spec = importlib.util.spec_from_file_location(
    "nfip_v2_provenance_pull", os.path.join(_HERE, "nfip_v2_provenance_pull.py"))
assert _pull_spec is not None and _pull_spec.loader is not None
pull = importlib.util.module_from_spec(_pull_spec)
_pull_spec.loader.exec_module(pull)


# =============================================================
# CONSTANTS
# =============================================================
# The two relationship files, with the URLs the stage that reads them documents.
REL_FILES: tuple[dict[str, str], ...] = (
    {"filename": "tab20_tract20_tract10_natl.txt",
     "url": ("https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/"
             "tab20_tract20_tract10_natl.txt"),
     "manifest_sha256":
         "3c2ea8e13bf359349cc6ee042980e539d0a8032328ce8c5ae10679b9000e3d17",
     "source": "src/07_acs_nfip_match.py (comment above CROSSWALK_FILENAME)"},
    {"filename": "acs22_cousub22_tract22_st09.txt",
     "url": ("https://www2.census.gov/geo/docs/maps-data/data/rel2022/"
             "acs22_cousub22_tract22_st09.txt"),
     "manifest_sha256":
         "e3ed94f81229c0dd6bf5afb75922d60cc76020dce8becd4830db43ae9ff52591",
     "source": "src/07_acs_nfip_match.py (comment above CT_RELATIONSHIP_FILENAME)"},
)

NRI_ZIP_URL: str = ("https://hazards.fema.gov/nri/Content/StaticDocuments/"
                    "DataDownload//NRI_Table_CensusTracts/"
                    "NRI_Table_CensusTracts.zip")
NRI_CSV_NAME: str = "NRI_Table_CensusTracts.csv"
# The edition the frozen results were built on.
NRI_EXPECTED_VERSION: str = "NRI v1.20.0"
NRI_MANIFEST_SHA256: str = \
    "b9ba20ec2aaa9586d1d214e202d276c4320d237feb8311c02fed26581111e65d"
# The stage that reads the NRI table and documents its URL.
NRI_SOURCE_STAGE: str = "src/08_NRI.py (NRI_SOURCE_URL)"
# Pages that might carry a version string. Both are tried; fema.gov answers 403
# to most clients, so a failure here is reported, not fatal.
NRI_VERSION_PAGES: tuple[str, ...] = (
    "https://hazards.fema.gov/nri/data-resources",
    "https://hazards.fema.gov/nri/",
)

USER_AGENT: str = "curl/8.5.0"

#: Findings about a source rather than one fetch. They are written into
#: `docs/raw_inputs_provenance.md` on every run, because a hand-written line in
#: the generated file would not survive the next run.
STANDING_NOTES: tuple[str, ...] = (
    "**2026-08-25, CPI-U (BLS series CUUR0000SA0).** The unauthenticated v1 JSON "
    "API `api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0` **silently "
    "ignores `startyear`/`endyear`**. Asked for 2022 it returned "
    "`status: REQUEST_SUCCEEDED` with an `Annual` value of 321.943 — the **2025** "
    "annual average — and no 2022 row at all. Right series, right magnitude, "
    "success status, wrong year; written into the deflator table it would have "
    "deflated every 2022 dollar figure by a 2025 index. The **source of record "
    "is the bulk file** `download.bls.gov/pub/time.series/cu/cu.data.1.AllItems`, "
    "which labels every row with its own year. Against it, all four rows that "
    "pre-dated 2026-08-25 — 1994 = 148.2, 2016 = 240.007, 2023 = 304.702, "
    "2024 = 313.689 — reproduced exactly, and 2022 = 292.655 was taken from it. "
    "The year check now lives in `scripts/cpi_u_fetch.py::select_annual_average` "
    "and is pinned by `tests/test_cpi_u_fetch.py`. Note also that BLS throttles "
    "the bulk path hard: a 403 shortly after a successful fetch is a rate limit, "
    "not a header problem, and varying the user-agent does not help.",
)

NUMERIC_RTOL: float = 1e-9


# =============================================================
# LOADING THE STAGES' OWN DEFINITIONS
# =============================================================
# The stages are imported, not re-implemented: the comparison asks whether the
# same table and variable definitions produce the same numbers, and a copy of
# TABLE_DEFINITIONS here could drift. Module names begin with digits, so they
# are loaded by path.

def _load_stage(filename: str, name: str):
    """Load a stage module from src/ by file name."""
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(_REPO, "src", filename))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def acs_jobs() -> list[dict[str, Any]]:
    """List every (table, analysis year) pair that stages 04 and 04b produce.

    The pairs are read from the stages, so a table added there appears here.

    Returns
    -------
    list of dict
        One job per pair, with table_id, year, vintage, table_def and stage.
    """
    s04 = _load_stage("04_acs_data_load.py", "acs_stage_04")
    s04b = _load_stage("04b_acs_race_load.py", "acs_stage_04b")

    jobs: list[dict[str, Any]] = []
    for year in s04.YEARS:
        vintage = s04.ACS_VINTAGE[year]
        for table_id, table_def in s04.TABLE_DEFINITIONS.items():
            jobs.append({"table_id": table_id, "year": year,
                         "vintage": vintage, "table_def": table_def,
                         "stage": "04_acs_data_load.py"})
        for table_id, table_def in (("B03002", s04b.RACE_TABLE),
                                    ("B01001", s04b.POP_TABLE)):
            jobs.append({"table_id": table_id, "year": year,
                         "vintage": vintage, "table_def": table_def,
                         "stage": "04b_acs_race_load.py"})
    return jobs


# =============================================================
# THE SIX CHECKS
# =============================================================

def _column_digest(series: pd.Series) -> str:
    """Return an order-independent digest of one column's values.

    The values are sorted before hashing, so row order cannot change the
    digest. NaN maps to a sentinel string, so two frames that agree on
    missingness agree here; `sorted()` on raw floats would not ensure that.
    """
    vals = series.astype("object").map(
        lambda v: "\x00NA" if pd.isna(v) else repr(v))
    joined = "\n".join(sorted(vals.tolist()))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def _numeric_aggregates(df: pd.DataFrame) -> dict[str, tuple[float, ...]]:
    """Return sum, mean, min, max and count for each numeric column."""
    out: dict[str, tuple[float, ...]] = {}
    for col in df.columns:
        s = pd.to_numeric(df[col], errors="coerce")
        if s.notna().sum() == 0:
            continue
        out[col] = (float(s.sum()), float(s.mean()),
                    float(s.min()), float(s.max()), int(s.notna().sum()))
    return out


def _close(a: float, b: float, rtol: float = NUMERIC_RTOL) -> bool:
    """Check whether two numbers agree within a relative tolerance."""
    if a == b:
        return True
    scale = max(abs(a), abs(b))
    return abs(a - b) <= rtol * scale if scale else True


# pandas dtype labels that mean the same storage here. pandas 3.0 reports text
# columns as `str` where 2.x reported `object`, so a frozen parquet from the old
# pandas and a fresh pull read under the new one disagree on the label only.
# Only the type check uses the normalisation; the value digest and the
# aggregates still catch a real change in a text column.
_DTYPE_ALIASES: dict[str, str] = {"object": "str", "string": "str"}


def _norm_dtype(dtype: Any) -> str:
    """Return a dtype label with the text aliases mapped to "str"."""
    s = str(dtype)
    return _DTYPE_ALIASES.get(s, s)


def compare_frames(old: pd.DataFrame, new: pd.DataFrame,
                   label: str, key: str = "fips11") -> list[dict[str, Any]]:
    """Run the six checks on a frozen and a re-pulled frame.

    Parameters
    ----------
    old : pandas.DataFrame
        The frozen copy.
    new : pandas.DataFrame
        The re-pulled copy.
    label : str
        Comparison label written into every row.
    key : str, default "fips11"
        Join key for the key-set check.

    Returns
    -------
    list of dict
        One receipt row per check, with the expected and observed values,
        a PASS or FAIL verdict and a note.
    """
    rows: list[dict[str, Any]] = []

    def add(check: str, expected: str, observed: str, ok: bool,
            note: str = "") -> None:
        rows.append({"comparison": label, "check": check,
                     "expected_frozen": expected, "observed_repull": observed,
                     "verdict": "PASS" if ok else "FAIL", "note": note})

    old_cols, new_cols = set(old.columns), set(new.columns)
    add("column set", f"{len(old_cols)} cols", f"{len(new_cols)} cols",
        old_cols == new_cols,
        "" if old_cols == new_cols
        else f"frozen-only={sorted(old_cols - new_cols)}; "
             f"repull-only={sorted(new_cols - old_cols)}")

    shared = sorted(old_cols & new_cols)
    type_diff = {c: (str(old[c].dtype), str(new[c].dtype)) for c in shared
                 if _norm_dtype(old[c].dtype) != _norm_dtype(new[c].dtype)}
    aliased = {c: (str(old[c].dtype), str(new[c].dtype)) for c in shared
               if str(old[c].dtype) != str(new[c].dtype)
               and _norm_dtype(old[c].dtype) == _norm_dtype(new[c].dtype)}
    add("column types", "identical", f"{len(type_diff)} differ",
        not type_diff,
        json.dumps(type_diff)
        + (f" | {len(aliased)} label-only difference(s) normalised as equivalent "
           f"(pandas 3.0 reports text as 'str' where 2.x reported 'object'): "
           f"{json.dumps(aliased)}" if aliased else ""))

    add("row count", f"{len(old):,}", f"{len(new):,}", len(old) == len(new))

    if key in old_cols and key in new_cols:
        ok_keys = set(old[key].astype(str))
        nk = set(new[key].astype(str))
        dup_o = int(old[key].duplicated().sum())
        dup_n = int(new[key].duplicated().sum())
        same = (ok_keys == nk) and dup_o == dup_n
        add(f"key set on {key}",
            "0 left-only, 0 right-only",
            f"{len(ok_keys - nk)} left-only, {len(nk - ok_keys)} right-only",
            same,
            f"shared={len(ok_keys & nk):,}; dup_frozen={dup_o}; "
            f"dup_repull={dup_n}; multiplicity_diff={dup_o - dup_n}")
    else:
        add(f"key set on {key}", "present", "ABSENT", False,
            f"{key} missing from one side; the join key cannot be compared")

    digest_diff = [c for c in shared
                   if _column_digest(old[c]) != _column_digest(new[c])]
    add("per-column order-independent value digest",
        f"{len(shared)} columns identical", f"{len(digest_diff)} columns differ",
        not digest_diff, ", ".join(digest_diff))

    agg_o, agg_n = _numeric_aggregates(old[shared]), _numeric_aggregates(new[shared])
    common = sorted(set(agg_o) & set(agg_n))
    disagree = [c for c in common
                if not all(_close(a, b) for a, b in zip(agg_o[c], agg_n[c], strict=True))]
    add(f"numeric aggregates within {NUMERIC_RTOL:g} relative tolerance",
        f"{len(common)} numeric columns agree", f"{len(disagree)} disagree",
        not disagree, ", ".join(disagree))
    return rows


# =============================================================
# FETCHERS
# =============================================================

def _http_get(url: str, timeout: int = 600) -> bytes:
    """Download a URL with the fixed user agent."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def sha256_bytes(b: bytes) -> str:
    """Return the sha256 hex digest of a byte string.

    Parameters
    ----------
    b : bytes
        Data to hash.

    Returns
    -------
    str
        The hex digest.
    """
    return hashlib.sha256(b).hexdigest()


def fetch_acs(staging: str, main_raw: str,
              compare_only: bool = False) -> tuple[list[dict], list[dict]]:
    """Re-pull every ACS raw table into staging and compare it.

    Parameters
    ----------
    staging : str
        Directory the re-pulled parquets are written to.
    main_raw : str
        The data/raw/ directory holding the frozen copies.
    compare_only : bool, default False
        Re-run the checks on the parquets already in staging and fetch
        nothing. A changed comparison then needs no new Census API calls,
        and the receipt comes from the same bytes as the first run.

    Returns
    -------
    receipts : list of dict
        The check rows of `compare_frames` for every table.
    records : list of dict
        One provenance record per staged file.
    """
    s04 = _load_stage("04_acs_data_load.py", "acs_stage_04")
    client = None
    if not compare_only:
        from census import Census  # noqa: PLC0415

        from config import CENSUS_API_KEY  # noqa: PLC0415
        client = Census(CENSUS_API_KEY)
    receipts: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []

    for job in acs_jobs():
        table_id, year = job["table_id"], job["year"]
        fname = f"acs_{table_id}_{year}.parquet"
        dest = os.path.join(staging, fname)
        started = pull.utc_now_iso()
        print(f"\n  {fname}  (ACS {job['vintage']}, {job['stage']})", flush=True)

        if compare_only:
            if not os.path.exists(dest):
                print(f"    SKIPPED — {dest} not staged")
                continue
            df = pd.read_parquet(dest)
            started = datetime.fromtimestamp(
                os.path.getmtime(dest), tz=UTC).isoformat(
                    timespec="seconds")
        else:
            assert client is not None
            frames = [df for state in s04.ALL_STATES
                      if (df := s04.fetch_state_table(
                          client.acs5, state, job["table_def"], year,
                          job["vintage"])) is not None]
            if not frames:
                print(f"    ERROR: no data collected for {fname}")
                continue
            df = pd.concat(frames, ignore_index=True)
            df = s04.convert_numeric_columns(df)
            df = s04.handle_sentinels(df)
            df.to_parquet(dest, index=False)
        # A comparison-only run fetches nothing, so the file keeps the date
        # it was staged on.
        finished = started if compare_only else pull.utc_now_iso()

        old_path = os.path.join(main_raw, fname)
        if not os.path.exists(old_path):
            print(f"    frozen counterpart ABSENT at {old_path}")
            verdict, rows = "NO_FROZEN_COUNTERPART", []
        else:
            rows = compare_frames(pd.read_parquet(old_path), df,
                                  f"ACS raw {table_id} {year}: frozen vs fresh "
                                  f"re-pull")
            receipts.extend(rows)
            fails = [r for r in rows if r["verdict"] == "FAIL"]
            verdict = "IDENTICAL" if not fails else "DIFFERS"
            print(f"    {verdict}  ({len(rows) - len(fails)}/{len(rows)} checks pass)")
            for r in fails:
                print(f"      FAIL {r['check']}: {r['observed_repull']} "
                      f"{r['note']}")

        with open(dest, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        records.append({
            "relpath": f"data/raw/{fname}",
            "url": "https://api.census.gov/data/{vintage}/acs/acs5".format(
                vintage=job["vintage"]),
            "version": f"ACS 5-year {job['vintage']}",
            "retrieval_started_utc": started,
            "retrieval_finished_utc": finished,
            "sha256": digest,
            "size_bytes": os.path.getsize(dest),
            "row_count": int(len(df)),
            "schema_hash": pull.schema_hash(
                {c: str(t) for c, t in zip(df.columns, df.dtypes, strict=True)}),
            "verdict": verdict,
            "staged_as": fname,
            "filter": (f"for=tract:*; in=state:<each of "
                       f"{len(s04.ALL_STATES)}>; variables="
                       f"{','.join(job['table_def']['variables'])}"),
            "source_stage": job["stage"],
        })
    return receipts, records


def fetch_relationship(staging: str, main_raw: str) -> list[dict[str, Any]]:
    """Re-download the Census relationship files and compare their hashes.

    Parameters
    ----------
    staging : str
        Directory the downloads are written to.
    main_raw : str
        The data/raw/ directory holding the frozen copies.

    Returns
    -------
    list of dict
        One provenance record per file. The verdict compares the download
        with the sha256 in REL_FILES; the note also reports the local file.
    """
    records: list[dict[str, Any]] = []
    for spec in REL_FILES:
        fname = spec["filename"]
        started = pull.utc_now_iso()
        print(f"\n  {fname}", flush=True)
        try:
            blob = _http_get(spec["url"])
        except Exception as exc:                            # noqa: BLE001
            print(f"    DOWNLOAD FAILED: {type(exc).__name__} {exc}")
            records.append({"relpath": f"data/raw/{fname}", "url": spec["url"],
                            "version": "rel file", "retrieval_started_utc": started,
                            "retrieval_finished_utc": pull.utc_now_iso(),
                            "sha256": "", "size_bytes": 0, "row_count": 0,
                            "schema_hash": "", "verdict": "DOWNLOAD_FAILED",
                            "staged_as": "", "filter": None,
                            "source_stage": spec["source"],
                            "note": f"{type(exc).__name__}: {exc}"})
            continue
        dest = os.path.join(staging, fname)
        with open(dest, "wb") as fh:
            fh.write(blob)
        digest = sha256_bytes(blob)

        old_path = os.path.join(main_raw, fname)
        local = ""
        if os.path.exists(old_path):
            with open(old_path, "rb") as fh:
                local = hashlib.sha256(fh.read()).hexdigest()
        same_manifest = digest == spec["manifest_sha256"]
        same_local = (digest == local) if local else None
        verdict = "IDENTICAL" if same_manifest else "DIFFERS"
        print(f"    sha256 {digest}")
        print(f"    manifest {spec['manifest_sha256']}  -> "
              f"{'MATCH' if same_manifest else 'DIFFERS'}")
        if local:
            print(f"    local file on disk                 -> "
                  f"{'MATCH' if same_local else 'DIFFERS'}")
        records.append({
            "relpath": f"data/raw/{fname}", "url": spec["url"],
            "version": "rel2020" if "rel2020" in spec["url"] else "rel2022",
            "retrieval_started_utc": started,
            "retrieval_finished_utc": pull.utc_now_iso(),
            "sha256": digest, "size_bytes": len(blob), "row_count": 0,
            "schema_hash": digest, "verdict": verdict, "staged_as": fname,
            "filter": None, "source_stage": spec["source"],
            "note": (f"manifest sha256 {spec['manifest_sha256']} "
                     f"{'matches' if same_manifest else 'DOES NOT MATCH'}"
                     + ("" if not local else
                        f"; local file {'matches' if same_local else 'differs'}")),
        })
    return records


def nri_version_from_pages() -> tuple[str | None, list[str]]:
    """Look for a version string like `1.20.0` on the NRI pages.

    A failed page fetch is noted, never raised.

    Returns
    -------
    version : str or None
        The first, in string sort order, of the version strings on the
        first page that has any; None if no page has one.
    notes : list of str
        One note per page tried.
    """
    notes: list[str] = []
    for url in NRI_VERSION_PAGES:
        try:
            text = _http_get(url, timeout=120).decode("utf-8", "replace")
        except Exception as exc:                            # noqa: BLE001
            notes.append(f"{url} -> {type(exc).__name__} "
                         f"{getattr(exc, 'code', '')}")
            continue
        hits = sorted(set(re.findall(r"\b[Vv]?(\d+\.\d+\.\d+)\b", text)))
        notes.append(f"{url} -> HTTP 200, version strings seen: {hits or 'none'}")
        if hits:
            return hits[0], notes
    return None, notes


def fetch_nri(staging: str, main_raw: str) -> list[dict[str, Any]]:
    """Re-download the NRI table unless its edition changed, and compare it.

    A page version other than NRI_EXPECTED_VERSION stops the download, since
    a new edition is an author decision. If the download fails, the local
    frozen file is hashed against NRI_MANIFEST_SHA256 instead.

    Parameters
    ----------
    staging : str
        Directory the archive and the extracted CSV are written to.
    main_raw : str
        The data/raw/ directory holding the frozen copy.

    Returns
    -------
    list of dict
        One provenance record, or an empty list if the archive lacks the
        CSV.
    """
    version, notes = nri_version_from_pages()
    for n in notes:
        print(f"    {n}")
    expected = NRI_EXPECTED_VERSION.replace("NRI v", "")
    if version is not None and version != expected:
        print(f"    NRI version is {version}, not {expected} — NOT DOWNLOADED. "
              "A new edition is an author decision.")
        return [{"relpath": f"data/raw/{NRI_CSV_NAME}", "url": NRI_ZIP_URL,
                 "version": f"observed {version}, expected {expected}",
                 "retrieval_started_utc": pull.utc_now_iso(),
                 "retrieval_finished_utc": pull.utc_now_iso(),
                 "sha256": "", "size_bytes": 0, "row_count": 0,
                 "schema_hash": "", "verdict": "VERSION_CHANGED_NOT_DOWNLOADED",
                 "staged_as": "", "filter": None,
                 "source_stage": NRI_SOURCE_STAGE,
                 "note": "; ".join(notes)}]

    started = pull.utc_now_iso()
    print(f"\n  {NRI_CSV_NAME} (via {NRI_ZIP_URL})", flush=True)
    try:
        blob = _http_get(NRI_ZIP_URL, timeout=900)
    except Exception as exc:                                # noqa: BLE001
        print(f"    DOWNLOAD FAILED: {type(exc).__name__} {exc}")
        # hazards.fema.gov may be unreachable (08_NRI.py takes a manual download
        # for that reason). The upstream cannot then be confirmed, but the local
        # file can: its hash shows that the frozen input is the edition the
        # manifests name, though not that FEMA still publishes it.
        local = os.path.join(main_raw, NRI_CSV_NAME)
        local_sha, local_size, verdict = "", 0, "DOWNLOAD_FAILED"
        local_note = f"No local frozen file exists at {local}, so nothing was hashed."
        if os.path.exists(local):
            h = hashlib.sha256()
            with open(local, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 23), b""):
                    h.update(chunk)
            local_sha = h.hexdigest()
            local_size = os.path.getsize(local)
            ok = local_sha == NRI_MANIFEST_SHA256
            verdict = ("UPSTREAM_UNREACHABLE_LOCAL_VERIFIED" if ok
                       else "UPSTREAM_UNREACHABLE_LOCAL_DIFFERS")
            local_note = ("The sha256 recorded here is of the local frozen file, which "
                          + ("matches the manifest value."
                             if ok else
                             f"differs from the manifest value {NRI_MANIFEST_SHA256}."))
            print(f"    local file sha256 {local_sha}")
            print(f"    manifest          {NRI_MANIFEST_SHA256}  -> "
                  f"{'MATCH' if ok else 'DIFFERS'}")
        return [{"relpath": f"data/raw/{NRI_CSV_NAME}", "url": NRI_ZIP_URL,
                 "version": NRI_EXPECTED_VERSION,
                 "retrieval_started_utc": started,
                 "retrieval_finished_utc": pull.utc_now_iso(),
                 "sha256": local_sha, "size_bytes": local_size, "row_count": 0,
                 "schema_hash": local_sha, "verdict": verdict, "staged_as": "",
                 "filter": None, "source_stage": NRI_SOURCE_STAGE,
                 "note": (f"upstream not re-fetched: {type(exc).__name__}: {exc}. "
                          f"The download from hazards.fema.gov failed; src/08_NRI.py "
                          f"takes a manual download for that reason. {local_note} "
                          f"Whether FEMA still publishes {NRI_EXPECTED_VERSION} is "
                          f"not verified. "
                          + "; ".join(notes))}]

    zpath = os.path.join(staging, "NRI_Table_CensusTracts.zip")
    with open(zpath, "wb") as fh:
        fh.write(blob)
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        names = zf.namelist()
        if NRI_CSV_NAME not in names:
            print(f"    {NRI_CSV_NAME} not in the archive; members: {names}")
            return []
        csv_bytes = zf.read(NRI_CSV_NAME)
    dest = os.path.join(staging, NRI_CSV_NAME)
    with open(dest, "wb") as fh:
        fh.write(csv_bytes)
    digest = sha256_bytes(csv_bytes)
    same = digest == NRI_MANIFEST_SHA256
    print(f"    csv sha256 {digest}")
    print(f"    manifest   {NRI_MANIFEST_SHA256}  -> "
          f"{'MATCH' if same else 'DIFFERS'}")
    return [{"relpath": f"data/raw/{NRI_CSV_NAME}", "url": NRI_ZIP_URL,
             "version": (NRI_EXPECTED_VERSION if version is None
                         else f"v{version}"),
             "retrieval_started_utc": started,
             "retrieval_finished_utc": pull.utc_now_iso(),
             "sha256": digest, "size_bytes": len(csv_bytes), "row_count": 0,
             "schema_hash": digest,
             "verdict": "IDENTICAL" if same else "DIFFERS",
             "staged_as": NRI_CSV_NAME, "filter": None,
             "source_stage": NRI_SOURCE_STAGE,
             "note": ("version not established from the pages; assumed unchanged"
                      if version is None else f"page version {version}")
                     + "; " + "; ".join(notes)}]


# =============================================================
# OUTPUTS
# =============================================================

def write_markdown(records: Sequence[dict[str, Any]], path: str,
                   generated: str) -> None:
    """Write the raw-inputs provenance register as Markdown.

    Parameters
    ----------
    records : sequence of dict
        Register rows, each with relpath, url, version,
        retrieval_finished_utc, sha256, size_bytes, verdict and note; main
        builds them from the merged data/provenance.json entries.
    path : str
        Markdown file to write.
    generated : str
        UTC timestamp written into the header.
    """
    lines = [
        "# Raw inputs — provenance register",
        "",
        (f"Generated {generated} by `python scripts/raw_inputs_provenance_fetch.py --staging DIR "
         "--main-tree DIR`, which regenerates it. It describes the raw files of that "
         "retrieval run (data/raw/ is not tracked); the commit is the one that adds "
         "this version."),
        "",
        "This register records the retrieval date, URL, sha256 and size of every "
        "raw input",
        "other than the NFIP extract. The NFIP extract's own record is written by "
        "`scripts/nfip_v2_provenance_pull.py`",
        "into `data/provenance.json` and its staging sidecar.",
        "",
        "A row marked **no** was not replaced. Re-fetching is not the same as",
        "replacing: a published vintage that no longer reproduces is an author "
        "decision,",
        "not a download. The last column compares, per source:",
        "",
        "- ACS tables: the re-pull with the frozen copy in `data/raw/`, by the six "
        "value checks",
        "  in the module docstring of `scripts/raw_inputs_provenance_fetch.py`;",
        "- relationship files and the NRI table: the sha256 of the download with "
        "the value fixed",
        "  in that script. A relationship file's note also compares the local "
        "frozen copy; when",
        "  the NRI download fails, the local frozen copy is hashed instead.",
        "",
        "| file | URL | version | retrieval date (UTC) | sha256 | size (bytes) "
        "| matches reference |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in sorted(records, key=lambda x: x["relpath"]):
        verdict = {"IDENTICAL": "yes", "DIFFERS": "**no**"}.get(
            r["verdict"], r["verdict"])
        digest = r["sha256"] or "—"
        lines.append(
            f"| `{r['relpath']}` | {r['url']} | {r['version']} | "
            f"{r['retrieval_finished_utc']} | `{digest}` | "
            f"{r['size_bytes']:,} | {verdict} |")
    lines += ["", "## Notes", ""]
    for r in sorted(records, key=lambda x: x["relpath"]):
        if r.get("note"):
            lines.append(f"- `{os.path.basename(r['relpath'])}` — {r['note']}")
    if STANDING_NOTES:
        lines += ["", "## Standing notes about the sources", "",
                  "Findings about a source rather than about one fetch. Emitted "
                  "on every run so a", "regeneration cannot drop them.", ""]
        for note in STANDING_NOTES:
            lines.append(f"- {note}")
    lines.append("")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))


def to_provenance_entries(records: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Convert records to data/provenance.json entries.

    Parameters
    ----------
    records : sequence of dict
        Provenance records; those without a sha256 are skipped.

    Returns
    -------
    dict
        Relative path to entry, in the schema of the pull module's
        `build_entry`.
    """
    entries: dict[str, Any] = {}
    for r in records:
        if not r["sha256"]:
            continue                     # nothing was fetched; no entry to make
        entries[r["relpath"]] = pull.build_entry(
            pull_timestamp_utc=r["retrieval_started_utc"],
            # These publishers expose no refresh timestamp, so the edition
            # string stands in for it.
            last_data_set_refresh=r["version"],
            sha256=r["sha256"],
            endpoint=r["url"],
            filter_=r["filter"],
            row_count=int(r["row_count"]),
            schema_hash_=r["schema_hash"],
            details={
                "retrieval_finished_utc": r["retrieval_finished_utc"],
                "size_bytes": r["size_bytes"],
                "verdict_vs_previous": r["verdict"],
                "staged_as": r["staged_as"],
                "source_stage": r["source_stage"],
                "note": r.get("note", ""),
                "replaced_in_data_raw": False,
            },
        )
    return entries


def _register_records(records: Sequence[dict[str, Any]],
                      entries: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the register rows: the merged entries plus this run's undated records.

    Notes
    -----
    Every entry this script wrote into data/provenance.json, whether in this
    run or an earlier one, becomes a row; entries of other scripts (the NFIP
    extract) carry no `verdict_vs_previous` and are left out. A record of
    this run without a sha256 (a failed download) has no entry, so it is
    added only when no dated entry exists for its path.
    """
    rows: dict[str, dict[str, Any]] = {}
    for relpath, e in entries.items():
        d = e.get("details") or {}
        if "verdict_vs_previous" not in d:
            continue
        rows[relpath] = {
            "relpath": relpath, "url": e["endpoint"],
            "version": e["last_data_set_refresh"],
            "retrieval_finished_utc": d.get("retrieval_finished_utc",
                                            e["pull_timestamp_utc"]),
            "sha256": e["sha256"], "size_bytes": d.get("size_bytes", 0),
            "verdict": d["verdict_vs_previous"], "note": d.get("note", ""),
        }
    for r in records:
        if not r["sha256"] and r["relpath"] not in rows:
            rows[r["relpath"]] = dict(r)
    return list(rows.values())


def main(argv: Sequence[str] | None = None) -> int:
    """Re-fetch the small raw inputs, compare them and write the records.

    Parameters
    ----------
    argv : sequence of str or None, optional
        Command-line arguments; sys.argv when None.

    Returns
    -------
    int
        Exit code 0; a difference is reported, not signalled.

    Raises
    ------
    SystemExit
        If nothing was fetched and data/provenance.json is absent.
    """
    ap = argparse.ArgumentParser(
        description="Date the small raw inputs and prove they still reproduce.")
    ap.add_argument("--staging", required=True)
    ap.add_argument("--main-tree", required=True,
                    help="repository whose data/raw/ holds the frozen copies. "
                         "Read-only: nothing is written there.")
    ap.add_argument("--repo-root", default=_REPO)
    ap.add_argument("--compare-only", action="store_true",
                    help="re-run the ACS comparison against parquets already in "
                         "staging; fetch nothing, and skip the relationship "
                         "files and the NRI table")
    ap.add_argument("--only", default="acs,rel,nri",
                    help="comma-separated subset of acs,rel,nri")
    args = ap.parse_args(argv)

    staging = os.path.abspath(args.staging)
    os.makedirs(staging, exist_ok=True)
    main_raw = os.path.join(os.path.abspath(args.main_tree), "data", "raw")
    only = {s.strip() for s in args.only.split(",") if s.strip()}

    print("=" * 78)
    print("RAW INPUTS — DATED RE-FETCH AND VALUE COMPARISON")
    print("=" * 78)
    print(f"staging   : {staging}")
    print(f"frozen    : {main_raw}   (read-only)")
    print(f"tasks     : {sorted(only)}")

    receipts: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []

    if "acs" in only:
        print("\n[1] ACS raw tables")
        t0 = time.time()
        r, rec = fetch_acs(staging, main_raw, args.compare_only)
        receipts += r
        records += rec
        print(f"\n    {len(rec)} files in {time.time() - t0:.0f}s")

    # Both fetchers download; a comparison-only run fetches nothing.
    if "rel" in only and not args.compare_only:
        print("\n[2] Census relationship files")
        records += fetch_relationship(staging, main_raw)

    if "nri" in only and not args.compare_only:
        print("\n[3] FEMA National Risk Index")
        records += fetch_nri(staging, main_raw)

    if receipts:
        rpath = os.path.join(staging, "acs_raw_repull_reproducibility.csv")
        pd.DataFrame(receipts).to_csv(rpath, index=False, lineterminator="\n")
        n_fail = sum(1 for r in receipts if r["verdict"] == "FAIL")
        print(f"\n[4] receipt -> {rpath}  "
              f"({len(receipts) - n_fail}/{len(receipts)} checks pass)")

    # The register is rebuilt from data/provenance.json merged with this run's
    # records, so a partial run (--only, --compare-only) keeps the dated rows
    # of the sources it did not touch. data/provenance.json is gitignored and
    # exists only in the tree where the fetches ran. When it is absent and this
    # run made no record (e.g. --only acs --compare-only with nothing staged,
    # as in a worktree), the register would be rewritten with no rows, so the
    # run is refused.
    prov_path = os.path.join(args.repo_root, pull.PROVENANCE_RELPATH)
    if not records and not os.path.exists(prov_path):
        raise SystemExit(
            "refusing to write an empty register. "
            f"{pull.PROVENANCE_RELPATH} does not exist under {args.repo_root}, "
            "and nothing was fetched, so every record set is empty. "
            "docs/raw_inputs_provenance.md would be rewritten with no rows, "
            "discarding the dated entries it holds. Run this in the main tree, "
            "where the fetches were made — data/ is gitignored and does not "
            "follow a worktree.")

    generated = pull.utc_now_iso()
    existing = None
    if os.path.exists(prov_path):
        with open(prov_path, encoding="utf-8") as fh:
            existing = json.load(fh)
    doc = pull.merge_provenance(existing, to_provenance_entries(records),
                                generated)

    md = os.path.join(args.repo_root, "docs", "raw_inputs_provenance.md")
    register = _register_records(records, doc["entries"])
    write_markdown(register, md, generated)
    print(f"[5] register -> {md}  ({len(register)} rows)")

    os.makedirs(os.path.dirname(prov_path), exist_ok=True)
    with open(prov_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=1)
        fh.write("\n")
    print(f"[6] provenance -> {prov_path}  ({len(doc['entries'])} entries)")

    differs = [r for r in records if r["verdict"] not in ("IDENTICAL",)]
    if differs:
        print("\nNOT IDENTICAL — nothing was replaced, and nothing should be "
              "without an author decision:")
        for r in differs:
            print(f"  {r['relpath']}: {r['verdict']}")
    else:
        print("\nEvery re-fetched file reproduces its frozen counterpart.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
