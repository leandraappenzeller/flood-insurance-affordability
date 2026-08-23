# NFIP LONG-RUN POLICIES-IN-FORCE SERIES

Production implementation of the series whose feasibility was established in
`docs/nfip_long_run_policy_count_feasibility.md`.

| | |
|---|---|
| Stage | `src/15_nfip_long_run_policy_count.py` |
| Tests | `tests/test_nfip_long_run_policy_count.py` (31), `tests/test_in_force_single_definition.py` (19) |
| Outputs | `output/tables/nfip_long_run/` |
| Figure | `output/figures/diagnostics/nfip_policies_in_force_2009_2025.png` (diagnostic only) |
| Branch / HEAD | `sq-analysis` / `29a22d37895ba33ba6aace944702c93ccd76c3ac` (working tree dirty; run with `--allow-dirty`) |
| Run | `python src/15_nfip_long_run_policy_count.py --allow-dirty` |

---

## 1. Purpose

A reproducible annual national count of NFIP policies in force at calendar
year-end, 2009-2025, as **descriptive context** for the thesis. It situates the
2023/2024 analytical period inside the programme's own trajectory. It is not a
hypothesis test, not an equity measure, and not an estimate of any reform's
effect.

The stage answers one question — how large was the NFIP book on 31 December of
each year — and computes nothing else. No ACS, FIAR, income, poverty, premium,
coverage, CRS or NRI quantity is touched.

---

## 2. Why the series begins in 2009

Not a choice, and not a limitation of method. OpenFEMA's v2 policy dataset
declares its temporal coverage as **"Beginning January 1, 2009 (ongoing)"**, and
FEMA states that because of data-retention policy in place before 2009 it does
not hold complete earlier policy records. The local extract contains no record
with an effective date before 2009-01-01: the 2000-2008 snapshots return
**exactly zero rows**, not few rows.

The stage therefore **emits no row at all** for 2000-2008. A zero there would
read as a measurement — "the NFIP had no policies" — when the fact is that the
records do not exist. Every output carries the column
`pre_2009_status = "NOT OBSERVABLE FROM OPENFEMA MICRODATA"` so the absence is
stated rather than inferred from a gap.

`tests::test_no_pre_2009_rows_at_all` fails if a pre-2009 row ever appears.

If a reach-back before 2009 is wanted, the only defensible route is to publish
**FEMA's own aggregate**, which exists from 1978, cited to FEMA — a different
object, sourced differently, and labelled as such.

---

## 3. Data source

Two vintages of one dataset, plus one published aggregate for validation.

| Role | Source | Vintage |
|---|---|---|
| 2009-2024 | `data/raw/FimaNfipPoliciesV2.parquet`, sha256 `7f7a1b27…8857e`, 71,194,889 rows | data as-of ≈ 2025-09 |
| 2025 | OpenFEMA v2 API, `https://www.fema.gov/api/open/v2/FimaNfipPolicies` | dataset **frozen 2026-06-01** |
| Validation | FEMA, *Total Policies in Force by Calendar Year* | published; page since retired |

OpenFEMA v2 is **deprecated: frozen 2026-06-01, withdrawn 2026-10-15**, successor
`nfip-redacted-policies-v3` (not audited here). Every API response is cached to
`data/raw/openfema_v2_api/nfip_snapshot_partitions.json`, and that cache is
hashed into the run manifest — which is what keeps the 2025 figure reproducible
after the endpoint disappears. The canonical raw extract was **not** overwritten;
the refreshed source is a separate, separately-provenanced artefact.

The bulk v2 file could not be re-downloaded in this environment (`fema.gov`
returns HTTP 403 to everything except its JSON API), so the API was used as the
refreshed source. No third-party mirror, aggregator or archive of the microdata
was used at any point.

---

## 4. Counting unit

**`SUM(policyCount)`.** FEMA's data dictionary defines the field as:

> "Insured units in an active status. A policy contract ceases to be in an active
> status as of the cancellation date or the expiration date."

Re-verified in production at 2024-12-31 over all 3,633,372 active rows:

| Property | Value |
|---|---|
| minimum | 1 |
| maximum | **1,203** |
| null / zero / negative / non-integer | **0 / 0 / 0 / 0** |
| rows with `policyCount = 1` | 3,560,715 (98.000%) |
| rows with `policyCount > 1` | 72,657 (**2.000%**) |

