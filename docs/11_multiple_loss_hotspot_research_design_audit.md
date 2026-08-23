# FEMA Multiple Loss Properties / historical repetitive-loss hotspot diagnostic

**Diagnostic only.** No canonical code, output or figure was modified; the frozen
figure pipeline was untouched; nothing was committed; no hotspot indicator was
promoted. Downloaded data lives in the gitignored `data/diagnostic/multiple_loss/`;
diagnostic tables in `output/tables/diagnostics/mlp_hotspots/`.

---

## 1. Provenance

Branch `sq-analysis`, HEAD `29a22d3`, Python 3.12.13.

| | |
|---|---|
| dataset | **NFIP Multiple Loss Properties**, OpenFEMA entity `NfipMultipleLossProperties` |
| version | **v1** |
| publisher | FEMA / Resilience / Federal Insurance Directorate |
| `lastRefresh` | 2026-08-04T22:40:36Z |
| declared `recordCount` | **240,651** — matched exactly on download |
| `asOfDate` in the data | **2026-08-02** (a single value for every record) |
| retrieved | 2026-08-18T07:26:54Z, `…/NfipMultipleLossProperties.parquet` |
| size / sha256 (first 32) | 20,598,605 bytes / `9962c951aeb5e1ea8f2a1afe81ab7042` |
| data dictionary | `https://www.fema.gov/openfema-data-page/NFIP-Multiple-Loss-Properties-v1` |
| field metadata | OpenFEMA `DataSetFields` API — 27 documented fields |

A second, **different** dataset exists and must not be confused with this one:
`IndividualAssistanceMultipleLossFloodProperties` (IHP applicant-level,
1,108,120 records, damage assessed by high-water mark, not NFIP claims).

## 2. Official dataset definition

FEMA: *"structures that have had multiple National Flood Insurance (NFIP) claims
across the history of the program … NFIP-insured structures that fall within the
four categories of Repetitive Loss and Severe Repetitive Loss that FEMA tracks."*

**Selection mechanism** — every one of these must hold before a structure appears:

1. a flood occurs;
2. the structure is damaged;
3. the structure carries NFIP coverage at the time of loss;
4. a claim is filed **and paid** above the relevant threshold;
5. the paid claims reach an RL/SRL classification rule;
6. the classification is **still true as of 2026-08-02** (see §4).

This is therefore **historical NFIP repetitive-loss burden**, never "flood risk",
"flood probability", "flood exposure" or "repeatedly flooded properties". Places
with little NFIP take-up cannot generate MLP records however often they flood.

## 3. Schema audit

27 fields. Missingness and cardinality (240,651 rows):

| field | type | missing % | unique | role |
|---|---|---|---|---|
| `fipsCountyCode` | text | 0.000 | 2,279 | **primary geography** (derived from geocode) |
| `state` / `stateAbbreviation` | text | 0.221 | 55 | geography |
| `county` | text | 0.000 | 1,412 | label (name collisions across states) |
| `zipCode` / `reportedCity` | text | 0.841 / 0.052 | 13,263 / 12,606 | address-reported |
| `communityIdNumber` / `communityName` | text | 0.000 | 8,982 / 7,575 | **NFIP community** |
| `censusBlockGroup` | text | 3.261 | **5,512** | **CORRUPTED — see §6** |
| `nfipRl`, `nfipSrl`, `fmaRl`, `fmaSrl` | boolean | 0.000 | 2 | **the four categories** |
| `asOfDate` | date | 0.000 | **1** | snapshot date |
| `floodZone` | text | 2.331 | 67 | rating zone |
| `latitude` / `longitude` | decimal(9,1) | 0.693 | 296 / 597 | **redacted to 1 dp** |
| `occupancyType` | smallint | 0.005 | 14 | building use |
| `originalConstructionDate` | date | 0.103 | 17,498 | building age |
| `originalNBDate` | date | 0.243 | 18,049 | first policy |
| `postFIRMConstructionIndicator` | boolean | 0.000 | 2 | rating |
| `primaryResidenceIndicator` | boolean | 0.000 | 2 | occupancy |
| `mitigatedIndicator` | boolean | 0.000 | 2 | **substantive status** |
| `insuredIndicator` | boolean | 0.000 | 2 | **substantive status** |
| `totalLosses` | smallint | 0.000 | 47 | **paid claim COUNT since 1978** |
| `mostRecentDateofLoss` | date | 0.000 | 10,379 | **only temporal anchor** |
| `id` | uuid | 0.000 | 240,651 | unique, no duplicates |

