# H9 CRS POLICY-RATING EQUITY IMPLEMENTATION

> **SCIENTIFICALLY FROZEN 2026-08-18.** Author decisions implemented; see §32
> for the freeze record and `docs/11_h9_final_measurement_audit.md` for the
> evidence behind them. Final statuses: **H9a SUPPORTED** (for the incidence of
> *recorded* positive CRS classifications only), **H9b NOT SUPPORTED**,
> **H9c RETIRED**.

**Overarching H9**

> CRS-related policy-rating information is socioeconomically patterned across
> U.S. census tracts within the observed NFIP portfolio.

No broader claim about equitable receipt of realized CRS benefits is made.

**Branch** `sq-analysis` · **implemented** 2026-08-18 · **not committed**
**New code** `src/04b_acs_race_load.py`, `src/sq3_h9_core.py`,
`src/11d_SQ3_h9_crs_equity.py`, `tests/test_h9_crs_policy_rating_equity.py`
**Modified** `src/11_SQ3_equity.py` (comment-only deprecation banner, +29 lines)

---

## 1. Final research question

> Are CRS-related policy-rating classifications within the observed NFIP
> portfolio socioeconomically and racially/ethnically patterned across U.S.
> census tracts?

Associational and ecological throughout. Poverty and race are tract
characteristics; nothing here observes a household.

## 2. Final H9a/H9b architecture

| | H9a — incidence | H9b — strength |
|---|---|---|
| outcome | `crs_discount_class_share` | `crs_strength_mean` |
| definition | policies with `crsClassCode` 1–9 ÷ **all** observed tract policies | mean (10 − class) over class 1–9 policies only |
| population | tracts with ≥1 observed 2024 policy | H9a tracts with ≥1 class 1–9 policy |
| model | fractional logit (Papke–Wooldridge 1996) + State FE | OLS + State FE |
| RHS | `poverty_pct + log_owner_occ + flood_eal` + State FE | identical |
| weighting | equal tract | equal tract |
| inference | county-clustered, two-sided | county-clustered, two-sided |
| prediction | β_poverty < 0 | β_poverty < 0 |

## 3. Retired H9c

H9c (CRS → observed NFIP participation) was **considered during research design
and retired by author decision**, to keep H9 focused on CRS-related
policy-rating equity. No live code models policy presence as an H9 outcome.
The H9c diagnostics (`docs/11_h9c_april_vs_december_snapshot_audit.md`,
`docs/11_h9c_utah_snapshot_anomaly_audit.md`) and the retired
independent-community-geography diagnostics are **kept as provenance** and were
not deleted or rewritten.

## 4. NFIP CRS field definition

Retrieved from the OpenFEMA data dictionary on 2026-08-18 and stored verbatim
in `sq3_h9_core.H9_FIELD_DEFINITION`:

> "The Community Rating System (CRS) Classification Credit Percentage used to
> rate the policy."

Source: `https://www.fema.gov/api/open/v1/DataSetFields`, dataset `openfema-74`
(FimaNfipPolicies v2), field `crsClassCode`, `lastRefresh`
2024-08-27T19:21:04.454Z. **This matches the author-supplied wording exactly**,
so the policy-rating interpretation is confirmed by the official source rather
than assumed (§66 stop condition 2 cleared).

## 5. CRS class interpretation

Class 1 strongest → class 9 weakest discount-bearing → class 10 no premium
reduction. Because "lower is better" reads backwards against every other
measure in the stage, H9b stores **strength = 10 − class**, so higher is
stronger and *both* hypotheses predict a negative poverty coefficient.

**§3 support gate — PASSED.** In the 2024 analytical sample `crsClassCode` is
`SMALLINT` with observed support **{2,…,10}**, min 2, max 10, **zero values
outside 1–10**, and no value above 10. A percentage reading would require
values above 10; none exist. **Class 1 is absent** — checked, not assumed.

## 6. RR2.0 discount-schedule limitation

The OpenFEMA field description itself carries the pre-RR2.0 SFHA/non-SFHA
schedule (SFHA 45/40/…% vs non-SFHA 10/5%) and closes with *"These percentages
are subject to change. Always refer to the Flood Insurance Manual."* That
zone-specific schedule does not describe the RR2.0 architecture rating 2024
policies, so **no class-implied discount percentage is constructed** (§16
condition not met). All measures stay in **CRS class units**.

