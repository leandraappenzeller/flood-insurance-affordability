# H9c April vs December NFIP snapshot diagnostic

**Diagnostic only.** No canonical code, output or figure was modified; the frozen
figure pipeline was untouched; H9 was not implemented; nothing was committed.
The global snapshot configuration was **not** changed.

**Headline: the two snapshots are near-interchangeable empirically — but the
premise of the question is worth re-examining. Moving policies to April is not
the only way to remove the timing mismatch, and it is not the cheapest.**

---

## 1. Provenance

Branch `sq-analysis`, HEAD `29a22d3`, Python 3.12.13. Diagnostic tables in
`output/tables/diagnostics/h9c_snapshot_alignment/`.

## 2. Scientific motivation

The author selected the CRS classification effective **2024-04-01** while the
thesis policy snapshot is **2024-12-31**, and asked whether moving the policy
outcome to April 1 would remove the mismatch.

## 3. Canonical in-force semantics

Read from the repository, not assumed:

* `config.IN_FORCE_MODE = 'snapshot'`
* `config.IN_FORCE_SNAPSHOT_MONTH_DAY = '12-31'`
* `config.EXCLUDE_CANCELLED_AT_SNAPSHOT = True`

`07_acs_nfip_match.in_force_predicate` resolves to:

```sql
policyEffectiveDate    <= DATE 'd'
AND policyTerminationDate  >  DATE 'd'
AND (cancellationDateOfFloodPolicy IS NULL OR cancellationDateOfFloodPolicy > DATE 'd')
```

Boundary rules: effective **inclusive**, termination **exclusive**, cancellation
**exclusive**.

## 4. Diagnostic predicate validation

A diagnostic helper reproduces that expression with only the date substituted.
At `2024-12-31` it is **string-identical** to `sq2_core.in_force_sql(2024)` and
returns **2,463,139 rows** — exactly the canonical count. April proceeded only
after this check passed.

## 5. April 1 policy snapshot construction

| snapshot | rows in force | before cancellation filter | cancellation exclusions | tracts | states |
|---|---|---|---|---|---|
| **2024-04-01** | **2,484,127** | 2,526,752 | 42,625 | 70,881 | 55 |
| 2024-12-31 | 2,463,139 | 2,505,033 | 41,894 | 68,239 | 55 |

Every filter is inherited from the existing pipeline — the April snapshot is
built on `nfip_sfh_analysis.parquet`, the same owner-occupied SFH analytical
file, with no new sample definition.

## 6. Counting-unit validation

`nfip_sfh_analysis.parquet` carries **no `policyCount` column**;
`01_nfip_explore.py:320` records that after SFH pre-filtering `policyCount = 1`
for all entries. So **one row = one policy** and `COUNT(*)` is the policy count
at both dates. Verified, not assumed from December.

**Analytical population** (§3 of the brief): in-force NFIP policies in the
project's owner-occupied single-family analytical file. The outcome must be
labelled **"observed NFIP policy presence in the thesis analytical population"**
— never household take-up or overall NFIP participation.

## 7. Eligible tract universe

ACS 2024 tracts with the B1 controls complete: **82,913 tracts, 51
jurisdictions, 3,143 counties**. Built from the ACS side, **not** from
NFIP-positive records, so zero-policy tracts are retained. **Identical at both
dates by construction.**

## 8–9. Policy presence at each date

| | policies | NFIP-positive tracts | zero-policy tracts |
|---|---|---|---|
| **April 1 2024** | 2,370,069 | **62,965 (75.94%)** | 19,948 |
| **December 31 2024** | 2,413,252 | **62,750 (75.68%)** | 20,163 |
| difference | +43,183 (**+1.82%**) | −215 | +215 |

## 10. April vs December tract transitions

| | Dec = 0 | Dec = 1 |
|---|---|---|
| **Apr = 0** | 19,065 | **883** |
| **Apr = 1** | **1,098** | 61,867 |

* agreement **97.61%**
* Cohen's κ **0.9349**
* Jaccard on the positive sets **0.9690**

(Descriptive only — not hypothesis tests.)

## 11. Policy-count stability

Among the 61,867 tracts positive at both dates: Pearson **0.99197**, Spearman
**0.98563**, median absolute change **1 policy**, median percentage change
**0.00%** (p5 −28.6%, p95 +33.3%).