**There is no monetary field.** `totalLosses` is a count of paid NFIP claims
> $1,000 since 1978 — FEMA warns it "may be inflated based on incorrectly linked
structures". §33 of the brief (dollar amounts, inflation adjustment) is therefore
moot: no dollar aggregation is possible from this dataset.

## 4. The four RL/SRL definitions

Verbatim from the OpenFEMA field descriptions:

| flag | FEMA definition (abridged) | RL/SRL | true | % |
|---|---|---|---|---|
| `nfipRl` | NFIP **insurance**-related RL: ≥2 claims paid, each >$1,000 (building + contents), in any 10-year period | RL | 219,028 | 91.01 |
| `nfipSrl` | NFIP **insurance**-related SRL: ≥4 claims each >$5,000 with cumulative >$20,000; **or** ≥2 building-only claims cumulatively exceeding the building's market value; ≥2 claims within 10 years; claims within 10 days count as one | SRL | 34,996 | 14.54 |
| `fmaRl` | **Flood Mitigation Assistance (grant)**-related RL: flood damage on 2 occasions where average repair cost ≥25% of structure value at each event | RL | 40,493 | 16.83 |
| `fmaSrl` | FMA (grant)-related SRL: same wording as `nfipSrl` | SRL | 50,131 | 20.83 |

**They are four independent booleans, NOT a categorical, and they are NOT
mutually exclusive.** 14 of 16 possible combinations occur; every record has at
least one flag. Largest cells: `nfipRl` only 69.54%, `nfipRl+fmaRl+fmaSrl` 9.43%,
`nfipRl+fmaRl` 6.16%, all four 4.97%.

Note `nfipSrl` (34,996) and `fmaSrl` (50,131) differ substantially despite
near-identical published wording — the insurance and grant programmes evidently
apply the rule to different universes or vintages. **Do not merge them into one
"SRL" without deciding which programme's definition is meant.**

**Critical caveat, from FEMA's own text**: for `nfipRl` and `nfipSrl`, *"When
mitigated, this value may change from true to false."* The flags are
**as-of-date status, not an immutable historical record**, and a mitigated
structure may lose its flag — and with it, potentially, its place in the dataset.
This materially weakens any claim that the file is a complete history.

## 5. Raw data-quality audit

* duplicate `id`: **0**; exact duplicate rows: **0**
* duplicates on (county, BG, occupancy, losses, construction date, community):
  49,302 — expected, since these are genuinely distinct structures sharing
  coarse attributes; **not** evidence of duplication
* `totalLosses`: min 1, max 63, mean 3.07, median 2; **676 records with exactly 1**
  (a structure with one paid claim satisfying no stated RL rule — worth an
  author query, 0.28% of records)
* `fipsCountyCode`: 238,407 valid 5-digit (99.07%) + **2,244 literal `"Unknown"`** (0.93%)
* latitude/longitude missing 1,667 (0.69%), and **redacted to one decimal place**
  (~11 km). FEMA states the redaction "may result in a point location that exists
  in an incorrect community, county or state". **Unusable for mapping**, and never
  to be aggregated when `fipsCountyCode` exists.

## 6. Geography quality — the decisive finding

**`censusBlockGroup` is corrupted at source by scientific-notation formatting.**

Observed string lengths: 10 → 124,475; 11 → 88,662; **12 → 13,287**; 9 → 6,106;
8 → 273. A valid 2020 block-group GEOID is 12 digits, so only **5.5%** are
well-formed. Actual values:

```
fipsCountyCode  censusBlockGroup
22055           2.2055E+11
40109           4.01091E+11
42029           4.20293E+11
06077           060770051193     <- intact
22011           2.2012E+11       <- county digits ROUNDED to 22012
12067           1.2068E+11       <- county digits ROUNDED to 12068
```

Three consequences:

1. The GEOID is irrecoverable for 94.5% of records — the digits are gone, not
   merely reformatted.