## 7. 2024 policy snapshot and analytical population

Canonical and unchanged: `sq2_core.in_force_sql(2024)` → effective ≤ 2024-12-31,
termination > 2024-12-31, cancellation NULL or > 2024-12-31. **2,463,139**
policies. No April snapshot was created; no boundary rule was altered. One row
= one policy in this sample (`01_nfip_explore.py:320`).

## 8. CRS code distribution

`h9_crs_policy_class_distribution_2024.csv`

| class | strength | policies | share | tracts | states |
|---|---|---|---|---|---|
| 2 | 8 | 747 | 0.030% | 106 | 1 |
| 3 | 7 | 59,191 | 2.403% | 1,032 | 6 |
| 4 | 6 | 13,828 | 0.561% | 677 | 9 |
| 5 | 5 | 164,001 | 6.658% | 1,547 | 18 |
| 6 | 4 | 615,162 | 24.975% | 7,879 | 31 |
| 7 | 3 | 398,100 | 16.162% | 7,585 | 41 |
| 8 | 2 | 413,681 | 16.795% | 9,127 | 50 |
| 9 | 1 | 179,405 | 7.284% | 5,502 | 49 |
| 10 | — | 8,066 | 0.327% | 351 | 12 |
| NULL | — | 610,958 | 24.804% | 42,426 | 54 |

## 9. NULL and Class-10 accounting

| bucket | policies | share |
|---|---|---|
| class 1–9 (discount-bearing) | 1,844,115 | 74.868% |
| class 10 (no reduction) | 8,066 | 0.327% |
| NULL | 610,958 | 24.804% |
| **invalid** | **0** | **0.000%** |

Sums to the sample exactly; asserted at national level and again per tract
(`class_1_9 + class_10 + NULL == n_policies` for every tract).

**NULL is not given a substantive meaning.** NFIP documentation does not
establish that NULL means "the community does not participate in CRS", so the
measure is named for what is **recorded**, not for what is received. NULL
contributes nothing to the numerator and stays in the denominator.

## 10–11. H9a and H9b construction

H9a numerator = class 1–9 only (class 10 and NULL excluded); denominator = every
observed policy. H9b = mean of (10 − class) over class 1–9 policies; a tract
with none gets **NA, never 0** — asserted in code and in tests. Policy weighting
happens *inside* the tract outcome; the regressions are equal-tract weighted.

## 12. Canonical tract-universe reconciliation

The universe is **not** rebuilt from raw ACS: it is
`11_SQ3_equity.load_sample(include_zeros=False)`, the same NFIP-positive
population the rest of SQ3 uses. `h9_tract_universe_reconciliation_2024.csv`
records every disagreeing tract:

| reason | tracts |
|---|---|
| in both — no difference | **62,727** |
| policies observed but tract fails ACS validity / control completeness | 4,926 |
| canonical NFIP-positive by panel count but no policy row at the 2024-12-31 snapshot | 1,288 |
| territory: excluded from the SQ3 analysis states | 586 |

**H9a** 62,727 tracts · 2,915 counties · 50 states · 2,413,207 policies.
**H9b** 27,420 tracts (asserted a subset of H9a).

*Note on the 1,288.* The canonical panel's `n_policies_y1` is a
crosswalk-adjusted count and can be positive without a policy row carrying that
`censusTract` at the snapshot. This is a definitional difference between the
panel and the raw snapshot, not a defect, and it is recorded rather than
absorbed.

## 13–14. ACS race/ethnicity construction and validation

Added by a **new additive stage** `src/04b_acs_race_load.py` →
`data/processed/acs_race_{year}.parquet`.

**Why a separate stage rather than a sixth table in `04_acs_data_load.py`:**
adding B03002 there would force a re-run of 04 and 06, regenerating
`acs_analysis_2024.parquet` — the file defining the tract universe for H6, H7,
H8 and downstream SQ1/SQ2. Acquiring one supporting extension must not put the
canonical Equity sample at risk (§66 stop condition 4). The Census API idiom is
**not duplicated**: the per-state fetch, numeric conversion and sentinel
handling are imported from 04 via `core_io.load_sibling`.

