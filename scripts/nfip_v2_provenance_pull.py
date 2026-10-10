"""nfip_v2_provenance_pull.py - a dated, hashed OpenFEMA v2 re-pull

PURPOSE   Downloads the NFIP policies extract into a staging directory and
          records its five acquisition facts (D-G item 1).
INPUTS    the OpenFEMA v2 datasets metadata and bulk parquet
OUTPUTS   the extract in --staging; data/provenance.json (merged)
RUN       python scripts/nfip_v2_provenance_pull.py --staging DIR
          [--metadata-only] - stage-00 provenance; the move into data/raw is
          the author's
REGISTER  D-G

PURPOSE
-------
Replace the undated, right-censored NFIP extract with one whose acquisition
facts are written down at the moment of acquisition, as required by
`docs/decisions_sq2.md`, D-G item 1.

The extract this repository has used until now
(`data/raw/FimaNfipPoliciesV2.parquet`, 71,194,889 rows) carries **no recorded
pull date anywhere** — no `data/provenance.json`, no stage-00 manifest, no
stage-07 manifest. Its only dated fact is a filesystem mtime, which OneDrive
rewrites. Its content stops at approximately 2025-09, and nothing in the repository
explains the gap between those two dates. This script exists so that the next
reader is never in that position again.

WHAT IT RECORDS, AND WHY THOSE FIVE FIELDS
------------------------------------------
D-G item 1 names five acquisition facts. They are genuinely distinct, and the
incident above is what shows why:

  pull timestamp UTC      when *we* downloaded it. A file can have a recent pull
                          date and stale content, which is exactly what happened.
  lastDataSetRefresh      when *the publisher* last refreshed the source. For v2
                          this is frozen at 2026-06-01: the dataset is deprecated
                          and FEMA has stopped updating it.
  sha256                  which bytes we actually hold.
  endpoint                where it came from, so the pull can be repeated.
  filter                  what was asked for. `null` here means the FULL dataset,
                          which is not the same as "unknown" and is written down
                          as `null` rather than omitted.

`row_count` and `schema_hash` are added because a hash identifies bytes but says
nothing a human can check, and because a silent column rename upstream would
otherwise reach stage 00 as a `Binder Error` in the middle of a long run.

THE PROVENANCE FILE SCHEMA
--------------------------
`core_io.PROVENANCE_FILE` (= `data/provenance.json`) is READ by
`core_io.provenance_block()`, which embeds it verbatim into every stage
manifest, but `core_io` declares no schema for it — it only describes what it
would say if the file were ABSENT (`src/core_io.py:437-459`). So this script
defines the schema, and this docstring is its specification:

    {
      "schema_version": "1.0",
      "generated_utc":  "<ISO-8601 UTC, seconds>",
      "entries": {
        "<repo-relative path of the raw file>": {
          "pull_timestamp_utc":    "<ISO-8601 UTC, when WE downloaded it>",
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

The seven keys above the `details` block are REQUIRED and are checked by
`validate_provenance_document()`; `details` is where anything else goes, so that
adding information can never change the shape another reader depends on. The
file is a MAPPING keyed by path, not a list, so a second raw input (the ACS
tables, the relationship files, the NRI archive) is added by a later task
without rewriting what is already there.

WHY THE USER-AGENT IS `curl/...` AND NOT A BROWSER STRING
---------------------------------------------------------
This is not cargo cult. Measured against the live service on 2026-08-25:
`www.fema.gov` serves the bulk-download URLs to a `curl/8.5.0` user-agent
(HTTP 206 on a ranged GET) and returns **HTTP 403 to every `Mozilla/...`
string tried**, including the research user-agent that
`src/15_nfip_long_run_policy_count.py` uses successfully against the *API*
host path. The JSON API tolerates both; the bulk-download path does not. The
same WAF is why `fema.gov/about/openfema/api` and the dataset's own data page
answer 403 to every client. If a future run starts getting 403s,
the user-agent is the first thing to look at, not the last.

THE ROUTE: A FULL-FILE PARQUET, NOT API PAGING
----------------------------------------------
The v1 `DataSets` metadata record for `FimaNfipPolicies` advertises a
`distribution` block with two bulk files, csv ("x-large (> 10GB)") and parquet
("large (500MB - 10GB)"). The parquet one is real: 4,886,972,727 bytes, magic
`PAR1`, and the server honours `Range`, so the download is resumable. That makes
API paging — 7,361 requests at `$top=10000`, against an endpoint documented to
shed load with HTTP 503 under sustained querying — unnecessary. This script
therefore takes the bulk file and does NO format conversion, which also means
there is no cast table to get wrong: the column types are whatever FEMA wrote.

`compare_schemas()` still runs, because "no conversion" is a claim that has to be
checked rather than assumed, and a type that changed upstream must be reported
even though this script did not cause it.

IDEMPOTENT AND RESUMABLE
------------------------
The download streams to `<final>.part` and resumes with a `Range` header from
whatever is already there, so an interrupted 4.9 GB transfer costs only what it
had not yet fetched. `.part` IS the checkpoint — there is no second checkpoint
file to fall out of step with it. If the final file already exists, it is
verified rather than re-fetched.

WHAT THIS SCRIPT DOES NOT DO
----------------------------
It does not touch `data/raw/`, and it does not run any pipeline stage. It writes
into a staging directory outside the repository; moving the file into place is a
deliberate, manual author step (see the hand-over section of the run report), so
that no pipeline input is ever replaced as a side effect of a download.

RUN
---
  python scripts/nfip_v2_provenance_pull.py --staging C:/nfip_repull_2026-08
  python scripts/nfip_v2_provenance_pull.py --staging ... --metadata-only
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
# The metadata endpoint is v1 even for a v2 dataset: /api/open/v2/DataSets is a
# 404. Established by the 2025 feasibility check and re-confirmed 2026-08-25.
META_URL: str = "https://www.fema.gov/api/open/v1/DataSets"
FIELDS_URL: str = "https://www.fema.gov/api/open/v1/DataSetFields"
API_BASE: str = "https://www.fema.gov/api/open/v2/FimaNfipPolicies"
DATASET: str = "FimaNfipPolicies"
DATASET_VERSION: int = 2

# See the docstring: a Mozilla/... string gets 403 from the bulk-download path.
USER_AGENT: str = "curl/8.5.0"

# The full dataset is taken, so there is no filter. Recorded as None, and
# serialised as JSON null, because "no filter" and "filter not recorded" must
# not look the same in the provenance file.
PULL_FILTER: str | None = None

CHUNK_BYTES: int = 8 * 1024 * 1024
HTTP_TIMEOUT: tuple[int, int] = (30, 300)      # (connect, read)
HTTP_TRIES: int = 8
HTTP_BACKOFF_MAX: float = 120.0

PROVENANCE_RELPATH: str = os.path.join("data", "provenance.json")
RAW_RELPATH: str = "data/raw/FimaNfipPoliciesV2.parquet"
PROVENANCE_SCHEMA_VERSION: str = "1.0"

# The seven keys every entry in data/provenance.json must carry. Five are D-G
# item 1; row_count and schema_hash are the two additions the docstring explains.
REQUIRED_ENTRY_KEYS: tuple[str, ...] = (
    "pull_timestamp_utc",
    "last_data_set_refresh",
    "sha256",
    "endpoint",
    "filter",
    "row_count",
    "schema_hash",
)

# The metadata keys lifted verbatim from the publisher's record. Recorded as the
# publisher wrote them — no reformatting, no timezone normalisation — because a
# provenance record that "tidies" its source can no longer be compared to it.
METADATA_KEYS: tuple[str, ...] = (
    "name", "title", "version", "lastDataSetRefresh", "lastRefresh",
    "recordCount", "depDate", "depApiMessage", "depWebMessage", "webService",
    "landingPage", "publisher", "hash", "identifier", "issued", "modified",
)


# =============================================================
# PURE HELPERS  (no network, no filesystem — these are what the tests exercise)
# =============================================================

def utc_now_iso() -> str:
    """Current UTC instant, ISO-8601, second resolution."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def parse_dataset_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    """Lift the one `FimaNfipPolicies` v2 record out of a v1 `DataSets` reply.

    The endpoint answers with `{"DataSets": [ ... ]}` and returns every VERSION
    of a dataset when filtered by name alone, so the version is matched here as
    well. Raising on 0 or >1 matches is deliberate: silently taking `[0]` would
    make a future v2-plus-v4 listing pull the wrong record's refresh date into a
    provenance file that claims to be exact.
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
    """The publisher's record, reduced to METADATA_KEYS, values verbatim.

    A key the publisher did not send is OMITTED rather than stored as None, so
    that "FEMA stopped publishing recordCount" is distinguishable from "FEMA
    published recordCount: null".
    """
    return {k: record[k] for k in METADATA_KEYS if k in record}