2. The float rounding has **altered county digits** in some rows, so even the
   retained precision is wrong.
3. The 13,287 intact values are exactly those in states whose FIPS begins with a
   leading zero (01–09), which preserved the string form. The usable subset is
   therefore **systematically biased by state** — not a random sample.

Only **5,512 unique** values exist across 240,651 records (the US has ~240,000
block groups), and the BG prefix matches `fipsCountyCode` for just **5.66%** of
rows.

**Verified as upstream, not a download artefact:** the identical corruption
appears in FEMA's parquet, JSON API and CSV distributions.

**Therefore: county (`fipsCountyCode`) is the finest defensible geography.**
Tract- and block-group-level MLP analysis is **not feasible** from the public v1
dataset. `communityIdNumber` (100% present, 8,982 values) is an alternative
non-nested geography worth considering, and is the unit at which CRS is actually
assigned.

## 7. Connecticut

CT records: 3,267, all under **legacy** county FIPS `09001`–`09015` — 2020
vintage, pre-reorganisation. The project's harmonised universe uses planning
regions `09110`–`09190`.

`core_geo.harmonize_ct_tracts` was applied (existing helper, unmodified; no new
crosswalk invented) to the tract implied by the block-group field: 3,250 legacy
values, 2,949 mapped, **301 unmapped**, tract match 95 → 2,740. **But these
numbers are contaminated by the §6 corruption** and should not be relied on.

At **county** level the CT question is simpler and clean: the county FIPS are
legacy, and CT county-level MLP counts cannot be joined to planning-region
geography without an author decision, because `core_geo` explicitly *"does not
map the legacy COUNTY codes … a county-level mapping does not exist"*
(one legacy county distributes across four planning regions). **Connecticut is an
unresolved special case for any county-level MLP indicator.**

## 8. Occupancy crosswalk

MLP uses both the legacy 1–6 and the current 11–19 code sets, as the policy data
do:

| code | FEMA MLP definition | n | % | thesis analogue |
|---|---|---|---|---|
| 1 | Single family residence | 97,273 | 40.42 | **yes — in policy file** |
| 11 | Single-family, excl. mobile home / unit in multi-unit | 100,107 | 41.60 | **yes — in policy file** |
| 2 | 2–4 unit residential | 7,477 | 3.11 | no |
| 12 | Residential non-condo, 2–4 units | 4,670 | 1.94 | no |
| 3 / 13 | Residential >4 / non-condo 5+ units | 3,104 / 1,554 | 1.29 / 0.65 | no |
| 14 | Residential mobile/manufactured | 1,304 | 0.54 | no |
| 15 | Residential condo association | 3,683 | 1.53 | no |
| 16 | Single unit within multi-unit | 786 | 0.33 | no |
| 4 / 18 | Non-residential building | 10,871 / 7,274 | 4.52 / 3.02 | no |
| 6 | Non-residential business | 2,459 | 1.02 | no |
| 17 / 19 | Non-res. mobile / unit in multi-unit | 17 / 60 | ~0 | no |
| missing | — | 12 | 0.005 | — |

The thesis policy file contains **only** codes `{1, 11}` (435,797 and 7,260,252
policies), so **`occupancyType ∈ {1, 11}` is the directly comparable residential
restriction: 195,633 MLP records (82.06%)**.

Two differences remain and must be stated: the thesis population is
**owner-occupied** SFH, while MLP has no owner-occupancy field
(`primaryResidenceIndicator` is about primary residence, not tenure); and the
thesis population is *currently in force*, while MLP is a historical accumulation.

## 9–11. The three populations

| population | n | % of A | nfipRl | nfipSrl | fmaRl | fmaSrl | states | counties | communities | mitigated % | insured % | mean losses |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **A** historical burden (valid county) | 238,407 | 100.0 | 216,804 | 34,823 | 40,433 | 49,934 | 54 | 2,278 | 8,982 | 5.52 | 44.02 | 3.08 |
| **B1** not mitigated | 225,248 | 94.5 | 215,314 | 34,283 | 34,615 | 39,935 | 54 | 2,274 | 8,946 | 0.00 | 44.64 | 2.98 |
| **B2** not mitigated **and** insured | 100,556 | 42.2 | 95,399 | 13,194 | 18,424 | 15,875 | 53 | 1,741 | 5,454 | 0.00 | 100.00 | 2.96 |
| **C** residential SFH (occ 1, 11) | 195,633 | 82.1 | 175,907 | 27,217 | 36,917 | 40,742 | 54 | 2,183 | 8,217 | 6.09 | 45.28 | 3.05 |