Verified after the run: `acs_analysis_2024.parquet` SHA-256 **unchanged**
(`8E40A859…97A0C1`).

| code | group |
|---|---|
| B03002_003 | NH White |
| B03002_004 | NH Black |
| **B03002_005** | **NH American Indian and Alaska Native** |
| **B03002_006** | **NH Asian** |
| B03002_012 | Hispanic or Latino |

`Other` = total − White − Black − Hispanic − Asian, labelled **residual Other**
and never "minority", "other race" or "AIAN". AIAN is carried separately as
`aian_nh_*` for descriptive transparency.

**§31 verified in production**, not inherited: B03002_001 == B01001_001 for
**83,608 of 83,608** positive-population tracts (100.0000%).

**§33 validation:** 84,401 tracts, 793 zero-population (given NaN shares, never
0), max |share-sum − 1| = **2.22e-16**, zero negative residuals, zero shares
outside [0,1], zero missing among positive-population tracts. No clipping.

## 15–16. H9a primary model, rationale and result

*Estimand*: the tract-level association between poverty and the share of a
tract's observed policies carrying a recorded discount-bearing CRS class.
*Model*: fractional logit, because the outcome is a fraction with large mass at
**exact 0 (56.3%) and exact 1 (36.7%)**; Papke–Wooldridge quasi-MLE is
consistent under correct conditional-mean specification and admits the boundary
values as ordinary observations — nothing is clipped or epsilon-shifted.
*Alternative*: OLS, reported as robustness (§17) but not primary because it
does not respect the unit interval. *Limitation*: NULL semantics (§9).

> **H9a: −2.821 pp per +10 pp poverty**, 95% CI [−4.123, −1.519],
> p = 2.18 × 10⁻⁵, n = 62,727 tracts / 2,915 counties.
> **Direction as predicted → SUPPORTED.**

**Interpretation (the only one this licenses):**

> Higher tract poverty is associated with a **lower incidence of recorded
> positive CRS classifications** among observed NFIP policies.

**Support is confined to recorded classification incidence.** It does not extend
to CRS benefit receipt, realized discounts, or community CRS participation.

### The NULL assumption — stated here, not in a footnote

> **Policies with `crsClassCode` = NULL are analytically treated as having no
> recorded CRS-related rating benefit applied. FEMA does not explicitly define
> the substantive meaning of the NULL state.**

**H9a is not robust to an alternative treatment of NULL, and no robustness to
one is claimed.** Class 1–9 is **99.5595%** of all non-NULL valid codes, so this
is empirically a *recorded-1–9-versus-NULL* contrast, not 1–9-versus-10. The
same specification fitted to the **NULL share** returns **+2.898 pp** per +10 pp
poverty (CI [+1.599, +4.197], p = 1.2e-05) — the **mirror image** of H9a. The
coded-only sensitivity has almost no identifying variation because **98.80%** of
its tracts equal exactly 1, so its null reflects absent variation rather than a
refuted association.

Carried on `h9a_crs_incidence_poverty_model_2024.csv`,
`h9_primary_summary_2024.csv`, `h9a_null_dependence_2024.csv` and the manifest.

## 17. H9a OLS robustness

Identical RHS: **−2.905 pp**, CI [−4.253, −1.557], p = 2.5 × 10⁻⁵. Same sign,
near-identical magnitude.

## 18–19. H9b primary model, rationale and result

*Estimand*: among policies that do carry a discount-bearing class, the
association between poverty and mean rating strength. *Model*: OLS, because the
outcome is a **policy-weighted continuous mean** of class-derived strength
values, not an ordinal single-policy class — an ordered logit/probit would
misrepresent the unit of observation. *Alternative*: none adopted. *Limitation*:
conditional on incidence, so it says nothing about tracts with no CRS-classed
policy.

Functional-form diagnostic (`h9b_functional_form_diagnostic_2024.csv`): support
1.00–8.00, 89.7% integer-valued, no boundary pile-up pathology, R² 0.225. **OLS
is not clearly inadequate**, so the family was not changed.

