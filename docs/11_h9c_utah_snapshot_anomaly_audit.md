# UTAH APRIL–DECEMBER 2024 NFIP SNAPSHOT ANOMALY DIAGNOSTIC

**Status:** DIAGNOSTIC ONLY — no canonical code, outputs or figures modified; no commit created.
**Date:** 2026-08-18
**Branch / HEAD:** `sq-analysis` @ `29a22d3` (figure-pipeline technical freeze)

---

## 1. Provenance

| item | value |
|---|---|
| raw NFIP source | `data/raw/FimaNfipPoliciesV2.parquet` (4.73 GB, 81 columns, mtime 2025-05-19) |
| thesis analytical sample | `data/processed/nfip_sfh_analysis.parquet` (30 columns) |
| pre-filtered extract | `data/processed/nfip_sfh_primary.parquet` |
| eligible tract universe | `acs_analysis_2024.parquet` × `nri_flood_index_tract.parquet`, B1 controls complete |
| in-force semantics | `config.py` + `sq2_core.in_force_sql(2024)` |
| filter definitions | `src/00_nfip_data_load.py` (pre-filters), `src/03_nfip_filters_applied.py` (filters 1–26) |
| external validation | OpenFEMA API `v2/FimaNfipPolicies`, queried 2026-08-18 |
| prior diagnostic | `docs/11_h9c_april_vs_december_snapshot_audit.md` |
| tables written | `output/tables/diagnostics/h9c_utah/` (21 files) |

**Path note (pre-existing, not modified).** `config.NFIP_PATH` is an absolute path under
`C:\Users\User\…`, which does not resolve on this machine. Every stage that reads the raw
file therefore depends on that constant being repaired before a rerun. This diagnostic read
the local copy at `data/raw/FimaNfipPoliciesV2.parquet` directly. This is an observation about
the repository, not a change to it.

---

## 2. Exact anomaly to explain

From the prior snapshot-alignment diagnostic, Utah (FIPS `49`) between 2024-04-01 and
2024-12-31 within the thesis analytical population:

- analytical policies **−43.02 %**
- NFIP-positive tract share **−12.15 pp** (84.75 % → 72.60 %)

against a national median state change of −2.46 % (thesis sample) / −1.03 % (all-NFIP).

---

## 3. Canonical snapshot predicate

Re-read from the repository, unmodified:

```
IN_FORCE_MODE                 = 'snapshot'
IN_FORCE_SNAPSHOT_MONTH_DAY   = '12-31'
EXCLUDE_CANCELLED_AT_SNAPSHOT = True

policyEffectiveDate  <= DATE 'd'
AND policyTerminationDate  > DATE 'd'
AND (cancellationDateOfFloodPolicy IS NULL
     OR cancellationDateOfFloodPolicy > DATE 'd')
```

The diagnostic predicate is **string-identical** to `sq2_core.in_force_sql(2024)` at
2024-12-31 and returns **2,463,139** national rows — the canonical count. Boundary rules
(`<=` on effective, `>` on termination and cancellation) were copied verbatim and not altered.

---

## 4. Reproduction of prior result

`utah_reproduction.csv`

| snapshot | analytical policies | positive tracts | zero-policy tracts | positive share | counties with policies |
|---|---|---|---|---|---|
| 2024-04-01 | 4,598 | 600 | 108 | 84.746 % | 27 |
| 2024-12-31 | 2,620 | 514 | 194 | 72.599 % | 26 |

- absolute change **−1,978** policies
- percent change **−43.02 %** (prior diagnostic: −43.02 %)
- positive-share change **−12.147 pp** (prior diagnostic: −12.15 pp)
- 1 → 0 tracts **87**; 0 → 1 tracts **1**

Eligible Utah universe: **708** tracts in **29** counties, identical at both dates by construction.

> **REPRODUCED EXACTLY.** Causal investigation proceeded.

---

## 5. All-NFIP stock April vs December

`utah_universe_comparison.csv`

| universe | 2024-04-01 | 2024-12-31 | change |
|---|---|---|---|
| **A** raw rows in force (all NFIP, all occupancies) | 6,770 | 3,998 | **−40.95 %** |
| **A** insured units `SUM(policyCount)` | 7,393 | 4,601 | **−37.77 %** |
| **B** thesis-filtered rows | 4,713 | 2,650 | **−43.77 %** |
| **C** tract-eligible analytical policies | 4,598 | 2,620 | **−43.02 %** |