Population A excludes only the 2,244 `"Unknown"` county records — a
**measurement-quality exclusion**. Mitigated, demolished and no-longer-insured
properties are **retained**: those are estimand restrictions, not noise.

Note B1 and B2 differ enormously (94.5% vs 42.2%): "unresolved" is entirely
driven by whether current insurance is required. **B1 is the defensible
"unresolved burden" definition**; B2 is "unresolved *and still in the NFIP*",
a much stronger and more selected condition.

## 12. Coverage

54 state-level FIPS present. **All 51 SQ3 jurisdictions have MLP records**
(AK 44, HI 313, DC 27). Territories present: PR 566, VI 314, GU 16 — outside the
SQ3 universe and to be excluded for any SQ3 join. Plus 2,244 `"Unknown"`.

## 13. Temporal structure

`mostRecentDateofLoss` spans **1978-01-26 to 2026-07-21**, with **zero missing**.

| most recent loss ≥ | records | % |
|---|---|---|
| 1990 | 222,541 | 93.3 |
| 2000 | 198,967 | 83.5 |
| 2010 | 144,691 | 60.7 |
| 2015 | 100,706 | 42.2 |
| 2020 | 49,871 | 20.9 |

Decade of most recent loss: 1970s 1,623 · 1980s 14,243 · 1990s 23,574 ·
2000s 54,276 · **2010s 94,820** · 2020s 49,871.

**There is no qualification date and no per-claim date** — only the single most
recent loss. A "legacy vs recent" split is possible on that one field alone, and
a property whose last loss was in 1985 is indistinguishable from one that
qualified in 1985 and has been quiet since. The accumulated stock must never be
described as a 2024 or 2026 incidence.

## 14. State-level burden

| state | MLP | nfipSrl | SRL share % | mitigated % | insured % |
|---|---|---|---|---|---|
| TX (48) | 39,235 | 6,935 | 17.68 | 5.21 | 43.33 |
| LA (22) | 38,549 | 5,430 | 14.09 | 10.93 | 46.85 |
| FL (12) | 33,579 | 5,389 | 16.05 | 3.69 | 58.02 |
| NY (36) | 19,510 | 2,048 | 10.50 | 1.73 | 49.52 |
| NJ (34) | 16,206 | 3,101 | 19.13 | 7.02 | 43.18 |
| NC (37) | 12,268 | 1,571 | 12.81 | 3.16 | 54.14 |
| PA (42) | 9,022 | 1,292 | 14.32 | 5.36 | 29.34 |

**The top 5 states hold 61.7% of all MLP records.**

## 15–17. County measures and denominators

2,278 counties have ≥1 MLP; 2,244 have an ACS denominator. Distribution of MLP
per county: median **11**, p75 39, p90 152, p99 1,652, max 19,904.
**49.2% of counties have ≤10 records.**

Spearman rank correlations:

| | mlp | per 10k occ | per 10k owner | per 1k policy | SRL share | flood EAL |
|---|---|---|---|---|---|---|
| **mlp** | 1.000 | 0.692 | 0.714 | 0.329 | 0.483 | **+0.552** |
| **per 10k occ** | 0.692 | 1.000 | **0.996** | 0.642 | 0.378 | **−0.097** |
| **per 1k policy** | 0.329 | 0.642 | 0.634 | 1.000 | 0.270 | −0.239 |

**Denominator findings.**

* Occupied housing units and owner-occupied units are **interchangeable**
  (ρ = 0.996). Either works; occupied units is the broader, less thesis-specific
  choice. *Caveat: ACS `tenure_total` counts **occupied** units — vacant stock is
  excluded, so this is not "all housing units".*
* The **NFIP-policy denominator is a genuinely different object** (ρ = 0.64 with
  the housing-unit rate) and is **endogenous**: it divides a historical numerator
  by current insurance participation, so a county where NFIP take-up collapsed
  appears more concentrated. Not recommended as primary.
