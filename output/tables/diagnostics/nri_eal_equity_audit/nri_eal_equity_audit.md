# NRI flood EAL — construct and equity-control overlap audit

**DIAGNOSTIC — NOT FOR THESIS REPORTING.** Agent run, 2026-08-19, branch
`sq-analysis` at `29a22d3`. Interpreter: conda env `python_course`, 3.12.13.

No production file, no processed parquet and no canonical Equity output was
modified. No H6a/H6b test was run, no control was selected, no risk measure was
replaced, no specification was promoted. Every claim about what EAL contains
comes from official FEMA documentation (see `02_official_nri_construct.md`);
never from column names.

Reproduce with `scripts/nri_eal_equity_audit.py` → this directory.

---

## A. What is `FLOOD_EALT` measuring?

`FLOOD_EALT = CFLD_EALT + IFLD_EALT` is the **modelled average economic loss in
dollars per year** that FEMA expects a census tract to sustain from coastal and
inland flooding — the sum, over consequence types, of
`exposure × annualized frequency × historic loss ratio`, where exposure is the
dollar value of exposed buildings (Hazus 6.0), the monetised value of exposed
population (Value of Statistical Life, $13.7 M per fatality or ten injuries), and
for inland flooding the exposed agricultural value (USDA 2017). It is therefore
neither a hazard measure nor an exposure measure but a **modelled expected-loss**
measure combining likelihood, what is there to be damaged, and how much of it is
historically lost. In FEMA's vocabulary it is *Expected Annual Loss*, **not**
*Risk*: FEMA's Risk Index multiplies EAL by a Community Risk Factor built from
Social Vulnerability and Community Resilience, and the project reads no `RISK*`
and no `SOVI*` column.

**Empirically it is a building-value measure.** Building loss is **96.4 %** of
national flood EAL; the median tract gets **99.7 %** of its flood EAL from the
building term, and building is the dominant component in **99.6 %** of tracts
(`08_eal_component_shares.csv`). Population equivalence is 2.9 % and agriculture
0.65 % nationally.

## B. Is poverty mechanically embedded in it? — **NO**

Poverty enters the NRI **only** through Social Vulnerability, whose source is the
Census Community Resilience Estimates Social Vulnerability Measure — the first
of whose 10 variables is Income-to-Poverty Ratio (Tech Doc v1.20 §4.1.1, p. 4-2).
Social Vulnerability is a **separate component**, combined with Community
Resilience into the Community Risk Factor and **multiplied by** EAL to produce
Risk (§3.1, Equation 2). It is not inside any `*_EAL*` field.

The only socioeconomic parameter anywhere inside EAL is the Value of Statistical
Life, and it is a **single national constant** — the same $13.7 M in the poorest
and richest tract — so it cannot transmit local income or poverty into local EAL.

## C. Is population mechanically embedded in it? — **partially, and precisely**

Population enters as the **exposure input to one additive consequence term**:
exposed population → (× frequency × population historic loss ratio) → expected
fatalities and injuries (`*_EALP`, in people) → monetised at the Value of
Statistical Life into `*_EALPE` (dollars) → **added** to the building (and
agriculture) term to form `EALT`.

Three qualifications matter for the control question:

1. **That term is 2.9 % of national flood EAL** — EAL is overwhelmingly a
   building-value quantity, not a headcount quantity.
2. **EAL is not population-adjusted.** It is an unnormalised dollar total; it is
   not per-capita and not population-scaled.
3. **The standalone `POPULATION` column is not the quantity in the loss term.**
   It is the tract's Hazus 6.0 total — the *maximum possible* population exposure
   — whereas the loss term uses the hazard-**exposed** subset. `log_pop` is built
   from the standalone column, i.e. from tract size, not from flood-exposed
   population. Verified, not assumed: `src/08_NRI.py` passes `POPULATION` through
   unchanged (no COALESCE, NULL stays NULL) and `src/11_SQ3_equity.py:1054` takes
   `log1p` of it.

## D. Is building/property exposure embedded in it? — **YES, and it dominates**

Building exposure value (Hazus 6.0 building values, derived from the 2020 Census
and inflation-adjusted) is the exposure input to the building EAL term, which is
96.4 % of the total. Correspondingly `BUILDVALUE` is the **strongest empirical
correlate of flood EAL** of everything tested: Spearman **0.63** nationally,
**0.67** within state. *That* is the variable that would be redundant beside EAL
— and the project does not use it.

## E. Is the current language "flood exposure" accurate? — **No**

`13_terminology_audit.csv` finds **99 occurrences** across the Equity-related
files:

| classification | phrase | n |
|---|---|---|
| SHOULD BE REPHRASED | "flood exposure" | **14** (4 of them thesis-facing console headers) |
| ACCEPTABLE SHORTHAND WITH DEFINITION | "flood risk" / "flood-risk" | 73 |
| ACCURATE | "expected annual loss" | 12 |

"Flood exposure" is wrong in a specific, checkable way: **Exposure is a distinct
published NRI field** (`CFLD_EXPB`, `IFLD_EXPPE`, `*_EXPT`, …) that the project
does not use. EAL is exposure *already multiplied by* frequency and historic loss
ratio. The affected lines include the Section 1.3 title itself
(`src/11_SQ3_equity.py:1275`, "SECTION 1.3 — FLOOD EXPOSURE AND NFIP POLICY
COUNTS") and four printed headers a reader of the console output sees.

**Preferred wording** (supported by the documentation, not imposed):
*modelled expected annual flood loss*, or where a short contextual label is
needed, *expected flood-loss risk*. "Flood risk" is acceptable shorthand
**only** where the CFLD+IFLD EAL definition is stated nearby — FEMA reserves
"Risk" for EAL × Community Risk Factor, which this project deliberately does not
use. Nothing was edited.

## F. Is `owner_occupied` conceptually redundant with flood EAL? — **No**

On construct: ACS B25003_002E counts **insurable owner-occupied housing units**;
EAL prices **expected annual damage**. They answer "how many potential policies
could exist here?" and "how much loss is expected here?" — two tracts with
identical EAL can differ tenfold in owner-occupied units, and a tract can hold
many units with near-zero EAL. Mechanically, ACS tenure counts are **not** an NRI
input: NRI building exposure comes from Hazus building *value*.

The correlation is moderate, not redundant: Spearman 0.45 (Sample A), 0.51
within state; VIF for `log_owner_occ` is 4.9–6.1 — but that VIF is driven by
`log_pop` and `owner_share`, not by `flood_eal` (see G).

## G. Is `log_pop` conceptually redundant with flood EAL? — **PARTIALLY OVERLAPPING**

…but the overlap that the numbers actually show is **not with EAL**:

| pair | Sample A raw | Sample A within-state | Sample B raw | Sample B within-state |
|---|---|---|---|---|
| `flood_eal` × `log_pop` | 0.377 | 0.412 | 0.355 | 0.392 |
| `flood_eal` × `log_owner_occ` | 0.380 | 0.437 | 0.369 | 0.421 |
| **`log_pop` × `log_owner_occ`** | **0.579** | **0.601** | **0.672** | **0.685** |

VIF in the six-variable diagnostic block (`11_predictor_overlap_vif.csv`):

| variable | Sample A raw | Sample A within-state | Sample B raw | Sample B within-state |
|---|---|---|---|---|
| `flood_eal` | **1.24** | **1.32** | **1.20** | **1.27** |
| `poverty_pct` | 1.66 | 1.68 | 1.63 | 1.60 |
| `mortgage_share` | 1.25 | 1.20 | 1.31 | 1.25 |
| `log_pop` | 2.59 | 2.64 | 3.73 | 3.83 |
| `owner_share` | 3.46 | 3.35 | 3.37 | 3.32 |
| `log_owner_occ` | **4.94** | **5.02** | **5.97** | **6.13** |

Condition number 4.86–5.42 — no ill-conditioning anywhere. Values are reported;
**no cutoff is applied and no variable is recommended for removal on VIF
grounds.**

Reading: `flood_eal` has the **lowest** VIF of the six in every variant. It is
not the crowded regressor. The crowding is between the two size variables and
the tenure share. So the open question is not "EAL or population?" but
"**population or owner-occupied stock**, given that both are tract-size measures
and `owner_occupied` has the sharper construct claim for an NFIP market". The
project's current architecture already leans that way: `log_pop` is explicitly
listed in `D1_EXCLUDED_FROM_PRIMARY` and appears only in Section 1.3 specs B/C
and the legacy `_CONTROL_COLS`.

## H. Does poverty alongside EAL create a circular specification? — **No**

Not mechanically. Poverty is nowhere in EAL's construction (B), and the
association is weak and **negative** — Spearman **−0.23** (Sample A), **−0.18**
(Sample B); −0.26 / −0.20 within state. Higher-poverty tracts sit at *lower*
modelled flood loss on average, so conditioning on EAL is not conditioning on a
transformation of poverty.

Two genuine, non-circular limitations remain:

1. **Conditioning on EAL is conditioning on building value.** Because EAL is
   96.4 % building loss, "holding flood EAL constant" holds much of the tract's
   *building wealth* constant too (EAL × BUILDVALUE Spearman 0.63). A poverty
   coefficient net of EAL is therefore net of part of the property-wealth
   channel — which may be wanted or not, but should be said.
2. **Composition varies with poverty.** The population-equivalence share of flood
   EAL rises monotonically across poverty quintiles (1.9 % → 4.4 %) and falls
   across income quintiles (4.7 % → 1.5 %). Poorer tracts have less flood EAL
   *and* a differently-composed flood EAL. A single scalar EAL control cannot
   represent both facts.

## I. Are component-specific flood EAL columns available and validated? — **YES**

Present in the raw release and validated against FEMA's documented identities
(`04_eal_component_identity.csv`, 84,093 tracts):

| identity | documented in | result |
|---|---|---|
| `CFLD_EALT = CFLD_EALB + CFLD_EALPE` | Tech Doc v1.20 §7.6 **Eq. 33** | max **relative** residual 7.4e−6 (max absolute $6.67) — published-rounding scale |
| `IFLD_EALT = IFLD_EALB + IFLD_EALPE + IFLD_EALA` | §15.7 **Eq. 95** | exact (max residual 1.5e−8) |
| `FLOOD_EALT = building + population-equivalence + agriculture` | Eq. 33 + Eq. 95 | max relative residual 2.7e−6 |

Coastal flooding carries **no agriculture term** — documented, not inferred:
§4.4 lists the hazards for which agriculture is a relevant consequence type and
Coastal Flooding is not among them. Note also the unit trap: `*_EALP` is in
**people**, `*_EALPE` is the monetised dollars that enter `EALT`.

The canonical artefact was re-verified: `FLOOD_EALT = CFLD_EALT + IFLD_EALT` on
all 84,093 tracts, identical to the raw file (max diff 0.00).

## J. Would a building-only EAL sensitivity be methodologically meaningful?

**Pros.** It is exactly documented and exactly reconstructible; it removes the
Value-of-Statistical-Life monetisation, the one assumption in EAL that a reader
may find contestable in an equity context (it prices lives identically
everywhere, which is defensible, but it is a choice); and it isolates the
property-damage channel that NFIP building coverage actually insures.

**Limitations.** It would move almost nothing — building-only ranks correlate
**0.992** with the canonical total (K below) — so it is a *reassurance* check,
not a discriminating one; it drops the consequence channel whose share is
systematically **larger in poorer tracts**, so it makes the measure slightly less
sensitive to exactly the gradient the equity analysis studies; and it departs
from the FEMA headline quantity other work cites.

**Not promoted.** Whether it becomes a named sensitivity is an author decision.

## K. Are high-risk classifications robust to component choice? — **Yes for building, no for population**

`09_risk_rank_overlap.csv`, Sample A (82,386 tracts):

| alternative | Spearman vs canonical | top-20 % retained | top-20 % Jaccard | top-10 % retained |
|---|---|---|---|---|
| building-only flood EAL | **0.992** | **95.6 %** | 0.915 | 94.5 % |
| building + agriculture | 0.994 | 96.4 % | 0.930 | 95.3 % |
| population-equivalence-only | 0.362 | 36.5 % | 0.223 | 25.3 % |
| agriculture-only | 0.282 | 30.0 % | 0.176 | 17.0 % |

The planned quintile / top-decile "high expected flood-loss" classifications are
**robust** to swapping the total for a building-only measure, and **not** robust
to a population-consequence measure — which is a different construct, not a
variant of the same one.

**Scale dependence** (`10_eal_normalisation_diagnostics.csv`, diagnostic only —
these are not proposed as risk measures): EAL per capita correlates 0.82 with
canonical EAL and retains 68 % of the top quintile; EAL per owner-occupied unit
correlates 0.61 and retains 54 %. So roughly a third to a half of the top-quintile
membership of absolute EAL is a **tract-scale** phenomenon. Note the sign flip
that follows: canonical EAL correlates **−0.23** with poverty, EAL per capita
**−0.14**, and EAL per owner-occupied unit **+0.17**. Whether "high flood risk"
is a statement about total dollars at stake or about intensity per unit changes
the socioeconomic pattern it carries.

## L. What should be carried forward into the model-design stage

Evidence-based issues only; no regression is specified.

1. **Terminology.** 14 "flood exposure" usages, 4 thesis-facing, name a different
   NRI field than the one used. Rephrase to modelled expected annual flood loss /
   expected flood-loss risk.
2. **State the building share.** Any use of flood EAL should carry the fact that
   it is 96.4 % building loss — it disciplines what "controlling for flood risk"
   means and pre-empts the reviewer question.
3. **The redundancy question is `log_pop` vs `log_owner_occ`, not EAL vs either.**
   `flood_eal` is the least collinear regressor in the block (VIF 1.20–1.32).
4. **Owner-occupied stock has the sharper construct claim** for market-size roles
   (presence, counts, totals); its role in per-policy intensive outcomes is
   weaker and worth stating explicitly rather than inheriting.
5. **Never add `BUILDVALUE` beside EAL** — it is EAL's dominant input
   (ρ = 0.63/0.67).
6. **Composition varies with poverty and income**; a building-only sensitivity is
   available and validated if the author wants it.
7. **Scale sensitivity is real** — a third to a half of top-quintile membership
   moves under normalisation, and the poverty sign flips. If a "high-risk" label
   is used descriptively, say which of the two questions it answers.
8. **Provenance label is stale.** `src/13_figures.py:3812` records
   `_NRI_VINTAGE = "November 2024"`, but FEMA lists no November 2024 data
   version, and the raw file uses the `IFLD` naming introduced by **v1.20.0**
   (released 25 June 2025; documentation dated December 2025). The data are
   fine; the label names no release.

---

## FINAL VERDICTS

Independent of any later coefficient or significance.

| domain | verdict |
|---|---|
| **Risk measure** | **NRI TOTAL FLOOD EAL DEFENSIBLE WITH IMPORTANT QUALIFICATION** — a documented, reproducible, socioeconomics-free expected-loss measure whose components reconstruct to FEMA's published identities; the qualifications are that it is 96.4 % building-value loss, that it is an unnormalised dollar total (so rankings partly track tract scale), and that it must not be called "exposure". |
| **Poverty focal variable** | **NO MECHANICAL CIRCULARITY** — poverty is in Social Vulnerability, which multiplies EAL to form Risk; the project reads no `RISK*`/`SOVI*` column, and the empirical association is weak and negative (−0.23 / −0.18). |
| **Population control** | **POTENTIALLY REDUNDANT — AUTHOR DECISION REQUIRED** — redundant chiefly with `log_owner_occ` (r 0.58–0.69), not with EAL (r 0.38–0.41); already excluded from the D1 primary. |
| **Housing-stock control** | **DISTINCT MARKET-SIZE CONSTRUCT** — not an NRI input, moderate correlation with EAL (0.45/0.51), and the only variable in the block that counts insurable units. |

## REQUIRES_AUTHOR_DECISION

1. Whether `log_pop` remains in any primary model.
2. Whether owner-occupied stock replaces population wherever market size matters.
3. Whether building-only EAL becomes a named sensitivity.
4. Whether any EAL normalisation belongs in final reporting.
5. Whether NRI EAL is called "risk", "expected-loss risk" or "expected annual
   loss" in the thesis.
6. Final controls for each protection margin.
7. Whether First Street / SRL is later added.
8. Any modification of `src/08_NRI.py` — **including** whether the stale
   `_NRI_VINTAGE` label is corrected.

---

## Final question

**Given FEMA's construction of Expected Annual Loss and its empirical
relationships, what does conditioning on NRI flood EAL accomplish, and what
remains substantively distinct?**

Conditioning on flood EAL holds constant the **modelled dollar magnitude of
expected annual flood damage** — which, because the measure is 96.4 % building
loss, in practice holds constant a joint function of *how likely and severe
flooding is* and *how much building value stands in its way*. It does **not**
adjust for poverty (absent from EAL by construction, and negatively correlated
with it), and it does not adjust for tract size in any normalised sense (EAL is
an unnormalised total, and its population term is 2.9 % of it). What it buys is
the ability to compare tracts facing comparable expected flood loss; what it
costs is that part of the property-wealth channel is absorbed with it.

Three constructs remain genuinely distinct rather than duplicate adjustment:
**poverty**, which is mechanically absent from EAL and is the question itself;
**owner-occupied housing stock**, which counts insurable units where EAL prices
damage, and is not an NRI input; and **mortgage share**, which is near-orthogonal
to EAL (r ≈ 0.02–0.05) and carries the lender-requirement channel. The one
variable that is *not* clearly distinct is **population**: it is a second
tract-size measure sitting beside owner-occupied stock, correlated 0.58–0.69 with
it, whose claim to a separate role in a housing-insurance model is the weakest of
the set — and the weakness is against the housing-stock control, not against
flood EAL.
