# H9 FINAL MEASUREMENT AUDIT

**DIAGNOSTIC ONLY** when written. No canonical H9 specification, output, support
classification, figure, or H6/H7/H8 result was changed by this audit. No
external CRS data used. Diagnostic tables in `output/tables/sq3/diagnostics/`.

> **RESOLVED 2026-08-18.** The author has since ruled on every open question
> here, and the decisions are implemented in
> `docs/11_h9_crs_policy_rating_equity_implementation.md` §32 (freeze record).
> In summary: H9a stays primary and **SUPPORTED**, with support explicitly
> confined to the incidence of *recorded* positive CRS classifications and the
> NULL dependence stated in the main text; H9b stays unrestricted primary and
> **NOT SUPPORTED**; the total-policy ≥5 check is retired in favour of
> `n_crs_strength_policies >= 5`, kept as a **measurement-support sensitivity
> only**; the overall strength measure is kept as a **supporting decomposition
> only**. This document is retained unaltered as the evidence base — including
> its null and uncomfortable findings.

---

## 1. Scope

Two measurement questions, plus a combined-margin construction:

- **A** — does the H9a poverty gradient depend materially on how NULL
  `crsClassCode` is treated?
- **B** — is the H9b small-book sensitivity defined on the count of policies
  that actually support the strength mean?
- **C** — what does an unconditional (extensive × intensive) CRS rating-strength
  measure show?

## 2. Canonical H9 reproduction

| | reproduced | target |
|---|---|---|
| H9a | −2.8210 pp, CI [−4.1232, −1.5188], p = 2.178e-05, n = 62,727 | ✔ exact |
| H9b | −0.0480 units, CI [−0.1110, +0.0149], p = 0.1349, n = 27,420 | ✔ exact |

Both reproduce to four decimals. The audit proceeded.

---

# PART A — NULL SEMANTICS

## 3. Analytical treatment of NULL

Canonical H9a puts class 1–9 in the numerator and **all** observed policies in
the denominator, so class 10 and NULL alike contribute no positive recorded
classification. The operative assumption is:

> **A policy with `crsClassCode` = NULL is treated as not receiving a recorded
> CRS-related rating benefit.**

**This is an AUTHOR ANALYTICAL ASSUMPTION.** No official FEMA definition of the
null state was located: the OpenFEMA field description (`openfema-74`,
FimaNfipPolicies v2) defines the *codes* 1–10 and says nothing about NULL. The
implementation is already careful about this — `H9_NULL_LIMITATION` declines to
assign NULL a community-programme meaning — and this audit does not change that.

## 4. National CRS-code accounting

Within the H9a analytical sample (2,413,207 policies in 62,727 eligible tracts):

| bucket | policies | share of all |
|---|---|---|
| class 1–9 | 1,812,555 | 75.110% |
| class 10 | 8,020 | 0.332% |
| NULL | 592,632 | 24.558% |

> ### The decisive figure
> **Class 1–9 is 99.5595% of all non-NULL valid codes** (1,812,555 of 1,820,575).
> Class 10 is **0.4405%** of coded policies and **0.3323%** of all policies.

**H9a is therefore empirically a "recorded class 1–9 versus NULL" contrast, not
a "class 1–9 versus class 10" contrast.** This is not softened anywhere below.

Tract-level `crs_null_share`: mean 0.5900, median **1.0000**, p10 0.000,
p25 0.000, p75 1.000, p90 1.000; **exactly 0 for 37.20%**, **exactly 1 for
55.85%**, interior only **6.95%**. The variable is close to binary at tract level.

| NULL composition | tracts | median book | total policies |
|---|---|---|---|
| no NULL | 23,332 | 9 | 1,594,656 |
| mixed | 4,360 | 17 | 373,711 |
| all NULL | 35,035 | 4 | 444,840 |

## 5. Community structure of NULL

Using `nfipRatedCommunityNumber` from the policy data only, across all 16,874
rated communities:

| category | communities | share | policies | policy share |
|---|---|---|---|---|
| all class 1–9 | 1,741 | 10.318% | 1,844,115 | 74.868% |
| all NULL | 15,108 | 89.534% | 610,958 | 24.804% |
| all class 10 | 25 | 0.148% | 8,066 | 0.327% |
| **any mix** | **0** | **0.000%** | **0** | **0.000%** |

