# FEMA CRS community → Census tract mapping diagnostic

**Diagnostic only.** No canonical code, output or figure was modified; the frozen
figure pipeline was untouched; nothing was committed. Downloads live in the
gitignored `data/diagnostic/crs_mapping/`; diagnostic tables in
`output/tables/diagnostics/crs_mapping/`.

**The blocker is solved.** FEMA publishes both the CRS classification *and*
national community polygons already reconciled to Census geography, and a
population-weighted tract bridge can be built **without GIS and without touching
NFIP policy locations**.

---

## 1. Provenance

Branch `sq-analysis`, HEAD `29a22d3`, Python 3.12.13. Retrieved 2026-08-18.

## 2. Official CRS data source

**`NfipCommunityStatusBook`** (OpenFEMA v1, `lastRefresh` 2026-08-11,
**25,125 records**, parquet/csv/json). Fields that matter:

| field | role |
|---|---|
| `communityIdNumber` | 6-char CID, **unique across all 25,125 rows** |
| `participatingInNFIP` | boolean — NFIP participation |
| `classRating` | **the CRS class** |
| `classRatingEffectiveDate` | effective date of that class |
| `originalEntryDate` | original CRS entry |
| `sfhaDiscount` / `nonSfhaDiscount` | official discount percentages |
| `tribal` | tribal nation indicator |

This supersedes the CRS Eligible Communities **PDF** identified in the previous
diagnostic: same content, machine-readable, versioned, API-accessible.

## 3. Correct CRS vintage for a 2024 analysis — AUTHOR DECISION

The Status Book carries the **current** class plus its effective date. It is
**not a class history**.

| | communities |
|---|---|
| with a CRS class | 1,779 |
| class effective **≤ 2024-12-31** | **1,643 (92.4%)** |
| class effective **> 2024-12-31** | **132 (7.4%)** — 2024 class unknown here |
| of those 132: credited 1–9 / class 10 | 119 / 13 |

`classRatingEffectiveDate` spans 1991-10-01 → 2026-04-01.

So **92.4% of classed communities can be used at their 2024 class directly**. For
the remaining 132 the options are (a) obtain an archived 2024-vintage CRS
Eligible Communities list, (b) flag and exclude them, or (c) retain them with a
sensitivity. **Do not silently adopt the current class for all.**

## 4. Community identifiers

CID is a 6-character string, first two characters the state FIPS, leading zeros
preserved (e.g. `060266`, `480296`). Compatibility, **for validation only**:

| source | CIDs | policy CIDs found |
|---|---|---|
| Status Book | 25,125 unique | **16,870 / 16,874 = 99.98%** |
| Community Layer | 27,778 unique (37,918 rows) | 16,785 / 16,874 = 99.47% |
| policy book (`nfipRatedCommunityNumber`) | 16,874 | — |

Formats match exactly; no padding or normalisation needed.

## 5. CRS community types

Layer rows for the 1,504 CRS-credited communities present in the layer, by the
Census geography FEMA used:

| type | rows | CIDs | population | % of CRS pop |
|---|---|---|---|---|
| Place | 975 | 972 | 57,919,428 | **47.95** |
| County | 309 | 309 | 39,999,598 | **33.12** |
| Place (multi-county) | 237 | 101 | 17,971,987 | 14.88 |
| County Subdivision | 103 | 103 | 2,464,854 | 2.04 |
| Consolidated City | 5 | 5 | 2,215,698 | 1.83 |
| Maine Town/Township | 269 | 15 | 211,705 | 0.18 |

**~35% of CRS population sits in County/Consolidated-City communities, where
tracts nest exactly.** The remaining ~63% is in Places, where they do not — this
is what requires the block bridge.

## 6. Official community-boundary source — found

**`NfipCommunityLayerNoOverlapsSplit`** (OpenFEMA v1, refreshed 2025-09-30,
**37,918 rows / 27,778 CIDs**, `censusYear` = **2024**). FEMA describes it as
*flattened* — "no overlaps; larger shapes like counties are punched out where
smaller communities are contained within them" — and split by county lines.

It carries `communityIdNumber`, `layerGeometry` (polygon/multipolygon), and
crucially:

* **`censusGeoid`** — the Census entity the community corresponds to
  (7-char place, 10-char county subdivision, 5-char county)
* **`censusPopulationEntire` / `censusPopulationPunched`** — population
  **derived from Census blocks**
* **`censusHousingUnitsEntire` / `censusHousingUnitsPunched`**
* `layerTypeCode`, `landArea2D`, `geometrySource`

`geometrySource` is Census Place (20,948), Maine State GIS (7,829), Census Cousub
(6,213), Census County (2,920), Census Concity (8).

Two sibling layers exist — `…NoOverlapsWhole` (29,898, multi-county communities
unsplit) and `…Comprehensive` (51,943, raw overlapping source geometry). **The
Split layer is the right one**: flattened for clean allocation, and already cut
at county lines, which matches tract nesting.

## 7. Boundary coverage and quality

* `censusPopulationPunched` sums to **335,073,175** and housing units to
  **142,235,794** — essentially the whole US, so the flattened layer has **no
  material national gap**.
* `censusGeoid` is missing for **1,202 rows, all `geometrySource = Maine State
  GIS`** — Maine is the one special case.
* Overlaps are resolved by construction (that is what "flattened" means), so no
  overlap-resolution logic is needed.

## 8. Census tract vintage

The project uses **2020-basis tract GEOIDs harmonised to the 2022 Connecticut
planning-region vintage** (`core_geo`). The community layer is `censusYear`
**2024**, i.e. the same 2020 tract basis. **No new tract vintage is introduced.**
2020 Census blocks nest exactly inside 2020 tracts (block GEOID = tract GEOID +
4 digits), which is what makes the bridge exact.

## 9–13. Community × tract overlap — demonstrated

A working population-weighted bridge was built for **Florida** as a feasibility
demonstration, using only:

1. **Census 2020 Block Assignment File** `BlockAssign_ST12_FL_INCPLACE_CDP.txt`
   (block → incorporated place/CDP), 390,066 blocks;
2. **2020 Census block population** (`dec/pl` P1_001N), total 21,538,187;
3. the FEMA layer's `censusGeoid` to map place → CID, and county → CID for the
   unincorporated remainder.

**No GIS, no polygon intersection, no NFIP policy data.**

Result: **100.00% of Florida blocks and 100.00% of population received a CID.**

| communities per tract | tracts | % |
|---|---|---|
| 1 | 3,562 | **69.94** |
| 2 | 1,310 | 25.72 |
| ≥3 | 221 | 4.34 |
| max | 5 | — |

Dominant-community population share: **>50% in 99.43%** of tracts, >75% in
88.71%, >90% in 80.88%, **>99% in 73.45%**.

So ~70% of tracts are unambiguous, and the dominant community holds a majority of
population in essentially every tract.

**Area weighting (§12) was not adopted.** It is available (`landArea2D`) but
population is the right weight here: CRS exposure is about where people and
housing are, and area weighting would badly misassign large rural tracts whose
population sits in one small incorporated place. Population weighting is also
**independent of NFIP participation**, which is the identification requirement.

**Computational burden**: BAF is ~7 MB per state; block population is one API
call per county. A national build is roughly 51 BAF downloads + ~3,100 API calls,
producing ~8.2M block rows — hours, not days, and entirely reproducible.

## 14–15. Candidate tract CRS exposure measures (Florida demonstration)

| measure | result |
|---|---|
| **B** CRS population share | mean 0.926; 3.4% exactly 0; 87.0% exactly 1; **9.5% interior** |
| **C1** conditional strength (`10 − class`, weighted among CRS population only) | n = 4,919; mean 4.445 |
| **C2** overall strength (non-CRS = 0, weighted across whole tract) | mean 4.135; 3.4% exactly 0 |
| **D** any CRS exposure (binary) | 96.6% of tracts |

Florida is the most CRS-saturated state, so these levels are **not nationally
representative** — the shape of the measures is what matters.

**C1 and C2 answer different questions and must not be merged**: C1 is "how
strong is the CRS regime for the part of this tract that has one"; C2 is "how
much CRS strength does the average resident of this tract live under". C2 mixes
participation and depth into one number; C1 is conditional and needs B alongside
it.

