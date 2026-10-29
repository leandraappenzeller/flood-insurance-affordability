"""Download the OpenFEMA v2 NFIP policies extract with dated provenance.

The script downloads the NFIP policies extract into a staging directory
and records the acquisition facts that docs/decisions_sq2.md, D-G item 1,
requires: pull timestamp, the publisher's lastDataSetRefresh, sha256,
endpoint and filter. It adds the row count and a schema hash, because a
hash says nothing a human can check and an upstream column rename would
otherwise surface in stage 00 as a Binder Error mid-run. It writes a
sidecar in staging and merges the entry into data/provenance.json.

Notes
-----
Run::

    python scripts/nfip_v2_provenance_pull.py --staging DIR [--metadata-only]

The pull timestamp and lastDataSetRefresh are distinct facts: a file can
have a recent pull date and stale content. For v2, lastDataSetRefresh is
frozen at 2026-06-01, because FEMA deprecated the dataset. A filter of
null means the full dataset, not "not recorded".

core_io.provenance_block embeds data/provenance.json verbatim into every
stage manifest but declares no schema for it, so this script defines it::

    {
      "schema_version": "1.0",
      "generated_utc":  "<ISO-8601 UTC, seconds>",
      "entries": {
        "<repo-relative path of the raw file>": {
          "pull_timestamp_utc":    "<ISO-8601 UTC, when the download started>",
          "last_data_set_refresh": "<publisher's lastDataSetRefresh, verbatim>",
          "sha256":                "<64 hex chars of the file as stored>",
          "endpoint":              "<URL actually fetched>",
          "filter":                null | "<the OData filter applied>",
          "row_count":             <int>,
          "schema_hash":           "<sha256 of the canonical name/type map>",
          "details":               { ... everything else, free-form ... }
        }
      }
    }

`validate_provenance_document` checks the seven keys above `details`;
anything else goes into `details`, so added information never changes the
shape. Entries are keyed by path, so other raw inputs can be added later.

The user-agent is curl/8.5.0 because the bulk-download path of
www.fema.gov answered HTTP 403 to every Mozilla/... string tried
(measured 2026-08-25); the JSON API accepts both. The script takes the
full bulk parquet named in the metadata's distribution block instead of
paging the API (7,361 requests at $top=10000 against an endpoint that
sheds load with HTTP 503). It converts nothing; `compare_schemas` still
reports any type change FEMA made. The staged file is named by the UTC
date of the pull. The download resumes from <final>.part, which is the
only checkpoint; a later run reuses the date of an existing .part file, so
the resume also works on another UTC day. An existing final file of the
same date is verified, not re-fetched, and its entry keeps the pull
timestamp and declared record count of the run that fetched it, read
from that run's sidecar. The script never writes data/raw/: moving the
file there is a manual author step.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from typing import Any

import requests

# =============================================================
# CONSTANTS
# =============================================================
# The metadata endpoint is v1 even for a v2 dataset: /api/open/v2/DataSets
# returns 404.
META_URL: str = "https://www.fema.gov/api/open/v1/DataSets"
FIELDS_URL: str = "https://www.fema.gov/api/open/v1/DataSetFields"
API_BASE: str = "https://www.fema.gov/api/open/v2/FimaNfipPolicies"
DATASET: str = "FimaNfipPolicies"
DATASET_VERSION: int = 2

# A Mozilla/... string gets 403 from the bulk-download path (module docstring).
USER_AGENT: str = "curl/8.5.0"

# The full dataset, so no filter: JSON null, which differs from an absent key.
PULL_FILTER: str | None = None

CHUNK_BYTES: int = 8 * 1024 * 1024
HTTP_TIMEOUT: tuple[int, int] = (30, 300)      # (connect, read)
HTTP_TRIES: int = 8
HTTP_BACKOFF_MAX: float = 120.0

PROVENANCE_RELPATH: str = os.path.join("data", "provenance.json")
RAW_RELPATH: str = "data/raw/FimaNfipPoliciesV2.parquet"
PROVENANCE_SCHEMA_VERSION: str = "1.0"

# The seven keys every entry of data/provenance.json must carry.
REQUIRED_ENTRY_KEYS: tuple[str, ...] = (
    "pull_timestamp_utc",
    "last_data_set_refresh",
    "sha256",
    "endpoint",
    "filter",
    "row_count",
    "schema_hash",
)

# Metadata keys copied verbatim from the publisher's record, without
# reformatting, so the record can still be compared with its source.
METADATA_KEYS: tuple[str, ...] = (
    "name", "title", "version", "lastDataSetRefresh", "lastRefresh",
    "recordCount", "depDate", "depApiMessage", "depWebMessage", "webService",
    "landingPage", "publisher", "hash", "identifier", "issued", "modified",
)


# =============================================================
# PURE HELPERS (no network, no filesystem; the tests exercise these)
# =============================================================

def utc_now_iso() -> str:
    """Return the current UTC time as ISO-8601 with second resolution.

    Returns
    -------
    str
        The timestamp.
    """
    return datetime.now(UTC).isoformat(timespec="seconds")


def parse_dataset_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract the FimaNfipPolicies v2 record from a v1 DataSets reply.

    Filtered by name alone, the endpoint returns every version of the
    dataset, so the version is matched too. Taking the first record
    silently could record another version's refresh date.

    Parameters
    ----------
    payload : dict
        Parsed JSON reply, {"DataSets": [...]}.

    Returns
    -------
    dict
        The one matching metadata record.

    Raises
    ------
    TypeError
        If `payload` is not a dict.
    ValueError
        If the reply has no DataSets list or not exactly one matching
        record.
    """
    if not isinstance(payload, dict):
        raise TypeError(f"DataSets payload must be a dict, got "
                        f"{type(payload).__name__}")
    records = payload.get("DataSets")
    if not isinstance(records, list):
        raise ValueError("DataSets payload has no 'DataSets' list — the "
                         f"metadata endpoint answered with keys {sorted(payload)}")
    matches = [r for r in records
               if r.get("name") == DATASET and r.get("version") == DATASET_VERSION]
    if len(matches) != 1:
        raise ValueError(
            f"expected exactly one {DATASET} v{DATASET_VERSION} metadata record, "
            f"found {len(matches)} among {len(records)} returned "
            f"(versions seen: {sorted(str(r.get('version')) for r in records)})")
    return matches[0]