The stage **stops the run** if any null, zero, negative or non-integer value
appears among active rows: the headline is a sum of this field, and publishing
it without understanding such values would be unsound.

**Where the large values come from.** Descriptive, not a filter:

| occupancyType | condo code | rows | Σ policyCount |
|---|---|---|---|
| 15 | **A** (RCBAP) | 72,415 | 1,134,485 |
| 15 | H | 139 | 3,401 |
| 15 | L | 103 | 273 |

These are Residential Condominium Building Association Policies — one contract
insuring an entire building, up to 1,203 units in a single row. They are counted
as the units they insure and are **never filtered**:
`tests::test_no_filter_excludes_multi_unit_records` forbids the exclusion
idioms, and `tests::test_policycount_gt_1_records_are_not_dropped` proves a
250-unit record survives the pipeline intact. Dropping them would remove
condominium households from a national count.

---

## 5. Why row count is incorrect

Against FEMA's published series, over the ten overlapping years:

| Counting unit | Mean deviation | Max abs deviation |
|---|---|---|
| **`SUM(policyCount)`** | **−1.887%** | **2.220%** |
| `COUNT(*)` (rows) | −19.900% | 20.327% |

`COUNT(*)` is wrong by about a fifth in **every single year** — not on average,
in each one. The row count is nonetheless retained in every output as
`active_rows`, together with `policies_per_active_row` (1.224 in 2009 rising to
1.305 in 2025, as the condominium share of the book grows), because a reader
must be able to see the gap rather than take the headline on trust.

`tests::test_row_count_is_carried_but_is_not_the_headline` asserts
`policies_in_force > active_rows` in every observed year.

---

## 6. Point-in-time snapshot definition

Asked of the project's single definition,
`07_acs_nfip_match.in_force_predicate`, through a checked wrapper. The condition
is **not written out** anywhere in stage 15. Resolved configuration:

```
IN_FORCE_MODE                 = "snapshot"
IN_FORCE_SNAPSHOT_MONTH_DAY   = "12-31"
EXCLUDE_CANCELLED_AT_SNAPSHOT = True
```

giving `YYYY-12-31` for each year and the predicate

```sql
policyEffectiveDate  <= DATE 'YYYY-12-31'
      AND policyTerminationDate  > DATE 'YYYY-12-31'
      AND (cancellationDateOfFloodPolicy IS NULL
           OR cancellationDateOfFloodPolicy > DATE 'YYYY-12-31')
```

The diagnostic and the canonical helper **agree**; no divergence was found, so
no stop condition was triggered.

The stage is registered in `tests/test_in_force_single_definition.py` as a
**wrapper owner** with four call sites, and it refuses to run at all under
`IN_FORCE_MODE = "window"`, which does not define a stock.

**The OData problem, and how it is prevented from drifting.** The API speaks
OData, not SQL, so the rule must exist in a second syntax. `_api_snapshot_filter`
builds the OData filter and then **asserts that the canonical SQL predicate
contains the matching clauses** — same snapshot date, same three conditions,
same cancellation handling. If 07 or config changes in a way the translation does
not follow, the run raises instead of the API quietly answering a different
question.

**Boundaries are tested on records placed exactly on them** (synthetic fixture,
snapshot 2020-12-31):

| Record | In force? |
|---|---|
| terminates **on** 2020-12-31 | no — the term provides no cover that day |
| terminates 2021-01-01 | yes |
| effective **on** 2020-12-31 | yes |
| effective 2021-01-01 | no |
| cancelled **on** 2020-12-31 | no |
| cancelled 2021-06-01 | yes |

---

## 7. De-duplication decision

**None applied, deliberately.**

`id` is a per-row UUID — 71,194,889 distinct values across 71,194,889 rows — and
no policy number survives redaction. The feasibility work measured
simultaneously-active rows per property proxy at **0.38%**, so at a point-in-time
snapshot the file behaves as term-level rather than transaction-level. Collapsing
rows would invent a key the data does not contain.

The production data did not contradict that finding, so no stop condition fired.
`tests::test_identical_records_are_both_counted` puts two byte-identical in-force
records in the fixture and requires both to be counted;
`tests::test_the_stage_performs_no_distinct_or_dedup` forbids `DISTINCT`,
`drop_duplicates` and `GROUP BY id` in the stage.

---

