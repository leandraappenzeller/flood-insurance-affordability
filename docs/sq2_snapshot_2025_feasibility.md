# SQ2 feasibility: NFIP snapshot 31 December 2025 with ACS 2024 — read-only diagnostic

Anchor commit `f0d04cb948cd517966d58a57a43329b24481679d` (= HEAD at run time), branch
`sq-analysis`. Interpreter: conda env `python_course`, Python 3.12.13. Run 2026-08-21.

Read-only with respect to the pipeline. Nothing under `src/`, `data/` or the rest of
`output/` was written. `data/raw/scratch_2025/` was **not created**: no bulk download was
required, so the 2 GB approval threshold was never approached.

Every value below is in
`output/tables/diagnostics/snapshot_2025_feasibility/snapshot_2025_feasibility_counts.csv`
(227 rows: check, period, measure, value, source, vintage) with `manifest.json` beside it.

Facts only. No recommendation is given and no rating-regime effect is interpreted.

---

## Phase 0 — the predicate and the extract

The in-force rule is defined once, in `src/07_acs_nfip_match.py`, and is quoted here
verbatim from lines 601–653:

```python
def in_force_snapshot_date(year: int) -> str:          # line 601
    return f"{year}-{IN_FORCE_SNAPSHOT_MONTH_DAY}"

def in_force_predicate(year: int, alias: str = "") -> str:   # line 608
    p = f"{alias}." if alias else ""
    if IN_FORCE_MODE == "window":
        return (f"{p}policyEffectiveDate  <= '{year}-12-31'\n"
                f"      AND {p}policyTerminationDate >= '{year}-01-01'")
    d = in_force_snapshot_date(year)
    predicate = (f"{p}policyEffectiveDate  <= DATE '{d}'\n"
                 f"      AND {p}policyTerminationDate  > DATE '{d}'")
    if EXCLUDE_CANCELLED_AT_SNAPSHOT:
        predicate += (f"\n      AND ({p}cancellationDateOfFloodPolicy IS NULL\n"
                      f"           OR {p}cancellationDateOfFloodPolicy > DATE '{d}')")
    return predicate
```

| item | value | source |
|---|---|---|
| `config.IN_FORCE_MODE` | `snapshot` | `config.py:66` |
| `config.IN_FORCE_SNAPSHOT_MONTH_DAY` | `12-31` | `config.py:71` |
| `config.EXCLUDE_CANCELLED_AT_SNAPSHOT` | `True` | `config.py:80` |
| date fields the predicate reads | `policyEffectiveDate`, `policyTerminationDate`, `cancellationDateOfFloodPolicy` | lines 648–652 |
| other fields the tract aggregation reads | `censusTract`, `policyCost`, `totalContentsInsuranceCoverage`, `rateMethod` | `07_acs_nfip_match.py:719–738` |
| occupancy field (structural pre-filter, stage 00) | `occupancyType`, `numberOfFloorsInInsuredBuilding` | `00_nfip_data_load.py` |

The local extract, `data/raw/FimaNfipPoliciesV2.parquet`: **4,730,960,782 bytes**,
**71,194,889 rows**, 81 columns, sha256
`7f7a1b27e722c8448a9628afea3f64297b64b95d4c38da82cf1ccd82c4b8857e` (recorded in
`output/tables/provenance/nfip_long_run_policy_count_manifest.json`), file mtime
`2026-05-19T06:31:27Z`.

Exactly **seven** columns carry a DATE type. There is **no load, as-of, refresh, extract
or vintage field** in the file — no column name matches any of those terms.

| date field | min | max | non-null |
|---|---|---|---|
| `policyEffectiveDate` | 2009-01-01 | **2026-08-27** | 71,194,889 |
| `policyTerminationDate` | 0001-01-01 | 2028-09-20 | 71,194,889 |
| `cancellationDateOfFloodPolicy` | 2003-10-20 | 2026-03-11 | 3,033,224 |
| `originalConstructionDate` | 0001-01-01 | 9999-12-31 | 71,151,520 |
| `originalNBDate` | 0001-01-01 | 2033-03-25 | 71,181,480 |
| `endorsementEffectiveDate` | 2007-06-18 | 2026-07-25 | 55,909,738 |
| `propertyPurchaseDate` | 0001-01-01 | 9872-05-01 | 28,750,033 |

The extreme minima and maxima on the last four fields are sentinel/entry values; they are
reported because the brief asks for the max of every date field, and they are not used by
the predicate.