**The decline is already fully present in the raw, unfiltered, all-NFIP Utah stock.**
It is not created by the thesis sample definition, by geography, or by the ACS join.

Counting unit, verified for Utah rather than assumed: in the raw file `policyCount` ranges
1–27 with 69 rows > 1 at April (68 at December), so `SUM(policyCount)` is the correct
insured-unit measure for Universe A. In the analytical sample the SFH pre-filter removes
every `policyCount > 1` record (see §15), so one row = one policy there.

---

## 6. Thesis analytical stock April vs December

Universe B falls 4,713 → 2,650 (−43.77 %), i.e. **2.82 pp more** than the raw −40.95 %.
The thesis filters therefore *mildly amplify* an externally-generated decline; they do not
generate it.

---

## 7. Final tract-level H9c stock

Universe C falls 4,598 → 2,620 (−43.02 %), i.e. **0.75 pp less** than Universe B. The tract
eligibility restriction slightly *attenuates* the decline. Positive tracts 600 → 514.

---

## 8. Where the divergence enters

| stage | April | December | change | marginal contribution |
|---|---|---|---|---|
| raw in-force stock (A, rows) | 6,770 | 3,998 | −40.95 % | **−40.95 pp (all of it)** |
| + SFH pre-filter | 5,570 | 3,121 | −43.97 % | −3.02 pp |
| + quality filters 1–12 | 5,492 | 3,111 | −43.35 % | +0.62 pp |
| + explore filters 13–26 (B) | 4,713 | 2,650 | −43.77 % | −0.42 pp |
| + tract eligibility / ACS join (C) | 4,598 | 2,620 | −43.02 % | +0.75 pp |

**Answer: the divergence enters at the raw program stock**, before any thesis processing.
Everything downstream moves the figure by less than 3 pp in total.

---

## 9. Full filter waterfall

`utah_filter_waterfall_april_december.csv` — all 26 canonical filters plus both pre-filters,
in pipeline order, with the snapshot predicate applied first so retention is a within-snapshot
quantity.

Net gap amplification attributable to **all** filters combined: **−2.82 pp**
(−40.95 % at entry → −43.77 % at exit).

Only three steps shift the April/December gap by more than 0.5 pp:

| filter | description | April removed | Dec removed | gap shift |
|---|---|---|---|---|
| P1a | pre-filter `occupancyType IN (1, 11)` | 1,200 | 877 | −3.02 pp |
| 3 | `censusTract` missing | 62 | 5 | +0.54 pp |
| 20 | `primaryResidenceIndicator = false` | 659 | 408 | −0.72 pp |

Fourteen of the 26 filters remove **zero** Utah records at either date. No filter comes close
to explaining a 43 % decline.

---

## 10. Occupancy-type analysis

`utah_occupancy_transition.csv` — raw Utah in-force stock:

| occupancyType | April | December | share Apr | share Dec | % change |
|---|---|---|---|---|---|
| **11** (SFH, post-RR2.0) | 5,570 | 3,121 | 82.27 % | 78.06 % | **−43.97 %** |
| 16 | 452 | 237 | 6.68 % | 5.93 % | −47.57 % |
| 18 | 393 | 356 | 5.81 % | 8.90 % | −9.41 % |
| 12 | 124 | 72 | 1.83 % | 1.80 % | −41.94 % |
| 15 | 70 | 69 | 1.03 % | 1.73 % | −1.43 % |

`occupancyType = 1` is **absent** from the 2024 Utah stock — the state is fully on
post-RR2.0 coding, so the legacy/modern occupancy transition cannot be operating here.
The thesis-relevant code 11 falls −43.97 %, essentially the same rate as the whole state.
**Occupancy coding is not responsible**; occupancy composition is stable to within ~4 pp.

`occupancyType` missingness is 0.000 % at both dates.

---

## 11. Cancellation / termination analysis

Cohorts on the raw Utah stock (lineage-stable records, 366-day terms throughout):

| cohort | rows | insured units |
|---|---|---|
| A active at both dates | 776 | 832 |
| B active April, not December | 5,994 | 6,561 |
| C active December, not April | 3,222 | 3,769 |

Cohort B exits: **5,982 by termination**, only **45 by cancellation**. This is ordinary
policy expiry, not a cancellation event.