## 8. 2009-2024 local-data coverage

Computed in **one pass** over the 4.7 GB parquet — all sixteen years evaluated as
`FILTER` clauses in a single grouped aggregate, with only the four columns the
rule and the unit need projected. Runtime **9 seconds**. Sixteen separate scans
would have read the file sixteen times for no gain.

Every year: all **51** of the 50 states + DC present, none missing.

---

## 9. 2025 source-completeness problem

The local extract is right-censored. Measured directly against the refreshed
source rather than asserted:

| Effective month | Local extract | API | Local as % of API |
|---|---|---|---|
| 2025-06 | 373,954 | 374,404 | **99.88%** |
| 2025-07 | 396,468 | 397,256 | **99.80%** |
| 2025-08 | 337,440 | 355,463 | 94.93% |
| 2025-09 | 174,467 | 348,323 | **50.09%** |
| 2025-10 | 25,281 | 324,277 | **7.80%** |
| 2025-11 | 230 | 248,979 | **0.09%** |
| 2025-12 | 4 | 229,494 | **0.00%** |

The extract is essentially complete through July 2025 and then collapses. A
2025-12-31 snapshot taken from it would have reported roughly 3.37 million
policies — a fabricated ~28% one-year crash. `tests::test_the_local_extract_is_
never_used_for_2025` asserts the local pass stops at 2024.

---

## 10. Refreshed 2025 source

The OpenFEMA v2 API, same dataset version as the local extract, later vintage
(frozen 2026-06-01). It clears the completeness gate:

- the dataset is frozen at **2026-06-01 > 2025-12-31**;
- records exist with effective dates **well past** the target — 229,494 in
  December 2025 and 181,162 as late as June 2026;
- no collapse is present anywhere near the target date.

**How the snapshot is computed through an API that cannot scan.** A whole-table
`policyCount > 1` filter is shed by the endpoint (HTTP 503), but the same filter
inside an effective-date window is fast. So:

```
SUM(policyCount) = COUNT(*) + Σ (policyCount − 1)  over  policyCount > 1
```

with the second term accumulated over 48 monthly effective-date partitions — 48
months because the Flood Insurance Application offers a 3-year term as well as
the annual one, so a policy effective up to three years earlier can still be in
force.

**The partitioning proves its own completeness.** The partition row-counts are
summed and compared against an independently obtained total for the same
snapshot. Both required years returned **`partition_residual_rows = 0`**: the
windows demonstrably covered every active record. The page walk is likewise
checked against the count the API reported for the same filter, so a short read
raises rather than silently undercounting.

**Result: 2025-12-31 = 4,585,586 policies in force** (3,514,264 active rows).

---

## 11. 2024 source bridge

The 2025 value comes from a different vintage than 2009-2024, so it is a splice
and was gated.

**The gate was fixed before the comparison was run**, and is recorded in the code
and the manifest as `VINTAGE_BRIDGE_MAX_ABS_PCT = 0.10` with its rationale: the
series is read for year-over-year movement, and the smallest |YoY| it carries is
0.16 pp (2024). A vintage difference an order of magnitude below that cannot
alter the sign or magnitude of any reading taken from the series, so it is a
revision rather than a version break.

| 2024-12-31 | Local vintage | API vintage | Difference |
|---|---|---|---|
| `SUM(policyCount)` | 4,698,874 | 4,697,854 | **−1,020 (−0.02171%)** |
| `COUNT(*)` | 3,633,372 | 3,632,185 | −1,187 (−0.03267%) |

**Gate passed** at roughly one-fifth of its tolerance.

The design requires one bridge year. **Eight were obtained** (`--api-all-years`),
because checking eight overlapping years is strictly stronger evidence than
checking one:

| Year | Local | API | Δ policies | % Δ |
|---|---|---|---|---|
| 2009 | 5,578,527 | 5,578,537 | +10 | +0.00018 |
| 2010 | 5,531,703 | 5,531,716 | +13 | +0.00024 |
| 2011 | 5,541,087 | 5,541,100 | +13 | +0.00023 |
| 2012 | 5,511,575 | 5,511,588 | +13 | +0.00024 |
| 2013 | 5,468,043 | 5,468,059 | +16 | +0.00029 |
| 2014 | 5,310,805 | 5,310,822 | +17 | +0.00032 |
| 2015 | 5,109,739 | 5,109,755 | +16 | +0.00031 |
| **2024** | **4,698,874** | **4,697,854** | **−1,020** | **−0.02171** |

