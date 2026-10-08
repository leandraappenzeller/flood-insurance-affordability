# 09 — Why the ratio exceeds 1 in some tracts

**DIAGNOSTIC — NOT FOR THESIS REPORTING.** No ratio was clipped and no tract was
deleted. All 74 cases are listed in `09_ratio_gt1_cases.csv`.

## How often

| denominator | tracts with R > 1 | share of valid tracts | R > 1.25 | R > 1.5 |
|---|---|---|---|---|
| D0 (all owner-occupied) | 28 | 0.03 % | 15 | 10 |
| D1 (owner-occ 1-unit detached) | **245** | **0.30 %** | 138 | 89 |
| D2 (detached + attached) | **74** | **0.09 %** | 35 | 19 |

The 74 D2 cases hold 22,611 policies — **0.9 % of the national count**. They sit
in FL (24), LA (19), TX (15), CA (8), NY (6), MS (1), SC (1). The median R among
them is 1.23, and the median tract has 189 policies.

Note that D1 produces **3.3× as many** impossible ratios as D2. That is
independent evidence that attached 1-unit structures belong in the denominator:
removing them pushes hundreds of tracts above an arithmetic ceiling.

## What explains them

Quantified on the 74 cases; the mechanisms overlap, so the counts are not a
partition.

| mechanism | evidence | cases |
|---|---|---|
| **ACS sampling uncertainty** | R falls to ≤ 1 when D2 is taken at its 90 % upper bound (D2 + MOE) | **64 of 74 (86 %)** |
| **Small denominators** | D2 < 50 units (27 cases), of which D2 < 10 units (7 cases). At D2 = 1 the ratio is arbitrary | 27 |
| **Structure-classification mismatch** | the tract holds more owner-occupied units in *multi-unit* structures than in 1-unit structures — the policies plausibly sit on units ACS classifies as multi-unit (e.g. attached condominium-style stock) | **23** |
| **Genuinely unexplained by the denominator's own uncertainty** | still > 1 at the 90 % upper bound | **10** |

Mechanisms that cannot be ruled out and are *not* separately quantifiable here:

- **Condominium mismatch.** ACS cannot flag condominiums at all (see Phase 13),
  so an owner-occupied attached unit that is legally a condominium is in D2
  while its NFIP policy is excluded from the numerator. This pushes the ratio
  *down*, not up — but the reverse case (NFIP policies on units ACS places in a
  multi-unit structure) pushes it up, and is what the 23 cases above look like.
- **Time-base mismatch.** The numerator is a single instant (2024-12-31); the
  denominator is a 2020–2024 five-year average. A tract that added single-family
  housing late in the window has a denominator that understates its end-of-period
  stock.
- **Second homes.** Coastal Florida and Louisiana, which dominate the list, hold
  owner-occupied stock that is seasonally occupied. The numerator excludes
  non-primary-residence policies, so this works against R > 1 — meaning the
  observed excess is despite, not because of, that filter.
- **Crosswalk allocation.** Policies are apportioned from 2010 to 2020 tracts,
  so a tract's numerator can carry a fractional share of a neighbour's policies.

## Reading

R > 1 is **not** evidence of a coding error: 86 % of the cases are inside the
ACS's own published uncertainty on the denominator, and the arithmetic is exact
in every case (verified against `n_policies_y1`, D0, D1 and D2 in the CSV). It
*is* evidence that the ratio should be read as an approximate relative measure
rather than as a bounded share — which is the same conclusion the terminology
question reaches from the construct side.

**REQUIRES_AUTHOR_DECISION:** whether the 74 cases are retained as-is in
descriptive displays, shown with a note, or discussed only in an appendix.