---

## C1 — local coverage

The extract does contain 2025 terms: **2,600,881** with `policyEffectiveDate` in 2025,
and 7 records with an effective date in 2026. But the monthly profile collapses.

| effective month | local terms | 2024 same month | local ÷ 2024 |
|---|---|---|---|
| 2025-07 | 396,468 | 412,463 | 96.1% |
| 2025-08 | 337,440 | 362,359 | 93.1% |
| 2025-09 | 174,467 | 362,266 | 48.2% |
| 2025-10 | 25,281 | 345,768 | 7.3% |
| 2025-11 | 230 | 273,409 | 0.1% |
| 2025-12 | 4 | 250,667 | 0.0% |

Cancellations dated in-month fall the same way: 2025-07 = 7,532, 2025-08 = 4,284,
2025-09 = 534, 2025-10 = 20.

---

## C2 — remote coverage

The `DataSets` metadata endpoint is **v1** (`/api/open/v2/DataSets` returns 404). Two NFIP
policy datasets are declared. The field names below are quoted as returned.

| field (as returned) | `FimaNfipPolicies` (v2) | `NfipPolicies` (v3) |
|---|---|---|
| `lastDataSetRefresh` | 2026-06-01T23:31:01.731Z | **2026-08-04T09:03:33.169Z** |
| `lastRefresh` | 2026-07-27T22:39:30.327Z | 2026-07-27T22:39:30.327Z |
| `modified` | 2025-12-05T00:00:00.000Z | 2026-07-20T00:00:00.000Z |
| `recordCount` | 73,601,802 | 74,349,525 |
| `depDate` | **2026-10-15T00:00:00.000Z** | null |
| `webService` | `/api/open/v2/FimaNfipPolicies` | `/api/open/v3/NfipPolicies` |

v2's `depWebMessage` states the dataset "will not continue to be updated" and will be
removed by 15 October 2026.

Counts, `$inlinecount=allpages&$top=1`, reading `metadata.count` from the response:

| effective month | local | v2 API | local ÷ API |
|---|---|---|---|
| 2024-11 | 273,409 | 273,511 | 99.96% |
| 2024-12 | 250,667 | 250,778 | 99.96% |
| 2025-07 | 396,468 | 397,256 | 99.80% |
| 2025-08 | 337,440 | 355,463 | 94.93% |
| 2025-09 | 174,467 | 348,323 | 50.09% |
| 2025-10 | 25,281 | 324,277 | 7.80% |
| 2025-11 | 230 | 248,979 | 0.09% |
| 2025-12 | 4 | 229,494 | 0.00% |

Total terms effective in 2025: local **2,600,881**, v2 API **3,572,415** — the local file
is missing 971,534 (27.2%). All twelve months of 2024 and 2025 are in the CSV, as are
cancellations by month for both years (v2 2025 range: 6,698 in November to 10,850 in June).

These figures reproduce `output/tables/nfip_long_run/nfip_source_completeness.csv`, which
production's stage 15 computed independently at this commit, to the stated decimal.

**Field availability differs between versions.** From the `DataSetFields` endpoint:

| field | v2 | v3 |
|---|---|---|
| `censusTract` | PRESENT | **ABSENT** |
| `countyCode` | PRESENT | **ABSENT** |
| `censusBlockGroupFips` | PRESENT | **ABSENT** |
| `censusGeoid` | absent | **PRESENT** — declared as a 12-character block-group GeoID: state(2) + county(3) + tract(6) + block group(1) |
| `asOfDate` | absent | PRESENT — "the date when the record was created or last updated in the source system" |
| `policyEffectiveDate`, `policyTerminationDate`, `cancellationDateOfFloodPolicy`, `occupancyType`, `policyCost`, `rateMethod`, `policyCount` | PRESENT | PRESENT |