Every year passes; residual 0 in all eight. The pattern is itself informative:
the settled years agree to **+0.0002-0.0003%** — a handful of policies out of five
million — while 2024, the most recent year the local extract saw, differs by an
order of magnitude more and in the opposite direction. That is exactly the
signature of ordinary OpenFEMA revision: late-reported transactions and
retroactive cancellations continue to arrive for a year or two after a snapshot
and then settle. The two sources are the same statistical object, and no full
single-vintage recomputation was required.

The cross-check stopped at 2015: the endpoint began shedding load on 2016, and
the optional phase has a wall-clock budget (`API_OPTIONAL_BUDGET_S = 900`) so
best-effort evidence cannot consume unbounded time. 2016-2023 are recorded in the
manifest as `cross_check_years_unavailable`. This narrows the cross-check; it
does not touch the deliverable, because the required years are fetched first and
must succeed or stop the run.

`tests::test_the_gate_rejects_a_material_vintage_difference` feeds the gate a 4%
difference and requires it to fail, so the gate is demonstrably not decoration.

---

## 12. Final 2009-2025 series

Counting unit `SUM(policyCount)`; snapshot `YYYY-12-31`; all NFIP jurisdictions.

| Year | Policies in force | Active rows | Policies/row | YoY | Index (2009=100) | Source |
|---|---|---|---|---|---|---|
| 2000-2008 | *no row* | — | — | — | — | not observable |
| 2009 | **5,578,527** | 4,558,689 | 1.224 | — | 100.00 | local |
| 2010 | **5,531,703** | 4,521,238 | 1.223 | −0.84% | 99.16 | local |
| 2011 | **5,541,087** | 4,545,313 | 1.219 | +0.17% | 99.33 | local |
| 2012 | **5,511,575** | 4,516,209 | 1.220 | −0.53% | 98.80 | local |
| 2013 | **5,468,043** | 4,474,435 | 1.222 | −0.79% | 98.02 | local |
| 2014 | **5,310,805** | 4,323,563 | 1.228 | −2.88% | 95.20 | local |
| 2015 | **5,109,739** | 4,147,047 | 1.232 | −3.79% | 91.60 | local |
| 2016 | **5,015,294** | 4,070,782 | 1.232 | −1.85% | 89.90 | local |
| 2017 | **5,031,275** | 4,107,115 | 1.225 | +0.32% | 90.19 | local |
| 2018 | **5,064,010** | 4,142,156 | 1.223 | +0.65% | 90.78 | local |
| 2019 | **5,012,143** | 4,095,634 | 1.224 | −1.02% | 89.85 | local |
| 2020 | **4,966,746** | 4,044,668 | 1.228 | −0.91% | 89.03 | local |
| 2021 | **4,860,194** | 3,932,610 | 1.236 | −2.15% | 87.12 | local |
| 2022 | **4,730,372** | 3,735,515 | 1.266 | −2.67% | 84.80 | local |
| 2023 | **4,691,489** | 3,661,194 | 1.281 | −0.82% | 84.10 | local |
| 2024 | **4,698,874** | 3,633,372 | 1.293 | +0.16% | 84.23 | local |
| 2025 | **4,585,586** | 3,514,264 | 1.305 | −2.41% | 82.20 | **API** |

All 17 requested snapshots are observed. Structural checks pass in every year:
`policies_in_force > 0`, `active_rows > 0`, `policies_in_force ≥ active_rows`,
`policies_per_active_row ≥ 1`. Violations would stop the run rather than be
clamped — a stock below its own row count means the counting unit broke, and
quietly repairing it would hide exactly that.

**Reproduction of the feasibility diagnostic: 16 of 16 years exact**, zero
difference in both policies and rows (`nfip_diagnostic_reproduction.csv`). A
mismatch is a hard stop.

---

## 13. Year-over-year changes

Formed from the unrounded integers, then rounded once for presentation, so a
reader who re-derives a change from the published levels gets the published
change (`tests::test_yoy_is_consistent_with_the_published_levels`).

The book **falls 17.8% from 2009 to 2025** (index 82.20), and the decline is not
smooth: a plateau to 2013, a sharp two-year drop in 2014-2015 (−2.88%, −3.79%), a
partial recovery in 2017-2018, renewed decline from 2021, a flat 2024 (+0.16%),
and −2.41% in 2025.