> **H9b: −0.048 strength units per +10 pp poverty**, 95% CI [−0.111, +0.015],
> p = 0.135, n = 27,420 tracts.
> **NOT SUPPORTED.**

Wording: *the point estimate was negative in the hypothesised direction, but the
confidence interval included zero.* "Directional only" is **not** a hypothesis
status in this thesis and no longer appears in code or outputs.

## 20. Measurement-support sensitivity

The old `n_policies >= 5` check is **retired for H9b** as the scientifically
relevant support test. H9b's tract value is a mean over **Class 1–9** policies,
so its support is `n_crs_strength_policies`; the total-book floor admitted
**1,290 tracts (4.70%)** whose strength mean still rested on fewer than five
relevant policies. H9a keeps a total-policy floor, because its denominator *is*
all observed policies.

| spec | support variable | n | estimate | 95% CI | p | role |
|---|---|---|---|---|---|---|
| H9a primary | — | 62,727 | −2.821 | [−4.123, −1.519] | 2.2e-05 | primary |
| H9a `n_policies ≥ 5` | n_policies | 35,739 | −3.463 | [−4.972, −1.954] | 7.4e-06 | sensitivity |
| **H9b primary** | ≥1 Class 1–9 | 27,420 | **−0.048** | [−0.111, +0.015] | 0.135 | **primary** |
| ~~total `n_policies ≥ 5`~~ | wrong count | 18,836 | −0.081 | [−0.149, −0.014] | 0.019 | **superseded** |
| **H9b `n_crs_strength_policies ≥ 5`** | Class 1–9 count | 17,546 | **−0.080** | [−0.148, −0.012] | 0.022 | **sensitivity only** |

**The ≥5 CRS-classed result is NOT promoted to primary.** It improves support
for the tract-level mean, but it **changes the analytical population** (36% of
H9b tracts are dropped), and **no universal threshold of five defines the
estimand**. All rows, including the superseded one, are kept in
`h9_support_sensitivity_2024.csv` so the correction is auditable.

## 21. Race composition models (§35–37)

Four symmetric single-share models per outcome, Holm-corrected within outcome.
Contrast: **+10 pp group share**.

**These are associations with the incidence of *recorded positive CRS
classifications*** — never with CRS benefits or realized discounts. They are
ecological: statements about tract composition, not about households of any
group. H9b race results remain conditional-strength analyses. All pre-specified
results are retained and none is reinterpreted.

**H9a** (pp of the recorded CRS Class 1–9 share)

| group | estimate | 95% CI | p raw | p Holm |
|---|---|---|---|---|
| NH White | **−2.194** | [−2.945, −1.443] | 1.03e-08 | **4.10e-08** |
| NH Black | **+2.309** | [+1.385, +3.233] | 9.65e-07 | **2.89e-06** |
| Hispanic | +0.563 | [−0.517, +1.643] | 0.307 | 0.307 |
| NH Asian | **+4.653** | [+2.420, +6.886] | 4.42e-05 | **8.84e-05** |

**H9b** (strength units) — **all four null**: White −0.015 (Holm 1.000), Black
+0.012 (Holm 1.000), Hispanic +0.001 (Holm 1.000), Asian +0.045 (Holm 0.731).

Joint composition model (White omitted, `Other` a nuisance term) in
`h9_joint_composition_models_2024.csv`. The symmetric models are **not**
described as the joint compositional estimand.

## 22. Poverty × race heterogeneity (§38–40)

Four separate interaction models per outcome; evaluation points **p25 / median
/ p75**, which were distinct for all four groups, so no fallback rule was
triggered (the fallback ladder is defined in `interaction_points` *before* any
p-value is seen). Marginal poverty associations at each point are in the
`*_poverty_race_interactions_2024.csv` tables.

| outcome | group | interaction coef | p raw | p Holm |
|---|---|---|---|---|
| H9a | NH White | −0.0431 | 9.2e-05 | **3.68e-04** |
| H9a | NH Asian | +0.1289 | 0.0094 | **0.0281** |
| H9a | NH Black / Hispanic | +0.0080 / +0.0093 | 0.457 / 0.555 | 0.915 / 0.915 |
| H9b | NH White | −0.0246 | 0.0028 | **0.0111** |
| H9b | Black / Hispanic / Asian | — | 0.284 / 0.558 / 0.124 | 0.568 / 0.568 / 0.371 |

