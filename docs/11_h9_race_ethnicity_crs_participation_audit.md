# H9 race/ethnicity + CRS–NFIP participation diagnostic

**Diagnostic only.** No canonical code, output or figure was modified; the frozen
figure pipeline was untouched; nothing was committed. ACS data was downloaded to
the gitignored `data/diagnostic/acs_race/` and was **not** added to the canonical
loader. All model fits below are temporary and use provisional county clustering,
which the H9 audit left **unresolved**.

---

## 1. Provenance

Branch `sq-analysis`, HEAD `29a22d3`, Python 3.12.13. ACS 2024 5-year
(2020–2024 vintage, per `04_acs_data_load.ACS_VINTAGE`), pulled from
`api.census.gov/data/2024/acs/acs5` for `B03002_001/003/004/005/006/012` and
`B01001_001`: **84,401 tracts, 51 jurisdictions**. Panel rebuilt read-only from
`acs_analysis_2024.parquet` + the NRI artefact + `nfip_sfh_analysis.parquet`;
SQ3 was **not** rerun. (As in the politics diagnostic, this reconstruction gives
62,750 tracts against the canonical 62,727 — immaterial for a diagnostic, but not
the canonical sample.)

## 2. Wing et al. operationalisation — partially verified, one correction

[Wing et al. (2022), *Nature Climate Change* 12:156–162](https://doi.org/10.1038/s41558-021-01265-6)
use **ACS 2019** tract data and analyse demography by **ordinal quintiles** of
poverty rate and of the proportion White — not continuous shares, and not
interaction terms. Their headline demographic finding is that present-day flood
risk is concentrated in the most-White *and* most-impoverished tracts, while
projected increases fall disproportionately on Black communities.

**I could not verify their exact ACS variable list**: the article and its methods
are behind an access wall from this environment. The variable list in the brief
is therefore unverified as a description of Wing, and it contains one clear
error, which I *can* settle authoritatively from Census metadata.

**Design note worth carrying forward:** Wing binned; the brief proposes
continuous interactions. Binning is more robust to the extreme skew documented in
§7 (AIAN is zero in 65% of tracts) and is what the cited precedent actually did.

## 3. ACS B03002 field definitions (authoritative, from the Census API)

Concept for all: *Hispanic or Latino Origin by Race*; universe: **Total population**.

| variable | official label |
|---|---|
| `B03002_001` | Total |
| `B03002_003` | Not Hispanic or Latino: **White alone** |
| `B03002_004` | Not Hispanic or Latino: **Black or African American alone** |
| **`B03002_005`** | Not Hispanic or Latino: **American Indian and Alaska Native alone** |
| **`B03002_006`** | Not Hispanic or Latino: **Asian alone** |
| `B03002_012` | **Hispanic or Latino** (any race) |

> ### Correction
> The brief maps **`B03002_006` to "Non-Hispanic American Indian and Alaska
> Native alone"**. That is wrong. **`B03002_006` is Asian alone; AIAN is
> `B03002_005`.** Using 006 as "AIAN" would silently substitute a group with
> ~11× the national share (Asian mean 0.0497 vs AIAN 0.0045) and an entirely
> different geography. Every analysis below uses **005 for AIAN**.

Tract-level and ACS 5-year available for all of them; **none is in the current
pipeline** — `04_acs_data_load.py` loads only B19013, B19001, B25003, B17001,
B25091, B25119.

## 4. Denominator: `B03002_001` vs `B01001_001`

Measured on all 84,401 tracts: **exactly equal in 100.0000% of tracts**, maximum
absolute difference **0**, identical missingness (0), identical zero-population
count (793). Both are labelled "Total population".

**Recommendation: use `B03002_001`** — numerator and denominator then come from
one table and one universe. This does **not** diverge from Wing in any
measurable way: the two denominators are the same numbers.

## 5. "Other" construction

| construction | negatives | min |
|---|---|---|
| A same-table residual (`B03002_001 −` groups) | **0** | 0 |
| A′ same, using Asian (006) instead of AIAN | 0 | 0 |
| B Wing-exact (`B01001_001 −` groups) | **0** | 0 |

A and B are **numerically identical** because the totals agree exactly.
**Recommend A.**

"Other" is a **residual analytical category**, not a Census race category. It
combines NH Native Hawaiian/Pacific Islander, NH Some other race, NH Two or more
races, and — under construction A — NH Asian. That last point matters: with AIAN
broken out separately, **"Other" is majority-Asian**. It must never be labelled
or interpreted as a coherent group.

## 6. Composition validation

White + Black + Hispanic + AIAN + Other sums to **exactly 1** (max |sum − 1| at
machine precision) for every tract with positive population. The 793
zero-population tracts have undefined shares and are the only exceptions. No
clipping was applied or needed.

## 7. Support and distributions

| sample | n | | White | Black | Hispanic | AIAN | Other |
|---|---|---|---|---|---|---|---|
| **A** all ACS tracts | 83,608 | mean | 0.581 | 0.127 | 0.182 | **0.0060** | 0.103 |
| | | % zero | 0.5 | 10.6 | 2.7 | **65.1** | 1.5 |
| **B/C** NFIP-positive / H9a | 62,750 | mean | 0.618 | 0.116 | 0.163 | **0.0045** | 0.099 |
| | | % zero | 0.2 | 10.9 | 2.5 | **65.2** | 1.2 |
| **D** H9b credited | 27,440 | mean | 0.543 | 0.140 | 0.202 | 0.0035 | 0.112 |
| | | % zero | 0.2 | 8.3 | 1.5 | 66.5 | 1.3 |

**AIAN has no usable national support**: zero in 65% of tracts, mean 0.45%, and
only **500 tracts above 10%** (130 above 25%).

## 8. Geographic support (H9a sample)

| group | national mean | states with mean > 5% | within-State variance share |
|---|---|---|---|
| White | 0.618 | 50 | 72.2% |
| Black | 0.116 | **27** | 79.0% |
| Hispanic | 0.163 | **39** | 64.8% |
| AIAN | 0.0045 | **2** | 84.5% |
| Other | 0.099 | 47 | 70.3% |

Black and Hispanic have broad multi-state support and 65–79% of their variance
*within* State, so a State-FE interaction is identified. **AIAN is supported in
two states** — a national AIAN interaction would be identified off a handful of
tracts and should not be fitted.

## 9. Descriptive profile — credited vs no-credit tracts

Mean tract composition, NFIP-positive tracts:

| | White | Black | Hispanic | AIAN | Other | poverty % | n |
|---|---|---|---|---|---|---|---|
| **no CRS-credited policy** | **0.677** | 0.097 | 0.132 | 0.0053 | 0.089 | 11.83 | 35,310 |
| **has CRS-credited policy** | **0.543** | **0.140** | **0.202** | 0.0035 | 0.112 | 12.01 | 27,440 |

Tracts whose policies carry a CRS credit are **markedly more racially and
ethnically diverse**, while their poverty rate is essentially identical
(12.01 vs 11.83). Across CRS-strength quantiles among credited tracts the
composition gradient is weak and non-monotone.

This is the opposite of a naive "disadvantaged places get less" expectation and
should be stated plainly: on this descriptive margin, CRS-credited tracts are
*less* White. (CRS is a coastal/urban programme — §8 of the H9 audit showed
80.3% of the variation is between communities.)

## 10. H9a — poverty × race heterogeneity

Fractional logit, B1 controls, State FE, **provisional county clustering**.
Baseline poverty APE without race: **−0.002810** share points per +1pp poverty.

Marginal poverty association on the index scale, by group-share quantile:

| interaction | coef (t) | p25 | p50 | p75 | p95 |
|---|---|---|---|---|---|
| poverty × Black | +0.00795 (**t = 0.74**) | −0.0269 | −0.0267 | −0.0259 | −0.0225 |
| poverty × Hispanic | +0.00926 (**t = 0.59**) | −0.0198 | −0.0193 | −0.0182 | −0.0143 |
| poverty × AIAN | +0.10033 (t = 1.20) | −0.0150 | −0.0150 | −0.0149 | −0.0135 |
| poverty × Other | +0.07456 (t = 2.00) | −0.0145 | −0.0122 | −0.0082 | **+0.0045** |

**The poverty gradient is essentially flat across racial/ethnic composition.**
Neither Black nor Hispanic interaction is distinguishable from zero, and the
marginal association barely moves from p25 to p95. Only "Other" shows a gradient
— and "Other" is a residual category that is majority-Asian, so it is not
interpretable as a group effect.

**By contrast the main effects are strong.** Joint composition model (White
omitted as reference), same controls:

| | coef | se | t |
|---|---|---|---|
| Black share | **+1.790** | 0.281 | +6.36 |
| Hispanic share | **+1.101** | 0.322 | +3.42 |
| Other share | +2.765 | 0.557 | +4.97 |
| AIAN share | −6.280 | 2.024 | −3.10 |
| poverty_pct | −0.0254 | 0.0033 | — |

So, conditional on poverty, housing stock, flood exposure and State: **tracts
with larger Black, Hispanic and Other population shares have *higher* CRS-credit
incidence than otherwise-similar tracts with larger NH White shares**, and tracts
with larger AIAN shares have lower incidence (on very thin support).

## 11. H9b — poverty × race heterogeneity

OLS on `strength = 10 − mean class`, credited tracts (27,440; 844 counties).
Baseline poverty coefficient **−0.004730 (t = −1.51)** — *not* distinguishable
from zero under B1, as the H9 audit already flagged.

| interaction | coef (t) | p25 | p50 | p75 | p95 |
|---|---|---|---|---|---|
| poverty × Black | +0.00871 (t = 1.06) | −0.0081 | −0.0078 | −0.0067 | −0.0027 |
| poverty × Hispanic | +0.00757 (t = 0.58) | −0.0061 | −0.0056 | −0.0045 | −0.0013 |

No usable heterogeneity, on a margin whose main effect is itself weak.
H9b conditions on ≥1 credited policy; **nothing here says anything about tracts
without CRS credit.**

## 12. Compositionality / collinearity

Shares sum to 1, so all five plus an intercept cannot enter together. With
**NH White omitted as the reference**, VIFs are: Black 1.211, Hispanic 1.075,
AIAN 1.017, Other 1.029, poverty 1.285 — no collinearity problem. Correlations:
White↔Hispanic −0.658, White↔Black −0.593, Black↔poverty +0.379.

**Recommended architecture: separate pre-specified single-group models** for
interaction work (as the brief prefers), plus **one** joint composition model
with White as reference for the main effects — which is where the signal is.

## 13. Brody et al. (2017) — exact design, verified from the full text

[Brody, Highfield, Wilson, Lindell & Blessing (2017), *Journal of Risk Research*
20(6):760–775, DOI 10.1080/13669877.2015.1119179](https://doi.org/10.1080/13669877.2015.1119179):

* **Four communities**: Friendswood TX and League City TX (Texas Gulf coast);
  Sarasota FL and **Fort Meyers** FL (the paper's spelling). ✔
* **High CRS = Class 5** (Friendswood, Sarasota); **low CRS = Class 7**
  (League City, Fort Meyers), at the time of the survey. ✔
* **Sampling**: stratified random sample of 500 parcels per community from tax
  assessor files across the 100-year floodplain, the 500-year floodplain and the
  X-zone → 2,000 households; three mail waves; response rate ~18% → **351
  respondents**; of those, **99 selected because they reported living outside the
  100-year floodplain**. ✔
* **Dependent variable**: dichotomous self-report of presently holding NFIP flood
  insurance. ✔
* **Estimator**: binary logistic regression (preceded by two-sample t-tests),
  with **standard errors clustered on the four cities**. ✔
* **High CRS**: coefficient **0.8530\*\*\*, OR = 2.3468, SE 0.2173**, fully
  specified model, **n = 96**. ✔ (exp(0.8530) = 2.3468.)

Other fully specified ORs: assessed value 1.6834 (p<.01), housing tenure 1.0197
(p<.01), perceived insurance affordability 0.4628 (p<.01), flood experience
2.0113 (p<.01). t-test: 68.9% insured in high-CRS communities vs 32.4% in
low-CRS (mean difference 36.4 pp, p<.001).

**Interpretation discipline.** OR ≠ risk ratio. Write *"approximately 2.35 times
the **odds**"*. Note the paper's own prose says "over 2.3 times more likely",
which is the loose usage to avoid — and its sentence also inverts the class
direction ("a jurisdiction with a lower CRS class (i.e. higher score)"), so quote
the table, not that sentence.

## 14. What Brody establishes

Among 99 coastal Texas/Florida residents living **outside** the 100-year
floodplain — i.e. where purchase is **voluntary** — self-reported NFIP holding is
strongly associated with residing in a Class 5 rather than Class 7 community,
conditional on home value, tenure, perceived affordability and flood experience.
The authors' proposed pathway is explicit: *"The bulk of the points accrued for
the CRS in these high-scoring communities come from education and awareness
activities on the risks of flooding … outreach projects, hazard disclosure, and
flood protection information."*

## 15. What Brody does NOT establish

* Not causal — four communities, cross-sectional, self-reported outcome.
* **Four clusters**: standard errors clustered on four cities; inference on a
  community-level variable with four clusters is very weak.
* **Stepwise pre-selection**: "variables statistically significant at the .05
  level were carried forward to a final, fully specified model" — the reported
  p-values do not account for that search.
* Education was **dropped** for collinearity with home value, so the
  education mechanism is not in the final model.
* Nothing about mandatory-purchase contexts, non-coastal settings, or any state
  beyond TX/FL.
* Nothing about race/ethnicity — it is not in the model.
* The mechanism is **proposed**, not measured; no mediation was tested.

## 16. Official CRS community-data source — found

An **independent, non-policy-derived** source exists:
**FEMA "CRS Eligible Communities"**, effective 1 April 2025
(`https://www.fema.gov/sites/default/files/documents/fema_crs_eligible-communities_apr-2025.pdf`),
carrying **NFIP community number, original effective date, current effective
date, CRS class, and discount percentage**. FEMA states >1,500 communities
participate — consistent with the 1,741 credited communities observed in the
in-force policy book (H9 audit §3). The **NFIP Community Status Book** is a
second FEMA source covering participating and non-participating communities.

The join key is compatible: the policy data carry `nfipRatedCommunityNumber` and
the MLP data `communityIdNumber`. **Not downloaded** — it is a PDF requiring
table extraction, and §17 of the brief forbids promotion without approval.

## 17. Community → tract mapping — the blocking problem

This, not the CRS data, is what makes H9c hard.

Using observed policy locations to map communities to tracts is **exactly the
circularity §19 forbids** when NFIP participation is the outcome: a tract with no
policies would have no mapped community precisely because it has no policies.

Independent options, all non-trivial:

1. **FEMA political-jurisdiction boundaries** (National Flood Hazard Layer) →
   areal or population-weighted overlay onto tracts. Most defensible; a
   substantial GIS build, and NFHL coverage is not uniform.
2. **Census place / county-subdivision → tract relationship files**, name-matched
   to NFIP community names. Cheap but error-prone: NFIP communities are not
   Census places, "unincorporated area of X County" has no place analogue, and
   name matching across ~23,000 communities would need manual adjudication.
3. **County-level approximation** — assign each tract its county's CRS profile.
   Loses the within-county variation that is the whole point (H9 audit: 66.8% of
   any-credit variance is between counties, but a third is within).

**Assessment: feasible in principle, high complexity, and not resolvable in this
diagnostic.** H9c is therefore **unresolved**, gated on this mapping.

## 18. H9c outcome options

| option | estimand | issues |
|---|---|---|
| **A. any observed NFIP policy** (binary, all eligible tracts) | is there an NFIP market in this tract at all | closest to H6a; ~74% of ACS tracts are NFIP-positive, so reasonable balance; robust to book size |
| **B. policies / owner-occupied units** | policy density relative to housing stock | **not a household take-up rate** — the denominator is housing units, the numerator counts policies which may cover non-owner or non-SFH structures; sensitive to tract size |
| C. policies / total housing units | as B | ACS `tenure_total` is *occupied* units only |

**Recommend A as primary**, B as a secondary density measure explicitly labelled
"policy density", never "take-up".

## 19–20. H9c specification and race heterogeneity

Two conceptually different base models, and the difference must be stated rather
than resolved by default:

* **Model 1** — `participation ~ CRS strength + log_owner_occ + flood_eal + State FE`.
  Estimand: the **total** association of community CRS with participation,
  including any part running through the socioeconomic composition of the places
  that adopt CRS.
* **Model 2** — Model 1 **+ poverty_pct**. Estimand: the association **holding
  tract poverty fixed**. If CRS adoption is partly a consequence of local
  affluence/capacity, poverty is a confounder; if poverty composition is a
  consequence of the same processes, adjusting changes the question.

Race heterogeneity (`CRS × Black share`, `CRS × Hispanic share`) is
**not estimable** until §17 is solved. Given that the *poverty* interactions in
H9a/H9b are flat (§10–11), I would not expect strong CRS×race interaction either
— but that is a conjecture, not a result.

## 21. Voluntary / X-zone sensitivity

The single change that would move H9c closest to Brody's estimand. The policy
data carry `floodZone` and `ratedFloodZone`, so an X-zone / outside-SFHA
restriction is **feasible**. Points to settle: which zone field (rated vs
current), how to treat the 2.3% missing, and that a tract-level restriction is a
*share* of policies outside SFHA, not a household-level voluntary indicator.
**Do not restrict primary H9c** — report it as a targeted sensitivity, where the
comparison to Brody is legitimate precisely because the purchase is voluntary.

## 22. Information/outreach mechanism

Brody attributes the CRS association to Series 300 public-information activities
(outreach, hazard disclosure, flood-protection information). A racial/ethnic
heterogeneity hypothesis could be motivated by unequal reach or effectiveness of
such information — but **this thesis observes none of it**: no outreach measure,
no awareness measure, no household survey. Any such framing must be labelled a
*mechanism proposed in the literature*, never one measured here, and **no
mediation may be claimed**.

## 23. MLP and politics overlap

* **MLP** (county level only, per its diagnostic) is itself selected through
  historical NFIP insurance and claims — it is endogenous to the very
  participation process H9c would model. **Descriptive context only; never a
  control in H9c.**
* **Politics**: the Fekrazad diagnostic found estimated 2020 Trump vote share
  promising but exploratory. Race and political geography are strongly related
  socially and spatially; **do not put them in one model casually**, and **do not
  fit CRS × race × politics** — with the interactions above already flat, a
  triple interaction would be uninterpretable and unstable.

## 24. Multiple-testing architecture

Keep the formal family **small and pre-specified**: **Black and Hispanic only**,
across H9a and H9b — four tests. Apply **Holm within that family** if the
interactions are reported as supporting inference. AIAN is descriptive only
(insufficient support). "Other" is descriptive only (residual, majority-Asian).
White is the **reference**, not a separate test.

Given the observed results, the honest framing is that the family was
pre-specified, tested, and **found flat** — which is a result worth reporting,
not a failure to be re-searched.

## 25. Recommended final H9 race architecture

1. **Descriptive composition profile** (§9) — credited vs no-credit tracts, and
   by CRS strength. This is the strongest, clearest race finding. **Main text.**
2. **One joint composition model**, NH White as reference, B1 + State FE, for
   H9a — the **main effects are large and precise** and are the substantive
   result. **Main text, supporting.**
3. **Two pre-specified interaction models** (poverty × Black, poverty × Hispanic)
   for H9a and H9b, reported as **null/flat**, with Holm within the family.
   **Appendix.**
4. **AIAN and Other**: descriptive only, with support explicitly stated.
5. **H9c**: not proposed for this thesis unless §17 is solved. If it is, Brody
   becomes the motivating citation and the X-zone sensitivity the closest
   comparison.

## 26. Author decisions required

1. Accept the `B03002_006` correction (Asian, not AIAN) — AIAN is `005`.
2. Approve the ACS download of B03002 into the canonical loader (5 variables).
3. Denominator: `B03002_001` (recommended; identical to `B01001_001`).
4. Five-group scheme with "Other" as a documented residual — or drop AIAN from
   the scheme entirely given 65% zeros and fold it into Other.
5. Continuous shares vs Wing-style quintiles (Wing binned).
6. Confirm the interaction family = {Black, Hispanic} with Holm.
7. Accept that the interaction result is **flat** and report it as such.
8. Whether the composition **main-effect** model is promoted to main text.
9. Whether H9c is pursued at all, given §17.
10. If yes: outcome A vs B; Model 1 vs Model 2; whether to build the
    community→tract mapping; whether to extract the FEMA CRS PDF.
11. Terminology sign-off on ecological phrasing throughout.

## 27. Proposed implementation path (NOT implemented)

1. `04_acs_data_load.py` — add B03002 (5 variables). Check SQ1 invariance, since
   the loader feeds the upstream chain.
2. `06_acs_filters_applied.py` — derive the five shares and validate the sum.
3. `11_SQ3_equity.py` — descriptive profile + the joint composition model.
4. `11b_SQ3_robustness.py` — the two pre-specified interaction models, Holm.
5. `docs/decisions_sq3.md` — record the variable correction, the reference
   category, the family, and the flat result **before** any re-estimation.
6. H9c only after an approved community→tract mapping; figures only after the
   H9 rewrite, as a separate step (the figure pipeline stays frozen).

---

## Decision table

```
Wing-style B03002 groups feasible:        yes — with the code correction below
                                          (brief's 006 = Asian, NOT AIAN; AIAN = 005)
preferred denominator:                    B03002_001  (identical to B01001_001 in 100.0000%
                                          of 84,401 tracts; same-table coherence)
preferred Other construction:             same-table residual A: B03002_001 minus White/Black/
                                          AIAN/Hispanic — documented as a residual, majority-Asian
NH White:                                 reference (and descriptive)
NH Black:                                 main heterogeneity family + main-effect model
Hispanic:                                 main heterogeneity family + main-effect model
AIAN:                                     insufficient support — descriptive only
                                          (65% exact zeros; mean 0.45%; mean>5% in only 2 states)
Other:                                    descriptive only (residual, not a group)
H9a poverty x race:                       tested and FLAT — Black t=0.74, Hispanic t=0.59;
                                          report as a null result, appendix
H9b poverty x race:                       tested and FLAT — Black t=1.06, Hispanic t=0.58;
                                          baseline poverty term itself t=-1.51
Brody OR verified:                        yes — HighCRS coef 0.8530***, OR = 2.3468, SE 0.2173,
                                          fully specified model, n = 96, clustered on 4 cities
Brody interpretation:                     ODDS — "approximately 2.35 times the odds", never probability
independent FEMA CRS community source:    yes — FEMA "CRS Eligible Communities", eff. 2025-04-01
                                          (NFIP community number, CRS class, discount, dates);
                                          NFIP Community Status Book as a second source
community->tract mapping feasible:        UNRESOLVED — feasible in principle, high complexity;
                                          policy-derived mapping is forbidden (circularity)
H9c national aggregate extension:         UNRESOLVED — gated entirely on the mapping above
preferred H9c participation outcome:      A. any observed NFIP policy (binary, all eligible tracts);
                                          density secondary and never called "take-up"
CRS x BlackShare:                         unresolved — not estimable until the mapping exists
CRS x HispanicShare:                      unresolved — not estimable until the mapping exists
voluntary/X-zone sensitivity feasible:    yes — floodZone / ratedFloodZone exist; sensitivity only
triple race x politics interaction:       NO
canonical code modified:                  NO
canonical outputs modified:               NO
commit created:                           NO
```