`policies_per_active_row` rises monotonically from 1.224 to 1.305 — the
condominium share of the book grows across the period. This is the strongest
practical argument against the row count: a `COUNT(*)` series would understate
the level *and* overstate the decline, because the row-to-unit ratio is drifting.

---

## 14. FEMA published-series validation, 2009-2018

FEMA's *Total Policies in Force by Calendar Year* is measured at calendar
year-end, so the **date difference is zero** for every point; no allowance is
needed.

| Year | Reconstructed | FEMA published | Δ | % Δ | YoY diff (pp) |
|---|---|---|---|---|---|
| 2009 | 5,578,527 | 5,700,235 | −121,708 | −2.135 | — |
| 2010 | 5,531,703 | 5,645,436 | −113,733 | −2.015 | +0.122 |
| 2011 | 5,541,087 | 5,646,144 | −105,057 | −1.861 | +0.157 |
| 2012 | 5,511,575 | 5,620,017 | −108,442 | −1.930 | −0.070 |
| 2013 | 5,468,043 | 5,568,642 | −100,599 | −1.807 | +0.124 |
| 2014 | 5,310,805 | 5,406,725 | −95,920 | −1.774 | +0.032 |
| 2015 | 5,109,739 | 5,205,094 | −95,355 | −1.832 | −0.057 |
| 2016 | 5,015,294 | 5,081,470 | −66,176 | −1.302 | +0.527 |
| 2017 | 5,031,275 | 5,133,785 | −102,510 | −1.997 | **−0.711** |
| 2018 | 5,064,010 | 5,178,978 | −114,968 | −2.220 | −0.230 |

**Levels:** mean −1.887%, range −1.302% to −2.220%, max absolute 2.220%. Every
year negative, within a 0.92 pp band.

**Movements:** nine comparisons, mean −0.012 pp, median +0.032 pp, **max absolute
0.711 pp (2017)**.

> **Correction to the feasibility diagnostic.** That document reported year-over-
> year agreement "to within 0.06 pp", a figure taken from the two years it
> examined (2014, 2015). Measured across all nine comparable years in production,
> the maximum is **0.711 pp**. The two largest, 2016 (+0.527) and 2017 (−0.711),
> partly offset — a level effect concentrated in 2016 that unwinds the following
> year. The conclusion is unchanged, but the earlier figure was narrower than the
> evidence supports and should not be quoted.

---

## 15. Interpretation of the validation, and its limits after 2018

The reconstruction is **not numerically identical** to the published aggregate
and is not described as validated in that sense. The accurate statement is:

> The OpenFEMA point-in-time reconstruction closely reproduces the temporal
> movement in FEMA's published year-end series, while remaining approximately
> **1.3% to 2.2% lower in levels** during the overlapping 2009-2018 validation
> period.

**No calibration factor, no rescaling, no upward correction is applied**, and none
should be. The gap is stable and its direction is consistent; adjusting the
microdata to close it would substitute a published aggregate's level for a
measurement the microdata actually support.

**2019-2025 have no official aggregate comparator.** FEMA retired the
calendar-year table (the URL now redirects to a generic flood-insurance page) and
`fema.gov` returns HTTP 403 to this environment for all HTML and PDF, so the
Watermark quarterly reports — whose fiscal Q1 ends 31 December and would be an
exact-date match — could not be read. No secondary source was substituted. Those
years carry `validation_status = "no official FEMA aggregate located for this
year"`.

What supports them instead is different evidence, not weaker-but-similar
evidence: the 2024 vintage bridge (§11), the record-level agreement between local
and API vintages, and the internal structural checks. This should be stated
plainly rather than blurred into the 2009-2018 claim.

---

## 16. Jurisdiction scope

Not left ambiguous. The all-jurisdiction total covers the 50 states + DC + PR,
VI, GU, AS, MP (plus 127 rows coded `UN`, present only to 2018).

Both definitions are published — `policies_in_force` and
`policies_in_force_50_states_dc` — and the headline is the **all-jurisdiction**
total. That is an evidence-based choice, not an aesthetic one: in **all ten**
validation years the all-jurisdiction total is closer to FEMA's published count
than the 50+DC total is (`fema_published_matches_scope` column). FEMA's own
series evidently includes the territories, and matching FEMA's definition is
worth more than matching the thesis's analytical geography.

