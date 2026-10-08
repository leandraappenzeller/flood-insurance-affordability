# 01 — The exact NFIP numerator universe

**DIAGNOSTIC — NOT FOR THESIS REPORTING.** Reconstructed line by line from the
production filter chain on `sq-analysis` at `29a22d3`. No production file was
modified; the in-force predicate was **imported**, never re-written.

## Counting unit — the one definition

| item | value | source |
|---|---|---|
| mode | `snapshot` (point-in-time) | `config.IN_FORCE_MODE` |
| snapshot date, 2024 | **2024-12-31** | `config.IN_FORCE_SNAPSHOT_MONTH_DAY = "12-31"` → `07_acs_nfip_match.in_force_snapshot_date(2024)` |
| cancellation handling | records cancelled on or before the snapshot are **excluded** | `config.EXCLUDE_CANCELLED_AT_SNAPSHOT = True` |
| predicate | `policyEffectiveDate <= DATE '2024-12-31' AND policyTerminationDate > DATE '2024-12-31' AND (cancellationDateOfFloodPolicy IS NULL OR cancellationDateOfFloodPolicy > DATE '2024-12-31')` | `07_acs_nfip_match.in_force_predicate`, reached through `sq2_core.in_force_sql` |
| stated counting unit | "policies in force at 2024-12-31, excluding records cancelled on or before that date" | `07_acs_nfip_match.counting_unit_label(2024)` |

The calendar-year-overlap ("window") mode exists only to reproduce frozen
pre-correction results and was **not** used anywhere in this audit.

## Policy universe — the full restriction chain

Applied in two stages: `00_nfip_data_load.py` builds `nfip_sfh_primary.parquet`
(occupancy + mobile-home screen), `03_nfip_filters_applied.py` applies Filters
1–26 to produce `nfip_sfh_analysis.parquet` (7,696,049 records, all years).

**Universe-defining restrictions** (these decide *what a policy is*):

1. `occupancyType IN (1, 11)` — single-family residence (1 = pre-RR2.0 code,
   11 = post-RR2.0 explicit code).
2. `NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = 5)` plus
   Filter 18 — **mobile homes excluded**.
3. `condominiumCoverageTypeCode = 'N'` — **condominium coverage excluded**.
4. `primaryResidenceIndicator = true` — **primary residences only**.
5. `rentalPropertyIndicator = false`, `tenantIndicator = false` — owner-held,
   non-rental, non-tenant.
6. `stateOwnedIndicator = false`.
7. `regularEmergencyProgramIndicator = 'R'` — regular NFIP program only.
8. `policyTermIndicator = 1` — annual terms only.
9. `buildingDescriptionCode IN (1, 20, 0)` or NULL.
10. `agricultureStructureIndicator`, `houseOfWorshipIndicator`,
    `nonProfitIndicator`, `smallBusinessIndicatorBuilding`, `construction` all
    `false`.

**Data-quality screens** (these do not define the universe but do remove
records): effective date ≥ 2022; term ≤ 366 days; `policyCost > 0`; building
coverage ≤ $250,000 and contents ≤ $100,000; non-missing `censusTract` and
`nfipRatedCommunityNumber`; excluded deductible code H, subsidised rate type E,
rate method I, disaster-assistance code 3, flood-zone nulls without fallback.

Note what is **not** required: there is no filter requiring building coverage
> 0, so a contents-only policy on an owner-occupied SFH survives.

## Reproduction

| quantity | value |
|---|---|
| policies in force 2024-12-31, all geographies | 2,463,139 |
| of which US territories (GU, MP, PR, VI) | 3,189 |
| **50 states + DC** | **2,459,950** |
| canonical panel total (`dyn_panel_tract.n_policies_y1`) | **2,459,950** — exact match |
| numerator retained inside the ACS-valid equity universe | 2,456,101 (99.84 %) |
| tracts with ≥1 policy in the ACS-valid equity universe | 64,015 of 82,386 |
| zero-policy eligible tracts | 18,371 (17,816 of them with a valid D2 > 0) |

The 3,189-policy difference against the all-geography count is **exactly the
territories**, which the canonical 50-states+DC panel excludes. Crosswalk
harmonisation moves policies from 4,743 legacy tract keys (43,073 policies,
Connecticut-dominated) onto 2020 tracts **without changing the total**, which is
why the two figures agree to the policy.

## Numerator restrictions vs ACS matchability

Full table in `01_nfip_numerator_filters.csv`. Summary of the
`ACS_match_possible` column: **YES** for the mobile-home exclusion, the
non-tenant condition and valid-tract; **PARTIAL** for single-family occupancy,
non-rental, building description and the point-in-time status; **NO** for the
condominium exclusion, primary residence, the regular-program restriction, the
annual-term restriction and every quality screen.
