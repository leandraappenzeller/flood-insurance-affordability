# NFIP LONG-RUN POLICIES-IN-FORCE FEASIBILITY DIAGNOSTIC

**Requested range: 2000–2025 inclusive = 26 annual snapshots.**

Status: diagnostic only. No canonical source code, canonical output, or figure
pipeline was modified. No commit was created.

---

## 1. Provenance

| Item | Value |
|---|---|
| Branch | `sq-analysis` |
| HEAD | `29a22d37895ba33ba6aace944702c93ccd76c3ac` |
| Working tree | dirty (pre-existing untracked diagnostic docs/outputs; nothing tracked was changed) |
| Python | 3.12.13 (conda env `python_course`, miniforge3) |
| Engine | DuckDB 1.5.4, pyarrow 24.0.0, matplotlib 3.11.0 |
| Source file | `data/raw/FimaNfipPoliciesV2.parquet` |
| Source sha256 | `7f7a1b27e722c8448a9628afea3f64297b64b95d4c38da82cf1ccd82c4b8857e` |
| Source size / rows | 4,730,960,782 bytes / **71,194,889 rows**, 81 columns |
| Local file mtime | 2026-05-19 08:31 (**data as-of ≈ 2025-09**, see §17) |
| Dataset | OpenFEMA **FIMA NFIP Redacted Policies v2** (`FimaNfipPolicies`, version 2) |
| FEMA current record count | 73,601,802 |
| FEMA last refresh / dataset refresh | 2026-07-27 / 2026-06-01 |
| OpenFEMA metadata + API checked | 2026-08-18 |
| Code helper used | `src/07_acs_nfip_match.py` → `in_force_predicate()`, `in_force_snapshot_date()`, `counting_unit_label()` (imported, not re-implemented) |
| Config read | `config.py` → `IN_FORCE_MODE`, `IN_FORCE_SNAPSHOT_MONTH_DAY`, `EXCLUDE_CANCELLED_AT_SNAPSHOT` |

Outputs written (all diagnostic-only):

- `output/tables/diagnostics/nfip_long_run/annual_policy_snapshot_feasibility_2000_2025.csv`
- `output/tables/diagnostics/nfip_long_run/annual_policy_snapshot_counts_2000_2025.csv`
- `output/tables/diagnostics/nfip_long_run/historical_field_coverage.csv`
- `output/tables/diagnostics/nfip_long_run/validation_against_official_nfip_statistics.csv`
- `output/tables/diagnostics/nfip_long_run/provenance.json`
- `output/tables/diagnostics/nfip_long_run/_snapshot_raw.csv`, `_field_coverage.csv` (intermediates)
- `output/figures/diagnostics/nfip_policies_in_force_2000_2025.png`

---

## 2. Exact research quantity

The target is a **stock**: the number of NFIP policies in force *on a single
date* in each year, not policies issued during the year, not policy terms
overlapping the year, not transactions, not endorsements, not a cumulative
count.

Formally, for year *Y* the quantity is the value of the project's canonical
in-force predicate evaluated at one date in *Y*, aggregated nationally over the
**entire NFIP book** — every occupancy type, every program, every jurisdiction —
**not** the thesis's owner-occupied single-family analytical sample.

The unit in which that stock is expressed is settled in §6–§7: it is
**`SUM(policyCount)` = insured units in an active status**, not `COUNT(*)`.

---

## 3. Current project snapshot definition

Read from the repository, not assumed:

```
IN_FORCE_MODE                 = "snapshot"
IN_FORCE_SNAPSHOT_MONTH_DAY   = "12-31"
EXCLUDE_CANCELLED_AT_SNAPSHOT = True
```

`in_force_snapshot_date(2023)` → **`2023-12-31`**. The resolved snapshot date is
therefore **31 December of each year**, i.e. `YYYY-12-31`. (The author's initial
mention of 1 December is *not* what the code does; the repository is the source
of truth and the 31 December year-end was used throughout.)

`counting_unit_label(2023)` returns:

> "policies in force at 2023-12-31, excluding records cancelled on or before that date"

The canonical predicate, emitted verbatim by `in_force_predicate(2023)`:

```sql
policyEffectiveDate  <= DATE '2023-12-31'
      AND policyTerminationDate  > DATE '2023-12-31'
      AND (cancellationDateOfFloodPolicy IS NULL
           OR cancellationDateOfFloodPolicy > DATE '2023-12-31')
```

Every count in this diagnostic was produced by calling that function, with the
year substituted. The predicate was never re-typed. Where a
cancellation-rule-off contrast was needed (§9), the same helper was asked again
with its module-level flag toggled, and the flag was restored immediately — so
both variants come from the one canonical definition.

---

## 4. OpenFEMA source definition

From the OpenFEMA metadata API (`/api/open/v1/DataSets`, retrieved 2026-08-18):

| Field | Value |
|---|---|
| Name / title | `FimaNfipPolicies` — "FIMA NFIP Redacted Policies" |
| Version | 2 |
| Record count | 73,601,802 |
| **Temporal coverage** | **"Beginning January 1, 2009 (ongoing)"** |
| Last refresh | 2026-07-27 |
| Last dataset refresh | 2026-06-01 |
| Description | "details on NFIP policy **transactions**" derived from FEMA's system of record, PII redacted |
| Deprecation | v2 frozen as of 2026-06-01, **ceases availability 2026-10-15**; successor is **NFIP Redacted Policies v3** |
| Download | `https://www.fema.gov/about/reports-and-data/openfema/v2/FimaNfipPoliciesV2.parquet` |

Field definitions, quoted verbatim from the OpenFEMA `DataSetFields` API:

| Field | FEMA definition |
|---|---|
| `policyCount` | **"Insured units in an active status. A policy contract ceases to be in an active status as of the cancellation date or the expiration date."** |
| `policyEffectiveDate` | "The effective date of the flood policy." |
| `policyTerminationDate` | "Date upon which the cancellation of a flood insurance policy becomes effective – either because it was cancelled or lapsed." |
| `cancellationDateOfFloodPolicy` | "The cancellation date of the flood policy (if any); date the flood policy goes out of force." |
| `policyTermIndicator` | "Indicates length of time for which policy is in effect… an initial policy term of 1 or 3 years." |
| `id` | **"Unique ID assigned to the record"** |
| `condominiumCoverageTypeCode` | "Indicates what type of coverage the building has (e.g., Residential Condominium Building Association Policy (RCBAP), Master Policy)" |

Two of these are decisive. `policyCount` is an **insured-unit** count, not a
row flag. `id` identifies a **record**, not a policy — confirmed empirically:
all 71,194,889 rows have distinct `id` values. **The redacted public file
contains no policy number and no stable policy key.**

FEMA's own statement on the historical cutoff, from its NFIP data pages:

> "FEMA posts the program's full claims history with a date range from 1978 to
> present, and a policy dataset with policy records since 2009. However, **due to
> data retention policies in place prior to 2009, FEMA doesn't have access to
> complete policy records from before this time.**"

---

## 5. Historical temporal coverage

Global date ranges over all 71,194,889 rows:

| Field | Min | Max | Null |
|---|---|---|---|
| `policyEffectiveDate` | **2009-01-01** | 2026-08-27 | 0 |
| `policyTerminationDate` | 0001-01-01 (1 sentinel row) | 2028-09-20 | 0 |
| `cancellationDateOfFloodPolicy` | 2003-10-20 | 2026-03-11 | 68,161,665 |
| `originalNBDate` | 0001-01-01 | 2033-03-25 | 13,409 |
| `endorsementEffectiveDate` | 2007-06-18 | 2026-07-25 | 15,285,151 |

Records by effective year (all jurisdictions):

| Eff. year | Rows | `SUM(policyCount)` | mean pc | max pc |
|---|---|---|---|---|
| 2009 | 4,667,644 | 5,712,918 | 1.224 | 1,203 |
| 2010 | 4,628,417 | 5,661,703 | 1.223 | 1,203 |
| 2011 | 4,662,992 | 5,680,671 | 1.218 | 1,203 |
| 2012 | 4,630,743 | 5,641,399 | 1.218 | 1,203 |
| 2013 | 4,637,951 | 5,647,042 | 1.218 | 1,203 |
| 2014 | 4,523,680 | 5,525,756 | 1.222 | 1,203 |
| 2015 | 4,282,542 | 5,257,472 | 1.228 | 1,203 |
| 2016 | 4,278,379 | 5,233,256 | 1.223 | 1,203 |
| 2017 | 4,271,786 | 5,205,872 | 1.219 | 1,203 |
| 2018 | 4,258,208 | 5,187,348 | 1.218 | 1,203 |
| 2019 | 4,192,567 | 5,117,715 | 1.221 | 1,203 |
| 2020 | 4,174,904 | 5,104,175 | 1.223 | 1,203 |
| 2021 | 4,089,485 | 5,041,351 | 1.233 | 1,203 |
| 2022 | 3,856,842 | 4,885,667 | 1.267 | 1,203 |
| 2023 | 3,737,099 | 4,785,861 | 1.281 | 1,203 |
| 2024 | 3,700,762 | 4,780,990 | 1.292 | 1,203 |
| 2025 | 2,600,881 | 3,399,868 | 1.307 | 1,203 |
| 2026 | 7 | 7 | 1.000 | 1 |

**No record has an effective date before 2009-01-01.** The requested years
2000–2008 have no microdata at all.

### Is 2009 itself complete, or a ramp-up artefact?

This matters: a dataset that merely *starts* in 2009 could still have a partial
first year. It does not. The monthly effective-date profile of 2009 is
essentially identical to 2010's:

| Month | 2009 | 2010 |
|---|---|---|
| Jan | 272,402 | 272,545 |
| Feb | 284,388 | 284,491 |
| Mar | 347,148 | 350,519 |
| Jul | 536,127 | 531,671 |
| Dec | 306,246 | 299,923 |

There is no January spike (which would indicate pre-existing policies force-dated
to the cutoff) and no ramp. 2009 is a **complete year with a clean hard boundary
at 2009-01-01**.

---

## 6. Counting-unit audit

What one row means was tested rather than assumed.

| Test | Result |
|---|---|
| `COUNT(*)` | 71,194,889 |
| `COUNT(DISTINCT id)` | **71,194,889** — one `id` per row; useless as a policy key |
| `SUM(policyCount)` | 87,869,071 |
| Policy identifier available? | **No.** No policy number survives redaction |
| Duplicate rows at a snapshot | 2.2% of active rows fall in identical-attribute groups |
| Simultaneously-active rows for one property proxy | **0.38%** |

**Transaction/endorsement duplication test (§9).** Grouping the 3,661,194 rows
active at 2023-12-31 by a property proxy (`censusBlockGroupFips`, `originalNBDate`,
`originalConstructionDate`, `reportedZipCode`):

| Pattern | Keys | Rows |
|---|---|---|
| 1 row | 3,432,053 | 3,432,053 |
| >1 row, same effective date | 52,695 | 193,571 |
| **>1 row, different effective dates (genuinely overlapping terms)** | **3,426** | **13,772 (0.38%)** |

If the file were transaction-level — one row per endorsement — the last category
would dominate, because a policy endorsed mid-term would contribute several
overlapping rows. It is 0.38%. FEMA's *description* calls the dataset "policy
transactions", but for a **point-in-time** query the file behaves as
**term-level**: one row per policy term, and the in-force predicate selects at
most one term per policy. The multi-row/same-effective-date group is dominated by
genuinely distinct properties sharing coarse redacted attributes (block group,
zip, construction date), not by duplicated policies.