The two differ trivially in trend terms — territories are **1.20% of the book in
2009 falling to 0.11-0.24% thereafter** — so the substantive conclusions are
identical under either scope. No author decision is required, though the
alternative is one column away if wanted.

*Caveat:* for 2009-2024 the scope split is computed from the local extract while
the headline for those years is also local, so they are consistent. For 2025 the
split is not computed (it is a local-extract diagnostic and the year is
API-only), and the cells are NA rather than guessed.

---

## 17. Puerto Rico anomaly

Reproduced, quantified, and **not explained**.

| Year | PR policies | PR YoY | PR share of national | PR share of national change |
|---|---|---|---|---|
| 2012 | 57,265 | −4.40% | 1.039% | 8.9% |
| 2013 | 40,027 | **−30.10%** | 0.732% | **39.6%** |
| 2014 | 14,219 | **−64.48%** | 0.268% | 16.4% |
| 2015 | 9,703 | −31.76% | 0.190% | 2.3% |
| 2016 | 7,086 | −26.97% | 0.141% | 2.8% |

Puerto Rico loses about **83% of its observed book across 2013-2015** and its
share of the national total falls from 1.04% to 0.14%. In 2013 it accounts for
**39.6%** of the entire national year-over-year change — materially more than its
size would suggest — and 16.4% in 2014.

No authoritative cause was identified in available data or documentation, so the
row carries `cause_established = False` and is labelled *unexplained*. Inventing
an explanation would be worse than recording the gap. **Puerto Rico is retained**
in the series: an unusual pattern is not grounds for removal, and the 50+DC
column is available for any reader who wants the series without it.

---

## 18. Why no historical thesis-SFH series is produced

The feasibility work established that two thesis filter fields are not
historically usable: `subsidizedRateType` is ~100% null before 2014 and ~100%
null again from 2022, and `buildingDescriptionCode` swings between 49% and 5%
null. Applying the modern filter set backwards would produce a series whose
population changes over time while its name does not.

**No such series is produced, and the filters were not weakened to fabricate a
longer-looking line.** `tests::test_no_sfh_series_file_is_written` and
`tests::test_the_sfh_check_is_a_safety_check_not_a_series` enforce this — the
latter fails if the SFH function ever grows a `yoy` or index column.

**What is produced is a counting-unit safety check**, and only that. Within the
thesis SFH universe (`occupancyType ∈ {1, 11}`), `policyCount` is exactly 1 in
**16 of 16 years**, so `COUNT(*) ≡ SUM(policyCount)` there. The national
counting-unit finding therefore does **not** reach back into SQ1-SQ4: those
analyses count contracts and units identically, because the SFH filter is
precisely what removes condominium master policies. The equivalence is a property
of the filter, not of the NFIP book, and it is re-measured rather than assumed.

---

## 19. Reproducibility and provenance

`output/tables/nfip_long_run/provenance.json` (and the same manifest at
`output/tables/provenance/nfip_long_run_policy_count_manifest.json`) records the
dataset name, version and temporal coverage; the local path and SHA-256; the API
endpoint, request count, cache path and **cache SHA-256**; the FEMA aggregate
source and values; the in-force mode, snapshot dates and counting-unit label for
every year; the vintage gate and whether it passed; git commit and working-tree
state; environment; runtime; and every output path.

It records explicitly that **pre-2009 microdata are unavailable**, with the
reason.

The run was made with `--allow-dirty` because the working tree contains
uncommitted work, and the manifest says so: these outputs correspond to the
recorded commit **plus** uncommitted changes and must not be cited as
reproducible from that commit alone.

`--offline` reproduces a previous run from the cache alone, refusing to make a
request — the mode that will still work after 2026-10-15.

---

## 20. Limitations

1. **Levels sit 1.3-2.2% below FEMA's published series** throughout the validated
   period. Trends are sound; levels should not be quoted as exact.
2. **2019-2025 have no official aggregate validation** (§15).
3. **No policy identifier exists**; the series counts FEMA-defined insured units,
   and a distinct-policy count is impossible from redacted data.
4. **2025 is a different vintage** from 2009-2024. The bridge shows the
   difference is ~0.02%, but it is not zero.