`utah_exit_dates.csv` — cohort B termination months:

```
2024-04   1,738  ###########################################
2024-05   2,191  ######################################################
2024-06     264  ######
2024-07     270  ######
2024-08     257  ######
2024-09     370  #########
2024-10     343  ########
2024-11     295  #######
2024-12     254  ######
```

**66 % of all April→December exits terminate in April–May 2024.** The corresponding
*effective* months of the same cohort are April–May **2023**, in exactly matching counts
(1,738 and 2,191). There is no single-day mass termination — the largest single date is
2024-05-05 with 363 — but there is an unmistakable two-month expiry wave.

---

## 12. Effective-date inflows

`utah_effective_date_inflows.csv` — Utah monthly flows, all raw records:

| month | new effective | terminations | net |
|---|---|---|---|
| 2023-01 … 2023-03 | 200 / 298 / 410 | 236 / 272 / 334 | ≈ 0 |
| **2023-04** | **1,853** | 326 | **+1,527** |
| **2023-05** | **2,315** | 277 | **+2,038** |
| 2023-06 … 2024-03 | 200–384 | 200–410 | ≈ 0 |
| **2024-04** | 633 | **1,853** | **−1,220** |
| **2024-05** | 593 | **2,315** | **−1,722** |
| 2024-06 … 2024-12 | 237–381 | 258–384 | ≈ 0 |
| 2025-04 / 2025-05 | 518 / 488 | 633 / 593 | −115 / −105 |

The 2024 termination counts are **exactly** the 2023 effective counts, one year apart
(1,853 and 2,315 in both). Utah's stock did not bleed away gradually: a single one-year
cohort entered in April–May 2023 and left in April–May 2024.

Both mechanisms are present, and they are the same event:

- **unusually high outflow** in April–May 2024 (6.6× the monthly baseline), and
- **low renewal** — the replacement inflow (633 + 593 = 1,226) is only **29 %** of the
  expiring cohort (4,168).

---

## 13. Policy duration / term indicator

Duration is a non-issue. Every cohort is a clean annual term:

| cohort | n | median | p25 | p75 | p99 | ≤30 d | 360–366 d | >400 d |
|---|---|---|---|---|---|---|---|---|
| A both | 776 | 366 | 365 | 366 | 366 | 0.0 % | **100.0 %** | 0.0 % |
| B April-only | 5,994 | 366 | 366 | 366 | 366 | 0.0 % | **100.0 %** | 0.0 % |
| C Dec-only | 3,222 | 365 | 365 | 365 | 365 | 0.0 % | **100.0 %** | 0.0 % |

`policyTermIndicator = 1` for **100 %** of Utah records in every cohort — there is no
variation for the canonical restriction (filter 19) to act on. It removes **zero** Utah
records at either date, and the counterfactual without it is numerically identical
(−43.77 %). **policyTermIndicator is not implicated.**

---

## 14. Rating-method / cohort diagnostics

`rateMethod` is **`RatingEngine` for 100 %** of Utah in-force records at *both* dates.
There is no legacy/RR2.0 rating split in Utah 2024, so no rating-generation transition can
be operating. `rolloverTransferCode` is stable (`N` 91.2 % → 85.9 %; the shift is a
composition effect of the cohort leaving, not a recoding).

The one field that moves sharply is `waitingPeriodType`: `S` 70.68 % → 40.53 %
(−3,076 records), `N` 26.13 % → 54.00 %. The departing 2023 cohort was **87.86 %** type `S`
against **37.33 %** in the contemporaneous baseline cohort. This is a *marker* of the cohort,
not an independent cause — and the repository does not document the code semantics
(`01_nfip_explore.py:378` skips the variable), so no interpretation is offered here.

---

## 15. Condominium / policyCount diagnostics

`utah_policycount_condo.csv`

| snapshot | rows | insured units | rows with `policyCount > 1` | units from them | excess units | of which `occupancyType = 15` | of which `condominiumCoverageTypeCode != 'N'` | of which in thesis occupancy (1/11) |
|---|---|---|---|---|---|---|---|---|
| 2024-04-01 | 6,770 | 7,393 | 69 | 692 | 623 | 69 | 69 | **0** |
| 2024-12-31 | 3,998 | 4,601 | 68 | 671 | 603 | 68 | 68 | **0** |