def metadata_block(record: dict[str, Any]) -> dict[str, Any]:
    """Reduce the publisher's record to METADATA_KEYS, values verbatim.

    A key the publisher did not send is omitted, not stored as None, so a
    missing key differs from a published null.

    Parameters
    ----------
    record : dict
        Publisher metadata record.

    Returns
    -------
    dict
        The keys of METADATA_KEYS present in `record`.
    """
    return {k: record[k] for k in METADATA_KEYS if k in record}


def download_url_from(record: dict[str, Any], fmt: str = "parquet") -> str:
    """Return the bulk-download URL of a format from the distribution block.

    The URL is read from the metadata, not hard-coded, so a moved URL is
    followed and recorded as the endpoint.

    Parameters
    ----------
    record : dict
        Publisher metadata record.
    fmt : str, default "parquet"
        Distribution format.

    Returns
    -------
    str
        The accessURL of that format.

    Raises
    ------
    ValueError
        If the record has no distribution list, the format is not offered
        or its entry has no accessURL.
    """
    dist = record.get("distribution")
    if not isinstance(dist, list):
        raise ValueError("metadata record carries no 'distribution' list, so no "
                         "bulk-download URL can be established; the API-paging "
                         "route would have to be used instead")
    for entry in dist:
        if isinstance(entry, dict) and entry.get("format") == fmt:
            url = entry.get("accessURL")
            if not url:
                raise ValueError(f"the {fmt} distribution entry has no accessURL")
            return str(url)
    have = sorted(str(e.get("format")) for e in dist if isinstance(e, dict))
    raise ValueError(f"no {fmt!r} distribution offered; formats present: {have}")


def canonical_schema_map(schema: Iterable[tuple[str, str]]) -> dict[str, str]:
    """Build a column-to-type map from (name, type) pairs.

    Parameters
    ----------
    schema : iterable of tuple of str
        Ordered (column name, arrow type) pairs.

    Returns
    -------
    dict
        Arrow type strings keyed by column name.
    """
    return {str(name): str(dtype) for name, dtype in schema}


