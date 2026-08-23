# NFIP community participation status at 2024-12-31

**Diagnostic only.** No canonical code, output or figure was modified; the frozen
figure pipeline was untouched; H9 was not implemented and no H9 model was run;
nothing was committed. Downloads live in the gitignored
`data/diagnostic/nfip_community_status_2024/`; diagnostic tables in
`output/tables/diagnostics/nfip_community_status_2024/`.

**Headline: participation is reconstructable for 97.87% of US population, and
zero-policy tracts can be classified independently — but the unresolved 2.13% is
geographically concentrated, not random.** H9c is a **conditional go**.

---

## 1. Provenance

Branch `sq-analysis`, HEAD `29a22d3`, Python 3.12.13. Retrieved 2026-08-18.

## 2. H9c identification problem

H9c needs to distinguish *zero policies despite NFIP availability* from *zero
policies because the NFIP was not available*. That requires a **community**
attribute — participation on 2024-12-31 — established without reference to
observed policies.

## 3. Current Status Book

`NfipCommunityStatusBook` v1 (OpenFEMA), publisher FEMA/Resilience/FIMA,
`lastRefresh` 2026-08-11, **25,125 records**, endpoint
`https://www.fema.gov/api/open/v1/NfipCommunityStatusBook`, dictionary
`https://www.fema.gov/openfema-data-page/nfip-community-status-book-v1`.

FEMA's own description is explicit: it "contains the **current** NFIP status of a
community".

## 4. FEMA field definitions

16 fields. The temporally relevant ones, with FEMA's definitions:

| field | FEMA meaning | temporal usability |
|---|---|---|
| `regularEmergencyProgramDate` | "Date the community **first joined the NFIP**"; an "E" indicates Emergency Program | **entry event** |
| `participatingInNFIP` | current participation boolean | **current only** |
| `currentlyEffectiveMapDate` | date of the map currently in effect; its description carries the legend **`(S)` = Suspended Community, `(W)` = Withdrawn Community**, `E`, `(M)`, `(L)`, `(>)`, `N/A`, `NSFHA` | current only |
| `initialFloodHazardBoundaryMap` / `initialFloodInsuranceRateMap` | first FHBM / first FIRM | historical, but about mapping, not participation |
| `originalEntryDate` | **"The original entry date of the CRS information"** — CRS, *not* NFIP entry | CRS only |
| `classRatingEffectiveDate`, `classRating`, `sfhaDiscount`, `nonSfhaDiscount` | CRS | CRS only |

**There is no suspension date, no withdrawal date and no reinstatement date
anywhere in the 16 fields.** Written to
`community_status_current_fields_audit.csv`.

## 5. Historical status fields — what actually survives

The declared types are misleading in a useful way: `regularEmergencyProgramDate`
is stored as **text**, so FEMA's status letters survive the API typing. Exact
pattern census over all 25,125 rows:

| pattern | n |
|---|---|
| `##/##/##` (plain) | 24,712 |
| `##/##/##(E)` emergency program | **194** |
| `##/##/##(S)` **suspended** | **192** |
| `##/##/##(W)` **withdrawn** | **27** |
| missing | 45 (`nan`) |

Internal consistency is exact:

| code | participating = False | participating = True |
|---|---|---|
| (S) suspended | **192** | 0 |
| (W) withdrawn | **27** | 0 |
| (E) emergency | 1 | 193 |
| plain | 2,120 | 22,592 |

Every suspended and withdrawn community is flagged non-participating; Emergency
Program communities *are* participating. So the codes carry **current** status
with high fidelity — but **no date attaches to any of them**.

## 6. Historical FEMA status sources

I searched for a true status history — archived Community Status Books,
suspension/reinstatement histories, CIS historical extracts, OpenFEMA siblings.
**No official FEMA dataset providing dated NFIP participation history was
found.** The published Community Status Book is a *current* document reissued
over time; OpenFEMA exposes only the current edition, with no version history
and no `depDate`.

## 7. Best dated source near 2024-12-31

None exists in machine-readable official form. Unlike the CRS Eligible
Communities list — which FEMA republishes twice yearly with an explicit
effective date, and which I reconstructed for 2024 in the previous diagnostic —
the Community Status Book carries **no effective date** and is not archived by
FEMA as a dated series.

**Consequence: participation at 2024-12-31 must be *reconstructed* from the
current file plus its entry dates and status codes, not read from a dated
snapshot.** This is a materially weaker position than the CRS vintage case, and
the report treats it as such.