Multi-unit records are stable (69 → 68) and **every one** is `occupancyType = 15` with
condominium coverage — removed by the SFH pre-filter, and **none** is in the thesis
occupancy set. They cannot drive the analytical decline. The insured-unit and row measures
give −37.77 % and −40.95 % respectively; the gap is entirely this fixed condo block becoming
a larger *share* of a shrinking stock. **Not implicated.**

---

## 16. Missingness shifts

`utah_filter_missingness.csv` — largest shifts across April/December in-force records:

| variable | missing April | missing Dec | pp change |
|---|---|---|---|
| `floodZoneCurrent` | 72.157 % | 57.854 % | −14.303 |
| `buildingDescriptionCode` | 74.372 % | 61.306 % | −13.067 |
| `disasterAssistanceCoverageRequiredCode` | 85.805 % | 78.539 % | −7.266 |
| `waitingPeriodType` | 5.539 % | 10.880 % | +5.341 |
| `censusTract` | 1.211 % | 0.175 % | −1.036 |

All the large shifts are **decreases** in missingness (December data are *more* complete),
and all are composition effects of the 2023 cohort departing. Every variable that actually
gates a filter is either stable or improves: `occupancyType`, `condominiumCoverageTypeCode`,
`policyTermIndicator`, `houseOfWorshipIndicator` and the other indicator fields are
**0.000 % missing at both dates**. A missingness-driven artefact would have to *increase*
December exclusions; the opposite is observed. **Not implicated.**

---

## 17. Geography and ACS matching

`utah_geography_acs_join.csv`

| snapshot | analytical policies | tract missing | tract malformed | tract state ≠ 49 | in ACS universe | outside | distinct tracts | join rate |
|---|---|---|---|---|---|---|---|---|
| 2024-04-01 | 4,713 | 0 | 0 | 0 | 4,598 | 115 | 649 | 97.560 % |
| 2024-12-31 | 2,650 | 0 | 0 | 0 | 2,620 | 30 | 533 | 98.868 % |

Zero missing, zero malformed, zero cross-state tracts at both dates, and the ACS join rate
**improves** by 1.3 pp into December. Geography processing removes *proportionally fewer*
December records. **Geography is not the stage where the divergence enters.**

---

## 18. Tract-level churn

`utah_tract_transition.csv`

| transition | tracts |
|---|---|
| positive → positive | 513 |
| **positive → zero** | **87** |
| zero → positive | 1 |
| zero → zero | 107 |

The 87 flipping tracts are overwhelmingly thin books: median **1** April policy, p90 = 3,
max 16; **59.8 %** held exactly one policy. They are spread across **13 of 29** counties,
not concentrated in one place. Their characteristics are close to the state as a whole
(poverty 10.65 % vs 9.18 %; owner-occupied 961 vs 1,116; FLOOD_EALT 308k vs 464k), i.e.
they are slightly poorer and slightly lower-risk than average, but not a distinct population.

No H9 model was run.

---

## 19. County concentration

`utah_county_transition.csv`

| county | April | December | change | % |
|---|---|---|---|---|
| 49035 | 1,366 | 693 | −673 | −49.27 % |
| 49011 | 720 | 329 | −391 | −54.31 % |
| 49049 | 856 | 465 | −391 | −45.68 % |
| 49043 | 264 | 90 | −174 | −65.91 % |
| 49057 | 372 | 201 | −171 | −45.97 % |

Concentration of the statewide loss: top 1 county **33.4 %**, top 3 **72.3 %**, top 5 **89.5 %**.

This is concentrated, but it tracks Utah's population distribution — the losses sit in the
largest counties and the percentage declines are similar across them (−45 % to −66 %), i.e.
a **statewide proportional** contraction, not a single-county data failure. No county is an
outlier in *rate*.

---

## 20. Community / ZIP concentration

`utah_community_transition.csv`, `utah_zip_transition.csv`

Distinct NFIP communities 188 → 176; distinct ZIPs 192 → 184. The top 3 communities account
for **17.9 %** of the loss and the top 3 ZIPs for **13.0 %** — i.e. the decline is diffuse
across ~180 communities, not confined to one. Identifiers are reliable at both dates
(`nfipRatedCommunityNumber` 0 % missing). These are reported descriptively and are not
treated as causal units.

---

## 21. Monthly 2024 Utah trajectory

`utah_monthly_2024_policy_stock.csv`

