# ACS owner-occupied SFH denominator audit — final report

**DIAGNOSTIC — NOT FOR THESIS REPORTING.** Agent run, 2026-08-19, branch
`sq-analysis` at `29a22d3`. Interpreter: conda env `python_course`, 3.12.13.

No production file, no `data/processed` artefact and no canonical Equity output
was modified. No H6/H7 inference. No cutoff promoted. The quantity is never
called take-up, penetration, insurance rate or coverage rate.

**21 checks PASS, 0 FAIL, 1 REQUIRES_AUTHOR_DECISION**
(`18_implementation_checks.csv`). Reproduce with
`scripts/sfh_denominator_fetch_b25032.py` then
`scripts/nfip_sfh_denominator_audit.py`.

---

## A. Which ACS denominator most closely matches the NFIP numerator?

### **D2 — owner-occupied 1-unit detached + 1-unit attached (B25032_003E + _004E).**

The numerator is owner-occupied, single-family, non-mobile-home, primary-
residence, non-rental. D2 matches it on the first three exactly or closely;
nothing in ACS can match the last two.

| criterion | D0 | D1 | D2 |
|---|---|---|---|
| single-family alignment | WEAK | STRONG | STRONG |
| mobile-home alignment | WEAK | STRONG | STRONG |
| tract coverage (zero denominators) | STRONG (0) | ACCEPTABLE (1,368) | STRONG (640) |
| ratio > 1 frequency | STRONG (28) | **WEAK (245)** | ACCEPTABLE (74) |
| comparability with the numerator | WEAK | ACCEPTABLE | **STRONG** |

Full grid in `17_denominator_scorecard.csv`. **D0 is disqualified on construct**:
it contains owner-occupied units in 2–50+ unit structures *and* mobile homes,
both of which the numerator excludes by explicit filter. **D1 is disqualified on
alignment**, not on cleanliness: the numerator does not exclude attached
single-family dwellings, so removing them from the denominator creates a
mismatch — visible as 245 impossible ratios against D2's 74.

## B. Is D2 defensible? — **YES WITH IMPORTANT LIMITATIONS**

Defensible because the ACS side is verified end to end:

- Every variable was located **by its official label**, not by assumed id:
  `B25032_003E = "Estimate!!Total:!!Owner-occupied housing units:!!1, detached"`,
  `_004E = "…!!1, attached"`, in **both** the 2023 and 2024 5-year vintages
  (`03_b25032_official_metadata.csv`).
- B25032's ten owner categories **sum exactly** to its owner total in both
  vintages (max |diff| 0 over 84,400 / 84,401 tracts).
- B25032's owner total **equals B25003 owner-occupied exactly** on all 82,386
  joined tracts — the two ACS tables are mutually consistent, so switching
  denominators changes the structure restriction and nothing else.
- 82,386 of 82,386 equity tracts join, including **867 of 867 Connecticut
  tracts** on the harmonised planning-region geography. Zero unmatched.
- The numerator reproduces the canonical panel **to the policy** (2,459,950)
  once territories are excluded.

The limitations are in section C, and one of them is irreducible.

## C. Remaining numerator–denominator mismatches

Full table in `10_nfip_acs_construct_crosswalk.csv`.

| construct | alignment | consequence |
|---|---|---|
| mobile homes, boats/RVs, multi-unit structures | **EXACT** | both universes exclude them |
| owner occupancy | CLOSE | different instruments, same concept |
| single family | CLOSE | closest structural match available |
| **condominium exclusion** | **NOT ALIGNABLE** | see below — denominator too broad |
| **primary residence** | **NOT ALIGNABLE** | ACS occupied units include owner-occupied seasonal/second homes; denominator too broad |
| **regular NFIP program only** | **NOT ALIGNABLE** | denominator includes units in emergency-program and non-participating communities |
| annual policy term | NOT ALIGNABLE | no ACS counterpart |
| occupied at the reference moment | PARTIAL | one instant (2024-12-31) over a 2020–2024 five-year average |
| policy vs housing unit | PARTIAL | counting units differ; policies are crosswalk-allocated (fractional in 10,379 tracts) |
| **private flood insurance** | NOT ALIGNABLE | absent from the numerator entirely — the measure is *observed NFIP* presence, never total flood-insurance coverage |