v3 answered unfiltered requests (`$inlinecount` over the whole dataset returned
74,349,528) and answered one filtered cancellation-month query (2025-12 = 8,585, against
v2's 8,269). Filtered `policyEffectiveDate` queries against v3 returned HTTP 503 on every
attempt during the check window; the cause was not established.

The API user-guide **section could not be cited**: `https://www.fema.gov/about/openfema/api`
returns HTTP 403 to this client under urllib with two user-agents and under the WebFetch
tool. The count mechanism is instead evidenced directly by the API response, whose
`metadata` object carries a field named `count` when `$inlinecount=allpages` is supplied.

---

## C3 — reporting lag

Local cancellations dated in each month of 2024, against the same counts in the v2 API
today. The local extract has **no recorded pull date** (there is no `data/provenance.json`
and no stage-00 or stage-07 manifest at this commit), so the interval over which these
accrued is not documented; the only dated facts are the file mtime `2026-05-19T06:31:27Z`
and production's own inferred characterisation, "local extract, data as-of approx 2025-09".

| cancellation month (2024) | local | v2 API | late-arriving | % of API |
|---|---|---|---|---|
| Jan | 7,456 | 7,488 | 32 | 0.43% |
| Feb | 8,127 | 8,169 | 42 | 0.51% |
| Mar | 9,514 | 9,571 | 57 | 0.60% |
| Apr | 10,702 | 10,768 | 66 | 0.61% |
| May | 11,050 | 11,125 | 75 | 0.67% |
| Jun | 10,545 | 10,610 | 65 | 0.61% |
| Jul | 10,403 | 10,480 | 77 | 0.74% |
| Aug | 10,135 | 10,272 | 137 | 1.33% |
| Sep | 9,413 | 9,671 | 258 | 2.67% |
| Oct | 9,282 | 9,604 | 322 | 3.35% |
| Nov | 8,367 | 8,687 | 320 | 3.68% |
| Dec | 8,847 | 9,305 | 458 | 4.92% |
| **2024 total** | **113,841** | **115,750** | **1,909** | **1.65%** |

---

## C4 — snapshot counts

Under `in_force_predicate`, unmodified, on `data/processed/nfip_sfh_analysis.parquet`:

| snapshot | in-force policies | tracts with ≥1 policy | Package A figure | abs diff |
|---|---|---|---|---|
| 2023-12-31 | 2,497,756 | **71,338** | 71,338 | **0** |
| 2024-12-31 | 2,463,139 | **68,239** | 68,239 | **0** |
| 2025-12-31 | 0 | 0 | — | — |

The 2025 zero is a property of the existing intermediate, not evidence about 2025 data:
`nfip_sfh_analysis.parquet` descends from a stage-00 run with `YEARS = [2023, 2024]`, whose
load window kept only terms overlapping 2023 or 2024.

Applying the predicate to the raw extract under stage 00's structural pre-filters only
(`occupancyType IN (1, 11)`, legacy mobile homes excluded) — **not** the 26 substantive
filters:

| snapshot | records | distinct `censusTract` |
|---|---|---|
| 2023-12-31 | 3,012,390 | 73,465 |
| 2024-12-31 | 2,968,196 | 70,281 |
| 2025-12-31 | 2,092,118 | 61,434 |

2025 is 29.5% below 2024 on the same measure. For scale: **23.3%** of the 2024 in-force
snapshot (692,879 of 2,968,196) consisted of terms effective in October–December 2024 —
the months for which the local extract holds 7.8%, 0.09% and 0.00% of the API's 2025
counts.

No scratch pull was made, so no 2025 snapshot count from complete data appears here. For
context, production's committed `nfip_policies_in_force_2009_2025.csv` already carries a
2025-12-31 national figure of 4,585,586 policies in force (3,514,264 active rows), sourced
from the v2 API and marked COMPLETE, with the note that "the local extract is
right-censored at approx 2025-09".

---

## C5 — ACS 2024 vintage

| item | value |
|---|---|
| `acs/acs5` vintage 2024 exists | yes; `c_isAvailable` = True |
| `title` | ACS 5-Year Detailed Tables |
| `c_vintage` / `temporal` / `modified` | 2024 / `2024/2024` / 2025-09-02 17:33:50.0 |
| `B19013_001E`, `B19001_001E`, `B25003_001E`, `B17001_001E` | all PRESENT |
| `B19013_001E` label | "Estimate!!Median household income in the past 12 months (in 2024 inflation-adjusted dollars)" |
| tract-level smoke query, state 12 (FL) | 5,160 rows returned |
| geography vintage **as stated by the API** | `geography.json` tract entry: `"referenceDate": "2024-01-01"` |

The API's `temporal` field reports `2024/2024` and does **not** state the five-year window;
the window appears only in the dollar variables' labels. The 2023 vintage reports
`2023/2023` on the same field. Adjacent 5-year releases share four of their five survey
years, so a 2023-vintage and a 2024-vintage estimate are not independent observations.

The API does not anywhere state "2020 tract geography" in those words.

---

## C6 — geography

Distinct `censusTract` codes in the raw structural snapshot, matched against the 2020 tract
universe (85,528 distinct `GEOID_TRACT_20` in `data/raw/tab20_tract20_tract10_natl.txt`):

| snapshot | tracts | in 2020 universe | policies in 2020 universe | CT `090xx` | CT `091xx` |
|---|---|---|---|---|---|
| 2023-12-31 | 73,465 | 90.12% | 95.70% | 740 | 0 |
| 2024-12-31 | 70,281 | 93.81% | 98.90% | 734 | 0 |
| 2025-12-31 | 61,434 | 100.00% | 100.00% | 666 | 0 |

Against the operational join target — the tract set in `acs_analysis_{year}.parquet`:

| snapshot | tracts matching | policies matching |
|---|---|---|
| 2023-12-31 | 88.08% | 94.79% |
| 2024-12-31 | 91.63% | 97.93% |

On Connecticut: NFIP `censusTract` codes are on **legacy county codes (`090xx`) in every
year measured, including 2025** — 740, 734 and 666 tracts respectively — and on
planning-region codes (`091xx`) in none. The legacy codes are themselves valid 2020-vintage
GEOIDs, which is why they count inside the 2020 universe above. The divergence is on the
ACS side, whose tract universe moved to planning regions from the 2022 5-year vintage
onward. The county→planning-region harmonisation is therefore **not 2022-only on the NFIP
side**; it is required for every year checked. The 2025 row is computed on the truncated
population and its 100.00% figure should be read with C1 in view.

---

## Facts

1. The local extract is right-censored: it holds 99.8%+ of API terms effective through July 2025, then 94.93%, 50.09%, 7.80%, 0.09% and 0.00% for August through December 2025.
2. It is missing 971,534 of the 3,572,415 policy terms effective in 2025 (27.2%).
3. A 31-December snapshot draws 23.3% of its policies from terms effective in October–December of that year — the months the local extract lacks.
4. `in_force_predicate` reproduces the Package A tract figures exactly: 71,338 (2023) and 68,239 (2024), abs diff 0 in both years.
5. The predicate reads three date fields; the local extract carries seven date fields and no as-of, load or refresh field.
6. OpenFEMA v2 `FimaNfipPolicies` is deprecated (`depDate` 2026-10-15) and last refreshed 2026-06-01; v3 `NfipPolicies` is live, last refreshed 2026-08-04.
7. v3 drops `censusTract`, `countyCode` and `censusBlockGroupFips` and replaces them with `censusGeoid`, a 12-character block-group code whose first 11 characters are the tract.
8. Late-arriving 2024 cancellations rise monotonically with month, from 0.43% of the API count in January to 4.92% in December; 1.65% across the year.
9. ACS 5-year vintage 2024 exists with all four required tables and returns 5,160 FL tracts; the API states the tract geography `referenceDate` as 2024-01-01 and never states the five-year window.
10. NFIP Connecticut tract codes are on legacy county codes in 2023, 2024 and 2025 alike, so the CT harmonisation is not a 2022-only concern.

## Open

- **The local extract has no recorded pull date.** There is no `data/provenance.json` and no stage-00 or stage-07 manifest at this commit. The file mtime is 2026-05-19T06:31:27Z but the content stops around 2025-09, an eight-month gap that is not explained by anything in the repository. C3's lag figures are therefore an accrual over an undocumented interval.
- **v3 filtered queries on `policyEffectiveDate` did not complete**, returning HTTP 503 on every attempt, while an unfiltered count and one filtered cancellation-month query on the same endpoint succeeded. Whether this is load, a query-cost limit, or an unindexed field was not established.
- **The API user-guide section for `$inlinecount` could not be cited** — the documentation page returns HTTP 403 to every client tried.
- **No 2025 snapshot count under the full 26-filter chain exists**, from any source. Producing one requires a fresh stage-00 pass over data the local extract does not contain.
- **The v3 `censusGeoid` geography vintage is not stated by the API**; the field description links to the Census GeoID guidance page without naming a vintage.
- **The 2025 C6 figure (100.00% in the 2020 universe) is computed on the truncated population** and cannot be compared with the 2023 and 2024 figures on equal terms.
- **v2's own `recordCount` (73,601,802) exceeds the local extract's row count (71,194,889) by 2,406,913**, consistent with the censoring but not separately reconciled here.