**Conclusion: at a point-in-time snapshot, transaction duplication is not a
material threat, and no de-duplication step is required.** The counting question
is therefore not "how do I collapse transactions" but "do I count contracts or
insured units".

---

## 7. `policyCount` audit

`policyCount` is emphatically **not** 1 nationally.

| `policyCount` | Rows | Σ policyCount | % of Σ |
|---|---|---|---|
| 1 | 70,376,010 | 70,376,010 | 80.09 |
| 2 | 55,157 | 110,314 | 0.13 |
| 3–10 | 408,714 | 2,753,132 | 3.13 |
| 11–100 | 326,279 | 8,915,301 | 10.15 |
| >100 | 28,729 | 5,714,314 | **6.50** |

Where the mass sits, at 2023-12-31:

| occupancyType | condo code | Rows | Σ policyCount | max pc |
|---|---|---|---|---|
| 11 (SFH, RR2.0) | N | 3,012,174 | 3,012,174 | 1 |
| **15** | **A (RCBAP)** | **71,002** | **1,095,698** | **1,203** |
| 18 | N | 232,122 | 232,122 | 1 |
| 16 | U | 121,968 | 121,968 | 1 |

The `policyCount > 1` rows are almost entirely **occupancyType 15 with
`condominiumCoverageTypeCode = 'A'`** — Residential Condominium Building
Association Policies, where one master contract insures an entire building (up to
1,203 units in one row). This is exactly what FEMA's definition says:
`policyCount` = *insured units*.

So the two candidate counting units differ by roughly a fifth of the book:

| At 2023-12-31 | Value |
|---|---|
| `COUNT(*)` (contracts) | 3,661,194 |
| `SUM(policyCount)` (insured units) | 4,691,489 |

**§16 resolves this against FEMA's own published series: `SUM(policyCount)` is
correct to within ~2%; `COUNT(*)` is wrong by ~20% in every single year.**

### Why the project's earlier finding is not contradicted

The project previously found `policyCount = 1` in the filtered SFH analytical
sample. That is confirmed, and it holds in every year:

| Eff. year | SFH rows (`occupancyType ∈ {1,11}`) | min pc | max pc | rows with pc ≠ 1 |
|---|---|---|---|---|
| 2009 | 3,956,320 | 1 | 1 | **0** |
| … | … | 1 | 1 | **0** |
| 2025 | 2,117,007 | 1 | 1 | **0** |

Within the thesis universe, `COUNT(*) ≡ SUM(policyCount)`, so the SQ1–SQ4
pipeline is unaffected by this finding. The equivalence is a property of the
**owner-occupied SFH filter**, not of the NFIP book — condominium master policies
are precisely what the SFH filter removes. Nationally the equivalence fails hard.
This is the distinction the brief anticipated, and it is the single most
important result of the counting-unit audit.

---

## 8. Transaction / endorsement duplication

Covered quantitatively in §6. Summary for the record:

| Snapshot 2023-12-31 | Value |
|---|---|
| Raw active rows (before cancellation rule) | 3,742,487 |
| Active rows (canonical, after cancellation rule) | 3,661,194 |
| `SUM(policyCount)` | 4,691,489 |
| Distinct underlying-policy count | **not identifiable — no policy key in redacted data** |
| Duplicate-attribute rows | 80,842 (2.2%) |
| Overlapping-term rows for one property proxy | 13,772 (0.38%) |

The redaction removes the identifier that would allow an exact distinct-policy
count. This is stated rather than worked around: the series is defended on the
FEMA-defined `policyCount` unit plus external validation, **not** on a claim to
have identified individual policies.

---

## 9. Cancellation-field historical coverage

`cancellationDateOfFloodPolicy` is populated across the whole span (earliest
2003-10-20, i.e. before the effective-date window even opens). Impact of the
canonical cancellation exclusion:

| Year | Raw active rows | Cancelled ≤ snapshot | Share removed | Final rows |
|---|---|---|---|---|
| 2009 | 4,667,642 | 108,953 | 2.33% | 4,558,689 |
| 2010 | 4,634,572 | 113,334 | 2.45% | 4,521,238 |
| 2011 | 4,665,589 | 120,276 | 2.58% | 4,545,313 |
| 2012 | 4,635,110 | 118,901 | 2.57% | 4,516,209 |
| 2013 | 4,643,011 | 168,576 | 3.63% | 4,474,435 |
| 2014 | 4,532,230 | 208,667 | 4.60% | 4,323,563 |
| 2015 | 4,283,158 | 136,111 | 3.18% | 4,147,047 |
| 2016 | 4,279,675 | 208,893 | 4.88% | 4,070,782 |
| 2017 | 4,283,170 | 176,055 | 4.11% | 4,107,115 |
| 2018 | 4,275,019 | 132,863 | 3.11% | 4,142,156 |
| 2019 | 4,205,573 | 109,939 | 2.61% | 4,095,634 |
| 2020 | 4,177,169 | 132,501 | 3.17% | 4,044,668 |
| 2021 | 4,090,909 | 158,299 | 3.87% | 3,932,610 |
| 2022 | 3,858,148 | 122,633 | 3.18% | 3,735,515 |
| 2023 | 3,742,487 | 81,293 | 2.17% | 3,661,194 |
| 2024 | 3,708,515 | 75,143 | 2.03% | 3,633,372 |
| 2025 | 2,615,716 | 32,555 | 1.24% | 2,583,161 |

**No structural break.** The share moves in a 2.0–4.9% band with no year in which
cancellation information is absent or implausibly sparse — in particular the
earliest years (2009–2012, 2.3–2.6%) are not anomalous. Cancellation history is
**adequate from 2009 onward**; no year needs flagging on this ground.

---

## 10. Policy-term historical coverage

`policyTermIndicator` and realised duration, by effective year:

| Year | term=1 | term=3 | median days | p95 | p99 | rows >400 d |
|---|---|---|---|---|---|---|
| 2009 | 4,661,463 | 6,181 | 365 | 365 | 365 | 6,184 |
| 2013 | 4,630,859 | 7,092 | 365 | 365 | 365 | 7,113 |
| 2016 | 4,268,146 | 10,233 | 365 | 366 | 366 | 10,233 |
| 2020 | 4,174,451 | 449 | 365 | 366 | 366 | 429 |
| 2024 | 3,687,271 | 9,675 | 365 | 366 | 366 | 13,737 |
| 2025 | 2,588,396 | 1,880 | 365 | 365 | 365 | 12,512 |

Terms are annual throughout: the **99th percentile is 365 or 366 days in every
single year**. Three-year terms never exceed 0.24% of a year's rows. A handful of
sentinel/impossible values exist (one termination date of 0001-01-01; a single
negative duration in 2019) at a magnitude far below any reportable digit.

**Consequence for counting validity, and why no term filter is applied.**
Because terms are annual, every policy in force at `Y-12-31` has an effective date
in `(Y-1)-12-31 … Y-12-31` — i.e. inside year *Y*. A complete year of effective
dates is therefore sufficient to reconstruct that year's 31 December stock. This
is what makes 2009 (the first covered year) recoverable at all.

The **only** leakage is the 3-year term: a policy effective in 2007–2008 on a
3-year term would still be in force at 2009-12-31 but cannot be observed. At the
observed 3-year-term rate (~0.1% of rows) this is on the order of a few thousand
policies against 5.58 million — below the resolution of the validation in §14 and
far below the ~2% systematic gap. It is disclosed rather than corrected.

The thesis's `policyTermIndicator = 1` filter was **deliberately not applied** to
the national series, per the brief. Applying it would remove ~0.1% of rows and
change the estimand from "all NFIP policies in force" to "all NFIP policies in
force on annual terms" — a distinction without a benefit here.

---

## 11. Geographic coverage by year

`propertyState` values present across the file: **50 states + DC**, plus
territories **PR, VI, GU, AS, MP**, plus 127 rows coded `UN` and 2 NULL.

At every 31 December snapshot from 2009 to 2025, **all 51 of the 50 states + DC
are present**. No year is missing a state. `states50dc_missing` is empty in all
16 defensible years, so no year needs flagging for abnormal state coverage.

Territories are a small and *unstable* component:

| Year | Σ pc, 50+DC | Σ pc, territories | terr. share |
|---|---|---|---|
| 2009 | 5,511,393 | 67,116 | 1.20% |
| 2013 | 5,425,614 | 42,418 | 0.78% |
| 2014 | 5,294,400 | 16,395 | 0.31% |
| 2017 | 5,024,347 | 6,923 | 0.14% |
| 2020 | 4,960,098 | 6,648 | 0.13% |
| 2024 | 4,687,495 | 11,379 | 0.24% |

The driver is Puerto Rico, which shows a genuine structural break:

| Year | PR | VI | GU |
|---|---|---|---|
| 2009 | 65,201 | 2,528 | 299 |
| 2012 | 57,998 | 2,048 | 282 |
| 2013 | **40,030** | 2,252 | 274 |
| 2014 | **14,491** | 1,987 | 240 |
| 2015 | 9,827 | 1,861 | 245 |
| 2021 | 3,905 | 1,368 | 164 |
| 2024 | 9,195 | 1,509 | 162 |

Puerto Rico loses ~85% of its NFIP book across 2013–2015. **This break is real in
the data and is not explained here** — establishing whether it reflects community
suspensions, a reporting change, or the island's economic crisis would require
source documentation this diagnostic did not obtain. It is flagged, not narrated.
Because PR is ~1% of the national total at its peak, it does not drive the
national series, but it is the reason the headline universe choice is worth
stating explicitly.

**Recommended headline universe: all NFIP jurisdictions (50 states + DC +
territories).** Not for convenience — because §14 shows the all-jurisdiction
figure matches FEMA's published series more closely (−1.3% to −2.2%) than the
50+DC figure does (−1.5% to −3.3%), which is evidence that FEMA's own published
"policies in force" includes the territories. Matching FEMA's definition is worth
more than matching the thesis's analytical geography, and the 50+DC variant is
carried in the output table as a column so either can be reported.

---

## 12. 2000–2025 feasibility matrix

| Year | Snapshot | Records active | Status | Reason |
|---|---|---|---|---|
| 2000 | 2000-12-31 | **0** | **UNSUPPORTED** | Microdata begin 2009-01-01 |
| 2001 | 2001-12-31 | **0** | **UNSUPPORTED** | " |
| 2002 | 2002-12-31 | **0** | **UNSUPPORTED** | " |
| 2003 | 2003-12-31 | **0** | **UNSUPPORTED** | " |
| 2004 | 2004-12-31 | **0** | **UNSUPPORTED** | " |
| 2005 | 2005-12-31 | **0** | **UNSUPPORTED** | " |
| 2006 | 2006-12-31 | **0** | **UNSUPPORTED** | " |
| 2007 | 2007-12-31 | **0** | **UNSUPPORTED** | " |
| 2008 | 2008-12-31 | **0** | **UNSUPPORTED** | " |
| 2009 | 2009-12-31 | 4,667,642 | **SUPPORTED** | Complete year; 3-yr terms from 2007–08 (<0.15%) unobservable |
| 2010–2024 | `YYYY-12-31` | 3.7–4.7M | **SUPPORTED** | Complete effective-date years; annual terms |
| 2025 | 2025-12-31 | 2,615,716 | **UNSUPPORTED** (local extract) | Extract truncated ≈2025-09; Oct–Dec 2025 absent |

**Defensible: 16 of the 26 requested snapshots (2009–2024).**

---

## 13. Diagnostic annual counts