All three NOT-ALIGNABLE universe mismatches point the **same way**: the
denominator is broader than the population that could appear in the numerator.
The ratio is therefore expected to sit **below** a true policy-per-eligible-unit
rate, systematically and by an unknown amount.

### Condominiums specifically (Phase 13): **NO**

The proposed denominator **cannot** match the NFIP condominium exclusion.
Evidence, from official Census metadata only:

- **0 of 1,199** published 2024 ACS 5-year table groups contain "condominium"
  in their title.
- **0 of 28,475** published 2024 ACS 5-year variables contain "condominium" in
  label or concept.

"1, attached" is a **structure** category (a single-family unit sharing a wall),
not a **tenure-form** category. Attached single-family units may or may not be
legally condominiums, and ACS provides nothing to separate them. This cannot be
quantified from any ACS variable and is recorded as a limitation, not estimated.
No external or proprietary denominator was introduced.

## D. How often does the ratio exceed 1?

**74 tracts, 0.09 %** of the 81,746 tracts with D2 > 0, holding 0.9 % of
national policies. Under D1 it would be 245 (0.30 %); under D0, 28 (0.03 %).

Causes (`09_ratio_gt1_diagnostic.md`): **64 of 74 (86 %) fall to ≤ 1 when D2 is
taken at its published 90 % upper bound** — i.e. they are inside ACS sampling
uncertainty. 27 have D2 < 50 units. 23 sit in tracts holding more owner-occupied
*multi-unit* than 1-unit stock, which looks like structure-classification
mismatch. Ten remain unexplained by the denominator's own uncertainty. Nothing
was clipped or deleted.

## E. Can this be interpreted as a take-up or penetration rate? — **NO**

Established, not assumed, on four independent grounds:

1. **The denominator is not the eligible population.** It includes seasonal
   owner-occupied homes, units in non-participating and emergency-program
   communities, and condominium units — all of which are excluded from the
   numerator by explicit filter. A rate needs its denominator to contain its
   numerator's population; this one contains strictly more.
2. **The numerator is not all flood insurance.** Private flood insurance is
   unobserved. A tract at R = 0 may be insured privately.
3. **The counting units differ.** Policies (crosswalk-allocated, fractional in
   10,379 tracts) over housing units. The ratio exceeds 1 in 74 tracts, which a
   genuine take-up *share* cannot do.
4. **The time bases differ.** A single instant over a five-year average.

## F. Defensible terminology

| candidate | verdict |
|---|---|
| "NFIP take-up rate" | **NOT DEFENSIBLE** — implies a bounded share of an eligible population (E1–E4) |
| "NFIP penetration" | **NOT DEFENSIBLE** — same implication, plus a market-share connotation the data cannot support |
| "observed NFIP presence" | defensible but incomplete — does not say *relative to what* |
| "relative observed NFIP presence" | **DEFENSIBLE** as the short label |
| "NFIP policy-to-owner-occupied-SFH stock ratio" | **DEFENSIBLE and preferred** as the precise definition |

**Recommended:** *observed NFIP policy-to-owner-occupied-SFH-stock ratio*, short
label *relative observed NFIP presence*, with the denominator stated once
(B25032 owner-occupied 1-unit detached + attached, 2024 ACS 5-year).

## G. Is the 50 % cutoff empirically useful?

**The continuous distribution first** (`08_ratio_distribution.csv`, D2, 81,746
valid tracts): the ratio is **very small almost everywhere**.

