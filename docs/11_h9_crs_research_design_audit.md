# SQ3 H9 — CRS research-design diagnostic

**Diagnostic only.** No canonical code, output or figure was modified; nothing was
committed; no dataset was downloaded. Every model below is a *proposal* awaiting
author approval.

Path note: the brief suggested `docs/diagnostics/`. That directory does not
exist — this repository keeps diagnostics flat in `docs/` with a stage prefix
(`11_dead_code_report.md`, `10_cer_exclusion_audit.md`,
`SQ2_RESIDUAL_DEPENDENCE_DIAGNOSTIC.md`). This file follows that convention.

---

## 1. Provenance

| | |
|---|---|
| branch | `sq-analysis` |
| HEAD | `29a22d3` (figure-pipeline freeze) |
| Python | 3.12.13, conda env `python_course` |
| NFIP universe | `data/processed/nfip_sfh_analysis.parquet`, `sq2_core.in_force_sql(2024)` |

Files inspected: `src/11_SQ3_equity.py` (H9 block, §6086–6300; control sets;
D1/B1), `src/11b_SQ3_robustness.py`, `src/03_nfip_filters_applied.py`,
`src/04_acs_data_load.py`, `src/sq2_core.py`, `docs/decisions_sq4.md` (D-M1),
`docs/preregistration_sq4.md` (§A2), `docs/decisions_sq3.md`,
`output/tables/sq3/primary/05_h9_crs_*_2024.csv`.

Diagnostic scripts were written to the session scratchpad only.

---

## 2. Current H9 architecture

`compute_h9_tract_measures()` aggregates the 2024 in-force universe by tract:

* `crs_participation_share` = share of the tract's policies with `crsClassCode <= 9`
* `crs_depth_mean_class` = mean `crsClassCode` among those policies, NaN if none
* `n_policies_crs`, `n_participating`

`compute_h9()` then runs two county-clustered OLS regressions of each measure on
`poverty_pct` + `_CONTROL_COLS` + State FE, plus an income-tercile table.

Current results (`05_h9_crs_gradient_2024.csv`):

| measure | β(poverty) per pp | SE | p | n | counties |
|---|---|---|---|---|---|
| participation share | **−0.002645** | 0.000655 | 5.6e−05 | 62,727 | 2,915 |
| mean class among credited | **+0.006246** | 0.002709 | 0.021 | 27,420 | 844 |

Two defects, both requiring correction before H9 is rewritten:

**(a) The sign note is wrong — CONFIRMED.** `H9_DEPTH_SIGN_NOTE` states:

> "…so a NEGATIVE gradient on depth means better-off tracts hold policies in
> BETTER-rated communities."

The regressor is `poverty_pct`, not income. With lower class = stronger
classification:

* β < 0 → higher **poverty** → lower class number → **stronger** classification
* β > 0 → higher **poverty** → higher class number → **weaker** classification

The note reads as though the regressor were income. It is also attached to a
result whose estimate is **positive**, so it does not describe the finding it
is printed beside. The substantive reading of β = +0.0062 is: *tracts with
higher poverty hold credited policies in communities with weaker CRS
classifications* — which is the direction the pre-registration anticipated, and
the note obscures it. The note is written into both the gradient CSV and the
tercile CSV, so the error is in published output, not only in a comment.

**(b) The control set is not B1.** H9 uses
`_CONTROL_COLS = ["owner_share", "mortgage_share", "flood_eal", "log_pop"]` —
the legacy set — whereas `D1_PRIMARY` (B1) is
`["poverty_pct", "log_owner_occ", "flood_eal"]`. H9 is therefore *not* currently
comparable with H6/D1, contrary to the intention in §5 of the brief.

