# REPORT — decision logging, provenance re-pull, delta measurement

Brief: stage-00 re-pull brief, 2026-08-25.
Worktree: `C:\wt_repull_ed6c502` (detached), anchor `ed6c502f7e705369332819d871f1a2e615aac19c`.
Staging: `C:\nfip_repull_2026-08\`.
Main tree: read-only throughout.

The two absolute paths above are machine-local and belong to the 2026-08-25 run.
The staging directory holds the new extract and the raw evidence (logs, delta
CSVs, ACS receipt) and is **not** part of the repository; if it has since been
cleared, the durable records are `data/provenance.json`, the `.provenance.json`
sidecar copied beside the extract in `data/raw/`, and this report.

Markers used below: `NOT FOUND` (searched, absent), `NOT VERIFIED` (asserted
somewhere but not checked here), `AMBIGUOUS` (two readings, neither settled).

---

## §0 Integrity and baseline

### Anchor

```
$ git rev-parse HEAD                       # worktree, at creation
ed6c502f7e705369332819d871f1a2e615aac19c   # = the brief's anchor
$ git status --porcelain                   # worktree, at creation
(empty)
```

### Main tree, before and after

Unchanged. Verified at session start and again after every write:

```
$ git rev-parse HEAD
ed6c502f7e705369332819d871f1a2e615aac19c
$ git status --porcelain
?? output/tables/diagnostics/crs_2024_vintage/
?? output/tables/diagnostics/crs_mapping/
?? output/tables/diagnostics/h8_mandatory_purchase/
?? output/tables/diagnostics/h9_politics/
?? output/tables/diagnostics/h9c_snapshot_alignment/
?? output/tables/diagnostics/h9c_utah/
?? output/tables/diagnostics/mlp_hotspots/
?? output/tables/diagnostics/nfip_community_status_2024/
?? output/tables/diagnostics/nfip_sfh_denominator_audit/
?? output/tables/diagnostics/nri_eal_equity_audit/
?? output/tables/sq3/diagnostics/
?? output/tables/sq4/
```

Identical to the list in the brief's dispatch snapshot — the same twelve
untracked directories, no tracked file modified. Every `data/raw/` entry keeps
its pre-session mtime; `FimaNfipPoliciesV2.parquet` is still
`4,730,960,782` bytes at `2026-05-19T08:31:27`.

Its sha256 was measured and matches the value the status-quo report attributes
to the manifest, so the "old" side of every comparison below is provably the
frozen file:

```
old file sha256 : 7f7a1b27e722c8448a9628afea3f64297b64b95d4c38da82cf1ccd82c4b8857e
manifest sha256 : 7f7a1b27e722c8448a9628afea3f64297b64b95d4c38da82cf1ccd82c4b8857e   MATCH
```
(`docs/REPORT_data_methods_statusquo.md:326 @ ed6c502`)

### Interpreter

All work ran on the canonical environment, confirmed before anything else:

```
python 3.12.13 | conda-forge | miniforge3\envs\python_course\python.exe
numpy 2.5.0   pandas 3.0.3   pyarrow 24.0.0   duckdb 1.5.4   requests 2.34.2
BLAS matmul: OK
```

### Suite baseline (Task 0)

`pytest -q -p no:cacheprovider -o addopts="" --tb=line`, `PYTHONPATH` at the
main tree so `config` imports:

```
78 failed, 2014 passed, 465 skipped, 3 warnings, 2 errors in 65.05s
```

Per-module failure profile — this, not zero, is the comparison baseline (a
fresh worktree has no gitignored artefacts, so the artefact-comparing tests
cannot pass here):

| module | failed | errors |
|---|---:|---:|
| `tests/test_sq1_regression.py` | 36 | |
| `tests/test_sq2_trim_diagnostic.py` | 14 | |
| `tests/test_figure_input_contracts.py` | 9 | |
| `tests/test_sq2_regression.py` | 8 | |
| `tests/test_sq1_appendix.py` | 4 | |
| `tests/test_figure_generation_ledger.py` | 2 | |
| `tests/test_sq2_hls_grid.py` | | 2 |
| `tests/test_sq2_slopes.py` | 1 | |
| `tests/test_sq2_dii_diagnostic.py` | 1 | |
| `tests/test_figure_registry.py` | 1 | |
| `tests/test_figure_provenance.py` | 1 | |
| `tests/test_09b_upstream_alignment.py` | 1 | |
| **total** | **78** | **2** |

Saved as `C:\nfip_repull_2026-08\profile_task0.txt` (80 lines, one per failing
node id).

Note for the parked register: `docs/sq2_parked_items.md:37` records "41
pre-existing suite failures" and the environment memory records 52. Neither is
this number and neither is wrong — those were measured in the main tree, which
holds the gitignored artefacts a fresh worktree lacks. The 78 here is a
worktree figure and is only ever compared against itself.

---

## §1 Decision entries appended (commit 1)

Both blocks were appended **byte-verbatim**. Verified mechanically before
committing, by diffing the appended tail against the brief's text:

```
$ diff expect_sq2.txt <(tail -27 docs/decisions_sq2.md)   ->  SQ2 BLOCK VERBATIM: IDENTICAL
$ diff expect_sq4.txt <(tail -25 docs/decisions_sq4.md)   ->  SQ4 BLOCK VERBATIM: IDENTICAL
```

The diff is additions-only in all three files — zero deletions, so nothing
above the appended block was touched:

```
$ git diff --numstat
28	0	docs/decisions_sq2.md
26	0	docs/decisions_sq4.md
13	0	docs/sq2_parked_items.md
```

`D-G` is the correct next label: `docs/decisions_sq2.md` already carries
`D-A`…`D-F` (headings at lines 819, 879, 944 @ `ed6c502`).

### Parked items 27–28

Closed by appending, not editing. The file's own protocol
(`docs/sq2_parked_items.md:8-10`) says a done item gets a **new row**
referencing the original by date and opening words, and the original stays
where it is; the file's own precedent is an appended section (the
"Seed verification, 2026-08-21" block). So a `## Closures, 2026-08-25` section
was appended with two rows in the same four-field format. Lines 27 and 28 are
byte-identical to the anchor — confirmed by the zero-deletion diff above.

