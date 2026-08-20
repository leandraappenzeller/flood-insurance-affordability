# How one 2022 thesis policy observation was constructed

**DIAGNOSTIC — NOT FOR THESIS REPORTING**

Companion prose for `19_nfip_2022_snapshot_passport.csv`. Every number below is
taken from that table or from `10_filter_attrition_by_year.csv`; none is
restated from memory.

## The lineage, in one pass

| step | what it is | records |
|---|---|---|
| A | raw OpenFEMA records that are single-family (occupancyType 1 or 11), not a legacy mobile home, and **in force on 31 December 2022** under the project's single in-force predicate | 3,103,753 |
| B | everything stage 00 loaded for the pair [2022, 2023] — a calendar-overlap window, deliberately wider than the snapshot | 9,728,740 |
| C | of B, those in force at the snapshot | 3,103,753 |
| D | after the 26 quality and structural filters, for the whole pair | 8,021,860 |
| E | of D, in force at the snapshot | 2,576,199 |
| J | **the final thesis snapshot**, 50 states + DC | 2,574,051 |
| K | census tracts at J | 71,996 |
| L | counties at J | 2,936 |

A equals C exactly: stage 00's window is a strict superset of the snapshot
candidates, so nothing the snapshot needs was lost at load time
(`06_snapshot_completeness_raw_vs_stage00.csv`).

## What one retained record IS

One record is **one NFIP policy in force at 31 December 2022**, where in force
means

    policyEffectiveDate  <= DATE '2022-12-31'
    AND policyTerminationDate > DATE '2022-12-31'
    AND (cancellationDateOfFloodPolicy IS NULL
         OR cancellationDateOfFloodPolicy > DATE '2022-12-31')

That condition is not written by this audit. It is returned by
`07_acs_nfip_match.in_force_predicate(2022)`, the project's single definition,
and `07_snapshot_predicate_audit.csv` records that the rule is identical for
2022, 2023 and 2024 up to the date substitution.

It is a **stock at an instant**, not a count of policy terms overlapping a
calendar year, and not a household.

## Where the records went

The five filters that removed most, for the 2022 snapshot population:

| filter | rule | removed | share of the snapshot population |
|---|---|---|---|
| 20 | primaryResidenceIndicator = false | 474,945 | 15.4654% |
| 3 | censusTract missing | 15,563 | 0.5014% |
| 24 | rentalPropertyIndicator = true | 11,830 | 0.4568% |
| 15 | construction = true | 7,708 | 0.2501% |
| 14 | condominiumCoverageTypeCode != 'N' | 5,732 | 0.1856% |

## The effective-date question, answered

Filter 1 admits effective dates from `min(YEARS) - 1`, which for the pair
[2022, 2023] resolves to **2021** — the pipeline computes this itself, and the
shadow run printed `policyEffectiveDate < 2021`.

It turns out **no 2021-effective policy is needed**. Of the 2,576,199 filtered
policies in force at 31 December 2022, **100.0% took effect in 2022**, with a
term of exactly 365 days in every case
(`08_2021_effective_policy_recovery.csv`). This is a consequence of the design
rather than a property of 2022: filter 19 keeps annual terms only, so a policy
still in force on 31 December must have begun that same year. The same holds
for 2023 and 2024.

The lower bound is therefore **harmless but not load-bearing**, and the old
comment that "2021 dates are outside the analysis window" is not the reason it
works.

## What is NOT comparable, and must travel with every 2022 number

The 2022 book is **15.55% legacy-rated** (occupancyType = 1, a legacy
`rateMethod`, a populated `subsidizedRateType`); the 2023 and 2024 books are
effectively 100% Rating-Engine. The deductible code menu differs accordingly.
See `13_occupancy_type_transition.csv`, `14_rating_regime_composition.csv`,
`16_deductible_2022_comparability.csv` and issues EQ22-007 / EQ22-008.

No FEMA rollout date is asserted anywhere in this audit: **OFFICIAL TIMELINE NOT
VERIFIED IN THIS AUDIT**. No record is described as having switched rating
method — the data are independent snapshots, not policy histories.