def schema_hash(schema_map: dict[str, str]) -> str:
    """Return a stable digest of a column-to-type map.

    The map is sorted by name, so a pure column reorder upstream does not
    count as a change; every stage reads columns by name.

    Parameters
    ----------
    schema_map : dict
        Arrow type strings keyed by column name.

    Returns
    -------
    str
        The sha256 hex digest of the canonical JSON.
    """
    canonical = json.dumps(schema_map, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compare_schemas(old: dict[str, str],
                    new: dict[str, str],
                    required: Sequence[str]) -> dict[str, Any]:
    """Compare two column-to-type maps.

    The script converts nothing, so every entry of `type_changed` is a
    change FEMA made, which the caller must report.

    Parameters
    ----------
    old : dict
        Schema of the previous extract.
    new : dict
        Schema of the new extract.
    required : sequence of str
        Columns that stages 00 and 03 read. They are checked on their own,
        because losing one of them stops the pipeline while losing another
        column does not.

    Returns
    -------
    dict
        Column counts, the removed, added, type-changed and missing
        required columns, an empty casts_applied list and the verdict
        `identical`.
    """
    old_names, new_names = set(old), set(new)
    required_set = set(required)
    missing_required = [c for c in required if c not in new_names]
    type_changed = [
        {"column": c, "old_type": old[c], "new_type": new[c],
         "required_by_stage_00_or_03": c in required_set}
        for c in sorted(old_names & new_names) if old[c] != new[c]
    ]
    return {
        "n_columns_old": len(old),
        "n_columns_new": len(new),
        "removed": sorted(old_names - new_names),
        "added": sorted(new_names - old_names),
        "type_changed": type_changed,
        "missing_required": missing_required,
        "casts_applied": [],          # this route converts nothing
        "identical": (not (old_names ^ new_names)) and not type_changed,
    }


def build_entry(*, pull_timestamp_utc: str, last_data_set_refresh: str,
                sha256: str, endpoint: str, filter_: str | None,
                row_count: int, schema_hash_: str,
                details: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build one value of `entries` in the schema of the module docstring.

    Parameters
    ----------
    pull_timestamp_utc : str
        ISO-8601 UTC time the download started.
    last_data_set_refresh : str
        Publisher's lastDataSetRefresh, verbatim.
    sha256 : str
        Hex digest of the stored file.
    endpoint : str
        URL fetched.
    filter_ : str or None
        OData filter applied; None for the full dataset.
    row_count : int
        Rows in the file.
    schema_hash_ : str
        Digest from `schema_hash`.
    details : dict or None, optional
        Free-form additional facts; an empty dict when None.

    Returns
    -------
    dict
        The entry.
    """
    return {
        "pull_timestamp_utc": pull_timestamp_utc,
        "last_data_set_refresh": last_data_set_refresh,
        "sha256": sha256,
        "endpoint": endpoint,
        "filter": filter_,
        "row_count": row_count,
        "schema_hash": schema_hash_,
        "details": details or {},
    }


def validate_provenance_document(doc: dict[str, Any]) -> None:
    """Check a provenance document against the schema of the module docstring.

    The check runs before the file is written, so a malformed document
    never reaches a stage manifest through `core_io.provenance_block`.

    Parameters
    ----------
    doc : dict
        Provenance document.

    Raises
    ------
    TypeError
        If the document, its entries or an entry has the wrong type, or a
        filter is neither a string nor None.
    ValueError
        If a top-level or required entry key is missing, row_count is not a
        non-negative int, or a digest is not 64 characters.
    """
    if not isinstance(doc, dict):
        raise TypeError(f"provenance document must be a dict, got "
                        f"{type(doc).__name__}")
    for key in ("schema_version", "generated_utc", "entries"):
        if key not in doc:
            raise ValueError(f"provenance document is missing {key!r}")
    entries = doc["entries"]
    if not isinstance(entries, dict):
        raise TypeError("provenance 'entries' must be a mapping keyed by "
                        f"repo-relative path, got {type(entries).__name__}")
    for path, entry in entries.items():
        if not isinstance(entry, dict):
            raise TypeError(f"entry {path!r} must be a dict, got "
                            f"{type(entry).__name__}")
        missing = [k for k in REQUIRED_ENTRY_KEYS if k not in entry]
        if missing:
            raise ValueError(f"entry {path!r} is missing required key(s): "
                             f"{missing}")
        if entry["filter"] is not None and not isinstance(entry["filter"], str):
            raise TypeError(f"entry {path!r}: 'filter' must be a string or null, "
                            f"got {type(entry['filter']).__name__} — null means "
                            "the full dataset, not 'not recorded'")
        if not isinstance(entry["row_count"], int) or isinstance(
                entry["row_count"], bool) or entry["row_count"] < 0:
            raise ValueError(f"entry {path!r}: 'row_count' must be a "
                             "non-negative int")
        for k in ("sha256", "schema_hash"):
            v = entry[k]
            if (not isinstance(v, str) or len(v) != 64
                    or not all(c in "0123456789abcdef" for c in v)):
                raise ValueError(f"entry {path!r}: {k!r} must be 64 hex "
                                 f"characters, got {v!r}")


def merge_provenance(existing: dict[str, Any] | None,
                     new_entries: dict[str, Any],
                     generated_utc: str) -> dict[str, Any]:
    """Merge new entries into an existing provenance document.

    Entries are replaced whole by path, never deep-merged: a new sha256
    beside an old pull date would be worse than either record. Other paths
    are kept unchanged.

    Parameters
    ----------
    existing : dict or None
        Current document, or None when there is none.
    new_entries : dict
        Entries keyed by repo-relative path.
    generated_utc : str
        ISO-8601 UTC time written as generated_utc.

    Returns
    -------
    dict
        The merged, validated document.
    """
    doc: dict[str, Any] = {
        "schema_version": PROVENANCE_SCHEMA_VERSION,
        "generated_utc": generated_utc,
        "entries": {},
    }
    if existing:
        prior = existing.get("entries")
        if isinstance(prior, dict):
            doc["entries"].update(prior)
    doc["entries"].update(new_entries)
    validate_provenance_document(doc)
    return doc


# =============================================================
# NETWORK
# =============================================================

def _session() -> requests.Session:
    """Open an HTTP session with the script's user-agent."""
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept": "*/*"})
    return s


def _get_json(sess: requests.Session, url: str,
              params: dict[str, str] | None = None) -> dict[str, Any]:
    """GET a JSON reply with bounded exponential backoff.

    The endpoint sheds load with HTTP 503, so failures are retried.

    Raises
    ------
    RuntimeError
        If all HTTP_TRIES attempts fail.
    """
    delay, last = 4.0, "no attempt made"
    for attempt in range(HTTP_TRIES):
        try:
            r = sess.get(url, params=params, timeout=HTTP_TIMEOUT)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as exc:   # HTTP or JSON error
            last = f"{type(exc).__name__}: {exc}"
            if attempt < HTTP_TRIES - 1:
                time.sleep(delay)
                delay = min(delay * 2, HTTP_BACKOFF_MAX)
    raise RuntimeError(f"{url} failed after {HTTP_TRIES} attempts — {last}")


def fetch_metadata(sess: requests.Session) -> dict[str, Any]:
    """Fetch the publisher's metadata record for FimaNfipPolicies v2.

    Parameters
    ----------
    sess : requests.Session
        HTTP session.

    Returns
    -------
    dict
        The metadata record.
    """
    payload = _get_json(sess, META_URL, {"$filter": f"name eq '{DATASET}'"})
    return parse_dataset_metadata(payload)


def fetch_field_names(sess: requests.Session) -> list[str]:
    """Fetch every field name the API declares for this dataset version.

    Parameters
    ----------
    sess : requests.Session
        HTTP session.

    Returns
    -------
    list of str
        Field names, paged in batches of 1,000.
    """
    names: list[str] = []
    skip = 0
    while True:
        payload = _get_json(sess, FIELDS_URL, {
            "$filter": (f"openFemaDataSet eq '{DATASET}' and "
                        f"datasetVersion eq {DATASET_VERSION}"),
            "$top": "1000", "$skip": str(skip)})
        batch = payload.get("DataSetFields", [])
        names.extend(str(f["name"]) for f in batch)
        if len(batch) < 1000:
            return names
        skip += 1000


def api_record_count(sess: requests.Session) -> int:
    """Return the row count of the full dataset the service reports now.

    main asks after the download, so rows added during the transfer are
    measured, not assumed away. The count is unfiltered, like the bulk
    file.

    Parameters
    ----------
    sess : requests.Session
        HTTP session.

    Returns
    -------
    int
        The reported count, via $inlinecount.
    """
    params = {"$inlinecount": "allpages", "$top": "1", "$select": "id"}
    payload = _get_json(sess, API_BASE, params)
    return int(payload["metadata"]["count"])


def download_resumable(sess: requests.Session, url: str,
                       dest: str) -> dict[str, Any]:
    """Stream a URL to a file, resuming from `<dest>.part` if it exists.

    The size of the .part file is the resume offset, so no second
    checkpoint can fall out of step with it.

    Parameters
    ----------
    sess : requests.Session
        HTTP session.
    url : str
        URL to download.
    dest : str
        Final file path.

    Returns
    -------
    dict
        Transfer facts: bytes, declared_total, elapsed_s, mb_per_s and
        resumed_from.

    Raises
    ------
    RuntimeError
        If the file on disk is smaller or larger than the declared total;
        the .part file is kept for a resume.
    """
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0

    headers: dict[str, str] = {}
    if have:
        headers["Range"] = f"bytes={have}-"
        print(f"  resuming from {have:,} bytes")

    t0 = time.time()
    with sess.get(url, headers=headers, stream=True, timeout=HTTP_TIMEOUT) as r:
        if have and r.status_code == 200:
            # The server ignored Range: restart, because appending a full body
            # to a partial one gives a corrupt file of plausible size.
            print("  server ignored Range — restarting from zero")
            have = 0
        r.raise_for_status()

        content_range = r.headers.get("Content-Range")
        if content_range and "/" in content_range:
            total = int(content_range.rsplit("/", 1)[1])
        else:
            cl = r.headers.get("Content-Length")
            total = (int(cl) + have) if cl else 0

        got = have
        last_report = t0
        with open(part, "ab" if have else "wb") as fh:
            for chunk in r.iter_content(chunk_size=CHUNK_BYTES):
                if not chunk:
                    continue
                fh.write(chunk)
                got += len(chunk)
                now = time.time()
                if now - last_report >= 30:
                    rate = (got - have) / max(now - t0, 1e-9) / 1e6
                    pct = f"{100 * got / total:.1f}%" if total else "?"
                    print(f"    {got:,} / {total:,} bytes ({pct}) "
                          f"{rate:.1f} MB/s", flush=True)
                    last_report = now

    elapsed = time.time() - t0
    size = os.path.getsize(part)
    if total and size != total:
        raise RuntimeError(
            f"download incomplete: {size:,} bytes on disk, {total:,} declared. "
            f"The partial file is kept at {part} — re-run to resume.")
    os.replace(part, dest)
    return {"bytes": size, "declared_total": total, "elapsed_s": round(elapsed, 1),
            "mb_per_s": round(size / max(elapsed, 1e-9) / 1e6, 2),
            "resumed_from": have}


# =============================================================
# FILE FACTS
# =============================================================

# A copy of core_io.sha256_file: the script imports no project code, so it
# runs on a staging download without src/.
def sha256_file(path: str, chunk: int = CHUNK_BYTES) -> str:
    """Return the sha256 hex digest of a file, read in chunks.

    Parameters
    ----------
    path : str
        File path.
    chunk : int, optional
        Read size in bytes; CHUNK_BYTES by default.

    Returns
    -------
    str
        The hex digest.
    """
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def parquet_schema_map(path: str) -> dict[str, str]:
    """Read the column-to-type map of a parquet file from its schema.

    Parameters
    ----------
    path : str
        Parquet file.

    Returns
    -------
    dict
        Arrow type strings keyed by column name.
    """
    import pyarrow.parquet as pq
    s = pq.read_schema(path)
    return canonical_schema_map((f.name, str(f.type)) for f in s)


def parquet_row_count(path: str) -> int:
    """Read the row count from the parquet footer, without a column scan.

    Parameters
    ----------
    path : str
        Parquet file.

    Returns
    -------
    int
        Number of rows.
    """
    import pyarrow.parquet as pq
    return int(pq.ParquetFile(path).metadata.num_rows)


def column_facts(path: str, columns: Sequence[str]) -> dict[str, Any]:
    """Count nulls per column and summarise the three date fields.

    DuckDB runs the query as a streaming aggregate, so memory stays flat
    on a file of some 73.6 million rows.

    Parameters
    ----------
    path : str
        Parquet file.
    columns : sequence of str
        Columns to count nulls in.

    Returns
    -------
    dict
        "null_counts" per column and "date_ranges" with min, max and
        non-null count of each date field present in `columns`.
    """
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='4GB'")
    con.execute("SET threads=4")
    safe = path.replace("'", "''")

    nulls = ", ".join(
        f'SUM(CASE WHEN "{c}" IS NULL THEN 1 ELSE 0 END) AS "{c}"'
        for c in columns)
    row = con.execute(f"SELECT {nulls} FROM read_parquet('{safe}')").fetchone()
    null_counts = {c: int(v) for c, v in zip(columns, row or [], strict=False)}

    dates: dict[str, dict[str, Any]] = {}
    for col in ("policyEffectiveDate", "policyTerminationDate",
                "cancellationDateOfFloodPolicy"):
        if col not in columns:
            continue
        lo, hi, n = con.execute(
            f'SELECT MIN("{col}"), MAX("{col}"), COUNT("{col}") '
            f"FROM read_parquet('{safe}')").fetchone()
        dates[col] = {"min": str(lo) if lo is not None else None,
                      "max": str(hi) if hi is not None else None,
                      "non_null": int(n)}
    con.close()
    return {"null_counts": null_counts, "date_ranges": dates}


# =============================================================
# THE 44 FIELDS STAGES 00 AND 03 READ
# =============================================================
# Transcribed, not imported: importing 00 pulls in the gitignored config,
# absent from a fresh clone, and this script must run before the pipeline.
# tests/test_nfip_v2_provenance_pull.py re-derives both lists and fails if
# they drift.

# Stage 00: the 30 SELECT_COLUMNS, plus numberOfFloorsInInsuredBuilding (the
# legacy mobile-home proxy), which only its WHERE clause reads.
STAGE00_FIELDS: tuple[str, ...] = (
    "occupancyType", "policyEffectiveDate", "policyTerminationDate",
    "id", "censusTract", "countyCode", "propertyState", "reportedZipCode",
    "nfipRatedCommunityNumber", "policyCost", "totalBuildingInsuranceCoverage",
    "totalContentsInsuranceCoverage", "buildingReplacementCost",
    "buildingDeductibleCode", "contentsDeductibleCode",
    "cancellationDateOfFloodPolicy", "ratedFloodZone", "floodZoneCurrent",
    "crsClassCode", "postFIRMConstructionIndicator", "elevatedBuildingIndicator",
    "floodproofedIndicator", "mandatoryPurchaseFlag", "grandfatheringTypeCode",
    "subsidizedRateType", "rateMethod", "rolloverTransferCode",
    "disasterAssistanceCoverageRequiredCode", "cancellationVoidanceReasonCode",
    "communityProbationSurcharge",
    "numberOfFloorsInInsuredBuilding",
)

# Stage 03: explore filters 13-26 (from nfip_universes), applied by joining
# the raw parquet on id.
STAGE03_FIELDS: tuple[str, ...] = (
    "agricultureStructureIndicator", "condominiumCoverageTypeCode",
    "construction", "houseOfWorshipIndicator", "nonProfitIndicator",
    "numberOfFloorsInInsuredBuilding", "policyTermIndicator",
    "primaryResidenceIndicator", "regularEmergencyProgramIndicator",
    "smallBusinessIndicatorBuilding", "buildingDescriptionCode",
    "rentalPropertyIndicator", "tenantIndicator", "stateOwnedIndicator",
)


def required_fields() -> list[str]:
    """Return the union of the raw fields that stages 00 and 03 read.

    Returns
    -------
    list of str
        The 44 names, de-duplicated, stage 00's first.
    """
    out: list[str] = []
    for name in STAGE00_FIELDS + STAGE03_FIELDS:
        if name not in out:
            out.append(name)
    return out


#: Stem of the staged file; the UTC pull date and the suffix follow it.
STAGED_STEM: str = "FimaNfipPoliciesV2_pulled-"


def _staging_stamp(staging: str, today: str) -> str:
    """Return the date stamp that names the staged file of this run.

    Notes
    -----
    The stamp of an interrupted download (a `<final>.part` file in
    staging) is reused, the latest one if there are several, so a run on a
    later UTC day resumes that download instead of starting from zero. A
    completed file of an earlier day is not reused: a run on a new day is a
    new pull. Without a `.part` file the stamp is `today`.
    """
    suffix = ".parquet.part"
    stamps = [name[len(STAGED_STEM):-len(suffix)] for name in os.listdir(staging)
              if name.startswith(STAGED_STEM) and name.endswith(suffix)]
    stamps = [s for s in stamps if len(s) == 8 and s.isdigit()]
    return max(stamps) if stamps else today


def _prior_pull_facts(sidecar: str) -> dict[str, Any] | None:
    """Return the pull facts the sidecar of an earlier run recorded.

    Notes
    -----
    A run that finds the staged file complete downloads nothing, so the
    pull timestamp and the declared record count belong to the run that
    fetched it. They are read from that run's sidecar; None when it is
    absent or unreadable.
    """
    try:
        with open(sidecar, encoding="utf-8") as fh:
            entry = json.load(fh)["entries"][RAW_RELPATH]
        return {"pull_timestamp_utc": str(entry["pull_timestamp_utc"]),
                "record_count_declared_at_pull":
                    int(entry["details"]["record_count_declared_at_pull"])}
    except (OSError, ValueError, KeyError, TypeError):
        return None


# =============================================================
# MAIN
# =============================================================

def main(argv: Sequence[str] | None = None) -> int:
    """Pull the extract into staging, hash it and write the provenance.

    Parameters
    ----------
    argv : sequence of str or None, optional
        Command-line arguments; sys.argv when None.

    Returns
    -------
    int
        Exit status 0.

    Raises
    ------
    SystemExit
        If a field that stages 00 or 03 read is missing from the API's
        field list or from the downloaded file.
    """
    ap = argparse.ArgumentParser(
        description="Dated, hashed OpenFEMA v2 re-pull with a provenance sidecar.")
    ap.add_argument("--staging", required=True,
                    help="directory the extract is downloaded into. Must be "
                         "outside the repository: nothing here writes data/raw/.")
    ap.add_argument("--repo-root", default=None,
                    help="repository root that data/provenance.json is written "
                         "under (default: the parent of scripts/)")
    ap.add_argument("--metadata-only", action="store_true",
                    help="fetch and print the publisher metadata, then stop")
    args = ap.parse_args(argv)

    repo_root = args.repo_root or os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))
    staging = os.path.abspath(args.staging)
    os.makedirs(staging, exist_ok=True)

    sess = _session()
    started = utc_now_iso()
    client = {
        "requests": requests.__version__,
        "python": sys.version.split()[0],
        "user_agent": USER_AGENT,
        "note": ("a Mozilla/... user-agent gets HTTP 403 from the bulk-download "
                 "path; see this module's docstring"),
    }

    print("=" * 78)
    print("NFIP v2 PROVENANCE RE-PULL")
    print("=" * 78)
    print(f"pull started (UTC) : {started}")
    print(f"metadata endpoint  : {META_URL}")
    print(f"api endpoint       : {API_BASE}")
    print(f"filter             : {PULL_FILTER!r}  (None = the full dataset)")
    print(f"client             : requests {client['requests']}, "
          f"python {client['python']}, UA {USER_AGENT!r}")
    print(f"staging            : {staging}")

    print("\n[1] publisher metadata")
    record = fetch_metadata(sess)
    meta = metadata_block(record)
    for k, v in meta.items():
        text = str(v)
        print(f"    {k:20s} {text[:110]}{' …' if len(text) > 110 else ''}")
    declared_rows = int(record["recordCount"])
    url = download_url_from(record, "parquet")
    print(f"    {'download URL':20s} {url}")

    if args.metadata_only:
        print("\n--metadata-only: stopping before the download.")
        return 0

    print("\n[2] declared field inventory")
    api_fields = fetch_field_names(sess)
    req = required_fields()
    absent = [c for c in req if c not in set(api_fields)]
    print(f"    API declares {len(api_fields)} fields for "
          f"{DATASET} v{DATASET_VERSION}")
    print(f"    stages 00/03 require {len(req)}; absent from the API list: "
          f"{absent or '(none)'}")
    if absent:
        raise SystemExit(
            "STOP: the API no longer declares field(s) stages 00/03 read: "
            f"{absent}. Stage 00 would fail mid-run. Report before pulling.")

    stamp = _staging_stamp(staging, datetime.now(UTC).strftime("%Y%m%d"))
    dest = os.path.join(staging, f"{STAGED_STEM}{stamp}.parquet")
    sidecar = os.path.join(staging, f"{STAGED_STEM}{stamp}.provenance.json")

    pull_timestamp = started
    print(f"\n[3] download -> {dest}")
    if os.path.exists(dest):
        print("    destination already exists; verifying rather than re-fetching")
        transfer: dict[str, Any] = {"skipped": True,
                                    "bytes": os.path.getsize(dest)}
        # Nothing is fetched now, so the pull facts are the fetching run's.
        prior = _prior_pull_facts(sidecar)
        if prior is not None:
            pull_timestamp = prior["pull_timestamp_utc"]
            declared_rows = prior["record_count_declared_at_pull"]
            transfer["pull_facts_from"] = os.path.basename(sidecar)
        else:
            transfer["pull_facts_from"] = ("this run; no sidecar of the fetching "
                                           "run was found")
        print(f"    pull facts from {transfer['pull_facts_from']}")
    else:
        transfer = download_resumable(sess, url, dest)
        print(f"    {transfer['bytes']:,} bytes in {transfer['elapsed_s']}s "
              f"({transfer['mb_per_s']} MB/s)")

    print("\n[4] file facts")
    digest = sha256_file(dest)
    rows = parquet_row_count(dest)
    new_schema = parquet_schema_map(dest)
    print(f"    sha256     {digest}")
    print(f"    row_count  {rows:,}   (API declared {declared_rows:,})")
    print(f"    columns    {len(new_schema)}")

    facts = column_facts(dest, req)
    for col, rng in facts["date_ranges"].items():
        print(f"    {col:32s} {rng['min']} .. {rng['max']} "
              f"({rng['non_null']:,} non-null)")

    print("\n[5] verification")
    count_after = api_record_count(sess)
    print(f"    API recordCount at pull start : {declared_rows:,}")
    print(f"    API $inlinecount after pull   : {count_after:,}")
    print(f"    rows in downloaded file       : {rows:,}")
    print(f"    file - declared               : {rows - declared_rows:+,}")
    print(f"    file - inlinecount            : {rows - count_after:+,}")

    missing_in_file = [c for c in req if c not in new_schema]
    print(f"    required fields present       : "
          f"{len(req) - len(missing_in_file)}/{len(req)}"
          f"{'' if not missing_in_file else '  MISSING: ' + str(missing_in_file)}")
    if missing_in_file:
        raise SystemExit(f"STOP: downloaded file lacks required field(s): "
                         f"{missing_in_file}")

    old_schema_path = os.path.join(staging, "old_schema.json")
    cast_table: dict[str, Any] | None = None
    if os.path.exists(old_schema_path):
        with open(old_schema_path, encoding="utf-8") as fh:
            old_schema = json.load(fh)
        cast_table = compare_schemas(old_schema, new_schema, req)
        print(f"    schema vs previous extract    : "
              f"{'IDENTICAL' if cast_table['identical'] else 'DIFFERS'}")
        for row in cast_table["type_changed"]:
            print(f"      type change: {row['column']} "
                  f"{row['old_type']} -> {row['new_type']}")
        if cast_table["removed"]:
            print(f"      removed: {cast_table['removed']}")
        if cast_table["added"]:
            print(f"      added:   {cast_table['added']}")
    else:
        print(f"    schema vs previous extract    : NOT COMPARED "
              f"(no {old_schema_path})")

    completed = utc_now_iso()
    entry = build_entry(
        pull_timestamp_utc=pull_timestamp,
        last_data_set_refresh=str(record["lastDataSetRefresh"]),
        sha256=digest,
        endpoint=url,
        filter_=PULL_FILTER,
        row_count=rows,
        schema_hash_=schema_hash(new_schema),
        details={
            "dataset": DATASET,
            "dataset_version": DATASET_VERSION,
            "pull_completed_utc": completed,
            "metadata_endpoint": META_URL,
            "api_endpoint": API_BASE,
            "publisher_metadata": meta,
            "record_count_declared_at_pull": declared_rows,
            "api_inlinecount_after_pull": count_after,
            "size_bytes": os.path.getsize(dest),
            "n_columns": len(new_schema),
            "schema": new_schema,
            "staged_as": os.path.basename(dest),
            "client": client,
            "transfer": transfer,
            "required_fields_stage_00_03": req,
            "null_counts_required_fields": facts["null_counts"],
            "date_ranges": facts["date_ranges"],
            "schema_comparison_vs_previous_extract": cast_table,
            "conversion": ("none — the publisher's parquet is stored byte-for-byte "
                           "as served; no cast was applied"),
        },
    )

    print(f"\n[6] sidecar -> {sidecar}")
    with open(sidecar, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schema_version": PROVENANCE_SCHEMA_VERSION,
                   "generated_utc": completed,
                   "entries": {RAW_RELPATH: entry}}, fh, indent=1)
        fh.write("\n")

    prov_path = os.path.join(repo_root, PROVENANCE_RELPATH)
    os.makedirs(os.path.dirname(prov_path), exist_ok=True)
    existing = None
    if os.path.exists(prov_path):
        with open(prov_path, encoding="utf-8") as fh:
            existing = json.load(fh)
    doc = merge_provenance(existing, {RAW_RELPATH: entry}, completed)
    with open(prov_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=1)
        fh.write("\n")
    n = len(doc["entries"])
    print(f"[7] provenance -> {prov_path}  "
          f"({n} entr{'y' if n == 1 else 'ies'})")

    print("\nDone. The file stays in staging; moving it into data/raw/ is a "
          "deliberate author step.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