* **The choice of numerator matters more than the choice of denominator**:
  absolute burden correlates **+0.55** with modelled flood EAL, while the
  normalised rate correlates **−0.10**. These are not two views of one concept.

## 18. Small-area stability

| MLP count band | counties | median rate /10k | p95 | max |
|---|---|---|---|---|
| 1–4 | 728 | 2.05 | 10.19 | 36.10 |
| 5–9 | 353 | 4.95 | 27.78 | 61.02 |
| 10–24 | 429 | 8.19 | 50.41 | 107.73 |
| 25–99 | 471 | 16.73 | 114.82 | 257.78 |
| 100+ | 297 | 49.09 | 539.11 | 3,600.00 |

The unfiltered top-10 rate ranking is dominated by very small counties — the
maximum is a county with **126 MLP over 350 occupied units** (3,600 per 10,000).
A support rule is unavoidable **but must be an author decision**: options are a
minimum count for *ranking only*, empirical-Bayes smoothing, or publishing raw
rates with their support shown. No threshold was imposed here.

## 19. Method 1 — empirical percentile

| measure | cut | threshold | counties | share of all MLP |
|---|---|---|---|---|
| absolute burden | top 10% | 150.7 | 225 | **82.5%** |
| concentration | top 10% | 54.07 | 225 | 66.5% |

A percentile cut on the **count** selects large counties; on the **rate** it
selects small ones. Transparent and reproducible, but the cutoff is arbitrary and
it ignores contiguity.

## 20. Method 2 — burden × concentration typology

Top-decile on each axis:

| cell | counties | % of all MLP | median MLP | median rate | median EAL | median poverty | **median CRS credit share** |
|---|---|---|---|---|---|---|---|
| **both (hotspot)** | 112 | **63.3%** | 846 | 133.0 | 2.3e7 | 12.9 | **0.836** |
| high burden only | 113 | 19.2% | 259 | 17.8 | 1.1e8 | 11.5 | 0.522 |
| **high concentration only** | 113 | 3.2% | 64 | 81.4 | 4.4e6 | **16.0** | **0.000** |
| neither | 1,906 | 14.4% | 7 | 4.3 | 8.3e6 | 13.3 | 0.000 |

State composition (derived, **not** imposed):

* **both**: LA 24, FL 18, NC 12, TX 12, NJ 8, MS 7, VA 6 — coastal
* **high burden only**: FL 13, PA 12, NY 11, TX 10, NJ 8, IL 7, CA 5 — large/urban
* **high concentration only**: **WV 15, LA 14, MS 11, VA 9, KY 6, MO 6** — small,
  rural, inland

The third cell is the striking one: small rural counties, **highest poverty
(16.0%)**, and a **median CRS credit share of exactly 0.000**, versus 0.836 in the
large coastal hotspots. That is an equity-relevant contrast that a single scalar
score would have hidden entirely.

## 21. Method 3 — formal spatial statistic

**Not implemented, and not recommended as the primary definition for this thesis.**

If pursued, the standard choices are the local **Getis-Ord Gi\*** statistic
(Getis & Ord 1992; Ord & Getis 1995) and **Local Moran's I / LISA**
(Anselin 1995). Requirements and problems, all of which need decisions:

* **spatial weights**: county queen/rook contiguity or k-nearest-neighbour; the
  choice materially changes results and there is no default;
* **islands and edges**: Alaska boroughs, Hawaii, Nantucket etc. have no
  contiguity neighbours and must be handled explicitly;
* **null hypothesis**: Gi\* tests local clustering against complete spatial
  randomness — a null nobody believes for flood geography, so "significance" is
  weak evidence;
* **multiple testing**: ~3,100 local tests require FDR control;
* **variance instability**: the underlying rate is unstable in small counties
  (§18), which local statistics amplify;
* **interpretability**: "Gi\* z > 1.96" is far harder to defend in a thesis than
  "top decile on both burden and concentration".

Do not invent a bespoke clustering algorithm. If spatial statistics are wanted at
all, they belong in an appendix as corroboration of the §20 typology, not as its
replacement.

## 22. Recommended hotspot architecture