| snapshot | raw rows | insured units | thesis rows | eligible policies | positive tracts | units vs Apr-24 |
|---|---|---|---|---|---|---|
| 2023-04-01 | 3,425 | 3,978 | 2,353 | 2,164 | 492 | −46.19 % |
| 2023-12-31 | 6,879 | 7,492 | 4,812 | 4,676 | 601 | +1.34 % |
| 2024-01-01 | 6,880 | 7,493 | 4,813 | 4,677 | 601 | +1.35 % |
| 2024-02-01 | 6,883 | 7,496 | 4,810 | 4,676 | 601 | +1.39 % |
| 2024-03-01 | 6,841 | 7,457 | 4,772 | 4,649 | 600 | +0.87 % |
| **2024-04-01** | 6,770 | 7,393 | 4,713 | 4,598 | 600 | 0.00 % |
| 2024-05-01 | 5,618 | 6,232 | 3,829 | 3,733 | 574 | −15.70 % |
| **2024-06-01** | 4,010 | 4,624 | 2,697 | 2,624 | 522 | **−37.45 %** |
| 2024-07-01 | 4,023 | 4,684 | 2,684 | 2,619 | 522 | −36.64 % |
| 2024-08-01 | 4,014 | 4,675 | 2,671 | 2,611 | 519 | −36.76 % |
| 2024-09-01 | 4,002 | 4,663 | 2,676 | 2,624 | 520 | −36.93 % |
| 2024-10-01 | 4,024 | 4,685 | 2,666 | 2,624 | 516 | −36.63 % |
| 2024-11-01 | 4,033 | 4,702 | 2,666 | 2,630 | 516 | −36.40 % |
| 2024-12-01 | 4,022 | 4,682 | 2,663 | 2,631 | 516 | −36.67 % |
| **2024-12-31** | 3,998 | 4,601 | 2,650 | 2,620 | 514 | −37.77 % |

**The entire divergence occurs in the two months 2024-04-01 → 2024-06-01.** Before it the
series is flat to within 1.4 %; after it the series is flat to within 1.1 % for seven months.
April 1 is the **last** date on the high plateau; December 31 sits on the low plateau.

---

## 22. 2023 comparison

`utah_2023_2024_comparison.csv` — Utah insured units:

| snapshot | insured units |
|---|---|
| 2022-04-01 | 3,796 |
| 2022-12-31 | 3,789 |
| 2023-04-01 | 3,978 |
| 2023-12-31 | 7,492 |
| 2024-04-01 | 7,393 |
| 2024-12-31 | 4,601 |
| 2025-04-01 | 4,571 |

April → December change by year: **2022 −0.18 %**, **2023 +88.34 %**, **2024 −37.77 %**.

There is **no** recurring April→December seasonality in Utah. 2022 is flat; 2023 rises by
88 %; 2024 falls by 38 %. The 2024 fall is the mirror image of the 2023 rise, and the
December 2024 level (4,601) **exceeds** the pre-event baseline (3,796–3,978) — Utah ended
the episode modestly larger than it started, and stayed there through April 2025 (4,571).

**December 2024 is the structurally normal level. April 2024 is the anomalous one.**

Is the 2023 surge itself a data artefact? Three checks say no:

1. **No duplication.** Of the 4,168 bulge records, **0 (0.00 %)** overlap in time with any
   other record sharing the same policy lineage (`originalNBDate` × tract). They are distinct
   insured units, not double-counted renewals.
2. **Genuinely new business.** **87.67 %** of the bulge cohort has
   `originalNBDate == policyEffectiveDate`, versus **19.88 %** in the contemporaneous
   baseline cohort. This was new entry into the program, not re-recorded existing policies.
3. **Distinctive non-renewal.** Only **31.6 %** of bulge lineages have a successor policy at
   expiry, against **80.9 %** for baseline lineages. The cohort entered together and left
   together.

Its composition also differs sharply from the baseline cohort — 86.5 % rated flood zone `X`
(vs 53.7 %), 93.1 % `postFIRMConstructionIndicator = False` (vs 62.4 %), 81.9 % primary
residence (vs 73.4 %) — i.e. a wave of new, largely **outside-high-risk-zone** enrolment.

---

## 23. Source-data completeness

- **No missing months.** Zero months with no new-effective Utah records across 2022-01 … 2025-06.
- **No truncation at either snapshot.** Utah effective dates run 2009-01-01 … 2025-11-09 and
  termination dates 2010-01-01 … 2026-11-09; 4,609 Utah records terminate after 2025-06-30.
  The extract extends far beyond both candidate dates.