**Every rated community is internally pure — a single code state, including the
NULL state (100.000%).** Not one community mixes NULL with a coded value.

This is **consistent with a structural, community-level pattern** rather than
sporadic record-level missingness. It does **not** prove that NULL means
non-participation in CRS, and it is not reported as proof.

## 6. State structure of NULL

Across the 51 jurisdictions with ≥1,000 policies, the NULL share runs
**min 0.000 → median 0.593 → max 1.000**: lowest HI 0.000, FL 0.022, SC 0.083,
LA 0.142, VA 0.145; highest MN 0.888, NH 0.889, OH 0.914, PR 0.947, DC 1.000.

NULL is heavily geographically concentrated, so the State fixed effects in the
canonical model already absorb a large part of its structure — the H9a estimate
is a within-state comparison.

## 7. Poverty gradient in the NULL share

Diagnostic model, identical architecture to canonical H9a (fractional logit,
B1 + State FE, equal tract, county-clustered):

> **+10 pp poverty → +2.8979 pp NULL share**, CI [+1.5991, +4.1967],
> p = 1.225e-05 (OLS equivalent +2.9833, p = 1.4e-05).

This is the **mirror image** of the canonical H9a estimate (−2.8210). This is a
measurement diagnostic — **not H9c, not a hypothesis, and not evidence about
causal missingness**.

## 8. Coded-only H9a sensitivity

`crs_discount_share_coded = class 1–9 ÷ (class 1–9 + class 10)`, on the 27,692
tracts with ≥1 non-NULL valid code:

- outcome mean **0.989159**; **exactly 1 for 98.8011%** of tracts; exactly 0 for
  0.9822%; **interior for 0.2167%**
- **+10 pp poverty → +0.0987 pp**, CI [−0.2367, +0.4340], **p = 0.5643**

> **Identifying variation is nearly absent.** With class 10 at 0.44% of coded
> policies and 98.8% of tracts pinned at exactly 1, this specification has almost
> nothing to estimate. Its null result is a statement about the *absence of
> variation*, not evidence that the H9a association is spurious.

## 9. Complete-record H9a diagnostic

The pre-defined zero-NULL subset (no threshold search): **23,332 tracts**,
1,594,656 policies, 49 states, poverty mean 12.307.

The outcome is equally degenerate here — 98.7185% at exactly 1, 0.2143%
interior — and the model returns **+0.0658 pp**, CI [−0.2735, +0.4051],
p = 0.7039.

## 10. H9a interpretation decision

**A. Is canonical H9a substantively dependent on treating NULL as absence of a
recorded CRS rating benefit?**
**YES — completely.** Remove NULL from the denominator and the outcome becomes
near-constant (98.8% at 1) and the gradient vanishes (p = 0.56, p = 0.70). The
H9a poverty gradient **is** the NULL gradient, with the opposite sign
(−2.821 vs +2.898).

**B. Is poverty associated with NULL recording/status itself?** **Yes**, strongly
and significantly (+2.90 pp per +10 pp poverty, p = 1.2e-05), within state.

**C. Is NULL predominantly community-structured?** **Yes** — 100% of rated
communities are internally pure, and state NULL shares span the full [0,1] range.

**D. Is the class 1–9 vs class 10 contrast variable enough to support an
alternative H9a estimand?** **No.** Class 10 is 0.44% of coded policies; the
coded-only outcome is degenerate.

**E. Recommended limitation sentence.**

> H9a measures the share of a tract's observed NFIP policies carrying a
> *recorded* discount-bearing CRS classification. Because policies with a
> missing `crsClassCode` make up roughly a quarter of the sample and are treated
> as carrying no recorded CRS-related rating benefit — an analytical assumption,
> not an explicit FEMA definition of the null state — the estimated poverty
> gradient reflects variation in whether a discount-bearing CRS class is
> *recorded at all*, rather than variation among policies that carry a valid
> code. Missingness is structured at the level of the NFIP-rated community and
> is strongly geographically concentrated; the estimate is a within-state
> comparison.

**Recommended H9a status: AUTHOR DECISION.** The estimate is reproducible,
correctly implemented, and internally consistent — but its meaning rests
entirely on the NULL assumption, and that must be visible in the thesis text
rather than buried in a limitations list. I am not changing the primary
specification.

---

# PART B — H9b SUPPORT SIZE

## 11. Relevant support count