**Recommend Method 2 — the transparent 4-cell typology — as the thesis-facing
definition**, with the three concepts named distinctly and never as synonyms:

| concept | recommended term |
|---|---|
| many MLP records | **historical repetitive-loss burden** |
| many relative to housing stock | **historical repetitive-loss concentration** |
| high on both | **historical repetitive-loss hotspot** |
| spatially clustered high values | **spatial cluster** (appendix only, if at all) |

SRL share is a **descriptor** attached to a cell, not a fourth axis.

**Do not build a weighted composite index.** There is no external basis for the
weights, and §20 shows the two axes point at genuinely different places (ρ with
flood EAL: +0.55 vs −0.10). Summing them would average away the one contrast that
carries the equity story. PCA is no better here: two components with opposite
correlations to flood risk are not one latent construct.

## 23. NRI flood EAL overlap

County-level tract-summed `FLOOD_EALT` (read-only from `08_NRI.py`'s existing
artefact; **not** rerun):

* Spearman(MLP count, EAL) = **+0.552**
* Spearman(concentration, EAL) = **−0.097**
* Spearman(SRL share, EAL) = **+0.211**

Top-decile cross-tab (burden × EAL): 112 counties high on both, **113 high EAL
but not high burden**, **113 high burden but not high EAL**. For concentration ×
EAL only 32 counties are high on both.

So historical NFIP burden and current modelled flood EAL agree only moderately,
and in *rate* terms barely at all. NRI EAL is a **current modelled expected annual
loss** and must not be called future or climate risk.

## 24. Literature validation of the derived geography

The derived geography was produced **without any regional labels**. Compared
afterwards: the "both" cell reproduces the Gulf and South Atlantic coasts
(LA, FL, NC, TX, MS, VA, NJ) that the flood literature repeatedly identifies,
and the "high concentration only" cell reproduces **Appalachia and the rural
Deep South** (WV, KY, MO, MS, LA, VA). That independent reproduction is
reassuring **external validation**; it played no role in constructing the
classification, and no county was coded as "Gulf", "Appalachia" etc.

If regional labels are ever wanted, use authoritative sources (Appalachian
Regional Commission county list, Census regions/divisions, NOAA coastal county
definitions, USGS hydrologic units) — not ad-hoc groupings. Not needed here.

## 25. Future-risk storyline — literature check

**The recalled claim could not be verified, and the leading national study
appears to contradict it.**

The claim: *"areas already strongly affected by flooding may experience
particularly large increases in future flood risk."*

The relevant reference is **Wing et al. (2022), "Inequitable patterns of US flood
risk in the Anthropocene", *Nature Climate Change* 12, 156–162**
(DOI `10.1038/s41558-021-01265-6`). Scope: US, present → **2050**, **RCP4.5 +
SSP2**; headline **+26.4% (24.1–29.1%)** in average annual flood loss, ~$32.1bn →
$40.6bn.

Its spatial finding is a **shift, not a concentration**: current risk falls
disproportionately on poorer, *proportionally whiter* communities (Appalachia
prominent), while projected increases concentrate in predominantly Black
communities from **Texas through Florida to Virginia** (≥20% increase over 30
years). Roughly 75% of the total increase comes from **population growth**, much
of it "in many places where increases due to climate change are minimal", with
climate-driven increases concentrated on the east coast.

**Recommendation: do not make this claim.** As recalled it is not supported, and
the actual finding — that the *demographic and geographic incidence* of flood
risk shifts over time — is a more interesting and better-evidenced bridge to an
equity argument anyway.

*Verification limitation:* the article itself is behind an access wall from this
environment; the above rests on the abstract and a detailed secondary summary.
**Read the paper before citing any of these numbers.** Commercial flood-risk
websites were not used.

## 26. CRS overlap (descriptive)

2,234 counties have both MLP and CRS data.

* Spearman(MLP count, CRS credit share) = **+0.440**
* Spearman(concentration, CRS credit share) = **+0.097**
* Spearman(SRL share, CRS credit share) = +0.131

CRS credit share by historical-burden decile is **exactly 0.000 for deciles 0–6**
and rises only in the top two (0.116, then 0.653). CRS presence is concentrated in
the highest-burden counties — consistent with CRS being adopted where repeated
losses are worst — but it leaves the *high-concentration, low-burden, high-poverty*
counties with essentially no CRS credit at all.