- **Internal identity holds.** April–May 2023 new business (4,168) equals April–May 2024
  terminations (4,168) exactly.
- **The surge is Utah-specific, not a national extract fault.** Measuring each state's
  April–May 2023 new business against its own baseline:

| state | baseline median monthly new | Apr–May 2023 ratio |
|---|---|---|
| **UT** | 286 | **7.29×** |
| ND | 428 | 1.82× |
| MT | 294 | 1.72× |
| MN | 530 | 1.67× |
| WY | 130 | 1.59× |

All-state median **1.00×**, p95 **1.69×**, maximum outside Utah **1.82×**. Utah is four
times more extreme than any other state. A file-level or ingestion-level defect would not
select one state this cleanly.

---

## 24. OpenFEMA validation

`utah_openfema_validation.csv` — five narrow queries against
`https://www.fema.gov/api/open/v2/FimaNfipPolicies` (same dataset version as the local
extract), 2026-08-18:

| check | local | OpenFEMA | match |
|---|---|---|---|
| UT effective 2023-04-01…2023-05-31 | 4,168 | **4,168** | ✔ |
| UT effective 2023-08 (baseline month) | 264 | **264** | ✔ |
| UT effective 2024-04-01…2024-05-31 (replacement inflow) | 1,226 | **1,226** | ✔ |
| UT terminations 2024-04-01…2024-05-31 (cohort expiry) | 4,168 | **4,168** | ✔ |
| UT effective 2022-04-01…2022-05-31 (prior-year control) | 603 | **603** | ✔ |

**All five match exactly.** The live FEMA source independently confirms the April–May 2023
surge, its absence in the same calendar window of 2022 (603 vs 4,168), the matched
April–May 2024 expiry, and the undersized replacement inflow. The local extract is not
incomplete or corrupted, and the event is present in FEMA's own current data.

*(The API notes that v2 is deprecated from 2026-10-15 in favour of `nfip-redacted-policies-v3`;
v2 was queried deliberately because it is the version the thesis extract was drawn from. No
new dataset was downloaded and nothing was promoted into the canonical pipeline.)*

---

## 25. Most likely classification of anomaly

> **A. REAL PROGRAM-STOCK CHANGE.**

The evidence is convergent and the alternatives are individually excluded:

| candidate | verdict | decisive evidence |
|---|---|---|
| real point-in-time stock change | **CONFIRMED** | present at full magnitude in raw all-NFIP stock; confirmed by live OpenFEMA |
| thesis sample filter interaction | excluded | all 26 filters together shift the gap by 2.82 pp of 43 |
| termination/cancellation concentration | *is the mechanism, and it is ordinary expiry* | 5,982 terminations vs 45 cancellations; matched 1-year cohort |
| coding change | excluded | `rateMethod` 100 % RatingEngine, `policyTermIndicator` 100 % = 1, `occupancyType = 1` absent, at both dates |
| geography issue | excluded | 0 missing/malformed tracts; ACS join rate *improves* 97.56 % → 98.87 % |
| tract assignment issue | excluded | same eligible universe; 87 flips are 1-policy tracts across 13 counties |
| occupancy/product/rating cohort | excluded | code 11 falls −43.97 %, the same rate as the state |
| local extract incompleteness | excluded | no missing months, extract runs to 2026; 5/5 OpenFEMA matches |
| `policyCount` / condo master policies | excluded | 69 → 68 stable, all `occupancyType = 15`, none in thesis occupancy |
| missingness shift | excluded | missingness *falls* into December; filter-gating fields 0 % missing at both dates |

**Mechanism.** Roughly 3,600 excess new NFIP policies (4,168 written against a ~286/month
baseline) entered Utah in April–May 2023 as one-year terms, predominantly new business in
flood zone `X`. They expired in April–May 2024 and only ~30 % renewed. Utah's stock therefore
sat at ~7,400 insured units from mid-2023 through 2024-04-01 and returned to ~4,600 by
2024-06-01, where it remained through April 2025.

**Cause of the 2023 surge: EXTERNAL EXPLANATION REQUIRED.** The data isolate the timing
(April–May 2023), the population (new business, largely zone `X`, primary residences,
`waitingPeriodType = S`), the geography (statewide, diffuse across ~180 communities,
concentrated in the largest counties in proportion to population) and the outcome
(~70 % non-renewal at expiry). Attributing *why* requires verification against sources
outside this dataset and is deliberately not attempted here.