## 23. Multiple-testing correction

Four pre-specified Holm families of four tests each, fixed before results were
read: H9a composition, H9b composition, H9a poverty×composition, H9b
poverty×composition. All four families are **complete** — no group was dropped,
and null results are retained in the outputs. Holm was not applied to
descriptive tables.

## 24. Community/county dependence diagnostic

Built from `nfipRatedCommunityNumber` in the policy data — **no external
dataset** (`h9_community_dependence_diagnostic_2024.csv`):

| quantity | value |
|---|---|
| rated communities | 16,874 |
| communities per tract (mean / max) | 1.29 / 11 |
| tracts in a single community | **76.27%** |
| tracts per community (median) | 2 |
| communities crossing county lines | **6.43%** |
| dominant-community share (mean) | 0.942 |
| dominant share > 50 / 75 / 90 / 99% | 96.9 / 88.2 / 82.5 / 77.8% |
| **`crsClassCode` constant within rated community** | **100.00%** |

The constancy claim was **re-verified in the final sample**, not inherited.

## 25. Cluster robustness

Point estimates are identical across covariance structures by construction, and
that is asserted in the tests.

| | county (primary) | dominant community | two-way (CGM) |
|---|---|---|---|
| H9a | −2.8210, p = 2.18e-05 | −2.8210, p = 1.34e-06 | −2.8210, p = 2.32e-05 |
| H9b | −0.0480, p = 0.134 | −0.0480, p = 0.088 | −0.0480, p = 0.137 |

**Inferential conclusions are stable**: H9a significant under all three, H9b
under none. County clustering is retained as primary for consistency with the
rest of the Equity analyses — *not* because of its p-value (it is in fact the
most conservative of the three). §66 stop condition 6 does not trigger.

## 26. Descriptive socioeconomic / racial profile

| incidence group | tracts | poverty | White | Black | Hispanic | Asian | policies |
|---|---|---|---|---|---|---|---|
| none recorded (share = 0) | 35,307 | 11.83 | 0.677 | 0.097 | 0.132 | 0.042 | 12.8 |
| partial (0 < share < 1) | 4,387 | 10.29 | 0.641 | 0.106 | 0.158 | 0.044 | 86.5 |
| all recorded (share = 1) | 23,033 | 12.33 | 0.524 | 0.147 | 0.210 | 0.062 | 68.7 |

Descriptive only. Note the unadjusted pattern runs **opposite** to the adjusted
poverty gradient — the adjusted models condition on State FE, housing scale and
flood risk, and CRS-rated geography is concentrated in particular states.

## 27. Retired old H9 outputs and terminology

| retired | replacement |
|---|---|
| `crs_participation_share` | `crs_discount_class_share` |
| `crs_depth_mean_class` (mean CLASS, sign backwards) | `crs_strength_mean` (10 − class, higher = stronger) |
| "CRS participation", "discount depth" | "recorded discount-bearing CRS-class share", "CRS rating strength" |
| NULL ≡ "community does not participate" | NULL given no substantive status |
| H9a OLS primary | fractional logit primary, OLS robustness |
| legacy `_CONTROL_COLS` (owner_share, mortgage_share, log_pop) | B1: poverty + log_owner_occ + flood_eal + State FE |

**⚠ OPEN AUTHOR DECISION — the old block could not be deleted.**
`output/tables/sq3/primary/05_h9_crs_terciles_2024.csv` is a **registered input
to the frozen figure pipeline** (`13_figures.py`, figure
`sq4_h9_crs_participation_depth`, in `FIGURE_SOURCES`), and
`11b_SQ3_robustness.py:834` calls `compute_h9_tract_measures()`. Deleting the
old H9 would break the frozen 92-figure baseline, which §61 places out of
scope. I therefore added a **comment-only deprecation banner** to the old
section in `11_SQ3_equity.py` (no numerical change; all 52 pre-existing SQ3
primary outputs verified byte-identical) and record the retirement of the old
figure and its two tables as an author decision. It was not made silently.

## 28. Tests