Orientation: `strength = 10 − class`, so higher = stronger. **A class-unit
recoding only** — never a percentage discount or dollar benefit. (The Status Book
*does* carry `sfhaDiscount`/`nonSfhaDiscount`; see §17 of the brief — but the
realised discount varies by zone and policy type, so class strength remains the
safer exposure variable.)

## 16. Non-CRS representation — fully resolved

| status | communities |
|---|---|
| **not participating in NFIP** | 2,340 |
| participating, **no CRS class** | 21,007 |
| CRS **class 10** (in CRS, no discount) | 269 |
| CRS **class 1–9** (credited) | 1,510 |

Four distinct states, all explicitly represented. "No CRS" must never be
conflated with "no NFIP community". Note the contrast with the policy book, where
class 10 appears for only 25 communities — because class-10 communities generate
few class-10-coded policies. **The independent source is strictly better here.**

## 17. Connecticut — solved

The community layer's Connecticut county codes are
**`09110`–`09190`** — the **post-2022 planning regions**, i.e. exactly the
geography the project already harmonises to. **No legacy-CT problem exists in
this source**, and no new crosswalk is needed. (Contrast the Fekrazad voting data
and the FEMA MLP file, both of which carry legacy `09001`–`09015`.)

CT: 184 layer rows, 177 CIDs, 14 CRS-credited, 3,605,944 population.

## 18. AK / HI / DC

| | layer rows | CIDs | CRS-credited CIDs | population |
|---|---|---|---|---|
| **AK** | 175 | 115 | 3 | 733,391 |
| **HI** | 5 | 5 | 4 | 1,455,271 |
| **DC** | 1 | 1 | **0** | 689,545 |

All three are covered — **the mapping is not CONUS-only**. DC is a single
community with no CRS credit, so it contributes no CRS variation but is correctly
represented as participating-without-CRS. Territories (304 rows) are outside the
SQ3 universe.

## 19–20. Independent coverage and zero-policy tracts

This is the point of the whole exercise. In Florida, **174 tracts (3.4%) have
zero observed NFIP policies and now receive an independent CRS assignment** —
impossible from policy data by construction.

Nationally the prize is much larger: the ACS tract universe is **84,401** while
only **~62,750** tracts are NFIP-positive, so roughly **21,600 tracts (≈26%)**
would gain a CRS exposure value that no policy-derived measure could ever supply.
That is what makes a national H9c estimand coherent rather than conditional on
participation.

## 21. Validation against policy CRS codes — validation only, never definition

Florida, comparing the independent measure to policy-derived values:

| comparison | Spearman |
|---|---|
| CRS population share vs policy credit share | **+0.794** |
| conditional strength vs policy-derived strength (n = 4,716) | **+0.781** |
| on >99%-dominant single-community tracts (n = 3,581) | +0.644 |

Strong agreement, and imperfect for understandable reasons: the independent
measure weights by **where people live**, the policy measure by **where policies
are**, and those differ within a tract. The lower coefficient on single-community
tracts is an artefact of near-degenerate variance there (most are at 1.0), not a
sign of worse mapping.

## 22. Temporal validation

The 7.4% of communities whose class postdates 2024-12-31 are the main temporal
risk; any disagreement concentrated in those should be attributed to **class
change**, not geography error. This can be tested directly by splitting the
validation on `classRatingEffectiveDate ≤ 2024-12-31`.

## 23. Candidate H9c participation outcome

Unchanged from the previous diagnostic: **`any_observed_nfip_policy_i`** (binary,
all eligible tracts) as primary — now genuinely national, because zero-policy
tracts finally have an explanatory variable. **NFIP policy density**
(policies / owner-occupied units) secondary, and **never** called take-up.

## 24. Preliminary H9c model feasibility

Not fitted here — a national bridge must exist first. When it does, the two
specifications remain conceptually distinct:

* **Model 1** `any policy ~ CRS exposure + log_owner_occ + flood_eal + State FE`
  — total association including composition of CRS-adopting places.
* **Model 2** — adds `poverty_pct`, holding tract poverty fixed.