**Candidate "gap" cell (§27 of the brief)**: high burden **and** high EAL **and**
bottom-quartile CRS credit → **13 counties**, concentrated in PA (6), NY (3),
MD, OH, TN, WI. The data *can* support such a typology. It must be called a
**historical-loss / mitigation-benefit gap**, never "unprotected", "underserved"
or "failed CRS communities" — CRS participation is a community decision this
dataset says nothing about.

## 27. Mitigation-status geography

Among the 752 counties with ≥25 MLP: mitigation share median **2.12%**
(IQR 0–5.42, max 63.8%). Spearman(mitigation share, MLP count) = **+0.276** —
higher-burden counties mitigate somewhat more.

**Mitigated properties must not be deleted.** Beyond being substantive, FEMA's own
note that mitigation can flip `nfipRl`/`nfipSrl` to false means deletion would
compound an existing survivorship problem. Mitigation share is a useful
*descriptor* of the difference between historical and unresolved burden, and must
not be read causally.

## 28. Current-insurance-status geography

Currently-insured share among ≥25-MLP counties: median **31.70%**
(IQR 20.51–44.49). Spearman with MLP count **+0.302**; with county poverty
**−0.221** — poorer counties have a *lower* share of their repetitive-loss stock
still insured.

That is substantively interesting and must not be used as a filter: a
repetitive-loss property leaving the NFIP may reflect mitigation, demolition,
sale, lapse, affordability or mandatory-purchase changes. It is **not** evidence
that risk was resolved.

## 29. Residential sensitivity

Population A vs population C (occupancy 1, 11):

* Spearman(all-MLP count, residential count) = **+0.980**
* Spearman(all rate, residential rate) = **+0.961**
* top-decile hotspot overlap: **216 of 225 (96.0%)**; top 5%: 110 of 113 (97.3%)

**The residential restriction does not materially change the hotspot geography.**
It should therefore be reported as a sensitivity, and the broader population A
kept as primary, since a "historical repetitive-loss burden" claim is more honest
when it counts every insured structure that generated repeated claims.

## 30. Limitations / NFIP selection

1. **NFIP-selection**: only insured, claimed, paid losses appear. Low-take-up
   areas are structurally under-represented — this is not a flood-hazard measure.
2. **As-of snapshot, not history**: `asOfDate` 2026-08-02; mitigation can remove
   flags; there is no qualification date.
3. **Geocoded geography**: county and block group are *derived from a geocoded
   address*, with FEMA's stated error; county name/FIPS are not reported by
   insurers.
4. **Block group unusable** (§6) — county is the floor.
5. **Coordinates redacted** to ~11 km and possibly in the wrong state.
6. **`totalLosses` may be inflated** by incorrectly linked structures.
7. **No dollar amounts** at all.
8. **Denominator mismatch**: a numerator accumulated since 1978 over a 2024 ACS
   denominator. Unavoidable; must be disclosed, and the measure must never be
   called a probability or an incidence rate.
9. **Connecticut** county codes are legacy and have no county-level mapping to
   planning regions.

## 31. Recommended role in SQ3

**Supporting descriptive layer**, not a hypothesis and not a regression control.
It answers "where has NFIP repetitive loss historically concentrated, and how does
that sit against current modelled risk, CRS benefits and poverty?" — a
county-level contextual chapter or appendix that frames the CRS equity analysis.

It should **not** enter H9 as a covariate: it is measured at county level, it is
selected on NFIP participation (as is the CRS outcome), and it is plausibly a
*consequence* of the same history that drives CRS adoption.

## 32. Author decisions required

1. Adopt the county-level historical-burden layer at all.
2. Confirm county as the geography (block group is not available).
3. Population A definition — confirm the only exclusion is `"Unknown"` county.
4. "Unresolved burden" — B1 (not mitigated) vs B2 (also insured).
5. Denominator — occupied housing units (recommended), owner-occupied, or NFIP policies.
6. The **minimum-support rule** — none is imposed here; one is needed for ranking.
7. Hotspot architecture — the §20 typology (recommended) vs percentile vs spatial.
8. Whether a formal spatial statistic is wanted at all, and if so its weights.
9. Territories excluded; **Connecticut** handling at county level.
10. Whether the 676 single-loss records should be examined or excluded.
11. Whether `nfipSrl` or `fmaSrl` is "SRL" for reporting.
12. Whether to validate against the FIMA NFIP Redacted Claims file (§34 below).
13. Drop the unverified future-risk claim (recommended) or replace it with the
    Wing et al. incidence-shift framing.