def download_url_from(record: dict[str, Any], fmt: str = "parquet") -> str:
    """The bulk-download URL for *fmt* out of the metadata `distribution` block.

    Read from the metadata rather than hard-coded, so that a URL move is
    followed automatically and shows up in the recorded endpoint.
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
    """`{column: arrow type}` from an ordered (name, type) sequence."""
    return {str(name): str(dtype) for name, dtype in schema}


def schema_hash(schema_map: dict[str, str]) -> str:
    """A stable digest of a column-name/type map.

    Sorted by name, so a pure column REORDER upstream does not read as a schema
    change — reordering columns in a parquet file changes nothing any stage can
    observe, since every read is by name.
    """
    canonical = json.dumps(schema_map, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compare_schemas(old: dict[str, str],
                    new: dict[str, str],
                    required: Sequence[str]) -> dict[str, Any]:
    """The schema-cast table: what changed between two column-name/type maps.

    Returns four lists and one verdict. `type_changed` is the row that matters:
    this script performs NO conversion, so anything listed there is a change FEMA
    made, which the caller must report rather than absorb.

    `required` is checked separately from the full column set because a column
    disappearing from the 81 is a curiosity, while one of the 44 that stages 00
    and 03 name disappearing is a stop condition.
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
        "casts_applied": [],          # this route converts nothing; see docstring
        "identical": (not (old_names ^ new_names)) and not type_changed,
    }