---

## 26. Implication for H9c snapshot choice

**The Utah anomaly does not favour April. If anything it counts mildly against April.**

1. **The December figure is not distorted.** December 2024 measures Utah at its
   structurally normal level (4,601 units, against a 2022 baseline of ~3,790 and an
   April-2025 level of 4,571). It is the **April** figure that captures a transient,
   one-off, one-year cohort at the last moment before it expired.
2. **Neither date is wrong**, because both correctly describe the stock in force on their
   own date. But a snapshot chosen to represent the ordinary state of the program is better
   served by December.
3. **One state must not drive the national choice.** Utah is 708 of 82,913 eligible tracts
   (0.85 %) and 2,620 of 2,413,252 December analytical policies (0.11 %). Its influence on
   any national H9c estimate is negligible either way.
4. The prior diagnostic's conclusion is unaffected: national agreement between the dates is
   97.61 % (κ 0.9349) and the H9c APEs are sign-stable with |difference| ≤ 0.0025.

Therefore the **October 2024 CRS + 2024-12-31 policies** pairing recommended in the prior
diagnostic remains the better option, and the Utah outlier does not disturb it. Had the
outlier gone the other way — a December artefact — this would have been a genuine argument
for April; it does not.

**Reporting recommendation.** Whichever date is fixed, Utah's April–May 2023 enrolment
episode is worth one footnote wherever state-level NFIP participation is described, because
a reader comparing Utah across vintages will otherwise see an unexplained 40 % swing.

---

## 27. Remaining uncertainty

1. **The cause of the April–May 2023 surge is unresolved** and deliberately so
   (§26 of the brief). It is characterised but not explained.
2. **`waitingPeriodType` code semantics are undocumented** in this repository, so the
   strongest single marker of the cohort (87.9 % type `S`) cannot be interpreted.
3. **Lineage matching is approximate.** `originalNBDate` × tract is a constructed key,
   not a FEMA policy identifier — the raw file has no stable cross-term policy ID. The
   duplication and renewal rates in §22 are therefore accurate to within the resolution of
   that key (99.95 % of Utah records carry `originalNBDate`; 3,253 distinct lineages across
   4,168 bulge rows implies some lineages hold several records).
4. **OpenFEMA v2 is frozen at 2026-06-01 and deprecated from 2026-10-15.** The validation
   is sound today but is not repeatable indefinitely against that endpoint.
5. **Whether other states hold smaller versions of the same pattern** was checked only via
   the April–May 2023 intensity ratio (max elsewhere 1.82×), not exhaustively.
6. `config.NFIP_PATH` does not resolve on this machine (§1) — unrelated to the anomaly, but
   it blocks any rerun of stages 00–03 until repaired.

---

## 28. Author decision required

| # | decision | recommendation |
|---|---|---|
| 1 | Accept the classification **REAL PROGRAM-STOCK CHANGE** | yes — raw stock + live FEMA both confirm it |
| 2 | Does Utah change the April-vs-December choice? | **no** — it mildly reinforces December |
| 3 | Footnote the Utah episode wherever state NFIP participation is reported | recommended |
| 4 | Pursue the external cause of the April–May 2023 surge | optional; a separate verification step, not a blocker |
| 5 | Repair `config.NFIP_PATH` before any rerun of stages 00–03 | separate housekeeping item |
| 6 | Keep these 21 diagnostic tables, or discard | author's call; none is canonical |

---

## Tables written (all diagnostic, none canonical)

`output/tables/diagnostics/h9c_utah/`

```
utah_universe_comparison.csv                    utah_reproduction.csv
utah_filter_waterfall_april_december.csv        utah_filter_counterfactuals.csv
utah_monthly_2024_policy_stock.csv              utah_2023_2024_comparison.csv
utah_policy_characteristics_april_december.csv  utah_occupancy_transition.csv
utah_exit_dates.csv                             utah_effective_date_inflows.csv
utah_filter_missingness.csv                     utah_tract_transition.csv
utah_county_transition.csv                      utah_community_transition.csv
utah_zip_transition.csv                         utah_geography_acs_join.csv
utah_snapshot_boundary_sensitivity.csv          utah_policycount_condo.csv
utah_state_context_ranking.csv                  utah_2023_surge_state_context.csv
utah_openfema_validation.csv
```