## 8. Community entry into NFIP

`regularEmergencyProgramDate` parses for **25,080 of 25,125** (45 unparseable),
spanning 1970-02-03 → 2026-08-05.

* entry **≤ 2024-12-31**: **24,967**
* entry **> 2024-12-31**: **113** — these had *not yet joined* at the snapshot
  and are definitively **non-participating** then. 84 of them are participating
  today.

Entry continues steadily: 83 (2021), 86 (2022), 104 (2023), 110 (2024).

## 9–11. Suspensions, withdrawals, reinstatements

FEMA distinguishes suspension `(S)` from withdrawal `(W)`, and 192 / 27
communities carry those codes today. But:

* **no suspension date**, so a currently-suspended community may or may not have
  been suspended on 2024-12-31;
* **no withdrawal date**, same problem;
* **no reinstatement field at all**, so a community suspended *and* reinstated
  between the snapshot and today is **indistinguishable** from one never
  suspended;
* repeated suspension/reinstatement cycles are documented NFIP practice and
  leave **no trace** in this file.

This is the single strongest reason current status cannot simply be backdated.

## 12. Can current status be backdated?

| | communities |
|---|---|
| **definitely** changed since the snapshot (entry after 2024-12-31) | **113** |
| **potentially** changed — suspended, date unknown | 192 |
| **potentially** changed — withdrawn, date unknown | 27 |
| entry date unparseable | 45 |
| **remainder: entered before the snapshot, no adverse code** | **24,748 (98.50%)** |

So backdating is safe for ~98.5% of communities and unsafe or unknowable for
377. **Only for a subset**, and the subset is identifiable.

## 13. Reconstructed status at 2024-12-31

Rule applied (conservative — ambiguity becomes NA, never a guess):

```
entry date > 2024-12-31                 -> D  had not yet entered NFIP        (participating = 0)
current (S)                             -> B  suspended, date unknown         (NA)
current (W)                             -> C  withdrawn, date unknown         (NA)
entry date unparseable                  -> F  unresolved                      (NA)
entry <= snapshot AND participating     -> A  participating                   (participating = 1)
entry <= snapshot AND not participating -> E  not participating, reason unstated (NA)
```

| status at 2024-12-31 | communities | % |
|---|---|---|
| **A participating** | **22,699** | 90.34 |
| E not participating, reason unstated | 2,053 | 8.17 |
| B suspended (date unknown) | 188 | 0.75 |
| **D had not yet entered NFIP** | **113** | 0.45 |
| F unresolved | 45 | 0.18 |
| C withdrawn (date unknown) | 27 | 0.11 |

Binary: **1 = 22,699 · 0 = 113 · NA = 2,313**. Written to
`community_status_2024_candidate.csv`; the non-A cases to
`community_status_changes_after_2024.csv`.

Category **E** is the honest weak point: 2,053 communities entered the NFIP
before the snapshot but are not participating today, and nothing says *when*
they left. Treating them as non-participating in 2024 would be a guess in one
direction; treating them as participating would be a guess in the other.

## 14. Communities changing status after the snapshot

113 definite (post-snapshot entry) plus up to 2,313 possible. Detailed rows in
table C.

## 15. Validation against CRS communities

A CRS Class 1–9 community must, by construction, be NFIP-participating. Using the
reconstructed October 2024 CRS list (1,502 credited communities):

**All 1,502 reconstruct as "A participating". Zero contradictions.**

That is a strong, independent consistency check on the reconstruction.

*Note on vintage*: the author's chosen CRS vintage is **2024-04-01**, published
only as a PDF; I used the already-validated October 2024 Excel for this check.
The check is "is a CRS community NFIP-participating", which is vintage-insensitive
— but the April list will still need separate extraction at implementation.

## 16–17. Match to FEMA community geography and national coverage

Joining to `NfipCommunityLayerNoOverlapsSplit` (37,918 rows, 27,778 CIDs):
**85.48% of layer rows matched a Status Book record.** Because the unmatched are
small, the **population**-weighted picture is far better:

| 2024 status | population | % of US | housing units | % |
|---|---|---|---|---|
| **A participating** | 327,923,174 | **97.866** | 138,940,142 | **97.68** |
| G no Status Book record | 4,511,347 | 1.346 | — | — |
| E not participating (unstated) | 2,127,070 | 0.635 | — | — |
| B suspended | 266,817 | 0.080 | — | — |
| D had not yet entered | 156,466 | 0.047 | — | — |
| C withdrawn | 64,400 | 0.019 | — | — |
| F unresolved | 23,901 | 0.007 | — | — |