## 33. Proposed implementation path (NOT implemented)

1. A loader for the OpenFEMA parquet into `data/processed/`, recording version,
   `asOfDate`, `lastRefresh`, retrieval date and checksum.
2. A county-level aggregation module producing burden, concentration, SRL share,
   mitigation share and insured share — with the denominator decision recorded.
3. The typology as an explicit, tested classification with its thresholds stored.
4. A descriptive block in `11b_SQ3_robustness.py` or a new stage — **not** in
   `11_SQ3_equity.py`.
5. Figures only after the H9 rewrite, as a separate author-approved step; the
   figure pipeline stays frozen for now.
6. `docs/decisions_sq3.md` entries for source, population, denominator, support
   rule and terminology.

**On §34 (validation against NFIP Redacted Claims):** a targeted check is
*feasible and cheap* — county-level counts of pre-existing repeat claims should
correlate strongly with MLP counts. It would corroborate the geocoded county
assignment, which is the main measurement worry. It is **not** necessary for the
descriptive layer, and a full claims pipeline is not warranted.

---

## Decision table

```
FEMA source verified:                    yes  (OpenFEMA DataSets + DataSetFields API; recordCount 240,651 matched)
dataset version:                         NfipMultipleLossProperties v1, lastRefresh 2026-08-04, asOfDate 2026-08-02
retrieval date:                          2026-08-18 (parquet, 20,598,605 bytes)
four RL/SRL categories reconstructed:    yes — nfipRl / nfipSrl / fmaRl / fmaSrl, four INDEPENDENT booleans,
                                         NOT mutually exclusive (14 of 16 combinations observed)
finest defensible geography:             COUNTY  (censusBlockGroup corrupted by scientific notation in
                                         parquet, JSON and CSV alike; only 5.5% well-formed)
historical burden population:            A = all records with a valid 5-digit county FIPS (238,407);
                                         mitigated / uninsured / non-residential RETAINED
unresolved burden population:            B1 = not mitigated (225,248). B2 (also currently insured, 100,556)
                                         is a much stronger condition and a different estimand
residential sensitivity:                 C = occupancyType in {1, 11} (195,633; 82.1%) — the thesis policy
                                         file contains only those two codes
recommended denominator:                 occupied housing units (owner-occupied is interchangeable, rho 0.996);
                                         NFIP policies NOT recommended as primary (endogenous)  [AUTHOR DECISION]
preferred primary historical measure:    MLP per 10,000 occupied housing units (concentration),
                                         reported jointly with the absolute count
preferred use of absolute count:         main — it is one of the two typology axes, not a supporting statistic
preferred SRL measure:                   SRL share of a county's MLP records, as a DESCRIPTOR; specify whether
                                         nfipSrl or fmaSrl is meant (they differ: 34,996 vs 50,131)
preferred hotspot concept:               burden x concentration typology (Method 2)
formal spatial statistic warranted:      no for the primary definition; optional appendix corroboration only
minimum-support rule:                    UNRESOLVED — none imposed; required for ranking  [AUTHOR DECISION]
mitigated properties removed:            NO
currently uninsured properties removed:  NO
current NRI overlap feasible:            yes  (burden rho +0.552; concentration rho -0.097)
future-risk literature claim verified:   NO — not supported as recalled; Wing et al. (2022) Nature Climate
                                         Change 12:156-162, DOI 10.1038/s41558-021-01265-6, finds a SHIFT in
                                         incidence, not larger increases where risk is already high
literature-derived regions used to BUILD indicator:   NO
literature used to VALIDATE indicator:                yes — after derivation only
CRS overlap feasible:                    yes  (2,234 counties; burden rho +0.440 with CRS credit share)
canonical source code modified:          NO
canonical outputs modified:              NO
figure pipeline modified:                NO
commit created:                          NO
```