5. **RCBAP master policies contribute up to 1,203 units from one row**, and their
   share is growing (`policies_per_active_row` 1.224 → 1.305). The series is
   sensitive to that convention; `active_rows` is published alongside.
6. **OpenFEMA v2 is withdrawn 2026-10-15.** After that the 2025 figure is
   reproducible only from the cached artefact. **v3 has not been audited**, and
   moving to it is not a drop-in substitution.
7. **Puerto Rico's 2013-2015 break is unexplained** and contributes ~40% of the
   2013 national change.
8. **3-year terms effective 2007-2008** cannot be observed at the 2009 snapshot
   (<0.15% of rows).
9. The 2025 jurisdiction split is not computed.
10. `config.NFIP_PATH` is stale (it points at a `C:\Users\User\…` directory that
    does not exist). This stage resolves the extract itself and does **not**
    repair the constant — that is `00_nfip_data_load.py`'s business, and fixing
    it here would edit a file this analysis has no reason to touch. It remains a
    live bug for that stage.

---

## 21. Recommended thesis use

**Descriptive context: one figure and a short paragraph, in the data or
background chapter, before the 2023/2024 analytical period is introduced.**

The defensible statement is that national NFIP participation fell about 18%
between 2009 and 2025, and that the thesis's analytical years sit near the bottom
of that decline — real context for an equity analysis of who remains insured.

The caption should say the series begins in 2009 **because the public microdata
begin there**, not present 2009 as the start of anything real.

**Do not** use this series to infer causal effects of Risk Rating 2.0, policy
attrition caused by pricing reform, affordability effects, or any treatment
effect. RR 2.0 phases in across 2021-2023 and the series does decline over that
window, but a national time series with no control group identifies nothing.
Any discussion of reform timing must remain explicitly descriptive. The manifest
carries this as an `interpretation_guard` so the constraint travels with the
data.

**This is not the CER.** CER is a tract-level 2023→2024 change measure,
`(P_2023 − P_2024) / P_2023`, computed inside the thesis analytical panel. This is
a national all-NFIP stock at annual snapshots. Different population, different
unit, different years. **It is also not the thesis analytical sample**, which is
owner-occupied single-family and roughly half the size: at 2023-12-31 the
all-NFIP stock is 4,691,489 insured units against 2,497,756 rows in the analytical
sample after filtering, and 2,280,321 in the matched tract panel.

---

## 22. Remaining author decisions

1. **Is the figure worth a slot** in a thesis whose core is 2023/2024?
2. **Levels or index?** Publishing `index_2009_100` sidesteps the 1.9% level bias
   entirely and is arguably the more honest presentation of a trend. Both columns
   are in the output.
3. **Pre-2009 reach-back**: publish FEMA's own 1978-2018 aggregate as a separately
   cited figure, or start the visual at 2009?
4. **Should the 2025 point be published at all**, given it is the only
   different-vintage year? The bridge says yes; the decision is the author's.
5. **Re-download before 2026-10-15?** A refreshed bulk v2 extract would let the
   whole series be recomputed single-vintage, removing limitation 4. After that
   date, only v3 exists — and it is unaudited.

---

## FINAL DECISION TABLE