`tests/test_h9_crs_policy_rating_equity.py` — **47 tests, all passing**, covering
every item A–P of §58: no external CRS source (parametrised over six forbidden
path shapes plus a source scan), canonical snapshot, class 1–9 numerator, class
10 and NULL excluded, denominator retains all policies, strength orientation
(class 2 > class 8), H9b excludes class 10, no-positive-class → NA not zero, the
exact toy examples (`[5,7] → mean strength 4`; `[5,10,NULL,7] → 0.5`),
B03002_005 = AIAN / 006 = Asian parsed from the loader's AST, shares sum to 1,
boundary retention, equal-tract weighting, and absence of the legacy control
block. Plus output-level checks that clustering never moves a point estimate.

Regression: `tests/test_sq3_equity.py` **134 passed**;
`tests/test_in_force_single_definition.py` passed.

`tests/test_ct_geography.py` has **2 failures that are pre-existing** and
unrelated: it reads only `acs_analysis_*.parquet` (2026-07-27) and
`dyn_panel_tract.parquet` (2026-08-09), none of which this work touched. Per §64
they were left alone.

## 29. Limitations

1. **The field is a policy-rating attribute**, not an observed published
   community CRS class, and not a guaranteed realized household discount.
2. **NULL is 24.8% of policies** and its meaning is undocumented. H9a is an
   incidence-of-*recorded*-classification measure for that reason.
3. **No discount percentage** is derivable for RR2.0-era policies from the
   schedule in the field description.
4. **Class 1 is absent** from the 2024 sample; strength support is 1–8 at
   policy level.
5. **Ecological**: tract-level associations only.
6. **H9b is conditional** on incidence, so H9a selection is not modelled.
7. `config.NFIP_PATH` remains stale (out of scope, §65) — it blocks re-running
   stages 00–03 but not H9.

## 29b. Overall CRS rating strength — supporting decomposition only

`h9_crs_margin_decomposition_2024.csv`. Defined as
**incidence × conditional strength** (Class 10 and NULL scored 0 under the same
NULL assumption); the identity is asserted in `sq3_h9_core` at construction.

- mean **1.188**, **56.3% exactly zero**
- **+10 pp poverty → −0.1005 units**, CI [−0.154, −0.047], p = 2.5e-04
- evaluated at means, **≈81%** of the gradient runs through the **incidence**
  margin (incidence channel −0.0818, strength channel −0.0195)

**This is not H9c and not independent confirmation of H9a**: it rests on the
same NULL = 0 analytical assumption. Its coded-only counterpart is −0.0437
(p = 0.180). Role: **supporting decomposition only**.

## 30. Final thesis interpretation

Within the observed NFIP portfolio, **higher tract poverty is associated with a
lower incidence of recorded positive CRS classifications** — about 2.8
percentage points per 10-point rise in the poverty rate, after adjustment for
housing-stock scale, flood risk and state. The association is stable under OLS,
under a support floor, and under three covariance structures. Its meaning is
bounded by the NULL assumption above: it describes whether a discount-bearing
CRS class is **recorded at all**, not whether a benefit is received.

**Conditional on a Class 1–9 rating being recorded, the strength of that
classification is not statistically distinguishable from zero** — the point
estimate is negative as hypothesised, but the confidence interval includes zero.

> The socioeconomic gradient in overall CRS-related policy rating appears to
> arise primarily through the incidence of recorded discount-bearing CRS
> classifications rather than through systematic differences in classification
> strength conditional on such ratings being observed.

The race extensions show tracts with larger NH Black and NH Asian population
shares have *higher* recorded CRS-classification incidence and those with larger
NH White shares *lower*, conditional on poverty — and no composition association
with conditional strength at all.

## 32. Freeze record — author decisions implemented