### Commit 1

```
commit e862944344f61b0b346c3729869a6f60f46bf125
Author: Leandra Appenzeller <leandra@appenzellers.ch>
Date:   Tue Aug 25 11:35:48 2026 +0200

    docs: log D-G (re-pull, 2025 window) and the 2022 targeted extension; close parked items 27-28

 docs/decisions_sq2.md    | 28 ++++++++++++++++++++++++++++
 docs/decisions_sq4.md    | 26 ++++++++++++++++++++++++++
 docs/sq2_parked_items.md | 13 +++++++++++++
 3 files changed, 67 insertions(+)
```

---

## §2 Pull route and metadata (the REPORT-FIRST checkpoint)

**Outcome: none of the three stop conditions fired. Proceeded under the
pre-approval.**

### 2.1 How the existing extract was obtained — `NOT FOUND`

`grep -rn -iE "openfema|FimaNfipPolicies|api\.fema\.gov|hazards\.fema\.gov" src/ scripts/ docs/ README.md`
returns no download command, no data-page URL and no dated note for the
parquet. The only trace of its acquisition anywhere in the repository is a
free-text label:

```python
# src/00_nfip_data_load.py:70 @ ed6c502
produced_by="(downloaded from OpenFEMA - FimaNfipPoliciesV2)",
```

No URL, no method, no date. `src/15_nfip_long_run_policy_count.py:230` names
the *API* base but that endpoint is used for cross-check counts, not for the
bulk file. This is exactly the gap D-G item 1 exists to close, and it is why
`data/provenance.json` did not exist before today.

### 2.2 What OpenFEMA offers for v2 today