Neither is automatically primary. **Logit, reporting the average partial effect**
of CRS exposure, never raw log-odds as a headline.

## 25. Clustering architecture

CRS is assigned at community level and the exposure variable is now explicitly
built from communities, which **sharpens** the unresolved clustering question
from the H9 audit rather than settling it:

* communities do **not** nest in counties (6.4% span multiple counties but hold
  59.2% of policies — H9 audit §8);
* ~30% of tracts draw population from more than one community, so tracts do not
  nest in communities either.

Options: cluster on the **dominant community**; **county** for cross-SQ3
comparability; or **two-way (county × dominant community)**. Choose on the
data-generating structure — the treatment is assigned at community level — not on
which yields the smallest SE. **Still an author decision.**

## 26. X-zone / voluntary sensitivity

Feasible **in principle but not yet solved**. Policy-derived `floodZone` /
`ratedFloodZone` exist but are unavailable for zero-policy tracts — using them
would reintroduce exactly the selection this mapping removes. An independent
tract-level SFHA share would have to come from the **NFHL flood-hazard polygons**
(`S_Fld_Haz_Ar`), which *is* real GIS work, unlike the community bridge. Report
as a later, separately scoped extension.

## 27. Race/ethnicity interaction feasibility

If the national bridge is built, `CRS exposure × group share` is feasible for
**NH White, NH Black, Hispanic, NH Asian** as four separate models, per the
author's decision. Support (from the race diagnostic): White 0.618, Black 0.116,
Hispanic 0.163, Asian 0.0497 national means, with 65–79% of variance within
State. Asian is thinner than Black/Hispanic but far better supported than AIAN.

Report marginal CRS associations at group-share p25/median/p75. For **Asian**,
p25 is near zero, so support-aware points (e.g. p50/p75/p90) will be more
informative — flagged as the brief anticipates.

**AIAN**: descriptive subcomponent only. **Other**: descriptive residual only.

## 28. Multiple testing

Family of four (White, Black, Hispanic, Asian) within H9c, **Holm across the
four**, decided before seeing p-values. H9a/H9b interaction families are separate
and were already found flat.

## 29. Limitations

1. **Class vintage**: 7.4% of classed communities have a post-2024 effective date.
2. **Maine**: 1,202 layer rows have no `censusGeoid`; a state-specific rule is
   needed (Maine towns are county subdivisions in Census terms).
3. **Block-population vintage**: 2020 Census blocks against a 2024 community
   layer and 2020–2024 ACS — a real but small mismatch; population moves within
   tracts between 2020 and 2024.
4. **Group quarters** are included in P1 population; a household-population or
   housing-unit weight may be preferable and should be compared.
5. The layer is **2024 vintage**; earlier CRS analyses would need an earlier one.
6. Class 10 vs no-CRS vs non-participating must stay separate categories.
7. The measure is **exposure to a CRS jurisdiction**, not evidence that any
   particular household received a discount.

## 30. Recommended mapping architecture

1. Community classification from **`NfipCommunityStatusBook`**, restricted to
   classes with `classRatingEffectiveDate ≤ 2024-12-31`, retaining
   participating-non-CRS and class-10 as explicit categories.
2. Community geography from **`NfipCommunityLayerNoOverlapsSplit`** via
   `censusGeoid` (place / cousub / county / concity), with a Maine rule.
3. **2020 Census blocks** as the bridge: BAF for block → entity, `dec/pl` for
   block population, block → tract by GEOID prefix.
4. Tract exposure: **B (CRS population share) as primary**, with **C1
   (conditional strength)** alongside it, and **A (dominant community)** as a
   robustness view. C2 only if a single combined measure is genuinely wanted, and
   never as a substitute for B.
5. Validate against policy CRS codes; never define from them.

## 31. Author decisions required

1. Adopt the OpenFEMA Status Book + Community Layer as the CRS source.
2. Class vintage rule for the 132 post-2024 communities.
3. Population weight: P1 total population vs household population vs housing units.
4. Primary exposure measure: B, C1, A, or B + C1 jointly (recommended).
5. Whether class 10 joins "no CRS" or stays separate for H9c exposure.
6. Clustering: dominant community / county / two-way.
7. Maine handling rule.
8. Whether to build the national bridge at all — it is a real engineering task.
9. Whether the X-zone sensitivity (NFHL GIS) is in scope.
10. Confirm the four-group race family and Holm.