| # | decision | implemented as |
|---|---|---|
| 1 | H9a wording = recorded-classification incidence | `H9A_INTERPRETATION`, `H9A_OUTCOME_DESCRIPTION`, on every H9a table |
| 2 | NULL assumption stated prominently + NULL gradient reported | `H9_NULL_ASSUMPTION`, `H9_NULL_DEPENDENCE`, `h9a_null_dependence_2024.csv`, §16 above |
| 3 | H9a stays primary, **SUPPORTED**, scope-limited | `H9A_SUPPORT_SCOPE`; no robustness to alternative NULL treatment claimed |
| 4 | H9b unrestricted primary, **NOT SUPPORTED** | `_support()` rewritten; "directional only" removed from code and outputs |
| 5 | Retire total ≥5; use `n_crs_strength_policies >= 5`, sensitivity only | `h9_support_sensitivity_2024.csv` (superseded row retained) |
| 6 | Overall strength = supporting decomposition only | `h9_crs_margin_decomposition_2024.csv`; identity asserted in core |
| 7 | Race extensions described as incidence associations | `association_with` / `ecological` columns on both race tables |
| 8 | Overarching wording | `H9_OVERARCHING`, carried on the summary |
| 9 | Final statuses recorded | `h9_primary_summary_2024.csv` |
| 10 | Provenance preserved | all 11 audit diagnostics retained, including null findings |
| 11 | Figure pipeline untouched | `git diff src/13_figures.py` empty; deprecation banner left in place |
| 12 | Tests | 239 passed |

**§11 — old figure input.** `05_h9_crs_terciles_2024.csv` remains in place with
its deprecation banner. **It must be replaced during the later Equity figure
refactor**, together with the `sq4_h9_crs_participation_depth` figure and the
`compute_h9_tract_measures()` call in `11b_SQ3_robustness.py:834`.

## 31. Remaining author decisions

1. **H9b small-book sensitivity (§20).** The ≥5-policy floor changes H9b from
   DIRECTIONAL ONLY to SUPPORTED. Which is primary is the author's call; the
   brief forbids choosing on significance.
2. **Retirement of the old H9 figure (§27).** Removing
   `05_h9_crs_gradient/terciles_2024.csv` and `compute_h9_tract_measures()`
   requires touching the frozen figure pipeline and `11b_SQ3_robustness.py`.
3. **Whether the old income-tercile CRS table is still needed (§42).** It is
   redundant against the poverty gradient plus the race analyses; my
   recommendation is to retire it with the old figure.
4. **Whether the H9a/H9b split should be reported as the headline framing** —
   incidence significant, strength not.
5. **Commit** — nothing has been committed.

---

## Final decision table