Verified in the canonical sample: every H9b tract has
`n_crs_strength_policies ≥ 1`, and the strength mean recomputed from class 1–9
policies alone reproduces the canonical column with **max |difference| = 0.0**.
The correct support count is the number of class 1–9 policies, **not**
`n_policies`.

## 12. H9b support distribution

min 1, p10 1, p25 3, **median 9**, p75 44, p90 199, p95 364, max 2,609.

| CRS-classed policies | tracts | tract share | policy share | poverty mean | strength mean |
|---|---|---|---|---|---|
| 1 | 4,006 | 14.610% | 0.221% | 13.716 | 2.752 |
| 2 | 2,481 | 9.048% | 0.274% | 12.325 | 2.794 |
| 3 | 1,871 | 6.823% | 0.310% | 11.732 | 2.846 |
| 4 | 1,516 | 5.529% | 0.335% | 11.353 | 2.820 |
| **≥5** | **17,546** | **63.990%** | **98.861%** | 11.650 | 2.962 |

> **36.01% of H9b tracts rest on 1–4 CRS-classed policies**, and 14.6% on a
> single policy — yet those 36% carry only 1.14% of the CRS-classed policies.

## 13. Existing total-policy ≥5 sensitivity

The existing filter **does misclassify support**: **1,290 tracts (4.70% of the
H9b sample)** have ≥5 total policies but **<5 CRS-classed** policies, so they
pass the old rule while the strength mean still rests on fewer than five
relevant policies. (The converse is impossible — support ≤ total.) A further
7,960 tracts have <5 total policies that are *all* class 1–9.

## 14. CRS-classed-policy ≥5 sensitivity

One new pre-specified sensitivity, canonical specification otherwise unchanged
(OLS, poverty + `log_owner_occ` + `flood_eal` + State FE, equal tract,
county-clustered). No other threshold was run.

| sample rule | n | retained | counties | poverty mean | strength mean | +10 pp | 95% CI | p | R² |
|---|---|---|---|---|---|---|---|---|---|
| canonical: all H9b | 27,420 | 100.00% | 844 | 12.002 | 2.900 | **−0.0480** | [−0.1110, +0.0149] | 0.135 | 0.225 |
| existing: total ≥5 | 18,836 | 68.69% | 800 | 11.522 | 2.928 | **−0.0811** | [−0.1486, −0.0135] | 0.019 | 0.217 |
| **NEW: CRS-classed ≥5** | **17,546** | **63.99%** | 723 | 11.650 | 2.962 | **−0.0801** | [−0.1485, −0.0118] | **0.022** | 0.210 |

## 15. Sample-composition comparison

Retained vs excluded under CRS-classed ≥5 (standardised differences):

| variable | retained | excluded | std. diff |
|---|---|---|---|
| poverty_pct | 11.650 | 12.628 | **−0.101** |
| log_owner_occ | 6.929 | 6.731 | +0.314 |
| flood_eal | 13.438 | 13.223 | +0.239 |
| White share | 0.557 | 0.517 | +0.148 |
| Black share | 0.139 | 0.142 | −0.012 |
| Hispanic share | 0.198 | 0.209 | −0.054 |
| Asian share | 0.052 | 0.073 | −0.217 |
| n_policies | 106.5 | 9.5 | +0.595 (mechanical) |
| crs_discount_class_share | 0.962 | 0.867 | +0.449 |

All 49 states retained. The restriction is **mostly mechanical** — it selects
larger books, hence higher incidence — with only a **small** substantive shift
(poverty differs by 0.98 points, std. diff −0.10).

## 16. H9b interpretation decision

**A.** 36.01% of H9b tracts have only 1–4 CRS-classed policies.
**B.** Yes — the total-policy rule misclassifies support for 1,290 tracts (4.70%).
**C.** CRS-classed ≥5 gives **−0.0801**, CI [−0.1485, −0.0118], p = 0.022.
**D. Sign stable** — negative in all three specifications.
**E. Magnitude stable** — the two ≥5 rules agree to within 0.001 units
(−0.0811 vs −0.0801); both are ~1.7× the all-tract estimate.
**F.** No material compositional difference (max substantive std. diff 0.22;
poverty 0.10).
**G. Is there a defensible methodological case for making CRS-classed ≥5
primary, independent of the p-value?** **Yes, and it is the stronger argument
of the two ≥5 rules** — but it is a case for *replacing the existing robustness
filter*, not automatically for changing the primary:

> A tract's H9b value is a mean over its class 1–9 policies. A tract with one
> such policy contributes a single-policy "mean" with no within-tract averaging
> at all, and 14.6% of the sample is in that position. Equal-tract weighting
> then gives that tract the same influence as one built on 2,609 policies. If a
> support floor is applied at all, it must count the policies that enter the
> mean — which the existing total-policy filter does not do for 1,290 tracts.

The two ≥5 rules give nearly identical answers, so the **choice between them is
a correctness question, not a results question**. Whether *any* floor should be
primary remains the author's call: the all-tract specification is the
unrestricted estimand and 36% of tracts would be dropped.

---

# PART C — UNCONDITIONAL / COMBINED-MARGIN STRENGTH

## 17. Construction and identity

`crs_strength_all_policy` = 10 − class for class 1–9, **0** for class 10, **0**
for NULL. The NULL→0 coding is the same **author analytical assumption** as in
Part A and is not claimed to be a FEMA definition. **Zero invalid codes** were
encountered, so nothing was silently zeroed.

Tract measure = mean over **all** observed policies; tracts with no class 1–9
policy take **0** (substantively defined for this combined measure — distinct
from the NA used by conditional H9b).

**§19D decomposition identity verified:**
`crs_strength_overall == crs_discount_class_share × crs_strength_mean`,
**max |discrepancy| = 8.882e-16**. Tracts with no class 1–9 policy are exactly 0
while conditional H9b stays NA.

## 18. Distribution

n 62,727; mean **1.1879**; SD 1.6805; min 0.000; p10 0.000; p25 0.000; median
**0.000**; p75 2.000; p90 4.000; max 8.000. **Exactly zero for 56.287%**,
positive for 43.713%.

Correlations: with H9a incidence **0.8437** (all tracts); with conditional H9b
strength **0.9152** (on the 27,420 H9b tracts, where both are defined). The
zero mass — the majority of the distribution — is *entirely* an incidence
phenomenon.

## 19. Model and NULL sensitivity

OLS, B1 + State FE, equal tract, county-clustered:

> **+10 pp poverty → −0.1005 strength units**, CI [−0.1542, −0.0468],
> p = 2.494e-04, n = 62,727, R² 0.2884.

Coded-only version (NULL excluded, 27,692 tracts): **−0.0437**,
CI [−0.1075, +0.0201], **p = 0.180** — i.e. the unconditional gradient, like
H9a, **does not survive removing NULL**.

## 20. Margin decomposition

| measure | margin | +10 pp estimate | 95% CI | p |
|---|---|---|---|---|
| H9a incidence | extensive | −2.8210 pp | [−4.1232, −1.5188] | 2.2e-05 |
| H9b conditional strength | intensive \| class 1–9 | −0.0480 units | [−0.1110, +0.0149] | 0.135 |
| **overall strength** | **combined** | **−0.1005 units** | [−0.1542, −0.0468] | 2.5e-04 |

Evaluating the product rule at sample means
(share 0.4054, conditional strength 2.9000):

- incidence channel 2.9000 × (−0.02821) = **−0.0818**
- strength channel 0.4054 × (−0.0480) = **−0.0195**
- sum −0.1013 against the fitted −0.1005 (the small gap is the covariance term)

> **≈81% of the overall gradient runs through the extensive (incidence) margin.**

**A.** The overall gradient is statistically and substantively evident.
**B. Yes — it is mainly incidence-driven**, ~81% by the mean decomposition.
**C.** It adds *little independent* information beyond H9a; its value is that it
puts both margins on one interpretable scale.
**D. Yes — interpretation depends materially on NULL = 0** (coded-only p = 0.18).

## 21. Recommended thesis wording

> The socioeconomic gradient in overall CRS-related policy rating appears to
> arise primarily through the incidence of *recorded* discount-bearing CRS
> classifications rather than through systematic differences in classification
> strength conditional on such ratings being observed.

No causal language; no claim about realized premium savings or household
receipt.

**Recommended role for the unconditional measure: SUPPORTING / DESCRIPTIVE.**
It is a clean way to present both margins together, but it inherits the whole
of the NULL assumption and adds little beyond H9a.

## 22. Remaining author decisions

1. **H9a and the NULL assumption.** The gradient is the NULL gradient. Keep H9a
   as-is with the §10E limitation stated prominently in the main text, or
   reframe H9a explicitly as *"recorded-CRS-classification incidence"*.