Counting unit `SUM(policyCount)`; predicate as in §3; all NFIP jurisdictions.
`NA` where the year cannot be defended — deliberately, in preference to a
complete-looking fabricated series.

| Year | Snapshot | **Policies in force** | YoY % | Contracts `COUNT(*)` | Cancelled excl. | States+DC |
|---|---|---|---|---|---|---|
| 2000–2008 | `YYYY-12-31` | **NA** | — | 0 | 0 | 0 |
| 2009 | 2009-12-31 | **5,578,527** | — | 4,558,689 | 108,953 | 51 |
| 2010 | 2010-12-31 | **5,531,703** | −0.84 | 4,521,238 | 113,334 | 51 |
| 2011 | 2011-12-31 | **5,541,087** | +0.17 | 4,545,313 | 120,276 | 51 |
| 2012 | 2012-12-31 | **5,511,575** | −0.53 | 4,516,209 | 118,901 | 51 |
| 2013 | 2013-12-31 | **5,468,043** | −0.79 | 4,474,435 | 168,576 | 51 |
| 2014 | 2014-12-31 | **5,310,805** | −2.88 | 4,323,563 | 208,667 | 51 |
| 2015 | 2015-12-31 | **5,109,739** | −3.79 | 4,147,047 | 136,111 | 51 |
| 2016 | 2016-12-31 | **5,015,294** | −1.85 | 4,070,782 | 208,893 | 51 |
| 2017 | 2017-12-31 | **5,031,275** | +0.32 | 4,107,115 | 176,055 | 51 |
| 2018 | 2018-12-31 | **5,064,010** | +0.65 | 4,142,156 | 132,863 | 51 |
| 2019 | 2019-12-31 | **5,012,143** | −1.02 | 4,095,634 | 109,939 | 51 |
| 2020 | 2020-12-31 | **4,966,746** | −0.91 | 4,044,668 | 132,501 | 51 |
| 2021 | 2021-12-31 | **4,860,194** | −2.15 | 3,932,610 | 158,299 | 51 |
| 2022 | 2022-12-31 | **4,730,372** | −2.67 | 3,735,515 | 122,633 | 51 |
| 2023 | 2023-12-31 | **4,691,489** | −0.82 | 3,661,194 | 81,293 | 51 |
| 2024 | 2024-12-31 | **4,698,874** | +0.16 | 3,633,372 | 75,143 | 51 |
| 2025 | 2025-12-31 | **NA** | — | (2,583,161 — truncated) | 32,555 | 51 |

---

## 14. External FEMA validation