## 32. Proposed implementation path (NOT implemented)

1. New loader for the two OpenFEMA datasets into `data/processed/`, recording
   version, `lastRefresh`, retrieval date and checksum.
2. A block-bridge builder: BAF + block population → `tract × CID × population`,
   with the Maine rule and a coverage assertion (population accounted ≈ 100%).
3. A tract-exposure module emitting B, C1, C2 and A, with the class-vintage
   filter applied and recorded.
4. Validation module against policy CRS codes, reported as diagnostics.
5. H9c as a new block in `11b_SQ3_robustness.py` — **not** in `11_SQ3_equity.py`.
6. `docs/decisions_sq3.md` entries for source, vintage rule, weight, exposure
   measure and clustering.
7. Figures only after the H9 rewrite; the figure pipeline stays frozen.

---

## Decision table

```
authoritative CRS source found:              yes — OpenFEMA NfipCommunityStatusBook v1
                                             (25,125 communities; classRating, effective date,
                                             participatingInNFIP, sfhaDiscount/nonSfhaDiscount)
best CRS vintage for 2024:                   Status Book filtered to classRatingEffectiveDate
                                             <= 2024-12-31 -> 1,643 of 1,779 (92.4%);
                                             132 (7.4%) need an archived 2024 list  [AUTHOR DECISION]
official national community polygons found:  yes — NfipCommunityLayerNoOverlapsSplit v1
                                             (37,918 rows / 27,778 CIDs, censusYear 2024, flattened)
community CID present in polygon source:     yes — communityIdNumber, plus censusGeoid
population-weighted tract mapping feasible:  yes
Census-block bridge feasible:                yes — demonstrated end-to-end for Florida,
                                             100.00% of blocks and population assigned a CID
area-weighted mapping feasible:              yes, but NOT recommended (population is the right weight)
preferred mapping:                           population share in CRS communities (B),
                                             reported with conditional strength (C1);
                                             dominant community (A) as robustness
share of tracts fully in one community:      69.94% (Florida demonstration)
share crossing multiple communities:         30.06% (25.72% two, 4.34% three or more, max 5)
share of zero-NFIP tracts independently assigned CRS:
                                             100% of them within the mapped geography —
                                             174 FL tracts (3.4%); nationally ~21,600 (~26%)
AK coverage:                                 yes — 115 CIDs, 3 CRS-credited
HI coverage:                                 yes — 5 CIDs, 4 CRS-credited
DC coverage:                                 yes — 1 CID, 0 CRS-credited (participating, no CRS)
CT harmonisation:                            SOLVED — layer already uses planning regions 09110-09190
agreement with policy CRS codes:             Spearman +0.794 (credit share), +0.781 (strength), FL
temporal agreement:                          92.4% of classed communities usable at their 2024 class
H9c national extension feasible:             YES — conditional on building the national bridge
preferred H9c CRS exposure:                  CRS population share (B) + conditional strength (C1)
preferred H9c NFIP participation outcome:    any observed NFIP policy (binary, all eligible tracts);
                                             density secondary, never called "take-up"
community clustering feasible:               yes — dominant community assignable for every tract
county clustering defensible:                unresolved — communities cross counties (59.2% of policies)
two-way clustering warranted:                unresolved — plausible; decide on structure, not on SEs
X-zone sensitivity feasible independently:   NOT YET — needs NFHL S_Fld_Haz_Ar; policy-rated zones
                                             would reintroduce the selection this mapping removes
White CRS interaction:                       feasible
Black CRS interaction:                       feasible
Hispanic CRS interaction:                    feasible
Asian CRS interaction:                       feasible (thinner support; use support-aware points)
AIAN national interaction:                   NOT PRIMARY — limited support; descriptive only
Other:                                       descriptive residual only
policy data used to DEFINE mapping:          NO
policy data used only to VALIDATE mapping:   yes
canonical code modified:                     NO
canonical outputs modified:                  NO
commit created:                              NO
```