---

## Final decision table

```
prior Utah anomaly reproduced:            yes -- exactly (-43.02%, -12.147 pp)
Utah April analytical policies:           4,598
Utah December analytical policies:        2,620
analytical policy change:                 -43.02%
positive-tract-share change:              -12.147 pp  (84.746% -> 72.599%)
all-NFIP insured-unit April count:        7,393   (6,770 raw rows)
all-NFIP insured-unit December count:     4,601   (3,998 raw rows)
all-NFIP change:                          -37.77% insured units / -40.95% rows
drop already present in raw all-NFIP:     yes -- in full
main stage where divergence enters:       raw stock (before any thesis processing)
largest responsible filter:               none -- all 26 filters together shift the
                                          April/December gap by only 2.82 pp of 43;
                                          largest single step is the SFH pre-filter
                                          occupancyType IN (1,11) at 3.02 pp
occupancy coding responsible:             no -- occupancyType 11 falls -43.97%, the
                                          same rate as the state; occupancyType 1 is
                                          absent from Utah 2024; 0.000% missing
termination/cancellation surge:           yes -- termination, not cancellation
                                          (5,982 terminations vs 45 cancellations);
                                          66% of exits fall in April-May 2024
low renewal/inflow:                       yes -- replacement inflow 1,226 against
                                          4,168 expiring (29%); bulge lineages renew
                                          at 31.6% vs 80.9% baseline
policyTermIndicator implicated:           no -- 100% = 1 in every cohort; removes
                                          zero Utah records at either date
ratingMethod/cohort implicated:           no -- rateMethod is RatingEngine for 100%
                                          of records at both dates
policyCount/condo master policies:        no -- 69 -> 68 stable, all occupancyType 15,
                                          none in the thesis occupancy set
missingness shift implicated:             no -- missingness FALLS into December;
                                          all filter-gating fields 0.000% missing
geography/tract join implicated:          no -- 0 missing/malformed/cross-state
                                          tracts; ACS join rate improves 97.56% ->
                                          98.87%
county concentration:                     top 1 33.4% / top 3 72.3% / top 5 89.5%,
                                          but rates are uniform (-45% to -66%) --
                                          a proportional statewide contraction
month where major divergence begins:      2024-04 -> 2024-06 (complete within two
                                          months; flat before and after)
similar April->December pattern in 2023:  no -- 2022 -0.18%, 2023 +88.34%,
                                          2024 -37.77%; no recurring seasonality
one-day snapshot boundary artifact:       no -- Mar31/Apr1/Apr2 differ by <=15 rows
                                          and 0 tracts; Dec30/Dec31/Jan1 by <=3 rows
local source-data incompleteness:         no -- no missing months, extract runs to
                                          2026-11 terminations, internal identity
                                          (2023 effectives == 2024 terminations) holds
live OpenFEMA validation needed:          yes -- run to settle real-vs-artefact
live OpenFEMA consistent with local data: yes -- 5 of 5 targeted queries match exactly
best classification:                      REAL PROGRAM-STOCK CHANGE
Utah anomaly threatens April snapshot:    mildly -- April captures a transient one-year
                                          cohort at the last moment before expiry
Utah anomaly threatens December snapshot: no -- December measures Utah at its
                                          structurally normal level (4,601 vs a 2022
                                          baseline of ~3,790 and April 2025 of 4,571)
implication for April-vs-December:        favors December (weakly); Utah is 0.85% of
                                          eligible tracts and 0.11% of December
                                          analytical policies, so the national choice
                                          should not turn on it either way
external explanation required:            YES -- for the cause of the April-May 2023
                                          enrolment surge only; the surge itself is
                                          verified in FEMA's own current data
canonical source code modified:           NO
canonical outputs modified:               NO
figure pipeline modified:                 NO
commit created:                           NO
```

> DIAGNOSTIC COMPLETE — THE UTAH APRIL–DECEMBER 2024 OUTLIER WAS TRACED
> FROM THE RAW NFIP STOCK THROUGH EACH THESIS SAMPLE AND GEOGRAPHY FILTER
> WITHOUT ASSUMING THAT THE OBSERVED DECLINE WAS EITHER A REAL PROGRAM CHANGE
> OR A DATA ARTEFACT.