The metadata endpoint is **v1** even for a v2 dataset (`/api/open/v2/DataSets`
is a 404 — the feasibility check's finding, unchanged). Queried
`https://www.fema.gov/api/open/v1/DataSets?$filter=name eq 'FimaNfipPolicies'`,
HTTP 200, one v2 record. Verbatim:

| field | value |
|---|---|
| `name` | `FimaNfipPolicies` |
| `title` | `FIMA NFIP Redacted Policies` |
| `version` | `2` |
| `lastDataSetRefresh` | `2026-06-01T23:31:01.731Z` |
| `lastRefresh` | `2026-07-27T22:39:30.327Z` |
| `recordCount` | `73601802` |
| `depDate` | `2026-10-15T00:00:00.000Z` |
| `webService` | `https://www.fema.gov/api/open/v2/FimaNfipPolicies` |
| `identifier` | `openfema-74` |
| `hash` | `9f57e4c70b68b31e84c4a1e9ad91fc6fff3527a4` |
| `issued` | `2019-06-01T00:00:00.000Z` |
| `modified` | `2025-12-05T00:00:00.000Z` |
| `publisher` | `FEMA/Resilience/Federal Insurance Directorate` |

`depApiMessage`, verbatim:

> This dataset has been deprecated and will no longer be available by the date
> specified. It is recommended that the new endpoint be used. See the OpenFEMA
> documentation for additional information. NOTE: This dataset will not continue
> to be updated during the deprecation period. Data is frozen as of 06/01/2026.

`depWebMessage` additionally names the successor page and warns that the FIMA
prefix was dropped in v3; `metadata.DeprecationInformation.depNewUrl` is
`https://www.fema.gov/openfema-data-page/nfip-redacted-policies-v3`.

**Data pages: 403, as before.** Both
`https://www.fema.gov/openfema-data-page/fima-nfip-redacted-policies-v2` and
`https://www.fema.gov/about/openfema/api` returned HTTP 403 to every client
tried. This reproduces the 2026-08-21 finding rather than contradicting it.

### 2.3 A full-file parquet download exists — this is the route

The metadata carries a `distribution` block that the earlier feasibility work
did not reach (it was blocked at the 403 data page):

```json
"distribution": [
 {"format": "csv",     "accessURL": ".../openfema/v2/FimaNfipPoliciesV2.csv",     "datasetSize": "x-large (> 10GB)"},
 {"format": "parquet", "accessURL": ".../openfema/v2/FimaNfipPoliciesV2.parquet", "datasetSize": "large (500MB - 10GB)"}
]
```

Measured, not taken on trust:

| property | value |
|---|---|
| URL | `https://www.fema.gov/about/reports-and-data/openfema/v2/FimaNfipPoliciesV2.parquet` |
| size | **4,886,972,727 bytes = 4.887 GB** (`Content-Range: bytes 0-1023/4886972727`) |
| format | parquet — first four bytes are `PAR1` |
| ranges | honoured (HTTP 206), so the download is resumable |

4.887 GB is inside the author's 8 GB pre-approval, and the format is parquet,
so neither report-first trigger applies. **The API-paging route was therefore
not needed and was not used** — it would have been ~7,361 requests at
`$top=10000` against an endpoint documented to shed load with HTTP 503.

**One measured fact worth keeping.** The bulk-download path is behind a WAF
that discriminates by user-agent:

| user-agent | result |
|---|---|
| `Mozilla/5.0 (research; ETH Zurich masters thesis, …)` — the string `15_` uses | **403** |
| `Mozilla/5.0 (Windows NT 10.0; …) Chrome/140.0.0.0 …` | **403** |
| `curl/8.5.0` | **206 / 200** |

Both `HEAD` and `GET` are 403 for the Mozilla strings; the JSON API tolerates
all three. This is almost certainly why the earlier session concluded the data
pages were unreachable "to every client" — every client it tried was a browser
string. The pull script pins `curl/8.5.0` and documents why, so a future 403 is
diagnosable in one look.

### 2.4 Field inventory — all present, zero renames

`DataSetFields` for `openFemaDataSet eq 'FimaNfipPolicies' and datasetVersion eq 2`
returns **81** field names. The existing parquet
(`pyarrow.parquet.read_schema`) has **81** columns.

```
in OLD parquet but NOT in the API list : (none)
in API list but NOT in the OLD parquet : (none)
```

The sets are identical. No field is missing, renamed or added — in particular
none of the v3 `censusTract` → `censusGeoid` breakage reaches v2.

**Correction to the brief's field count: it is 44, not 43.** Stage 00's
`SELECT` list holds **30** column names, not 29 (mechanically extracted from
`src/00_nfip_data_load.py:97-140`), plus `numberOfFloorsInInsuredBuilding`
which only the `WHERE` clause reads (`:151`), plus the 14 columns stage 03
reads straight off the raw file in its two `id` joins
(`src/03_nfip_filters_applied.py:319-339` and `:356-377`), of which
`numberOfFloorsInInsuredBuilding` is a repeat. 30 + 1 + 13 = **44**. All 44 are
present in both the API list and the downloaded file; verifying 44 rather than
43 is strictly stricter, so nothing was weakened by the discrepancy.
`tests/test_nfip_v2_provenance_pull.py::TestRequiredFields::test_field_lists_match_the_stages`
re-derives both lists from the stage sources so the count cannot drift again.

### 2.5 Gate

| stop condition | status |
|---|---|
| (a) only route is CSV larger than 8 GB | **No** — parquet, 4.887 GB |
| (b) any required field absent | **No** — 44/44 present |
| (c) v2 answers 503/404 on the count query | **No** — HTTP 200 in 0.2 s and 0.6 s |

---

## §3 The NFIP re-pull (commit 2)

`scripts/nfip_v2_provenance_pull.py`, run once:

```
pull started (UTC) : 2026-08-25T09:44:22+00:00
filter             : None  (None = the full dataset)
client             : requests 2.34.2, python 3.12.13, UA 'curl/8.5.0'
```

### Transfer

| | |
|---|---|
| bytes | 4,886,972,727 (= declared exactly) |
| elapsed | 372.6 s |
| rate | 13.12 MB/s |
| resumed from | 0 (single clean pass) |
| staged as | `FimaNfipPoliciesV2_pulled-20260825.parquet` |

### File facts

| | |
|---|---|
| **sha256** | **`99926636a25c017946aab4d4dec27788cd06139b67ebd06577ef0e12e9ff18f4`** |
| row_count | **73,601,802** |
| columns | 81 |
| schema_hash | `cb79f445df4c64a0f2f6ec6425f8582cb2d3e6e4eeada3e2ba3529625dd06479` |

Date ranges over the whole file:

| field | min | max | non-null |
|---|---|---|---|
| `policyEffectiveDate` | 2009-01-01 | 2027-07-17 | 73,601,802 |
| `policyTerminationDate` | 0001-01-01 | 2029-06-06 | 73,601,802 |
| `cancellationDateOfFloodPolicy` | 2003-10-20 | 2027-07-17 | 3,118,594 |

`policyEffectiveDate` starting exactly at 2009-01-01 matches OpenFEMA's declared
temporal coverage. Two oddities are recorded rather than cleaned, because
neither is caused by this pull and both are present in the old extract too:
`policyTerminationDate` has a `0001-01-01` floor (a sentinel), and both date
fields run past the pull date into 2027 (forward-dated terms). Neither reaches
the analysis: every snapshot query bounds both ends.

Per-column null counts for all 44 required fields are in the sidecar
(`details.null_counts_required_fields`); 23 of the 44 have no nulls at all.
Sample: `censusTract` 309,952; `countyCode` 216,423; `crsClassCode` 32,575,001
(non-participating communities — expected, see D-M1); `buildingDescriptionCode`
13,067,927; `policyCost` 0; `mandatoryPurchaseFlag` 0.

### Verification

| check | result |
|---|---|
| row count vs API `recordCount` at pull start | 73,601,802 vs 73,601,802 — **exact, +0** |
| row count vs API `$inlinecount` after the pull | 73,601,802 vs 73,601,800 — **+2** |
| all 44 stage-00/03 fields present | **44/44** |
| schema vs previous extract | **IDENTICAL** — no column added, removed or retyped |
| casts applied | **none** — the publisher's parquet is stored byte-for-byte as served |

The `+2` is reported as measured and not explained away. It is the API's own
count moving by two rows between the start and end of a 6-minute window on a
dataset FEMA describes as *frozen as of 06/01/2026*. The bulk file agrees
exactly with the count declared in the dataset metadata, and §5's monthly table
shows it agreeing with the API to 100.00% in every month, so the discrepancy is
in the API's `$inlinecount`, not in the file. `NOT VERIFIED`: which two rows,
and why a frozen dataset's count moves at all.

Because the route is a direct bulk parquet, there was no conversion and
therefore no cast table to get wrong. `compare_schemas()` still ran — "no
conversion" is a claim that has to be checked — and reports `identical: true`.

### Provenance records written

* `C:\nfip_repull_2026-08\FimaNfipPoliciesV2_pulled-20260825.provenance.json`
  — the durable record, 10,159 bytes. Carries the seven required keys plus a
  `details` block with the publisher metadata verbatim, the client, the
  transfer, the full 81-column schema, the 44 null counts, the date ranges and
  the schema comparison.
* `<worktree>/data/provenance.json` — same entry, in the same schema, merged
  into a path-keyed document. Gitignored, so it is **not** in any commit; the
  author copies it across (§6).

`core_io` declares no schema for `PROVENANCE_FILE` — it only describes what it
would say if the file were absent (`src/core_io.py:437-459`), and
`provenance_block()` embeds whatever it finds verbatim. So the schema was
defined here, to D-G item 1's five fields plus `row_count` and `schema_hash`,
and is specified in the script's docstring and enforced by
`validate_provenance_document()` before any write:

```
pull_timestamp_utc  last_data_set_refresh  sha256  endpoint  filter
row_count  schema_hash   (+ a free-form `details` block)
```

`filter` is `null`, which means *the full dataset* — deliberately distinct from
"not recorded", and the validator rejects a non-string non-null value with that
sentence in the error.

### Tests

`tests/test_nfip_v2_provenance_pull.py` — **61 passed**, no network, all
fixtures in-process. Covers the metadata parser (including the
two-versions-returned case that would silently take the wrong record), the
provenance schema (every required key dropped in turn, digest length, row-count
type, `filter` nullability, JSON round-trip), the merge (unrelated entries
survive; an entry is replaced wholesale, never deep-merged), the schema-cast
table (type change, rename, addition, ordering), the schema hash (reorder is
not a change, retype is), and a drift guard that re-derives the 44 field names
from `src/00_*.py` and `src/03_*.py`.

### Commit 2

```
commit c01dfa457c597996021fb2ad80e8cbe924b4e2d9
Author: Leandra Appenzeller <leandra@appenzellers.ch>
Date:   Tue Aug 25 11:53:48 2026 +0200

    scripts: nfip_v2_provenance_pull — dated, hashed OpenFEMA v2 re-pull with provenance sidecar

 scripts/nfip_v2_provenance_pull.py    | 806 ++++++++++++++++++++++++++++++++++
 tests/test_nfip_v2_provenance_pull.py | 472 ++++++++++++++++++++
 2 files changed, 1278 insertions(+)
```

Suite before commit 2: `78 failed, 2075 passed, 465 skipped, 2 errors`.
Failure profile **identical** to Task 0 (`diff` of the two node-id lists is
empty); passes rose 2014 → 2075, which is exactly the 61 new tests. No data
file is in the commit.

---

## §4 The other re-pulls (commit 3)

`scripts/raw_inputs_provenance_fetch.py`. Every file was fetched into
`C:\nfip_repull_2026-08\acs_staging\` and compared against the frozen copy in
the main tree. **Nothing in `data/raw/` was written, moved or replaced.**

### 4.1 ACS raw tables — all 20 reproduce exactly, 120/120 checks

The stages' own definitions were imported rather than re-implemented
(`TABLE_DEFINITIONS`, `ACS_VINTAGE`, `ALL_STATES`, `fetch_state_table`,
`convert_numeric_columns`, `handle_sentinels` from `src/04_acs_data_load.py`;
`RACE_TABLE`, `POP_TABLE` from `src/04b_acs_race_load.py`). Neither stage was
run. 20 files = (8 tables from 04 + 2 from 04b) × 2 analysis years, 51 states
each, 1,020 Census API calls. The API key was read from `config` and appears in
no log, manifest, report or commit.

The same six checks the 2022 extension audit used, so the receipts read side by
side (`acs_raw_2023_repull_reproducibility.csv`, 48/48):

| table | 2023 | 2024 |
|---|---|---|
| B19013 median HH income | IDENTICAL 6/6 | IDENTICAL 6/6 |
| B19001 income distribution | IDENTICAL 6/6 | IDENTICAL 6/6 |
| B25003 tenure | IDENTICAL 6/6 | IDENTICAL 6/6 |
| B17001 poverty | IDENTICAL 6/6 | IDENTICAL 6/6 |
| B25091 mortgage status | IDENTICAL 6/6 | IDENTICAL 6/6 |
| B25119 median HH income by tenure | IDENTICAL 6/6 | IDENTICAL 6/6 |
| B25032 units in structure | IDENTICAL 6/6 | IDENTICAL 6/6 |
| B25118 owner-occupied income brackets | IDENTICAL 6/6 | IDENTICAL 6/6 |
| B03002 race/ethnicity | IDENTICAL 6/6 | IDENTICAL 6/6 |
| B01001 population | IDENTICAL 6/6 | IDENTICAL 6/6 |

**120/120 checks pass.** Row counts, `fips11` key sets, per-column
order-independent value digests and numeric aggregates at 1e-9 all agree, on
every table, in both years. Receipt at
`C:\nfip_repull_2026-08\acs_staging\acs_raw_repull_reproducibility.csv`.

**One judgment call, made explicitly.** The first pass reported 116/120, with
four files (`B19013` and `B25119`, both years) failing *only* the column-types
check. Every failing column was an annotation or flag column — e.g.
`median_hh_income_ea`, `median_hh_income_moe_flag` — and the difference was
`object` (frozen) vs `str` (fresh). That is the **pandas 3.0 string-dtype
change**, not a Census revision: the frozen parquets were written under pandas
2.x and read back under 3.0.3. Every value-level check passed on all four.

So `object`, `string` and `str` are normalised to one label **for the type
check only**, the normalisation is printed in the receipt's note column rather
than hidden, and the value digest is deliberately left un-normalised so a text
column whose *content* changed still fails — on the digest, where it belongs.
`tests/test_raw_inputs_provenance_fetch.py` pins all three properties
(`test_object_and_str_are_treated_as_the_same_type`,
`test_a_real_type_change_still_fails`,
`test_the_value_digest_is_not_normalised`).

Both passes are kept: `task4_run.log` (116/120, pre-normalisation) and
`task4_final.log` (120/120). No file was re-fetched to get the second number —
`--compare-only` re-ran the checks over the same staged bytes.

**Byte sizes differ, values do not.** The re-pulled parquets are not
byte-identical to the frozen ones (e.g. `acs_B19013_2024.parquet`: 2,390,250 vs
2,514,797 bytes) because pandas 3.0 encodes text columns differently. This is
exactly why the brief asked for a value comparison rather than a hash
comparison, and why the answer is "identical" despite different file hashes.

**No ACS file differs on values, so nothing is recommended for replacement and
ACS stages 04–06 do not need re-running.**

### 4.2 Relationship files — both match the manifest exactly

| file | fetched sha256 | vs manifest | vs local file |
|---|---|---|---|
| `tab20_tract20_tract10_natl.txt` | `3c2ea8e13bf359349cc6ee042980e539d0a8032328ce8c5ae10679b9000e3d17` | **MATCH** | **MATCH** |
| `acs22_cousub22_tract22_st09.txt` | `e3ed94f81229c0dd6bf5afb75922d60cc76020dce8becd4830db43ae9ff52591` | **MATCH** | **MATCH** |

Downloaded from the URLs `src/07_acs_nfip_match.py:353-355` and `:363-364`
document. Byte-identical to both the manifest values in
`docs/REPORT_data_methods_statusquo.md` §1.1 and the files on disk. Retrieval
date recorded; nothing replaced (there is nothing to replace).

### 4.3 NRI — upstream unreachable, local file verified

`hazards.fema.gov` refused every request:

```
https://hazards.fema.gov/nri/data-resources   -> URLError
https://hazards.fema.gov/nri/                 -> URLError
NRI_Table_CensusTracts.zip                    -> URLError [WinError 10054]
                                                 connection closed by remote host
```

This is **not a new problem**: `src/08_NRI.py:66` and `:363` already record
that the file is a *manual* download because "hazards.fema.gov is not reachable
from this environment". The brief's instruction — query the download page for
the current version string, and re-download if it is still `v1.20.0` — cannot
be carried out, because the page that carries the version string is one of the
unreachable ones.

What *could* be established was established. The local frozen file was hashed:

```
local NRI csv sha256 : b9ba20ec2aaa9586d1d214e202d276c4320d237feb8311c02fed26581111e65d
manifest sha256      : b9ba20ec2aaa9586d1d214e202d276c4320d237feb8311c02fed26581111e65d   MATCH
size                 : 634,219,534 bytes
```

So the input the frozen results were built on **is** the edition the manifests
name. Recorded with verdict `UPSTREAM_UNREACHABLE_LOCAL_VERIFIED`. Whether FEMA
still publishes v1.20.0, and whether a newer edition exists, is
**`NOT VERIFIED`** — it needs a machine that can reach `hazards.fema.gov`.

Also noted for the register, unchanged from the status-quo report's
inconsistency #7: the version string `NRI v1.20.0` lives in
`src/sq3_equity_core.py:133`, not in `src/08_NRI.py`, which is the stage that
actually reads the file.

### 4.4 The registry

* `docs/raw_inputs_provenance.md` — tracked, 23 rows: file, URL, version,
  retrieval date UTC, sha256, size, and identical-to-previous yes/no, plus a
  notes block. This is the human-readable answer to `Access date: NOT FOUND`.
* `<worktree>/data/provenance.json` — **24 entries** (the 23 above plus the
  NFIP extract from §3), all in the one schema, all validated before writing.
  Gitignored; the author copies it across (§6).

### Commit 3

```
commit b2c2d0fd11206b625c88a34ff9dbc0cb09219125
Author: Leandra Appenzeller <leandra@appenzellers.ch>
Date:   Tue Aug 25 12:19:23 2026 +0200

    provenance: dated re-pulls of ACS tables, relationship files and NRI; docs/raw_inputs_provenance.md

 docs/raw_inputs_provenance.md             |  44 ++
 scripts/raw_inputs_provenance_fetch.py    | 719 ++++++++++++++++++++++++++++++
 tests/test_raw_inputs_provenance_fetch.py | 241 ++++++++++
 3 files changed, 1004 insertions(+)
```

Suite after commit 3: `78 failed, 2099 passed, 465 skipped, 2 errors in 68.57s`.
Failure profile **identical** to Task 0 (empty `diff` of node-id lists). Passes
2014 → 2099 = +61 (commit 2) +24 (commit 3), exactly the new tests. No data
file is in the commit.

---

## §5 Delta, old extract vs re-pull

Read-only DuckDB over both files. Nothing written into either tree; results at
`C:\nfip_repull_2026-08\delta_old_vs_new.csv` (99 rows) with the supporting
JSON beside it.

### 5.1 Shape

| | old | new | delta |
|---|---:|---:|---:|
| rows | 71,194,889 | 73,601,802 | **+2,406,913** |
| columns | 81 | 81 | 0 |
| columns only on one side | 0 | 0 | — |
| columns whose dtype differs | 0 | 0 | — |

The old row count matches the figure asserted in `src/00_nfip_data_load.py:4`,
which the status-quo report had to mark `NOT VERIFIED (no artefact)`. It is now
verified.

### 5.2 `id` is NOT stable across releases — this closes the brief's checks 4–6 route

**This is the finding that changes the plan.**

| | count |
|---|---:|
| distinct `id`, old | 71,194,889 (= row count) |
| distinct `id`, new | 73,601,802 (= row count) |
| ids present in **both** | **0** |

Zero overlap. FEMA regenerates the redacted row identifier on every
publication. `id` is a per-row UUID with no documented stability guarantee, and
it turns out not to have one in fact either. The brief specifies checks 4, 5
and 6 as an old-to-new match "on `id`"; that route is closed, and reporting
counts from it would have produced numbers that look precise and mean nothing.

The quantity the chapter needs does not actually require a record match, so it
was obtained another way (§5.4). Check 6 as literally specified — records
present on one side only, by effective year — genuinely does require a stable
key and is reported as `NOT MEASURABLE` rather than approximated.

### 5.3 Monthly policy terms, and the censoring

Terms by `policyEffectiveDate` month, old vs new vs the live v2 API
(`$inlinecount=allpages&$top=1`, the feasibility check's query). Full table in
the CSV; the part that matters:

| month | old | new | v2 API | old/new | **new/API** |
|---|---:|---:|---:|---:|---:|
| 2023-12 | 242,072 | 242,079 | 242,079 | 100.00% | **100.00%** |
| 2024-12 | 250,667 | 250,778 | 250,778 | 99.96% | **100.00%** |
| 2025-07 | 396,468 | 397,256 | 397,256 | 99.80% | **100.00%** |
| 2025-08 | 337,440 | 355,463 | 355,463 | 94.93% | **100.00%** |
| 2025-09 | 174,467 | 348,323 | 348,323 | 50.09% | **100.00%** |
| 2025-10 | 25,281 | 324,277 | 324,277 | 7.80% | **100.00%** |
| 2025-11 | 230 | 248,979 | 248,979 | 0.09% | **100.00%** |
| 2025-12 | 4 | 229,494 | 229,494 | 0.00% | **100.00%** |
| 2026-05 | 0 | 285,079 | 285,079 | 0.00% | **100.00%** |

Two things at once:

1. **The new file matches the live v2 API at 100.00% in every single month
   queried (2022-01 … 2026-08).** That is the strongest available check that
   the bulk parquet and the API are the same data.
2. **The old extract's censoring reproduces the feasibility check exactly** —
   ≥99.8% through 2025-07, then 94.93 / 50.09 / 7.80 / 0.09 / 0.00. Those five
   figures are identical to `docs/sq2_snapshot_2025_feasibility.md`, measured
   here from a different direction.

The API was queried through 2026-08 only; the new file's 19 rows effective
after that (2026-09 … 2027-07, forward-dated terms) have no API comparator and
are marked as such in the CSV.

### 5.4 In-force stock, and the late-cancellation figure

The in-force rule was **not re-implemented**. It is fetched from
`src/07_acs_nfip_match.in_force_predicate()`, whose body is at
**`src/07_acs_nfip_match.py:641-653`**, and resolves under the committed config
(`IN_FORCE_MODE="snapshot"`, `EXCLUDE_CANCELLED_AT_SNAPSHOT=True`) to, verbatim:

```sql
policyEffectiveDate  <= DATE '<d>'
      AND policyTerminationDate  > DATE '<d>'
      AND (cancellationDateOfFloodPolicy IS NULL
           OR cancellationDateOfFloodPolicy > DATE '<d>')
```

Applied together with stage 00's structural pre-filter only
(`src/00_nfip_data_load.py:146-152`):

```sql
occupancyType IN (1, 11)
AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = 5)
```

Stage 00's *analysis-window* filter is deliberately not applied: it is bound to
`config.YEARS` and would hide exactly the years this delta is about.

| snapshot | in-force old | in-force new | Δ | tracts old | tracts new | Δ |
|---|---:|---:|---:|---:|---:|---:|
| 2022-12-31 | 3,103,753 | 3,103,598 | **−155** | 74,639 | 74,615 | −24 |
| 2023-12-31 | 3,012,390 | 3,012,131 | **−259** | 73,465 | 73,431 | −34 |
| 2024-12-31 | 2,968,196 | 2,967,197 | **−999** | 70,281 | 70,243 | −38 |
| 2025-12-31 | 2,092,118 | 2,851,728 | **+759,610** | 61,434 | 65,460 | +4,026 |

The 2025 row is not a revision — it is the censoring being repaired. The old
extract simply did not hold the fourth quarter of 2025, and 23.3% of a
31-December snapshot comes from terms effective in Oct–Dec of that year.

**Decomposition — where the movement comes from, without needing a record key.**
At snapshot `d`, under the pre-filter, split the population:

* `A(d)` = records whose **term covers** `d` (effective ≤ d, termination > d)
* `B(d)` = of those, cancelled on or before `d`
* in-force(d) = A − B, which is the canonical predicate

Then Δin-force = ΔA − ΔB exactly, and ΔB **is** the late-cancellation count:

| snapshot | A old | A new | ΔA | B old | B new | **ΔB = late cancellations** | Δin-force |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2022-12-31 | 3,202,208 | 3,202,176 | −32 | 98,455 | 98,578 | **+123** | −155 ✓ |
| 2023-12-31 | 3,074,254 | 3,074,167 | −87 | 61,864 | 62,036 | **+172** | −259 ✓ |
| 2024-12-31 | 3,025,695 | 3,025,860 | +165 | 57,499 | 58,663 | **+1,164** | −999 ✓ |
| 2025-12-31 | 2,117,044 | 2,906,517 | +789,473 | 24,926 | 54,789 | **+29,863** | +759,610 ✓ |

The identity closes exactly at every date (−32 − 123 = −155; −87 − 172 = −259;
+165 − 1,164 = −999; +789,473 − 29,863 = +759,610).

**The numbers the chapter cites:**

> Late-arriving cancellations moved the **2024** year-end stock by **−999
> policies** (−0.034%) across **38** fewer tracts; **1,164** cancellations
> effective on or before 2024-12-31 were unknown to the old extract. For
> **2023** the movement is **−259** policies (−0.009%) across 34 fewer tracts,
> from **172** newly-known cancellations.

Note this is 1,164 / 58,663 = **1.98%** of the cancellations in force-scope at
2024-12-31, not the 1.65% quoted in D-G item 2 from the feasibility check.
Both can be right — they are shares of different denominators — but the
appended decision text carries 1.65%, so the chapter should cite 1.98% with
this measurement as its source, or the two denominators should be reconciled
before the figure is used. Flagged, not silently corrected: D-G is
append-only and was appended verbatim as instructed.

**Secondary route: a surrogate key.** Because `id` is unusable, a composite
key was tried — `censusTract, policyEffectiveDate, policyTerminationDate,
policyCost, totalBuildingInsuranceCoverage, totalContentsInsuranceCoverage,
occupancyType, buildingDeductibleCode, contentsDeductibleCode, ratedFloodZone,
originalConstructionDate` — deliberately excluding anything a late correction
would touch. It is 99.5–99.6% unique:

| snapshot | cohort rows (old) | distinct keys | uniqueness | matched 1:1 old↔new | newly cancelled |
|---|---:|---:|---:|---:|---:|
| 2023-12-31 | 3,074,254 | 3,059,127 | 99.51% | 2,467,412 | **117** |
| 2024-12-31 | 3,025,695 | 3,013,139 | 99.59% | 2,400,546 | **740** |

These record-level counts (117, 740) are **lower bounds**: they cover only the
~80% of the cohort where the key is unique on both sides. The aggregate figures
(172, 1,164) are the complete ones and are what should be cited. That the two
routes agree in magnitude and direction is the point of running both.

### 5.5 Check 6 — not measurable

Records present in old but absent in new and vice versa, by effective year,
requires a stable record key. `id` has zero overlap and the surrogate key is
only 99.5% unique, which is not good enough to call a non-match an absence.
Reported as `NOT MEASURABLE` in the CSV with the reason.

---

## §6 Hand-over checklist for the author

Everything below is filled in with the actual names and hashes.

```bat
:: 1. keep the old extract for the delta and for pre-re-pull artefacts
ren data\raw\FimaNfipPoliciesV2.parquet FimaNfipPoliciesV2_asof-2025-09_pulled-unknown.parquet
::    its sha256 is 7f7a1b27e722c8448a9628afea3f64297b64b95d4c38da82cf1ccd82c4b8857e
::    (4,730,960,782 bytes) — verified in this session against the manifest value