**97.87% of US population is in geography reconstructable as NFIP-participating
at the snapshot; 2.13% is not.**

**But the gap is geographically systematic, not random** — share of population
non-participating/unresolved:

| jurisdiction | % |
|---|---|
| American Samoa (60), N. Mariana (69) | 100.00 |
| **Alaska (02)** | **19.57** |
| Puerto Rico (72) | 18.55 |
| **North Dakota (38)** | **17.53** |
| US Virgin Islands (78) | 12.04 |
| **Michigan (26)** | **11.69** |
| **Kentucky (21)** | **10.42** |
| South Dakota (46) | 6.87 |
| Louisiana (22) | 5.97 |

This matters for §30 criterion 3 and is the main caveat below.

## 18. Mixed-community tracts (Florida demonstration)

Rebuilding the block bridge from the mapping diagnostic and attaching
reconstructed status: 390,066 blocks, 21,538,187 population, **100.00% assigned a
CID**.

Participating-population share across 5,093 Florida tracts: **mean 0.9998,
minimum 0.7686, median 1.0**; every tract is dominant-participating; only 8
tracts (0.16%) have >5% unresolved population.

**Florida cannot discriminate between the candidate thresholds** — it is a
near-fully incorporated, near-fully participating state. The threshold rules
retain 100.00% (>0%, ≥50%, ≥75%), 99.94% (≥90%) and 99.76% (~100%) of tracts.
Reported honestly as an upper bound, not a national estimate; the states that
would actually discriminate are AK, ND, MI, KY.

## 19. Zero-policy tracts — the core question

**174 Florida tracts (3.42%) have zero observed NFIP policies, and all 174 are
independently classified as predominantly NFIP-participating geography** (none
partially participating, none zero-participating, none majority-unresolved).

So in Florida, every zero-policy tract is a case of *no policies despite NFIP
availability* — exactly the distinction H9c needs, and one that policy data alone
could never make.

## 20. NFIP-positive tracts (validation only)

4,919 tracts with policies: mean participating share 0.9998, and **zero tracts
with policies in fully non-participating geography** — no inconsistency between
the reconstruction and observed policy presence.

## 21. AK / HI / DC / CT / territories

| | layer CIDs | matched to a status | participating population |
|---|---|---|---|
| **AK** | 115 | **37** | 581,677 |
| **HI** | 5 | 4 | 1,455,189 |
| **DC** | 1 | 1 | 689,545 |
| **CT** | 177 | 176 | 3,601,365 |

**Alaska is the weak spot**: only 37 of 115 layer communities match a Status Book
record, and 19.57% of AK population is non-participating/unresolved. HI, DC and
CT are essentially complete. **Connecticut joins cleanly on CID with no legacy
county problem**, as expected — the community layer already uses planning
regions. Territories (304 layer rows) remain outside the SQ3 core universe.

## 22. Candidate H9c population rules

Written to `h9c_population_definition_comparison.csv`. On the Florida
demonstration the rules are indistinguishable; nationally the choice will matter
mainly in AK, ND, MI, KY.

* **Option A (>0% participating)** — weakest; a tract mostly in non-participating
  geography would be retained.
* **Option B (≥50%)** — **recommended**. It matches the "predominantly within
  participating community geography" wording the author prefers, it is robust to
  the boundary noise the block bridge inevitably carries, and it retains the
  zero-policy tracts that motivate the design.
* **Option C (~100%)** — cleanest eligibility statement, but it discards
  boundary-straddling tracts for a definitional purity that the 0.05%
  definitively-non-participating population does not justify.

**Continuous alternative** (§22 of the brief): using
`nfip_participating_population_share` as a covariate rather than a restriction is
technically possible but changes the question — H9c asks about CRS exposure
*within* participating geography, and turning eligibility into a control would
mix an eligibility condition with a treatment gradient. The restriction is the
right instrument; the share can be reported as a descriptive.

## 23. H9c estimand

Supported wording:

> Among U.S. census tracts whose population lies predominantly (≥50%) within
> communities reconstructed as participating in the NFIP at 2024-12-31, is
> greater independently measured CRS exposure associated with a higher
> probability of observing at least one NFIP policy?

Not household take-up; not a causal effect of CRS; not a statement about all US
geography.