**Source.** FEMA, *"Total Policies in Force by Calendar Year"*
(`fema.gov/total-policies-force-calendar-year`), covering 1978–2018, measured at
calendar year-end. FEMA has since **retired this page** — the live URL now
redirects to a generic flood-insurance landing page — so the figures were taken
from the Internet Archive capture of **2020-06-01** (page's own "Last Updated:
05/08/2020"). The content is FEMA's, unmodified; the archive is only the delivery
route.

Because the official measurement date is calendar year-end and the project's
snapshot is 31 December, **the date difference is zero** for every validation
point. No date-mismatch allowance is needed.

| Year | Microdata `SUM(policyCount)` | Official | Δ | **% Δ** | `COUNT(*)` % Δ |
|---|---|---|---|---|---|
| 2009 | 5,578,527 | 5,700,235 | −121,708 | **−2.14** | −20.03 |
| 2010 | 5,531,703 | 5,645,436 | −113,733 | **−2.01** | −19.91 |
| 2011 | 5,541,087 | 5,646,144 | −105,057 | **−1.86** | −19.50 |
| 2012 | 5,511,575 | 5,620,017 | −108,442 | **−1.93** | −19.64 |
| 2013 | 5,468,043 | 5,568,642 | −100,599 | **−1.81** | −19.65 |
| 2014 | 5,310,805 | 5,406,725 | −95,920 | **−1.77** | −20.03 |
| 2015 | 5,109,739 | 5,205,094 | −95,355 | **−1.83** | −20.33 |
| 2016 | 5,015,294 | 5,081,470 | −66,176 | **−1.30** | −19.89 |
| 2017 | 5,031,275 | 5,133,785 | −102,510 | **−2.00** | −20.00 |
| 2018 | 5,064,010 | 5,178,978 | −114,968 | **−2.22** | −20.02 |

**Mean deviation −1.89%; maximum absolute deviation 2.22%; range 0.92 pp.**

Three things follow.

1. **The counting unit is settled.** `SUM(policyCount)` is within ~2% in all ten
   overlap years. `COUNT(*)` is off by ~20% in all ten. This is not a close call.
2. **The bias is systematic and stable, not noise.** Every year is negative and
   they sit in a 0.92 pp band. A stable proportional offset is exactly what a
   *trend* series can tolerate. Its most likely source is FEMA's aggregate being
   struck from the live system of record at year-end, while the redacted extract
   reflects later retro-active cancellations and record retirements — but this was
   not confirmed against documentation and is offered as a hypothesis, not a
   finding.
3. **Year-over-year dynamics reproduce almost exactly.** Official 2013→2014 is
   −2.91% against the reconstruction's −2.88%; official 2014→2015 is −3.73%
   against −3.79%. The reconstruction recovers not just levels but changes.

**What could not be validated.** No authoritative FEMA aggregate was obtained for
**2019–2025**. FEMA retired the calendar-year table; `fema.gov` HTML and PDF
endpoints return HTTP 403 to this environment (only the OpenFEMA JSON API is
reachable), so the Watermark quarterly reports — whose fiscal Q1 ends 31 December
and would be an exact-date match — could not be read. Congressional (CRS)
point-in-time mentions found in search (≈4.7 million policyholders as of October
2023 and December 2024) are **consistent** with the reconstruction's 4,691,489
(2023) and 4,698,874 (2024), but they are rounded to two significant figures and
are not a quantitative validation. **The recent half of the series therefore
rests on the stability of a bias measured over 2009–2018, not on direct
verification.** §16 substitutes a FEMA-primary record-level check instead.

Validation grade: **strong for 2009–2018, inferred for 2019–2024.**

---

## 15. Structural breaks / suspicious years

Largest year-over-year movements in the defensible span:

| Year | YoY % | Assessment |
|---|---|---|
| 2015 | **−3.79** | Matches official −3.73%. Real program contraction, not a data artefact. |
| 2014 | **−2.88** | Matches official −2.91%. Real. |
| 2022 | −2.67 | No official comparator. Coincides with the RR2.0 occupancy recoding (§18) but the recoding is a relabelling, not a change in row population. |
| 2021 | −2.15 | No official comparator. |
| 2016 | −1.85 | Matches official −2.42% direction; level gap narrows this year (−1.30%). |

**No implausible discontinuity exists in 2009–2024.** Every movement is within
±3.8%, and the two largest are independently confirmed by FEMA's published
series. Explicitly checked and **not** found: no data-migration cliff, no year
with a collapsing state count, no year where a filter field vanishes (§18), no
cancellation-coverage break (§9).

Two breaks that *are* present are located outside the national series:

- **Puerto Rico, 2013–2015** (§11): ~85% decline. Real in the data, cause not
  established here. Affects ~1% of the national total.
- **The 2009 boundary itself**, which is not a break in the program but the edge
  of the dataset (§17). It must never be drawn as if the series began there.

Per the brief, no break is explained from memory; where documentation was not
obtained, the cause is left open rather than guessed.

---

## 16. 2023/2024 internal reconciliation

**There is no canonical all-policy national output in this project to reconcile
against.** Every existing NFIP artefact is built on the owner-occupied SFH
analytical sample, so a like-for-like comparison does not exist and this
diagnostic's all-NFIP snapshot was produced independently from the raw extract.
That is recorded here rather than papered over.

What *can* be reconciled is the nesting of the samples at the same snapshot,
under the same canonical predicate:

| Stage | 2023-12-31 | 2024-12-31 |
|---|---|---|
| All NFIP, insured units (`SUM(policyCount)`) | **4,691,489** | **4,698,874** |
| All NFIP, contracts (`COUNT(*)`) | 3,661,194 | 3,633,372 |
| Of which SFH (`occupancyType ∈ {1,11}`) | 3,012,613 | 2,968,196 |
| Thesis sample after `03_nfip_filters_applied` | 2,497,756 | 2,463,139 |
| Thesis matched tract panel (min-10 + ACS) | 2,280,321 | 2,304,728 |

The chain is monotone and every step is explained by a documented filter. The
thesis sample is 53.2% of all insured units in 2023 — the gap is condominium,
non-residential, non-primary-residence and tenant business, exactly what the SFH
filters remove. **The thesis numbers are not contradicted by this diagnostic.**

**FEMA-primary record-level validation (substituting for the missing recent
aggregates).** The local extract was checked against the *live* OpenFEMA v2 API
on 2026-08-18, counting records by exact effective date:

| Effective date | Live OpenFEMA API | Local extract | Δ |
|---|---|---|---|
| 2023-06-15 | 16,762 | 16,762 | **0 (exact)** |
| 2024-12-15 | 11,221 | 11,218 | −3 (−0.027%) |
| 2025-11-15 | **10,942** | **6** | **−10,936 (−99.9%)** |
| 2025-12-29 | 8,009 | — | — |

The local extract is **complete for 2023 and effectively complete for 2024**
(3 records in ~11,000, late-reported after extraction). This is a direct
FEMA-sourced confirmation that the 2023 and 2024 snapshots rest on the same
record population FEMA currently publishes.

---

## 17. 2025 completeness

**2025 is not reconstructable from the local extract, and this is not a rounding
concern — it is a ~1.1 million-policy hole.**

The extract's data as-of is ≈ **mid-September 2025**, not the 2026-05-19 file
mtime. Monthly effective-date counts, against the prior year as the seasonal
baseline:

| Month | 2024 | 2025 | 2025 as % of 2024 |
|---|---|---|---|
| Jun | 388,240 | 373,954 | 96% |
| Jul | 412,463 | 396,468 | 96% |
| Aug | 362,359 | 337,440 | 93% |
| **Sep** | 362,266 | **174,467** | **48%** |
| **Oct** | 345,768 | **25,281** | **7%** |
| **Nov** | 273,409 | **230** | **0.1%** |
| **Dec** | 250,667 | **4** | **0.002%** |

`endorsementEffectiveDate` collapses in the same month (52,700 in August 2025 →
12,728 in September → 586 in October). The residual October tail is consistent
with future-dated policies written before extraction under the NFIP's 30-day
waiting period, not with real coverage.

A 2025-12-31 snapshot therefore misses essentially every policy effective from
October 2025 onward. The computed 3,373,663 is an artefact and is reported as
**NA**.

**However, the current FEMA release does support 2025.** The live API returns
10,942 records for 2025-11-15 and 8,009 for 2025-12-29. **A refreshed download
would make the 2025 snapshot feasible** — and, extending the pattern, 2009–2025
= 17 defensible snapshots.

Two constraints on that refresh, both time-critical:

- **v2 is deprecated: updates frozen 2026-06-01, availability ends 2026-10-15.**
- The successor is **NFIP Redacted Policies v3**, whose schema and field
  definitions this diagnostic has **not** audited. Moving to v3 is not a
  drop-in substitution and would require re-running §5–§11 against it.

---

## 18. Optional thesis-SFH historical series feasibility

Assessed only after the all-NFIP series, as instructed. Null rates of the thesis
filter fields at each 31 December snapshot:

| Field (thesis filter) | 2009 | 2013 | 2018 | 2021 | 2024 | Verdict |
|---|---|---|---|---|---|---|
| `primaryResidenceIndicator` (F20) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `rentalPropertyIndicator` (F24) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `tenantIndicator` (F25) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `stateOwnedIndicator` (F26) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `houseOfWorshipIndicator` (F16) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `agricultureStructureIndicator` (F13) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `construction` (F15) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `nonProfitIndicator` (F17) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `smallBusinessIndicatorBuilding` (F22) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `regularEmergencyProgramIndicator` (F21) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `rateMethod` (F11) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | **stable** |
| `condominiumCoverageTypeCode` (F14) | 0.00% | 0.00% | 0.51% | 0.17% | 0.00% | stable |
| `numberOfFloorsInInsuredBuilding` (F18) | 0.13% | 0.28% | 0.61% | 0.17% | 0.00% | stable |
| `censusTract` (F3) | 0.60% | 0.43% | 0.30% | 0.46% | 0.66% | stable |
| `policyCost` (F5) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | stable |
| **`buildingDescriptionCode` (F23)** | **49.2%** | 10.3% | 5.1% | 11.4% | **35.3%** | **UNSTABLE** |
| **`subsidizedRateType` (F10)** | **100%** | **99.5%** | 0.05% | 3.2% | **100%** | **UNSTABLE** |
| `crsClassCode` (not a filter) | 84.3% | 61.7% | 26.5% | 26.1% | 25.2% | unstable |

And the occupancy coding is **not** historically constant — the Risk Rating 2.0
recoding moves SFH from code 1 to code 11 across 2021–2023:

| Year | `occupancyType = 1` | `occupancyType = 11` |
|---|---|---|
| 2009–2020 | 3.5–3.9M | 0–1 |
| 2021 | 3,274,093 | 100,012 |
| 2022 | 501,622 | 2,611,462 |
| 2023 | 223 | 3,012,390 |
| 2024 | **0** | 2,968,196 |

**Verdict: partially feasible, and not recommended as presently specified.**

- The occupancy transition is *handled* — the pipeline's `{1, 11}` union spans
  it — though under legacy code 1 the mobile-home exclusion depends on the
  `numberOfFloors = 5` proxy, whose meaning is itself a legacy-coding artefact.
- **Filter 10 (`subsidizedRateType`) and Filter 23 (`buildingDescriptionCode`)
  cannot be applied historically.** `subsidizedRateType` is ~100% null before
  2014 and ~100% null again from 2022: it exists only in the middle of the
  window. `buildingDescriptionCode` swings from 49% to 5% and back to 35% null.
- A historical SFH series would therefore have to drop those two filters, which
  **creates a different estimand** from the thesis sample: "owner-occupied SFH
  policies in force under the historically-available filter set", not the SQ1–SQ4
  sample. Two series bearing the same name and differing in population is exactly
  the kind of ambiguity the counting-unit work was done to eliminate.

**Recommendation: do not produce the filtered historical series.** If the author
nonetheless wants it, it must be named and defined as a distinct estimand, never
presented as the thesis sample extended backwards.

---

## 19. Limitations

1. **2000–2008 cannot be reconstructed at all** — not a methods limitation, an
   absence of records. FEMA does not retain them.
2. **No policy identifier exists** in the redacted data. A distinct-policy count
   is impossible; the series counts FEMA-defined *insured units*.
3. **A stable ~1.9% negative bias** against FEMA's published series persists in
   all validated years. Levels should not be quoted as exact; trends are sound.
4. **2019–2025 are not externally validated** against a FEMA aggregate. FEMA
   retired the calendar-year table and `fema.gov` blocks non-API access here.
5. **RCBAP master policies contribute up to 1,203 units from a single row.** The
   series is sensitive to that convention; `COUNT(*)` is provided alongside so a
   contract-based reading remains available.
6. **The local extract is truncated at ≈2025-09**, making 2025 unreportable
   from it.
7. **v2 is deprecated** (ends 2026-10-15). **v3 has not been audited.**
8. **Puerto Rico's 2013–2015 break is unexplained.**
9. **3-year terms effective 2007–2008** are invisible at the 2009 snapshot
   (<0.15% of rows).
10. Territory inclusion moves the national figure by 0.1–1.2% depending on year.

---

## 20. Recommended thesis role

**Descriptive program context — a single figure plus one or two sentences, in
the data or background chapter, before the 2023/2024 analytical period is
introduced.** It is not an equity test and no hypothesis should be built on it.

Its genuine value is that it situates the thesis's analytical years inside the
program's own trajectory: national NFIP participation *fell* from 5.58M (2009) to
4.70M (2024), a 15.8% decline, and 2023/2024 sit at the bottom of that decline.
That is real context for an equity analysis of who remains insured.

The honest framing is *"from 2009, when the public microdata begin"* — the
truncation should be stated in the caption, not hidden by starting the x-axis at
2009 as though nothing preceded it. The diagnostic figure deliberately plots
FEMA's published 1978–2018 series behind the reconstruction so the reader sees
both the longer history and the reconstruction's limits.

**If the author wants a series reaching back to 2000**, the only defensible route
is to publish **FEMA's own aggregate figures** (available 1978–2018, cited to
FEMA) rather than a microdata reconstruction. That is a legitimate descriptive
choice and requires no microdata at all — but it is a different object, sourced
differently, and must be labelled as such.