| statistic | value |
|---|---|
| exactly zero | 21.8 % of tracts |
| median | **0.0041 (0.4 %)** |
| p75 | 0.0144 |
| p90 | 0.0715 |
| p95 | 0.1967 |
| p99 | 0.5917 |
| national aggregate (Σ policies / Σ D2) | 0.033 |

So **50 % lands between the 98th and 99th percentile.** Group sizes
(`13_candidate_cutoff_group_sizes.csv`):

| cutoff | zero | positive & below | positive & ≥ cutoff | share ≥ cutoff |
|---|---|---|---|---|
| 25 % | 17,816 | 60,667 | 3,263 | 4.0 % |
| 33 % | 17,816 | 61,536 | 2,394 | 2.9 % |
| **50 %** | 17,816 | 62,727 | **1,203** | **1.5 %** |
| 67 % | 17,816 | 63,377 | 553 | 0.7 % |
| 75 % | 17,816 | 63,571 | 359 | 0.4 % |

The problem is not that 50 % is fragile — it is that it is **far out in the
tail**, and the "lower" group would hold 76.7 % of all tracts with a median
ratio of 0.0064. A three-way split at 50 % is really "zero / almost none /
extreme", and the middle group spans two orders of magnitude. Empirical
quantile cutoffs are also tabulated: the positive-tract median ratio is 0.0067
and the 90th percentile 0.107.

**Clustering around the threshold is mild**, and MOE fragility is modest
(section I). The objection is distributional, not statistical.

## H. Detached-only or detached + attached? — **detached + attached (D2)**

Construct first: the numerator does not exclude attached single-family dwellings,
so a detached-only denominator excludes stock whose policies are counted. That
alone settles it. The empirical importance confirms it is not a rounding matter
(`11_attached_unit_importance.csv`):

- attached units are **7.1 %** of national D2, but **23 % of tracts** have more
  than 10 % attached;
- by state the share runs from **63.8 % (DC)**, 24.0 % (MD), 20.0 % (PA),
  16.1 % (DE), 13.3 % (VA) down to ~1 % (AR, MS, OK, AL);
- it rises with income (5.8 % in the lowest income quintile to 8.1 % in the
  highest) and is higher in **zero-NFIP tracts (9.1 %) than NFIP-positive ones
  (6.8 %)**.

Dropping attached units would therefore shrink the denominator hardest in the
urban mid-Atlantic and in exactly the tracts with no observed NFIP presence —
a systematic geographic distortion of the Equity landscape, not a neutral
tightening. And it triples the impossible-ratio count (245 vs 74).

## I. Does ACS uncertainty materially affect group assignment?

**Modestly.** `14_cutoff_moe_sensitivity.csv`, using the published 90 % MOE on
D2 only (**not** a simultaneous confidence interval, and the aggregation ignores
covariance between components):

| cutoff | definitely below | definitely above | **uncertain** | share uncertain |
|---|---|---|---|---|
| 25 % | 59,217 | 2,527 | 2,186 | 3.4 % |
| **50 %** | 61,420 | **688** | **1,822** | **2.9 %** |
| 75 % | 62,482 | 104 | 1,344 | 2.1 % |

At 50 %, 2.9 % of NFIP-positive tracts cannot be classified confidently — but
that 1,822 is **larger than the 1,203 tracts the cutoff places above it**. The
uncertain set is bigger than the group being defined. (415 tracts have a lower
denominator bound of zero, so their upper ratio is undefined; reported, not
hidden.)

Denominator uncertainty overall (`05_denominator_uncertainty_summary.csv`):
median relative MOE **0.196** for D2 (0.199 for D1); above 25 % in 30.6 % of
tracts, above 50 % in 7.1 %. It is markedly worse in **zero-NFIP tracts**
(median 0.264, above 25 % in 53.4 %) than in NFIP-positive ones (0.185, 24.3 %) —
those are small rural tracts, and they are exactly the ones a zero/low/high
grouping treats as the reference category.

## J. Is the denominator stable enough for a later 2022 extension?