def build_entry(*, pull_timestamp_utc: str, last_data_set_refresh: str,
                sha256: str, endpoint: str, filter_: str | None,
                row_count: int, schema_hash_: str,
                details: dict[str, Any] | None = None) -> dict[str, Any]:
    """One `entries` value, in the schema this module's docstring specifies."""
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
    """Raise unless *doc* satisfies the schema in this module's docstring.

    Called before the file is written, not after, so a malformed document never
    reaches disk to be embedded verbatim into a stage manifest by
    `core_io.provenance_block()`.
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
            if not isinstance(v, str) or len(v) != 64:
                raise ValueError(f"entry {path!r}: {k!r} must be 64 hex "
                                 f"characters, got {v!r}")


def merge_provenance(existing: dict[str, Any] | None,
                     new_entries: dict[str, Any],
                     generated_utc: str) -> dict[str, Any]:
    """Fold *new_entries* into an existing provenance document.

    Entries are merged BY PATH and replaced wholesale, never deep-merged: a
    half-updated record — new sha256 beside an old pull date — is worse than
    either version alone. Paths not mentioned are carried through untouched, so
    ACS and NRI entries written by a later task survive a later NFIP-only
    re-pull.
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
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept": "*/*"})
    return s


def _get_json(sess: requests.Session, url: str,
              params: dict[str, str] | None = None) -> dict[str, Any]:
    """GET with bounded exponential backoff. The endpoint sheds load with 503."""
    delay, last = 4.0, "no attempt made"
    for attempt in range(HTTP_TRIES):
        try:
            r = sess.get(url, params=params, timeout=HTTP_TIMEOUT)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as exc:   # D4.4: HTTP or JSON
            last = f"{type(exc).__name__}: {exc}"
            if attempt < HTTP_TRIES - 1:
                time.sleep(delay)
                delay = min(delay * 2, HTTP_BACKOFF_MAX)
    raise RuntimeError(f"{url} failed after {HTTP_TRIES} attempts — {last}")


def fetch_metadata(sess: requests.Session) -> dict[str, Any]:
    """The publisher's metadata record for FimaNfipPolicies v2."""
    payload = _get_json(sess, META_URL, {"$filter": f"name eq '{DATASET}'"})
    return parse_dataset_metadata(payload)


def fetch_field_names(sess: requests.Session) -> list[str]:
    """Every field name the API declares for this dataset version."""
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


def api_record_count(sess: requests.Session,
                     odata_filter: str | None = None) -> int:
    """`$inlinecount` row count, i.e. what the service believes it holds NOW.

    Asked again after the download so that rows added mid-transfer are measured
    rather than assumed away. For a frozen, deprecated dataset the two counts
    should be equal, and the point of measuring is to find out if that is false.
    """
    params = {"$inlinecount": "allpages", "$top": "1", "$select": "id"}
    if odata_filter:
        params["$filter"] = odata_filter
    payload = _get_json(sess, API_BASE, params)
    return int(payload["metadata"]["count"])


def download_resumable(sess: requests.Session, url: str,
                       dest: str) -> dict[str, Any]:
    """Stream *url* to *dest*, resuming from `<dest>.part` if it exists.

    The `.part` file is the checkpoint. Its size is the resume offset, so there
    is nothing to keep in sync with it and nothing to corrupt by crashing between
    two writes.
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
            # Server ignored the Range header: restart rather than concatenate a
            # full body onto a partial one, which would produce a corrupt file
            # whose size looks plausible.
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

# Own copy; the reference copy is core_io.sha256_file. This script imports no
# project code, so it stays runnable on a staging download without src/.
def sha256_file(path: str, chunk: int = CHUNK_BYTES) -> str:
    """The sha256 hex digest of the file at *path*, read in chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def parquet_schema_map(path: str) -> dict[str, str]:
    """{column: type} of a parquet file, from its schema only."""
    import pyarrow.parquet as pq
    s = pq.read_schema(path)
    return canonical_schema_map((f.name, str(f.type)) for f in s)


def parquet_row_count(path: str) -> int:
    """Row count from the parquet FOOTER — metadata only, no column scan."""
    import pyarrow.parquet as pq
    return int(pq.ParquetFile(path).metadata.num_rows)


def column_facts(path: str, columns: Sequence[str]) -> dict[str, Any]:
    """Null counts for *columns*, and min/max of the three date fields.

    DuckDB rather than pyarrow: this reads 44 columns of a 73.6-million-row file
    and the query is a streaming aggregate, so memory stays flat.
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
# Transcribed from the two stages, with the line ranges they came from, rather
# than imported: importing 00 pulls in `config`, which is gitignored and absent
# from a fresh clone, and this script must be runnable before the pipeline is.
# `tests/test_nfip_v2_provenance_pull.py` re-derives both lists from the source
# files and fails if they drift.

# src/00_nfip_data_load.py:97-160 — 30 in the SELECT list, plus one read only by
# the WHERE clause (numberOfFloorsInInsuredBuilding, the legacy mobile-home proxy).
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

# src/03_nfip_filters_applied.py:319-339 and 356-377 — explore filters 13-26,
# applied by joining the raw parquet back on `id`.
STAGE03_FIELDS: tuple[str, ...] = (
    "agricultureStructureIndicator", "condominiumCoverageTypeCode",
    "construction", "houseOfWorshipIndicator", "nonProfitIndicator",
    "numberOfFloorsInInsuredBuilding", "policyTermIndicator",
    "primaryResidenceIndicator", "regularEmergencyProgramIndicator",
    "smallBusinessIndicatorBuilding", "buildingDescriptionCode",
    "rentalPropertyIndicator", "tenantIndicator", "stateOwnedIndicator",
)


def required_fields() -> list[str]:
    """The de-duplicated union of the two stages' raw-field reads, in order.

    44 names. Stage 00's SELECT list holds 30 entries, not 29, which is why this
    is one more than the count carried in earlier notes.
    """
    out: list[str] = []
    for name in STAGE00_FIELDS + STAGE03_FIELDS:
        if name not in out:
            out.append(name)
    return out


# =============================================================
# MAIN
# =============================================================

def main(argv: Sequence[str] | None = None) -> int:
    """Pull the OpenFEMA v2 extract into staging, hash it, write the provenance."""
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

    stamp = datetime.now(UTC).strftime("%Y%m%d")
    dest = os.path.join(staging, f"FimaNfipPoliciesV2_pulled-{stamp}.parquet")
    sidecar = os.path.join(
        staging, f"FimaNfipPoliciesV2_pulled-{stamp}.provenance.json")

    print(f"\n[3] download -> {dest}")
    if os.path.exists(dest):
        print("    destination already exists; verifying rather than re-fetching")
        transfer: dict[str, Any] = {"skipped": True,
                                    "bytes": os.path.getsize(dest)}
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
        pull_timestamp_utc=started,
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