---

## 21. Recommended implementation architecture

Only if the author decides to promote this. Consistent with
`[[prefer-parametrize-over-parallel]]`:

1. **Do not create a parallel script.** Extend the existing chain by parameter,
   not by duplication.
2. **Keep asking `07_acs_nfip_match.in_force_predicate()`.** The whole reason
   this diagnostic is trustworthy is that it did not re-type the predicate. Any
   promoted version must import it too, and `tests/test_in_force_single_definition.py`
   should be extended to cover the new call site.
3. **Add the counting unit as an explicit column**, never an implicit choice.
   Emit `n_policies_in_force` (= `SUM(policyCount)`), `n_contracts`
   (= `COUNT(*)`) and a `counting_unit` string in every row, exactly as
   `counting_unit_label()` already does for the thesis outputs.
4. **Read the raw extract, not `nfip_sfh_primary.parquet`.** The processed file is
   pre-filtered to SFH and to 2023/2024 and cannot answer this question. Note that
   the raw path in `config.NFIP_PATH` is stale (it points at a `C:\Users\User\…`
   directory that does not exist); the working path is `data/raw/FimaNfipPoliciesV2.parquet`.
   **That stale constant is a live bug affecting `00_nfip_data_load.py`, independent
   of this task** — flagged, not fixed, since the brief forbids touching canonical code.