## 24. Limitations

1. **No dated FEMA status source exists** — participation is reconstructed, not
   read from a snapshot. Weaker than the CRS vintage case.
2. **No suspension/withdrawal/reinstatement dates**; 2,313 communities are NA.
3. **Category E (2,053)** is a genuine unknown, not a resolved zero.
4. **The unresolved population is geographically concentrated** (AK 19.6%, ND
   17.5%, MI 11.7%, KY 10.4%) — this violates the "non-systematic" criterion.
   State fixed effects will absorb much of it, but not all.
5. **Alaska coverage is poor** (37 of 115 communities matched).
6. The tract-level demonstration is **Florida only**; a national build is needed.
7. The April-2024 CRS list is a PDF and still needs extraction.

## 25. Recommended population architecture

1. Reconstruct status by the §13 rule, keeping all six categories plus
   `reconstruction_source` and `confidence` on every row.
2. Restrict H9c to tracts with **≥50% participating population**.
3. **Disclose** the unresolved share per tract and report a sensitivity that
   drops tracts with >5% unresolved population, and a second that drops AK, ND,
   MI and KY.
4. Never impute category E as participating or non-participating.
5. Use observed policies for validation only — as here.

## 26. Author decision required

1. Accept reconstruction-from-current-file, given no dated source exists.
2. Ruling on **category E (2,053 communities, 0.64% of population)**: NA
   (recommended) or treat as non-participating.
3. Threshold: **≥50%** (recommended) vs >0% vs ~100%.
4. Whether to run the AK/ND/MI/KY sensitivity.
5. Accept the April-2024 CRS + December-2024 participation vintage combination
   (§29 of the brief): since suspensions carry no dates, I **cannot verify** that
   a community participating in April still participated in December. All 1,502
   April/October CRS communities reconstruct as participating today, which is
   reassuring but not a temporal proof. The mismatch should be stated in the
   thesis rather than engineered away.
6. Whether H9c proceeds on this basis.

---

## Decision table

```
current Status Book sufficient by itself:     partially — current status + entry date + (S)/(W)/(E)
                                              codes, but NO suspension/withdrawal/reinstatement dates
historical dated FEMA status source found:    no — the Community Status Book carries no effective
                                              date and FEMA publishes no dated series of it
best source for 2024-12-31 participation:     reconstruction from NfipCommunityStatusBook v1
                                              (entry date + status codes + current boolean)
historical NFIP participation reconstructable: partially — 90.34% of communities resolved to
                                              "participating", 0.45% to "not yet entered",
                                              9.21% NA
community CIDs resolved:                      22,812 / 25,125 resolved (22,699 participating +
                                              113 not-yet-entered); 2,313 NA
community population resolved:                97.87% participating; 0.05% definitively not;
                                              2.13% non-participating-or-unresolved
community housing units resolved:             97.68% participating
communities entering after 2024:              113
communities leaving/suspended after 2024:     unknown — 192 suspended + 27 withdrawn carry NO date
communities with unresolved 2024 status:      2,313  (E 2,053 · B 188 · F 45 · C 27)
current participation can safely be backdated: only for a subset — 24,748 (98.50%) entered before
                                              the snapshot with no adverse code
zero-policy tracts independently classified:  174 / 174 (Florida demonstration)
zero-policy tracts predominantly participating: 174 (100.0%)
NFIP-positive tracts inconsistent with status: 0
tracts >0% participating:                     5,093 (100.00%)   [Florida]
tracts >=50% participating:                   5,093 (100.00%)   [Florida]
tracts >=75% participating:                   5,093 (100.00%)   [Florida]
tracts >=90% participating:                   5,090 (99.94%)    [Florida]
tracts ~100% participating:                   5,081 (99.76%)    [Florida]
preferred H9c population rule:                >=50% participating population
preferred H9c population is scientifically defensible:  yes, with disclosure of the unresolved share
H9c can proceed:                              CONDITIONAL — go, subject to (a) a national bridge,
                                              (b) a ruling on category E, (c) disclosure of the
                                              geographically concentrated unresolved 2.13%
April-2024 CRS + Dec-2024 NFIP status:        acceptable with disclosure — cannot be verified,
                                              because suspensions carry no dates
policy data used to DEFINE participation:     NO
policy data used only for validation:         yes
canonical source code modified:               NO
canonical outputs modified:                   NO
figure pipeline modified:                     NO
commit created:                               NO
```