Terminology in the current block ("participation", "the community does not
participate", "discount depth") also over-claims; see §3 and the decision table.

---

## 3. CRS code audit

**2,463,139 in-force policies, 68,239 NFIP-positive tracts, 3,007 counties.**

### A/B — policy-level distribution

| code | policies | share |
|---|---|---|
| 2 | 747 | 0.030% |
| 3 | 59,191 | 2.403% |
| 4 | 13,828 | 0.561% |
| 5 | 164,001 | 6.658% |
| 6 | 615,162 | 24.975% |
| 7 | 398,100 | 16.162% |
| 8 | 413,681 | 16.795% |
| 9 | 179,405 | 7.284% |
| **10** | **8,066** | **0.328%** |
| **NULL** | **610,958** | **24.804%** |

Credited (1–9): 1,844,115 = 74.87%. **No class 1 exists**; the minimum observed
class is 2 (one community). No out-of-range and no non-integer values.

### THE STRUCTURAL FINDING — `crsClassCode` is a community attribute

The data carry `nfipRatedCommunityNumber`. Grouping on it:

* **16,874 communities**, none with a missing identifier
* **16,874 of 16,874 (100.00%)** have exactly one distinct `crsClassCode`
* **0 communities** mix credited with non-credited policies
* **0 communities** mix credited with NULL

There is no within-community variation whatsoever. Two consequences:

1. **The A2 limitation is not observed in this snapshot.** §A2 of the
   pre-registration warns that policy-level exceptions (rate-cap interaction,
   floodplain-management violations, GFIP/provisionally rated, Emergency
   Program) are "reflected in the field to the extent FEMA encodes them". In the
   2024 in-force SFH universe, *no such policy-level exception appears* — the
   field behaves as a pure community attribute. The limitation should be
   restated as "not observed here" rather than as an active caveat.
2. **D-M1's NULL reading is corroborated, though still not verified against
   documentation here.** Community-level counts:

   | | communities |
   |---|---|
   | credited, class 1–9 | **1,741** (10.3%) |
   | class 10 | **25** (0.15%) |
   | NULL | **15,108** (89.5%) |

   1,741 credited communities is the right order of magnitude for FEMA's
   publicly reported CRS participation (roughly 1,500 communities nationally).
   That external agreement is the strongest available support for
   "class 1–9 ≈ CRS-participating community, NULL ≈ not participating".

   **I could not verify the OpenFEMA field documentation from this environment.**
   D-M1 states the interpretation was "confirmed against the OpenFEMA field
   documentation"; the code's own `H9_A2_LIMITATION` simultaneously says the
   class-10-vs-NULL encoding "is not documented". Those two statements are in
   tension and the author should reconcile them against the live data
   dictionary. Nothing in the *data* contradicts D-M1.

### Class 10 cannot carry a separate margin

25 communities, 8,066 policies (0.33%), concentrated in **NJ (4,199) and NC
(2,901) = 88% of all class-10 policies**, present in only 12 of 55 states. A
"participating but undiscounted" category built on 25 communities would be a
state-specific artefact, not a national margin. Bundling class 10 with NULL for
the credited/not-credited split is defensible **on support grounds**; the two
should still never be *described* as the same thing.

### C/D/E — tract configurations (§21 decomposition)

| config | tracts | % tracts | % policies |
|---|---|---|---|
| C — NULL only | 37,823 | 55.43% | 18.71% |
| F1 — credited only | 25,497 | 37.36% | 65.42% |
| F3 — credited + NULL | 4,568 | 6.69% | 15.34% |
| D — class 10 only | 263 | 0.39% | 0.22% |
| F2 — credited + class 10 | 53 | 0.08% | 0.27% |
| E — class 10 + NULL | 25 | 0.04% | 0.03% |
| F4 — credited + 10 + NULL | 10 | 0.01% | 0.01% |

* ≥1 credited policy: **30,128 tracts (44.15%)**
* no credited policy: **38,111 tracts (55.85%)**
* credited tracts with exactly one credited class: **27,046 (89.77%)**
* tracts mixing credited and non-credited: **4,631**
* within-tract credited-class spread: mean 0.19, median 0, max 6

### Where the interior shares come from

**23.73% of tracts span more than one rated community** (13,341 span two, 2,224
three, …). Since the code is constant within community, *all* within-tract
variation in the credit share is community composition. The tract share is a
**spatial-overlap measure**, not a policy-selection measure. This should shape
the wording of H9a: it is about *which communities a tract's policies sit in*.

### The share is nearly binary, and denominator-driven

| | share = 0 | share = 1 | interior |
|---|---|---|---|
| all tracts | 55.85% | 37.36% | **6.79%** |
| n = 1 (18.1% of tracts) | 69.2% | 30.8% | 0.0% |
| n = 2–5 (32.1%) | 65.4% | 30.4% | 4.2% |
| n = 6–20 (27.8%) | 58.0% | 33.4% | 8.6% |
| n = 21–100 (14.0%) | 37.1% | 50.2% | 12.8% |
| n > 100 (8.0%) | 12.6% | 71.7% | 15.8% |

93.2% of the mass is at the boundaries, and interior values are mechanically
unavailable to small books (median tract has **5** policies; 18.1% have exactly
one). Any interior variation is concentrated in large-book tracts.

### F — state concentration

| state | policies | credit % | NULL % | class-10 % |
|---|---|---|---|---|
| FL (12) | 765,122 | 97.75 | 2.23 | 0.03 |
| TX (48) | 478,096 | 64.03 | 35.97 | 0 |
| LA (22) | 311,699 | 85.84 | 14.16 | 0 |
| CA (06) | 109,451 | 74.44 | 25.56 | 0 |
| NY (36) | 84,245 | 18.60 | 81.40 | 0 |
| PA (42) | 26,379 | 14.38 | 85.47 | 0.15 |

100% NULL: DC (11) and territories 66, 69, 78. Only one state has 0% NULL.

---

## 4. Proposed H9a estimand

**Population.** NFIP-positive, ACS-eligible 2024 tracts. Zero-NFIP tracts are
**excluded**, not coded 0 — the field is unobserved there. (The current code
already does this via an inner join; keep it and state it.)

**Outcome.**

```
crs_credit_share_i = (policies in tract i with crsClassCode 1–9) / (all in-force policies in tract i)
```

Numerator and denominator both come from the single `sq2_core.in_force_sql(2024)`
universe; the denominator is the same `COUNT(*)` used elsewhere in SQ3.

**Wording.** "Share of a tract's observed NFIP policies that carry a CRS-related
premium credit." Never "the tract participates in CRS".

**Sample.** 68,239 NFIP-positive tracts before the ACS merge; the current H9
regression retains **62,727** tracts / 2,915 counties. The ~5,500-tract loss must
be decomposed (ACS ineligibility vs missing controls) before this is fixed as the
analysis sample — see §19.

**Crosswalk note.** The current H9 aggregation uses raw policy counts, not the
crosswalk-adjusted fractional counts used in Section 1.3. Whether H9 should adopt
the crosswalk-adjusted denominator is an open decision (§19); if it does, the
"count" language must become "crosswalk-adjusted mass".

---

## 5. H9a model-family diagnostic

**A. Fractional logit (Papke–Wooldridge QMLE) — RECOMMENDED PRIMARY.**
Handles exact 0 and 1 natively (93.2% of the sample), respects the [0,1] bound,
equal-tract, county-clustered sandwich, headline reported as the poverty **APE in
percentage points**. The repository already has this estimator in the D1 Part-1
family, so no new machinery. Because counts are (or may become) fractional after
crosswalking, it must be run as a **quasi-likelihood on a share**, never as a
binomial with integer trials.

**B. Raw-share OLS — ROBUSTNESS.** The current primary. Retain only as a
robustness line, and report the fraction of fitted values outside [0,1]; with
93% boundary mass, out-of-range fitted values are likely and are exactly the
reason not to keep OLS primary.

**C. Binary `any_crs_credit_i` — PRE-SPECIFIED COMPANION, not a third headline.**
Because 93.2% of tracts sit at 0 or 1, the share and the binary margin are
near-duplicates by construction; a logit on "the tract has ≥1 credited policy"
will move with the fractional logit almost mechanically. Its value is
*interpretive*, not incremental: it is the cleanest expression of "is this tract
in a CRS community at all", which is what the community structure says the
variation actually is. Report it as a companion and say plainly that it is not
independent evidence.

Call it **"any observed CRS-credited policy"**, never "tract participates".

**Recommendation:** fractional logit primary; OLS robustness; binary companion.
Add a **minimum-book robustness** (e.g. n ≥ 5 and n ≥ 20) because the outcome is
degenerate for thin books — with the floor disclosed as sensitivity, never as the
primary sample.

---

## 6. Proposed H9b estimand

**Population.** Only tracts with ≥1 credited policy: **30,128** tracts, 844
counties in the current fitted sample (27,420 after controls). Tracts with no
credited policy have no conditional strength and are **never** coded 0.

**Outcome.** Policy-weighted mean `crsClassCode` among credited policies —
support [2, 9], mean 7.10, median 7.00, and **90.03% of credited tracts take an
integer value** because they sit in a single CRS community.

Distribution of the rounded tract mean: class 2 → 101 tracts, 3 → 797, 4 → 677,
5 → 1,276, 6 → 6,962, 7 → 6,928, 8 → 8,394, 9 → 4,993.

---

## 7. H9b model-family diagnostic

**Orientation.** Two defensible representations:

* **A. mean class, original orientation.** Faithful to the source; requires the
  sign caveat on every table — which is exactly where the current error occurred.
* **B. `strength = 10 − mean class`, RECOMMENDED.** A monotone affine recoding in
  *class units*, so higher = stronger. It removes the recurring sign confusion at
  its source. It must be documented as a recoding of class units and **never**
  described as a discount percentage or a dollar benefit. (`H9_A2_PERCENTAGE_BOUND`
  already forbids the percentage translation; keep that.)

**Estimator.** OLS on the tract-level average, county-clustered, is adequate as
the primary: 90% of the outcome is a single community's class, the support is
bounded and reasonably central (mean 7.1 on [2,9]), and the estimand — "how does
tract poverty relate to the strength of the classification its credited policies
receive" — is a conditional mean, which OLS targets directly.

Alternatives, and what each would change:

* **Ordered logit/probit** on the modal or single class. Estimand changes from a
  conditional mean to a set of cumulative-category probabilities; it would fit
  the 90% single-class tracts well and would have to discard or arbitrarily
  round the 10% mixed ones. Not recommended as primary; a targeted robustness at
  most.
* **Community-level model** (1,741 credited communities, weighted by the tracts
  or policies they contain). This is arguably the *true* unit — but it changes
  the question from tract equity to community characteristics, and community
  socioeconomics would have to be built by aggregating tracts. Interesting, not
  a substitute.

**Recommended:** OLS on `10 − mean class`, B1 controls, State FE, county-clustered
(subject to §8 on clustering). Robustness: (i) same model on the original class
orientation to show the sign flip is arithmetic, (ii) restriction to the 90% of
tracts with a single credited class.

**Selection.** H9b conditions on observing a credited policy — that is
**44.15%** of NFIP-positive tracts, and the conditioning variable is precisely
the H9a outcome. This is not random missingness. The primary interpretation must
stay explicitly conditional: *among tracts whose policies are in CRS
communities*. **Do not** add Heckman or IPW: there is no credible exclusion
restriction here (anything predicting community CRS participation plausibly also
predicts classification strength), and a selection correction without one would
be identified only by functional form.

---

## 8. H6 control-set transfer

| variable | H6 role | proposed H9 role | retain primary? | justification | over-control concern | availability | recommendation |
|---|---|---|---|---|---|---|---|
| `poverty_pct` | focal | **focal equity predictor** | yes | the estimand | — | present | keep, linear |
| `log_owner_occ` | scale | **scale / market-size adjustment** | yes | tracts with more owner-occupied units have larger, more spatially spread policy books; affects both the denominator and the chance of spanning a CRS community | mild — housing stock is not plausibly a consequence of CRS status | present | keep |
| `flood_eal` | risk adjustment | **confounder, important** | yes | flood exposure drives both community CRS adoption and where poor households live; omitting it is the clearest confounding path | it is a *cause* of CRS participation, not a consequence, so adjustment is appropriate | present (08 NRI) | keep |
| State FE | context | **essential** | yes | §3 shows CRS coding varies enormously by state (FL 97.8% credited vs PA 14.4%); state institutions and NFIP administration differ | absorbs all between-state equity variation — must be stated | derived | keep, and report that the estimand is within-state |
| county clustering | dependence | **open — see below** | qualified | — | — | — | reconsider |

**Drop from H9**: `owner_share`, `mortgage_share`, `log_pop`. They are the legacy
set, they are not in B1, and keeping them would preserve the current
incomparability with H6/D1. `log_pop` in particular overlaps `log_owner_occ`.

**Clustering — a genuine problem.** The CRS treatment is assigned at community
level, but communities do not nest in counties:

* 6.43% of communities span more than one county…
* …and those communities hold **59.20% of all policies**
* 23.73% of tracts span more than one community

So county clusters **cut across** the units at which the regressor of interest is
actually constant, for the majority of policies. County clustering is therefore
not automatically conservative here. Options, in order of preference:

1. **Cluster on the tract's dominant (modal-policy) community**, with county
   clustering reported alongside. Closest to the assignment mechanism.
2. **Two-way cluster (county, dominant community)**.
3. Keep county clustering for cross-SQ3 comparability and disclose the
   cross-classification explicitly.

This needs an author decision (§19). It does not change the point estimates.

---

## 9. Functional form

**Confirmed: no threshold analysis.** No Hansen threshold regression, no
poverty/income breakpoint search, no post-hoc threshold fishing. Author decision,
recorded.

Functional form will be inspected **descriptively only**: poverty deciles with
equal-tract means/medians of the credit share and of strength, the same within
large states, and a flexible diagnostic (e.g. decile dummies plotted against the
linear fit) shown as a figure/appendix rather than as a model-selection step. The
**linear poverty term stays the parsimonious primary** unless the decile pattern
is grossly non-monotone.

Note from the existing tercile table that the *policy-weighted* credit share is
**non-monotone** in income group (low 0.719, medium 0.791, high 0.744). Whether
that survives equal-tract weighting and controls is exactly what the descriptive
pass must establish before the linear term is defended.

---

## 10. Geography

All of the following are descriptive and precede regression.

* **State**: NFIP-positive tracts, policies, policy-weighted credit share,
  share of tracts with any credited policy, conditional mean class/strength,
  flood-EAL summary, poverty, median income.
* **County**: the same CRS quantities. A minimum-support rule will be needed
  (many counties have very few NFIP-positive tracts); if one is used it must be
  shown **with and without**, and justified as disclosure, not selection.
* **No-credit geography**: where the 38,111 NFIP-positive tracts with no credited
  policy are — already visibly concentrated in NY, PA, OH, MN and the
  territories.
* **Flood-risk overlay**: cross-tabulate flood-EAL quartile × credit status to
  locate **high-risk / no-credit** clusters, the substantively important cell.
* **Equal-tract vs policy-weighted must be shown separately and labelled.** The
  gap is large: equal-tract mean credit share **0.411** vs policy-weighted
  ≈ **0.75**. Reporting either alone would misstate the picture, and a
  policy-weighted national figure is dominated by Florida (765k of 2.46M
  policies).

No `13_figures.py` change in this task; figure work is a later, separate,
author-approved step.

---

## 11. Race / ethnicity extension

**Not currently available.** `src/04_acs_data_load.py` loads exactly six tables:
B19013, B19001, B25003, B17001, B25091, B25119. No race/ethnicity table is
downloaded, and none is present in `data/raw/` or `data/processed/`.

**Required table: `B03002` — Hispanic or Latino Origin by Race**, ACS 5-year,
census-tract level. Preferred over `B02001` because it makes the categories
mutually exclusive (Hispanic origin separated from race), which is what the
interpretation requires. Suggested shares off the B03002 universe:

* non-Hispanic White alone
* non-Hispanic Black/African American alone
* Hispanic/Latino (any race)
* non-Hispanic Asian alone

**Design.** Do **not** enter all four shares plus interactions at once — they are
compositional (they sum to ≈1 with "other"), so one must be the omitted reference
and the rest are read against it. Before any model: correlation matrix, support
(many tracts have near-zero shares for some groups), VIF/rank check, and the
reference-category choice stated explicitly.

Preferred: **two or three pre-specified heterogeneity models**, each with one
group share and its poverty interaction, rather than a joint kitchen-sink
specification; plus descriptive stratification by quartile of group share.

**Ecological limitation, mandatory in every statement**: "tracts with larger
Black/Hispanic population shares", never "Black households receive less CRS".
The unit is the tract and the CRS attribute is a community's.

---

## 12. Housing-age feasibility

**Not in the pipeline.** Candidate tables, ACS 5-year, tract level:

* **`B25034` — Year Structure Built** (bins). Supports a defensible
  "share built before *X*" measure.
* **`B25035` — Median Year Structure Built** (single value; simpler, but a
  median of a bounded skewed distribution).

The cleanest transformation is a **pre-1975 (or pre-FIRM-era) share** from
B25034, because it connects to the project's existing `postFIRMConstructionIndicator`
concept rather than introducing an unrelated scale.

Expected strong correlation with pre-FIRM exposure, urbanicity, income and
housing value — which is exactly why it is **not** a candidate primary control:
it risks standing in for the housing-market variables already in B1 and could be
partly a *consequence* of the same development history that drives flood
exposure. **Role: descriptive contextual characteristic; exploratory CRS
correlate at most.** The exact table must be verified against current Census
documentation before any download.

---

## 13. Health-insurance feasibility

**Not in the pipeline.** Candidate: **`B27001` — Health Insurance Coverage Status
by Sex by Age** (detailed table, tract level, ACS 5-year), from which an uninsured
share is built by summing the "No health insurance coverage" cells over the
civilian noninstitutionalized population. The subject table `S2701` reports the
percentage directly but is a different product family from the B-tables this
pipeline uses; B27001 is the consistent choice.

There is **no CRS-specific theoretical mechanism** by which health insurance
affects a community's floodplain-management activity. Treat it as a broader
**socioeconomic-vulnerability proxy** and expect it to be strongly correlated
with poverty — its incremental information beyond `poverty_pct` must be measured
before it is used for anything.

Legitimate framing: *are NFIP-positive tracts without a CRS-credited policy also
characterized by broader socioeconomic vulnerability, including higher uninsured
rates?* **Role: descriptive / exploratory.** Never "no health insurance causes no
CRS".

---

## 14. Political-data feasibility

**No election or political data exist anywhere in this repository** (searched by
filename and content; the two apparent hits were false matches on "selection").

### Candidate sources

| source | geography | coverage | provenance | note |
|---|---|---|---|---|
| **MIT Election Data & Science Lab (MEDSL), county presidential returns**, Harvard Dataverse | county (FIPS) | national, 2000– | versioned, DOI-stable, widely cited | **recommended** |
| **VEST precinct boundaries + returns**, Harvard Dataverse | precinct | national but assembled state-by-state | DOI-stable, research-grade | needs areal interpolation to tracts |
| Dave Leip's *Atlas of U.S. Presidential Elections* | county | national, long series | stable citation | subscription; reproducibility for a third party is weaker |

Exact DOI and current version must be verified at download time; I did not fetch
anything.

### Year: 2020 vs 2024

**Recommend 2020.** CRS classifications are set through a multi-year application
and verification cycle and typically predate both elections; the 2024 election
(Nov 2024) is essentially contemporaneous with the 12/31/2024 in-force snapshot,
so it offers no timing advantage and is closer to being a co-outcome than a
context. 2020 is predetermined relative to the snapshot and to virtually all
current classifications. County partisan geography is highly persistent, so the
choice is unlikely to matter much — which is itself a reason to prefer the
predetermined one. A 2024 replication can be a stability check if the data are
easy to obtain.

### Geography: county vs precinct

**Recommend county-level.** It joins on the county FIPS already present, is
transparent, and aligns with the existing clustering discussion. Precinct-to-tract
crosswalking would require areal or population-weighted interpolation across
non-nesting boundaries, and would introduce a large provenance and
boundary-matching burden for a variable that is **exploratory**. Do not
precinct-crosswalk.

### Variable and role

Two-party Republican vote share = R / (R + D), joined on county FIPS, repeated
across the tracts of a county. Expected coverage: essentially all counties, with
known exceptions (Alaska reports by district, not county).

**Role: exploratory contextual extension only.** Interpret as *political
context/geography*, never a political causal effect, and keep it out of the
primary control set — a county-constant regressor alongside State FE and county
clustering is a context variable, not a confounder adjustment.

**No download without author approval.**

---

## 15. Other socioeconomic descriptors

For the "credited vs no-credited" profile comparison (§12 of the brief):

| candidate | source | tract? | in pipeline? | role |
|---|---|---|---|---|
| poverty rate | B17001 | yes | **yes** | focal |
| median household income | B19013 | yes | **yes** | descriptive (collinear with poverty) |
| owner-occupied units / tenure | B25003 | yes | **yes** | control (B1) |
| flood EAL | NRI | yes | **yes** | control (B1) |
| population | NRI | yes | **yes** | descriptive |
| race/ethnicity shares | B03002 | yes | no | heterogeneity (§11) |
| housing age | B25034/B25035 | yes | no | descriptive/exploratory |
| uninsured share | B27001 | yes | no | descriptive/exploratory |
| educational attainment | B15003 | yes | no | descriptive only |
| age 65+ share | B01001 | yes | no | descriptive only |
| median home value | B25077 | yes | no | descriptive; high collinearity risk |
| population density | B01003 + TIGER land area | yes | partial | descriptive |

Missingness, vintage and exact universes must be checked per table **at the time
of any approved download** — not assumed here.

---

## 16. Collinearity / overlap

Expected overlaps, to be measured before anything is promoted:

* **poverty ↔ median income** — strongly negative; never both as controls.
* **poverty ↔ uninsured share** — expected strong positive; the uninsured share
  may carry little independent information, which is the main empirical question
  for §13.
* **poverty ↔ race/ethnicity shares** — substantial; this is *why* the
  heterogeneity models must be pre-specified and few, and why interactions must
  be read as descriptive gradients rather than as decompositions.
* **housing age ↔ pre-FIRM ↔ flood exposure ↔ urbanicity** — a tangle; housing
  age is not a clean addition to a model that already contains `flood_eal`.
* **political context ↔ state, urbanicity, race, income** — highly correlated
  with everything, and county-constant; exploratory only.
* **`log_owner_occ` ↔ `log_pop`** — near-duplicates; another reason to drop
  `log_pop` when moving to B1.

Required diagnostics before promotion: pairwise correlation matrix, VIF on the
proposed design, and the rank check the equity stage already performs elsewhere.

---

## 17. Literature-gap positioning

**Caveat.** There are no literature notes or bibliography files in this
repository (`docs/` contains decisions, pre-registrations and diagnostics only),
and I could not consult external sources from this environment. The table below
states what is *well established* in general terms; every row must be checked
against the author's own reading before it is used in the thesis, and no claim of
the form "nobody has studied X" appears anywhere in it.

| literature finding | already known | what this thesis adds | remaining overlap | strength |
|---|---|---|---|---|
| Determinants of community CRS participation and activity level (flood risk/history, claims, income, population, fiscal capacity, education, housing) | extensively studied at community/jurisdiction level | nothing — explicitly **not** the contribution | total | avoid framing here |
| Socioeconomic correlates of CRS at community level | studied | this is at **tract** level, on the **observed policy portfolio** | substantial | moderate |
| Distribution of NFIP premiums/subsidies across income | studied | CRS-credit *incidence* specifically, separated from classification strength | partial | moderate |
| Equity of flood-mitigation benefits | active area | national tract-level overlay of CRS-credit geography with flood exposure and poverty | partial | moderate |
| **Separation of credit incidence (H9a) from conditional classification strength (H9b)** | rarely separated explicitly | the two-margin decomposition, with the conditional population stated | low | **strongest** |

The defensible contribution is the combination: *policy-rated CRS-benefit
incidence at census-tract level* + *the incidence/strength separation* + *tract
socioeconomic and racial/ethnic heterogeneity* + *national spatial overlay with
flood exposure*. Not any one of those alone.

---

## 18. Recommended final H9 architecture

**Main text**

* **H9a** — fractional logit of the CRS-credit share; equal tract; B1 controls
  (`poverty_pct`, `log_owner_occ`, `flood_eal`) + State FE; clustered per §8.
  Headline = poverty APE in percentage points.
* **H9b** — OLS of `10 − mean credited class` on the same right-hand side, on the
  credited-tract subsample, interpretation explicitly conditional.
* Descriptive geography: state/county tables, flood-risk × credit cross-tab,
  no-credit map, equal-tract **and** policy-weighted summaries, labelled.

**Supporting**

* Binary "any observed CRS-credited policy" logit (companion, stated as
  near-duplicate of H9a).
* Poverty-decile descriptive functional-form check.
* Credited-vs-no-credited socioeconomic profile table.

**Exploratory (approval required, each separately)**

* Race/ethnicity heterogeneity (B03002) — 2–3 pre-specified models.
* Political context (MEDSL county, 2020) — contextual only.
* Housing age (B25034), uninsured share (B27001) — descriptive.

**Appendix**

* Raw-share OLS with out-of-range fitted-value count.
* Minimum-book sensitivity (n ≥ 5, n ≥ 20).
* Original-orientation mean class, to show the sign flip is arithmetic.
* Single-credited-class subsample for H9b.
* Alternative clustering (community / two-way).

**Is the brief's provisional hierarchy coherent?** Yes, with three amendments:
(i) the B1 control set replaces the legacy set — this is a change from what H9
does today, not a continuation; (ii) the binary margin must be labelled a
companion rather than a third headline, because 93.2% boundary mass makes it
near-mechanically equivalent to H9a; (iii) clustering must be revisited because
the treatment is assigned at a level that cross-cuts counties.

---

## 19. Exact author decisions still required

1. **NULL semantics** — reconcile D-M1 ("confirmed against OpenFEMA
   documentation") with `H9_A2_LIMITATION` ("not documented"). The data support
   D-M1; the two statements should not both stand.
2. **Class 10** — confirm it stays bundled with NULL for the credited/not split
   (25 communities), and that it is never *described* as identical to NULL.
3. **Control set** — approve the move from the legacy set to B1.
4. **Clustering** — county (comparability) vs dominant community (assignment) vs
   two-way.
5. **H9b orientation** — `10 − mean class` vs original class.
6. **Denominator** — raw policy counts vs crosswalk-adjusted mass.
7. **Analysis sample** — decompose and approve the ~5,500-tract loss between the
   68,239 NFIP-positive tracts and the 62,727 currently fitted.
8. **Minimum-book rule** — sensitivity only, or a sample restriction?
9. **Race/ethnicity** — approve B03002 download and the specific heterogeneity
   models and reference category.
10. **Political data** — approve source, year and county-level design.
11. **Housing age / uninsured** — approve or drop.
12. **Sign-note correction** — approve rewording (the current text is wrong in
    published CSVs).
13. **Terminology** — approve the "carries a CRS-related credit" vocabulary
    replacing "participation"/"depth".

---

## 20. Proposed implementation plan (NOT implemented)

Files that *would* need changing later, in order:

1. `src/04_acs_data_load.py` — add B03002 (and, if approved, B25034/B27001).
   Requires an ACS download; touches the SQ1 upstream chain, so its effect on
   `acs_analysis_*` must be checked for invariance.
2. `src/06_acs_filters_applied.py` — derive the new shares.
3. **New** `data/raw/elections/` + a loader, if political context is approved.
4. `src/11_SQ3_equity.py` — rewrite the H9 block: B1 controls, fractional logit,
   `10 − mean class`, corrected sign note, corrected terminology, decomposed
   no-credit categories.
5. `src/11b_SQ3_robustness.py` — OLS, minimum-book, alternative clustering,
   orientation check.
6. `src/13_figures.py` — geography and descriptive figures (a separate,
   post-freeze, author-approved step).
7. `docs/decisions_sq3.md` — record every decision above.
8. New tests mirroring the existing pattern: outcome definition, population
   exclusion of zero-NFIP tracts, the conditional H9b population, and the
   no-credit category decomposition.

---

## Decision table

```
H9a outcome:                     RECOMMENDED — share of a tract's in-force policies with crsClassCode 1-9,
                                 NFIP-positive tracts only
H9a primary estimator:           RECOMMENDED — Papke-Wooldridge fractional logit, equal tract, poverty APE in pp
H9a controls:                    RECOMMENDED — B1 (poverty_pct, log_owner_occ, flood_eal) + State FE
                                 (a change from the legacy set H9 uses today)
H9b outcome representation:      RECOMMENDED — 10 - mean credited class (monotone recoding, class units, never a %)
H9b primary estimator:           RECOMMENDED — OLS on the credited-tract subsample, interpretation conditional
Clustering:                      UNRESOLVED — county cross-cuts the community level at which CRS is assigned
Race/ethnicity:                  supporting (heterogeneity) — requires B03002 download, author approval
Housing age:                     exploratory / descriptive
Uninsured share:                 exploratory / descriptive
Political context:               exploratory
Preferred election source:       MIT Election Data & Science Lab county presidential returns (Harvard Dataverse)
Preferred election year:         2020 (predetermined relative to the 2024 snapshot)
Preferred political geography:   county-level, joined on county FIPS; no precinct crosswalking
Income threshold:                DROP - author decision
No-credit terminology:           "NFIP-positive tract with no observed CRS-credited policy",
                                 decomposed into NULL-only / class-10-only / mixed; never "does not participate"
Current sign bug confirmed:      YES
Canonical code modified:         NO
Canonical outputs modified:      NO
Commit created:                  NO
```