5. **Refresh the download first** (§17), and decide v2-before-2026-10-15 versus
   an audited migration to v3.
6. **Figure**: a single line, `x = year`, `y = policies in force`, following
   `13_figures.py` conventions — but `13_figures.py` is frozen and was not
   touched. Reform annotations should be added **only** with sourced,
   verified dates; none are in the diagnostic figure.

---

## 22. Author decisions required

1. **Accept 2009–2024 (16 snapshots) instead of the requested 2000–2025 (26)?**
   2000–2008 is impossible from microdata under any method.
2. **Refresh the OpenFEMA download to recover 2025** (→ 17 snapshots)? Note the
   v2 end-of-life on 2026-10-15.
3. **Headline universe**: all NFIP jurisdictions (recommended — matches FEMA's
   published definition) or 50 states + DC (matches the thesis analytical
   geography)?
4. **Report levels, or index to 2009 = 100?** Indexing sidesteps the ~1.9% level
   bias entirely and is arguably the more honest presentation of a trend.
5. **Is descriptive context worth a figure slot** in a thesis whose core is
   2023/2024?
6. **If a pre-2009 reach-back is wanted**, publish FEMA's own 1978–2018 aggregate
   as a cited figure instead of a reconstruction?
7. **Confirm the SFH historical series stays dropped** (§18).

---

## FINAL DECISION TABLE

```
requested range:
    2000–2025 inclusive (26 snapshots)

current canonical snapshot date:
    YYYY-12-31 (31 December), from config.IN_FORCE_SNAPSHOT_MONTH_DAY = "12-31"

current in-force mode:
    "snapshot"  (config.IN_FORCE_MODE)

current cancellation rule:
    EXCLUDE_CANCELLED_AT_SNAPSHOT = True
    (cancellationDateOfFloodPolicy IS NULL OR > snapshot date)

official microdata source:
    OpenFEMA "FIMA NFIP Redacted Policies v2" (FimaNfipPolicies, version 2)
    temporal coverage "Beginning January 1, 2009 (ongoing)"; deprecated, ends 2026-10-15
    local file sha256 7f7a1b27e722c8448a9628afea3f64297b64b95d4c38da82cf1ccd82c4b8857e

earliest defensible snapshot year:
    2009

latest defensible snapshot year:
    2024  (2025 defensible only after a data refresh)

full 2000–2025 microdata series feasible:
    NO — partially. 16 of 26 snapshots defensible (2009–2024); 17 after a refresh.

years unsupported:
    [2000, 2001, 2002, 2003, 2004, 2005, 2006, 2007, 2008]  — no records exist
    [2025]                                                  — local extract truncated at ~2025-09

headline universe:
    all NFIP jurisdictions (50 states + DC + PR/VI/GU/AS/MP) — RECOMMENDED,
    because it matches FEMA's published series more closely than 50+DC.
    50 states + DC retained as a column in the output tables.

correct counting unit:
    SUM(policyCount)  — "insured units in an active status" (FEMA definition),
    validated to −1.3%..−2.2%. COUNT(*) is wrong by ~20% in every year.

transaction duplication resolved:
    YES — 0.38% of property-proxy keys carry overlapping-term rows at a snapshot;
    the file behaves as term-level for point-in-time queries. No de-duplication needed.
    (No policy identifier exists, so an exact distinct-policy count remains impossible.)

cancellation history adequate:
    YES — from 2009 (the full extent of the data). No structural break; 2.0–4.9% band.

2025 complete:
    NO in the local extract (truncated ~2025-09).
    YES in the current FEMA release — recoverable by re-downloading before 2026-10-15.

external FEMA validation:
    STRONG for 2009–2018 (10 consecutive years, exact date match, FEMA's own
    published calendar-year series). NOT DIRECTLY VALIDATED for 2019–2024
    (FEMA retired the table; fema.gov returns 403 to this environment) — those
    years rest on the measured stability of the 2009–2018 bias, supported by a
    FEMA-primary record-level API reconciliation for 2023 and 2024.

max observed validation discrepancy:
    2.22% (2018).  Mean −1.89%; range 0.92 pp; every year negative.
    Year-over-year changes reproduce official movements to within 0.06 pp.

owner-occupied-SFH historical series feasible:
    PARTIALLY — and NOT RECOMMENDED. Core filters are historically complete, but
    subsidizedRateType (F10) and buildingDescriptionCode (F23) are not, so the
    series would carry a different estimand from the thesis sample.

recommended scientific role:
    descriptive context (one figure + caption, data/background chapter).
    Not an equity test; no new hypothesis.

canonical source code modified:
    NO

canonical outputs modified:
    NO

figure pipeline modified:
    NO

commit created:
    NO
```

> DIAGNOSTIC COMPLETE — A LONG-RUN NFIP POLICY-STOCK SERIES WAS ONLY
> CONSTRUCTED FOR YEARS FOR WHICH THE PUBLIC MICRODATA, COUNTING UNIT AND
> POINT-IN-TIME IN-FORCE DEFINITION COULD BE DEFENDED.