**No obvious problem, with one caution.** 2023 → 2024
(`12_denominator_temporal_stability.csv`, 81,595 tracts):

- median relative change in D2 **+1.2 %** (D1 +1.1 %), IQR [−3.6 %, +6.6 %];
- |change| > 10 % in **25.4 %** of tracts, > 25 % in 5.6 %, > 50 % in 1.5 %;
- recomputing the ratio on the 2023 denominator with the same 2024 numerator
  gives a rank correlation of **0.9988** with the 2024 ratio, and moves 2.5 % of
  tracts by more than 25 %.

Rankings are highly stable; *individual tract levels* are not, in the tail. Since
consecutive 5-year vintages share four of five years, a 2022 extension would
overlap even more and the year-to-year movement above is close to a floor on the
noise, not an estimate of real change. No blocking issue was found; 2022 was not
implemented.

---

## FINAL VERDICTS

**Preferred denominator: D2** — owner-occupied 1-unit detached + 1-unit attached
(B25032_003E + B25032_004E), 2024 ACS 5-year.

**Construct validity: DEFENSIBLE WITH IMPORTANT QUALIFICATION.** Tenure,
single-family structure and the mobile-home exclusion align. Condominium status,
primary residence and NFIP community participation cannot be matched at all, and
all three make the denominator broader than the numerator's eligible population.

**50 % cutoff: RETAIN WITH SENSITIVITY** — usable but arbitrary. It is a
98th–99th-percentile threshold that selects 1.5 % of tracts, its "below" group
holds 77 % of tracts with a median ratio of 0.6 %, and the MOE-uncertain set at
that threshold (1,822) is larger than the group it defines (1,203). If a
threshold is used, 25 % or an empirical quantile deserves to be shown beside it,
and the continuous ratio deserves to be shown at all.

**Terminology:** *observed NFIP policy-to-owner-occupied-SFH-stock ratio*
(short: *relative observed NFIP presence*). Never take-up, penetration,
insurance rate, coverage rate or insured share.

**Ready for Equity reconstruction: YES AFTER AUTHOR DECISION ON CUTOFF.** The
denominator, the join, the numerator and the uncertainty are all verified; what
is open is how the continuous quantity is grouped, if at all.

## REQUIRES_AUTHOR_DECISION

1. Final denominator D1 vs D2 (the evidence points to D2).
2. Whether attached 1-unit structures remain in the denominator.
3. Treatment of the residual condominium mismatch — limitation text only, since
   no ACS variable can quantify it.
4. The final descriptive cutoff, if any.
5. Whether the continuous ratio is shown alongside categories.
6. Whether the denominator MOE sensitivity appears in the main text or an
   appendix.
7. Whether the 74 ratio > 1 tracts are retained as-is or only discussed.
8. Whether a 2022 extension is added later.

---

## Final conceptual question

**Does D2 make the resulting quantity sufficiently aligned with the project's
owner-occupied single-family NFIP numerator to support a descriptive measure of
relative observed NFIP presence, while remaining clearly distinct from a true
take-up or penetration rate?**

Yes on both halves, and the second half follows from the first. D2 aligns on
every dimension ACS can express — tenure, single-family structure, the exclusion
of mobile homes, boats and multi-unit buildings — and the two ACS tables involved
are internally exact, so the measure is reproducible and its numerator matches a
canonical count to the policy. It does **not** align on condominium status,
primary residence or NFIP community participation, and no ACS variable exists to
close any of the three. Those gaps all widen the denominator relative to the
population that could appear in the numerator, which is precisely why the
quantity must not be read as a rate: it is a ratio of an administrative policy
count to a housing-stock estimate that is deliberately broader than the insurable
population, unbounded above (74 tracts exceed 1), blind to private flood
insurance, and measured on two different time bases. As a *relative* descriptor —
which tracts show more or less observed NFIP presence per unit of owner-occupied
single-family stock — it is well founded. As a statement about what share of
households hold flood insurance, it is not, and no wording should let a reader
take it for one.