2. **H9b support floor.** If a floor is used, `n_crs_strength_policies >= 5` is
   the correct one; whether any floor is *primary* is unresolved.
3. **Whether to retain the unconditional measure** as a supporting descriptive.
4. Everything already listed in
   `docs/11_h9_crs_policy_rating_equity_implementation.md` §31.

---

## Final decision table

```
Canonical H9a reproduced:                     yes (-2.8210, p 2.178e-05, n 62,727)
Canonical H9b reproduced:                     yes (-0.0480, p 0.1349,   n 27,420)
Primary analytical NULL assumption:           NULL = no recorded CRS-related
                                              rating benefit (AUTHOR ASSUMPTION)
Official FEMA definition of NULL found:       NO - the OpenFEMA field description
                                              defines codes 1-10 and is silent on
                                              the null state
Class 1-9 share among non-NULL valid codes:   99.5595%  (1,812,555 of 1,820,575)
NULL share:                                   24.558% of H9a-sample policies
                                              (24.804% of all 2024 policies)
Communities with constant CRS-code state:     100.000%  (0 mixed communities)
NULL predominantly community-structured:      yes
Poverty +10pp -> NULL-share APE:              +2.8979 pp  [+1.5991, +4.1967]
                                              p 1.225e-05
Coded-only H9a n:                             27,692 tracts
Coded-only H9a +10pp poverty:                 +0.0987 pp [-0.2367, +0.4340] p 0.564
Coded-only H9a interpretation feasible:       NO - 98.80% of tracts at exactly 1;
                                              class 10 is 0.44% of coded policies
Canonical H9a substantively robust to NULL
  treatment:                                  NO - the gradient IS the NULL
                                              gradient, mirrored in sign
Recommended H9a status:                       AUTHOR DECISION (keep the estimate;
                                              state the NULL limitation in the
                                              main text, not only in limitations)

Canonical H9b:                                -0.0480 [-0.1110, +0.0149], p 0.135
H9b tracts with 1-4 CRS-classed policies:     36.01%  (14.61% have exactly one)
Existing total-policy >=5 result:             -0.0811 [-0.1486, -0.0135] p 0.0189
                                              n 18,836 (misclassifies 1,290 tracts)
New CRS-classed-policy >=5 n:                 17,546 tracts, 723 counties, 49 states
New CRS-classed-policy >=5 result:            -0.0801 [-0.1485, -0.0118] p 0.0219
H9b sign stable:                              yes - negative in all three
H9b magnitude stable:                         yes - the two >=5 rules agree to
                                              within 0.001 units
Restricted H9b sample materially different:   no - mostly mechanical; poverty
                                              std. diff -0.10, max substantive
                                              std. diff 0.22, all 49 states kept
Methodological case for >=5 CRS-classed
  primary:                                    strong AS THE CORRECT FLOOR
                                              (ambiguous as to whether any floor
                                              should be primary)
Recommended H9b status:                       AUTHOR DECISION - if a floor is
                                              used it must be the CRS-classed one

Overall CRS strength n:                       62,727
Overall CRS strength mean:                    1.1879  (56.287% exactly zero)
Overall CRS strength +10pp poverty:           -0.10046 strength units
95% CI:                                       [-0.15415, -0.04677]
p:                                            2.494e-04
Exact decomposition identity verified:        yes - max |diff| 8.882e-16
Correlation overall vs H9a incidence:         0.84371  (all tracts)
Correlation overall vs conditional H9b:       0.91519  (H9b tracts)
Overall gradient mainly extensive-margin:     yes - approx. 81% via incidence
Coded-only NULL sensitivity:                  -0.04368 [-0.10746, +0.02010]
                                              p 0.1798, n 27,692
Overall measure dependent on NULL=0:          yes - materially
Recommended role:                             SUPPORTING / DESCRIPTIVE

Canonical files modified:                     NO (52/52 pre-existing SQ3 primary
                                              outputs byte-identical; all 11
                                              canonical H9 tables untouched)
Figures modified:                             NO
H6/H7/H8 modified:                            NO
External CRS data used:                       NO
Commit/stage:                                 NO
```

> H9 FINAL MEASUREMENT AUDIT COMPLETE — NO CANONICAL H9 SPECIFICATION OR
> HYPOTHESIS STATUS WAS CHANGED.