```
H9 data source:                        canonical NFIP policy microdata ONLY
external CRS classification data used: NO
Wayback CRS data used:                 NO
Community Status Book used:            NO
community CRS polygons used:           NO
H9c:                                   RETIRED (diagnostics preserved)
policy snapshot:                       2024-12-31 (sq2_core.in_force_sql, unchanged)
crsClassCode exact NFIP definition:    "The Community Rating System (CRS)
                                       Classification Credit Percentage used to
                                       rate the policy." (OpenFEMA openfema-74,
                                       FimaNfipPolicies v2, lastRefresh
                                       2024-08-27; retrieved 2026-08-18)
observed crsClassCode support:         {2,3,4,5,6,7,8,9,10} - class 1 ABSENT
Class 1-9 policy count/share:          1,844,115  /  74.868%
Class 10 policy count/share:           8,066      /   0.327%
NULL policy count/share:               610,958    /  24.804%
invalid CRS codes:                     0
H9a outcome:                           recorded discount-bearing CRS-class share
H9a model:                             fractional logit + State FE
H9a sample n:                          62,727 tracts (2,915 counties, 50 states,
                                       2,413,207 policies)
H9a poverty +10pp APE:                 -2.821 pp
H9a 95% CI:                            [-4.123, -1.519]
H9a direction:                         negative (as predicted)
H9a support:                           SUPPORTED  (p = 2.18e-05) - for the
                                       incidence of RECORDED positive CRS
                                       classifications ONLY; not for benefit
                                       receipt, realized discounts, or
                                       community CRS participation
H9a robust to alternative NULL
  treatment:                           NO - and no such robustness is claimed.
                                       Class 1-9 is 99.5595% of non-NULL valid
                                       codes; the NULL-share gradient is
                                       +2.898 pp (the mirror image); the
                                       coded-only sensitivity is degenerate
                                       (98.80% of tracts at exactly 1)
H9b outcome:                           mean CRS rating strength (10 - class)
H9b model:                             OLS + State FE
H9b sample n:                          27,420 tracts
H9b poverty +10pp association:         -0.048 strength units
H9b 95% CI:                            [-0.111, +0.015]
H9b direction:                         negative (as predicted)
H9b support:                           NOT SUPPORTED - the point estimate was
                                       negative in the hypothesised direction,
                                       but the confidence interval included zero
                                       (p = 0.135). "Directional only" is not a
                                       hypothesis status and is absent from code
                                       and outputs.
H9b support sensitivity (correct
  count, n_crs_strength_policies >=5): -0.0801 [-0.1485, -0.0118] p 0.0219,
                                       n 17,546 - MEASUREMENT-SUPPORT
                                       SENSITIVITY ONLY, not promoted to primary
old total n_policies >= 5 check:       RETIRED for H9b (wrong support count;
                                       admitted 1,290 tracts with <5 Class 1-9
                                       policies); retained as a superseded row
overall CRS rating strength:           -0.1005 [-0.1542, -0.0468] p 2.5e-04,
                                       mean 1.188, 56.3% exactly zero;
                                       ~81% of the gradient via incidence -
                                       SUPPORTING DECOMPOSITION ONLY, not H9c,
                                       not independent confirmation of H9a
                                       (same NULL = 0 assumption)
primary controls:                      poverty_pct + log_owner_occ + flood_eal
                                       + State FE
primary regression weighting:          equal tract
race groups:                           NH White / NH Black / Hispanic / NH Asian
Other:                                 residual only
AIAN code:                             B03002_005
Asian code:                            B03002_006
H9a composition Holm family:           complete (4/4)
H9b composition Holm family:           complete (4/4)
H9a poverty-race Holm family:          complete (4/4)
H9b poverty-race Holm family:          complete (4/4)
n>=5 sensitivity stable:               H9a YES; H9b NO -> AUTHOR DECISION
                                       (H9b -0.081, p = 0.019, becomes SUPPORTED)
primary clustering:                    county
community-cluster robustness:          stable (H9a p 1.34e-06; H9b p 0.088)
two-way robustness:                    stable (H9a p 2.32e-05; H9b p 0.137)
old crs_participation_share retired:   yes (as a thesis-facing label; the old
                                       code block is deprecated in place because
                                       the FROZEN figure pipeline consumes its
                                       output - open author decision)
old mean-class sign interpretation:    yes - replaced by strength = 10 - class
class-implied scheduled discount:      NO - RR2.0 applicability unverified
realized premium discount claimed:     NO
H6/H7/H8 modified:                     NO - all 52 pre-existing SQ3 primary
                                       outputs byte-identical
acs_analysis_2024.parquet modified:    NO - SHA-256 unchanged
figure pipeline modified:              NO
targeted tests:                        239 passed / 0 failed across
                                       test_h9_crs_policy_rating_equity,
                                       test_sq3_equity,
                                       test_in_force_single_definition,
                                       test_nfip_filters
                                       (2 PRE-EXISTING unrelated failures remain
                                       in test_ct_geography; out of scope)
commit created:                        NO
```

---

## Freeze statement

H9 SCIENTIFIC FREEZE COMPLETE — H9a is interpreted as socioeconomic patterning
in the incidence of recorded positive CRS classifications, with the dependence
on the analytical treatment of NULL stated explicitly. H9b is not supported in
the unrestricted primary sample; the >=5 CRS-classed-policy result is retained
as a measurement-support sensitivity. The overall CRS rating-strength measure is
retained only as a decomposition showing that the observed socioeconomic
gradient is predominantly extensive-margin.

> H9 IMPLEMENTATION COMPLETE — THE FINAL CRS EQUITY ANALYSIS USES ONLY THE
> CRS CLASSIFICATION INFORMATION RECORDED IN THE CANONICAL NFIP POLICY DATA.
> IT DISTINGUISHES THE INCIDENCE OF RECORDED DISCOUNT-BEARING CRS
> CLASSIFICATIONS FROM THEIR RATING STRENGTH, DOES NOT RECONSTRUCT COMMUNITY
> CRS STATUS FROM EXTERNAL FILES, AND DOES NOT CLAIM REALIZED HOUSEHOLD
> DISCOUNTS.