:: 2. bring in the new extract and its provenance
copy C:\nfip_repull_2026-08\FimaNfipPoliciesV2_pulled-20260825.parquet data\raw\FimaNfipPoliciesV2.parquet
copy C:\nfip_repull_2026-08\FimaNfipPoliciesV2_pulled-20260825.provenance.json data\raw\
copy C:\wt_repull_ed6c502\data\provenance.json data\provenance.json

:: 3. verify the hash before anything runs
certutil -hashfile data\raw\FimaNfipPoliciesV2.parquet SHA256
::    MUST equal  99926636a25c017946aab4d4dec27788cd06139b67ebd06577ef0e12e9ff18f4
::    size        4,886,972,727 bytes
::    rows        73,601,802

:: 4. pull the agent's commits, then confirm a clean tree
git fetch && git merge --ff-only origin/sq-analysis
git status --porcelain
```

Note on step 4: the commits live in the **detached worktree**
`C:\wt_repull_ed6c502` and were **not pushed** — the brief did not authorise a
push, and `sq-analysis` is the working branch. They sit on top of the anchor in
a straight line, so from the main tree (on `sq-analysis`, clean of tracked
modifications):

```bat
git -C C:\wt_repull_ed6c502 rev-parse HEAD     :: read the tip
git merge --ff-only <that hash>                 :: fast-forward, brings all of them
```

The tip is read rather than quoted because the last commit is **this report**,
whose hash cannot be printed inside itself. The three that precede it, oldest
first:

```
e862944  docs: log D-G (re-pull, 2025 window) and the 2022 targeted extension; close parked items 27-28
c01dfa4  scripts: nfip_v2_provenance_pull — dated, hashed OpenFEMA v2 re-pull with provenance sidecar
b2c2d0f  provenance: dated re-pulls of ACS tables, relationship files and NRI; docs/raw_inputs_provenance.md
```

A fourth commit adds `docs/REPORT_repull.md` — this file. The brief specified it
as untracked at the worktree root; the author asked on 2026-08-25 for it to live
in `docs/` instead, beside `docs/REPORT_data_methods_statusquo.md`, so that it
survives `git worktree remove`. That is the only respect in which the delivered
artefacts differ from the brief's specification.

When the worktree is no longer needed:
`git worktree remove C:\wt_repull_ed6c502` (from the main tree).

ACS stages 04–06 do **not** need re-running: §4 finds no ACS file changed in
any value-level check (120/120).

Expected order for the full run — the staleness guard will demand it, because
the raw file is now newer than every artefact:

```
00_nfip_data_load  →  03_nfip_filters_applied  →  07_acs_nfip_match
→ 09 / 09b / 09c / 09d / 09e
→ 10_SQ2_indicators / 10_SQ2_threshold / 10b / 10d / 10e
→ 11_SQ3_equity (+11b, 11c, 11d, 11e; --allow-dirty expected here)
→ 13_figures
```

---

## §7 Open items

1. **`id` is not a stable key across OpenFEMA releases** (0 of 71,194,889
   overlap). Anything in the design that assumes record identity across
   extracts is unsupported. Nothing in the current pipeline does — stage 03
   joins `id` *within* one file — but the assumption should be written down
   before someone reaches for it. Candidate parked item.
2. **The 1.65% vs 1.98% late-cancellation share** (§5.4). D-G item 2 carries
   1.65% from the feasibility check; the measurement here gives 1.98% of
   cancellations in force-scope at 2024-12-31. Different denominators, both
   defensible; needs one sentence from the author about which the chapter uses.
3. **The `+2` `$inlinecount` drift** on a dataset FEMA calls frozen (§3).
   Harmless for this pull — the file matches the declared `recordCount` exactly
   and the API month-by-month at 100.00% — but unexplained.
4. **v2 dies 2026-10-15.** The extract is now pulled and hashed, so the
   deprecation no longer threatens reproducibility of *this* design. A v3
   migration is still needed for any future pull, and v3 drops `censusTract`
   for `censusGeoid` (tract = `LEFT(censusGeoid, 11)`).
5. **Check 6 not delivered** — records present on one side only, by effective
   year. Blocked by item 1, not by effort.
6. The suite's 78 worktree failures are the pre-existing profile, unchanged by
   all three commits. They are a worktree artefact, not a regression, and are
   not this brief's business — but the re-freeze that follows the full run will
   need them re-measured in the main tree.
7. **NRI upstream is unconfirmed** (§4.3). What we hold is verified against the
   manifest, but whether FEMA still publishes v1.20.0 needs a machine that can
   reach `hazards.fema.gov`. Candidate parked item, together with inconsistency
   #7 (the version string lives in `sq3_equity_core.py`, not in `08_NRI.py`).
8. **Check 3 of the brief is delivered for four snapshot dates, but the 2022 and
   2025 rows are informational only.** `config.YEARS = [2023, 2024]`, so the
   2022-12-31 and 2025-12-31 figures in §5.4 come from the same predicate
   evaluated outside the configured window. They are correct as measurements of
   the raw file and are exactly what the [2022, 2023] and [2024, 2025] passes
   will need — but they are not a pipeline output and should not be quoted as
   one until those passes run.

---

## §8 Final checklist

| item | status |
|---|---|
| Both decision blocks appended verbatim; parked items 27–28 closed by appended lines | **done** — diff-verified byte-identical, zero deletions (§1) |
| Nothing in the main tree modified | **done** — HEAD, `git status --porcelain` and every `data/raw/` mtime unchanged (§0) |
| New extract in staging with `.provenance.json` sidecar; sha256 in the report | **done** — `99926636…18f4` (§3) |
| 43 stage-00/03 fields verified present; schema diff reported | **done, as 44** — the count is 44, not 43; all present, schema identical (§2.4, §3) |
| ACS/relationship/NRI comparisons reported per file; nothing replaced on a difference | **done** — 120/120 ACS, 2/2 rel exact, NRI upstream unreachable; nothing replaced (§4) |
| Delta table delivered; late-cancellation counts for 2023 and 2024 stated | **done** — 172 (2023) and 1,164 (2024) newly-known cancellations; stock moved −259 and −999 (§5.4) |
| Three commits, each with hash and `git show --stat`; suite profile unchanged | **done** — `e862944`, `c01dfa4`, `b2c2d0f`; profile identical at every run |

Two items were delivered by a different route than the brief specified, both
flagged where they occur: the field count is 44 rather than 43 (§2.4), and
checks 4–6 could not use an `id` join because `id` is regenerated between
releases (§5.2). Check 6 is the only deliverable not produced, and the reason
is stated rather than worked around.