## 12. State-level stability

Median |change in NFIP-positive tract share| **0.552 pp**; maximum **12.15 pp**.

| state | share Apr | share Dec | diff (pp) | policies % diff |
|---|---|---|---|---|
| **UT (49)** | 84.75 | 72.60 | **−12.15** | **−43.02** |
| ND (38) | 76.75 | 74.56 | −2.19 | −4.35 |
| ME (23) | 86.47 | 88.47 | +2.00 | +13.98 |
| AZ (04) | 72.19 | 70.22 | −1.97 | −3.29 |

**Utah is a clear outlier** — a 43% fall in analytical policies between April and
December. Reported without explanation, as instructed; it warrants a look before
either date is fixed.

## 13. County-level stability

667 of 3,143 counties (**21.22%**) change at least one tract's classification.
The 1,981 flipping tracts span 752 counties and 50 states, and their April policy
counts are **median 1, p90 1, maximum 16** — flips are almost entirely
single-policy tracts crossing the zero/non-zero line, which is what a binary
presence outcome on a thin book will do at any pair of dates.

## 14. Within-2024 snapshot stability

| snapshot | policies | NFIP-positive tracts | vs April |
|---|---|---|---|
| 2024-01-01 | 2,366,805 | 63,009 | −0.14% |
| **2024-04-01** | **2,370,069** | **62,965** | — |
| 2024-07-01 | 2,377,665 | 62,815 | +0.32% |
| 2024-10-01 | 2,393,332 | 62,708 | +0.98% |
| 2024-12-31 | 2,413,252 | 62,750 | +1.82% |

Policies rise smoothly and monotonically through the year (+1.97% Jan→Dec) while
positive tracts drift slightly down; the total spread in positive tracts across
all five dates is **301 (0.36% of the universe)**.

**April is not an anomalous snapshot.** It sits on a smooth trend, with no
seasonality or data artefact.

## 15. April-1 boundary sensitivity

Policies with a date falling exactly on 2024-04-01: **6,431 effective**
(included, `<=`), **6,785 terminating** (excluded, `>`), **267 cancelled**
(excluded, `>`).

| snapshot | policies | positive tracts | diff vs Apr 1 |
|---|---|---|---|
| 2024-03-31 | 2,370,245 | 62,969 | +0.0074% |
| **2024-04-01** | 2,370,069 | 62,965 | — |
| 2024-04-02 | 2,369,858 | 62,961 | −0.0089% |

**No boundary artefact**: a one-day shift moves the count by under a hundredth
of a percent and at most 4 tracts.

## 16. CRS exposure alignment — **the structural point**

FEMA republishes CRS Eligible Communities on an **April 1 / October 1** cycle, so
each list is in force for six months:

| list | in force |
|---|---|
| April 1, 2024 | **2024-04-01 → 2024-09-30** |
| **October 1, 2024** | **2024-10-01 → 2025-03-31** |
| April 1, 2025 | 2025-04-01 → … |

That means:

* The **April 2024** classification was **superseded on 2024-10-01** and was
  *not* in force on 2024-12-31.
* The classification actually in force on **2024-12-31 is the October 2024 list**
  — which the previous diagnostic already reconstructed, at **99.972% coverage**.

So there are **two** ways to remove the mismatch, not one:

| option | policy snapshot | CRS vintage | contemporaneous? | canonical snapshot preserved? |
|---|---|---|---|---|
| **A** (the brief's proposal) | 2024-04-01 | April 2024 | yes | **no** |
| **B** | **2024-12-31** | **October 2024** | **yes** | **yes** |

Option B was not in the brief's option set, and it achieves the stated goal
without moving the thesis snapshot — and using a vintage already validated,
machine-readable and in hand.

**Retrieval note**: the April 2024 CRS list could not be obtained in this session.
`fema_crs_eligible-communities_apr-2024.pdf` returns HTTP 200 to a HEAD request
but **403 to any actual download** (curl and WebFetch alike), and the Wayback
CDX/availability APIs rate-limited (HTTP 429). The CRS exposure below therefore
uses the **reconstructed 2024 class** from the October archive. For a
*date-stability* comparison this is immaterial — CRS exposure is held fixed
across both arms — but the April list will need separate extraction if Option A
is chosen.

## 17. NFIP-participating geography restriction

Uses the reconstructed community participation from the previous diagnostic,
preserving participating / non-participating / **unresolved** shares. Unresolved
geography is **not** treated as non-participating. The restriction depends only
on community status, so it is **identical at both dates** — as it should be.

## 18. H9c sample comparison

Florida demonstration (the national bridge is not built), 5,050 eligible tracts
with CRS exposure; CRS population share mean 0.9258; conditional strength mean
4.360 over 4,882 tracts.

| rule | n | positive Apr | positive Dec | zero Apr | zero Dec | poverty mean | CRS share |
|---|---|---|---|---|---|---|---|
| >0% | 5,050 | 4,898 | 4,902 | 152 | 148 | 13.183 | 0.9258 |
| **≥50%** | 5,050 | 4,898 | 4,902 | 152 | 148 | 13.183 | 0.9258 |
| ≥75% | 5,050 | 4,898 | 4,902 | 152 | 148 | 13.183 | 0.9258 |
| ≥90% | 5,047 | 4,895 | 4,899 | 152 | 148 | 13.176 | 0.9261 |
| ~100% | 5,038 | 4,886 | 4,890 | 152 | 148 | 13.175 | 0.9267 |

Sample composition — poverty, CRS exposure, coverage — is **unchanged** by the
date; only 4 tracts differ in classification.

## 19–21. Model date stability

**Diagnostic fits only. Provisional county clustering; clustering is NOT locked.**
Florida-only, so State FE cannot be identified — these are date-stability
comparisons, not H9c estimates.

| model | snapshot | CRS APE | se | 95% CI | n |
|---|---|---|---|---|---|
| primary (CRS + poverty + owner + eal) | 2024-04-01 | +0.004880 | 0.009982 | [−0.0147, +0.0244] | 5,050 |
| primary | 2024-12-31 | +0.002383 | 0.011782 | [−0.0207, +0.0255] | 5,050 |
| supporting (CRS + owner + eal) | 2024-04-01 | +0.006148 | 0.009497 | [−0.0125, +0.0248] | 5,050 |
| supporting | 2024-12-31 | +0.003610 | 0.011387 | [−0.0187, +0.0259] | 5,050 |
| strength (conditional) | 2024-04-01 | +0.002535 | 0.002375 | [−0.0021, +0.0072] | 4,882 |
| strength | 2024-12-31 | +0.003074 | 0.002316 | [−0.0015, +0.0076] | 4,882 |

**Sign agreement in all three models**; |APE difference| ≤ 0.0025, far inside
every confidence interval. The date does not move the association.

## 22. ACS timing consideration

Controls come from the ACS 2020–2024 five-year vintage — a five-year average,
not a point-in-time measure. It is therefore *equally* (im)precisely aligned to
April 1 and December 31; neither date improves the socioeconomic measurement.
**Do not switch ACS vintages to chase date alignment** — that would trade a
trivial timing gain for a break in the cross-sectional architecture the whole
thesis rests on.

## 23. Advantages of April

* Exactly contemporaneous with an April 2024 CRS classification.
* Data complete, not anomalous, no boundary artefact.
* Marginally more positive tracts (62,965 vs 62,750).

## 24. Advantages of December

* It is the **canonical thesis snapshot**, used by SQ1, SQ2 and SQ3 throughout.
  Moving H9c alone would make H9c's outcome inconsistent with H9a and H9b, whose
  outcomes are also derived from the policy book.
* The classification **actually in force on 2024-12-31 is the October 2024 list**
  — so pairing December with the October vintage is contemporaneous *and*
  preserves the snapshot.
* The October 2024 CRS list is already reconstructed, validated and
  machine-readable; the April list is a PDF that FEMA currently will not serve.
* Slightly larger policy book (+1.82%).

## 25. Limitations

1. The April 2024 CRS list was not retrievable (FEMA 403; Wayback 429).
2. Models are **Florida-only** — no State FE, so they test date stability, not
   the H9c estimate.
3. The national community→tract bridge is still unbuilt.
4. Utah's −43% policy change between the dates is unexplained.
5. Participation status is reconstructed, with an unresolved share (previous
   diagnostic).

## 26. Recommended H9c snapshot

**Retain 2024-12-31 for the policy outcome, and pair it with the October 1, 2024
CRS vintage.**

The reasoning is temporal coherence, not statistics:

* it is contemporaneous — the October list *is* the classification in force on
  2024-12-31, so the mismatch the brief set out to remove disappears;
* it keeps H9c consistent with H9a, H9b and the rest of the thesis;
* it uses a CRS source already reconstructed at 99.972% coverage rather than one
  FEMA will not currently serve;
* and the empirical evidence says the choice barely matters anyway — 97.6%
  classification agreement, Spearman 0.986 on counts, and sign-stable models.

If the author prefers to keep the **April 2024 CRS vintage**, then the policy
snapshot **should** move to April 1 — Option A is internally coherent, and this
diagnostic shows it is technically safe. What should **not** happen is April CRS
paired with December policies, which is the one combination that is genuinely
mismatched.

## 27. Implications for final H9 implementation

Whichever is chosen, the CRS vintage and the policy snapshot must be stated
together and recorded in `docs/decisions_sq3.md`. If April is chosen, the April
CRS PDF must be extracted and validated as the October Excel was. The wording in
§28/§29 of the brief applies accordingly, and remains associational in either
case.

## 28. Author decision required

1. **Option B (December policies + October CRS)** — recommended — or **Option A
   (April policies + April CRS)**.
2. If Option A: approve the April CRS PDF extraction, and accept that H9c's
   outcome date differs from H9a/H9b.
3. Whether to investigate Utah before fixing either date.

---

## Decision table

```
canonical December predicate reproduced exactly:   yes — string-identical, 2,463,139 rows
April 1 snapshot technically feasible:             yes
April 1 data complete:                             yes
eligible tracts:                                   82,913  (51 jurisdictions, 3,143 counties)
NFIP-positive April:                               62,965 (75.94%)
NFIP-positive December:                            62,750 (75.68%)
zero-policy April:                                 19,948
zero-policy December:                              20,163
April/December binary presence agreement:          97.61%   (Cohen kappa 0.9349)
Jaccard positive-tract overlap:                    0.9690
0 -> 1 tracts:                                     883
1 -> 0 tracts:                                     1,098
policy-count Spearman correlation:                 0.98563  (Pearson 0.99197)
April national analytical policies:                2,370,069 in the eligible universe
                                                   (2,484,127 in force nationally)
December national analytical policies:             2,413,252 in the eligible universe
                                                   (2,463,139 in force nationally)
April atypical within 2024:                        no — smooth monotone trend; positive-tract
                                                   spread across five dates only 301 (0.36%)
March31/April1/April2 materially different:        no — <=0.009% of policies, <=4 tracts
H9c primary CRS APE April:                         +0.004880 (se 0.009982)   [Florida, no State FE]
H9c primary CRS APE December:                      +0.002383 (se 0.011782)   [Florida, no State FE]
same sign:                                         yes
substantively similar magnitude:                   yes — |difference| 0.0025, well inside every CI
supporting model stable:                           yes (+0.006148 vs +0.003610)
CRS strength addition stable:                      yes (+0.002535 vs +0.003074)
>=50% participating-geography population retained: 5,050 of 5,050 Florida tracts (100%)
systematic geographic snapshot sensitivity:        limited — median state change 0.55 pp, but
                                                   Utah -12.15 pp / -43.02% policies is an outlier
April alignment advantage:                         WEAK — the April CRS list was superseded on
                                                   2024-10-01 and was NOT in force on 2024-12-31,
                                                   so aligning to April fixes a mismatch that the
                                                   October vintage also fixes
recommended H9c policy snapshot:                   2024-12-31, paired with the OCTOBER 1 2024 CRS
                                                   vintage
reason:                                            contemporaneity is achieved without moving the
                                                   canonical snapshot; keeps H9c consistent with
                                                   H9a/H9b; uses a CRS source already reconstructed
                                                   at 99.972% coverage; and the empirical
                                                   difference between the dates is negligible
snapshot selected based on significance:           NO
canonical source code modified:                    NO
canonical outputs modified:                        NO
figure pipeline modified:                          NO
commit created:                                    NO
```