```
Requested period:
    2009-2025

Supported from OpenFEMA microdata:
    2009-2025 — all 17 snapshots observed

2009-2024 reproduced:
    YES — 16 of 16 years reproduce the feasibility diagnostic exactly (zero
    difference in policies and rows)

Primary counting unit:
    SUM(policyCount)  ("insured units in an active status", FEMA definition)

COUNT(rows) used as headline:
    NO — retained as the diagnostic column active_rows

Maximum policyCount:
    1,203  (RCBAP condominium master policy, occupancyType 15 / condo code A)

Share policyCount >1:
    2.000% of active rows at 2024-12-31 (72,657 of 3,633,372)

Point-in-time rule:
    effective <= YYYY-12-31 AND termination > YYYY-12-31 AND (cancellation IS
    NULL OR cancellation > YYYY-12-31); asked of
    07_acs_nfip_match.in_force_predicate, never restated

De-duplication applied:
    NO

Local 2025 source complete:
    NO — right-censored; 4 records for December 2025 against 229,494 in the
    refreshed source

Refreshed/live 2025 source obtained:
    YES — OpenFEMA v2 API, dataset frozen 2026-06-01, responses cached and hashed

2025 completeness gate passed:
    YES — freeze date 2026-06-01 > 2025-12-31; records present through 2026-06;
    no collapse near the target date; partition residual 0

2024 local/live bridge:
    SMALL DIFFERENCE — -1,020 policies (-0.02171%), inside a +/-0.10% gate fixed
    before the comparison. Eight bridge years obtained, all passing: 2009-2015
    agree to +0.00018%..+0.00032%, 2024 to -0.02171%. 2016-2023 unavailable
    (endpoint shed load; optional-phase budget exhausted).

Full single-vintage recomputation required:
    NO

2025-12-31 policies in force:
    4,585,586   (3,514,264 active rows)

Final observed years:
    2009-2025 (17 snapshots); 2000-2008 emitted as no row, documented
    NOT OBSERVABLE FROM OPENFEMA MICRODATA

FEMA aggregate validation years:
    2009-2018

Mean level deviation from FEMA:
    -1.887%

Maximum absolute level deviation:
    2.220%  (2018)

Maximum YoY difference:
    0.711 pp  (2017)  — corrects the diagnostic's 0.06 pp, which covered 2 years

2019-2025 official aggregate validation:
    UNAVAILABLE — FEMA retired the calendar-year table; fema.gov returns 403 to
    this environment for all non-API content. No secondary source substituted.

Primary geographic scope:
    ALL NFIP JURISDICTIONS — chosen on evidence (closer to FEMA's published
    series in all 10 validation years); 50 states + DC published as a column

Puerto Rico anomaly reproduced:
    YES — -83% across 2013-2015; 39.6% of the 2013 national change

Cause established:
    NO — unexplained in available data and documentation; PR retained in series

Historical owner-occupied-SFH series produced:
    NO — subsidizedRateType and buildingDescriptionCode are not historically
    usable; only a counting-unit safety check is produced (policyCount == 1 in
    16 of 16 years, so SQ1-SQ4 are unaffected)

Diagnostic figure created:
    YES — output/figures/diagnostics/nfip_policies_in_force_2009_2025.png

Frozen figure pipeline modified:
    NO

SQ1/SQ2/SQ3 outputs modified:
    NO

Canonical raw data overwritten:
    NO — the refreshed source is a separate, separately-provenanced cache

Tests:
    50 passed for this work (31 new in tests/test_nfip_long_run_policy_count.py
    + 19 in tests/test_in_force_single_definition.py).

    Full suite: 2802 passed, 42 failed, 33 skipped, 14 xfailed.
    ALL 42 FAILURES ARE PRE-EXISTING AND UNRELATED. They fall in four files:
      33  test_sq1_regression.py::test_only_declared_changes  — SQ1 artefacts vs
          frozen baseline; the compared files were last written 2026-08-09, ten
          days before this work, and stage 15 writes nothing under output/tables/sq1/
       6  test_sq1_appendix.py — fails because src/11c_SQ3_appendix_fiar_
          decomposition.py (a committed SQ3 file, present at HEAD) matches an
          "exactly one appendix script" assertion. Verified: stage 15 is not in
          the matched list.
       2  test_ct_geography.py — Connecticut panel mapping (n_ct_mapped == 0
          against 716 panel tracts); a data condition, nothing to do with this stage
       1  test_figure_registry.py — src/13_figures.py is byte-identical to HEAD
          and that test reads only that file, so it fails at HEAD

    None of the 42 references stage 15 or any artefact it writes. Not repaired,
    per the no-unrelated-technical-debt instruction — but they are flagged here
    because a suite that is already red cannot certify a later change.

Files staged:
    NO

Commit created:
    NO
```

> NFIP LONG-RUN POLICY SERIES IMPLEMENTATION COMPLETE — THE SERIES USES
> CALENDAR-YEAR-END POINT-IN-TIME SNAPSHOTS AND SUMS FEMA'S `policyCount`
> FIELD RATHER THAN COUNTING RECORDS. PRE-2009 YEARS ARE NOT RECONSTRUCTED
> FROM INCOMPLETE MICRODATA, 2025 IS INCLUDED ONLY IF A COMPLETE OFFICIAL
> OPENFEMA SOURCE PASSES THE SOURCE-VINTAGE BRIDGE, AND THE SERIES IS RETAINED
> AS DESCRIPTIVE NATIONAL CONTEXT RATHER THAN A CAUSAL RR 2.0 ESTIMATE.
