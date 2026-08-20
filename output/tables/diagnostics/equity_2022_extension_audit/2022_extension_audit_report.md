# Master diagnostic — 2022 NFIP / ACS extension

**DIAGNOSTIC ONLY — NOT FOR THESIS REPORTING.**
Audit date 2026-08-20. Repository HEAD `40736af` (working tree dirty — see EQ22-002).
Interpreter: conda env `python_course`, Python 3.12.13.
Production `config.YEARS` is unchanged at `[2023, 2024]`; no canonical artefact was written.

Every number below is taken from a table in this directory. Where something could
not be established it says so.

---

# A. CAN 31 DECEMBER 2022 BE CONSTRUCTED TO THE SAME STANDARD?

## **YES — WITH SPECIFIC QUALIFICATIONS.**

The *construction* is not merely comparable — it is the **same code**. Shadow run B
ran `00 → 03 → 05 → 06 → 07 → 09 → 10` with `YEARS = [2022, 2023]` and no
modification to any filter, predicate, aggregation or formula. The only code
deviation anywhere in the audit is **one row added to a lookup table**
(`ACS_VINTAGE[2022] = 2022`), plus **one reference-data row** (the 2022 CPI-U
annual average). Neither touches a construct.

That the harness is trustworthy is not asserted, it is demonstrated: shadow run A
(`YEARS = [2023, 2024]`) reproduced the frozen pipeline **exactly** —
54 of 54 value-level checks across stages 00, 03, 06, 07 and 10, including the
full 30-column `nfip_sfh_analysis.parquet` (7,696,049 rows), both
`acs_analysis_{year}.parquet`, both FIAR tract files and `dyn_panel_tract.parquet`
(`03_positive_control_2023_2024.csv`). The frozen H6b and H6a model blocks were
then reproduced to 1e-9 by the same fitters through the adapter
(`35_indicator_positive_control_23_24.csv`, 36/36; `45_h6a_2022_diagnostic.csv`).

The qualifications are **not about construction**. They are about what the
constructed 2022 data *are*:

1. **The 2022 policy book is a mixed rating regime** (EQ22-007). 15.55% of the
   filtered 2022 snapshot carries the legacy single-family occupancy code and a
   legacy `rateMethod`; 2023 and 2024 are 99.9994% / 99.9996% RatingEngine. The
   2022 *level* is measurable; a 2022→2023 *change* is measured across a regime
   recomposition.
2. **The deductible code menu differs** (EQ22-008). Building codes `3` ($3,000)
   and `4` ($4,000) and contents codes `3`, `4`, `G` appear in 2022 and in
   neither later year; contents code `F` ($1,250) is 10.24% of 2022 policies and
   effectively absent afterwards. **Every code observed in 2022 is already in the
   canonical `DEDUCTIBLE_MAP`**, so nothing is silently unmapped and the dollar
   construct is well defined — but its *composition* moves.
3. **ACS dollar quantities sit on different price years by design** — 2022, 2023
   and 2024 inflation-adjusted dollars respectively. Within-year ratios are
   safe; cross-year nominal differences are not, and no CPI adjustment is applied
   here (`26_acs_dollar_basis.csv`).

Everything else that could have blocked the extension did not.

---

# B. HEADLINE ANSWERS (A1–A18)

**A1 — Did the shadow [2023, 2024] pipeline reproduce production?**
**YES. SHADOW HARNESS REPRODUCES PRODUCTION.** 54/54 value-level checks PASS,
0 FAIL. Comparison was on values, not digests: row counts, column sets, key sets,
an order-independent per-column digest, and numeric aggregates at 1e-9 relative
tolerance.

**A2 — Can the existing pipeline run pairwise as [2022, 2023] without changing
substantive filters?**
**YES.** Seven production stages ran unmodified. Two non-substantive inputs were
missing and are recorded as issues, not worked around silently: `ACS_VINTAGE` has
no 2022 row (EQ22-006) and `cpi_u_reference.csv` has no 2022 CPI-U value
(EQ22-012). Stage 09's guard on the latter **raised rather than defaulted**,
which is the correct behaviour.

**A3 — Is the Stage-00 extract complete for the 31 December 2022 snapshot?**
**YES — COMPLETE, 0 missing.** Path A (raw → structural sample → canonical
snapshot predicate) returns 3,103,753 records for 2022-12-31; Path B (raw →
Stage 00 → same predicate) returns the identical 3,103,753, and the set
difference is empty. The same holds at 2023 and 2024
(`06_snapshot_completeness_raw_vs_stage00.csv`). The window is weaker than the
snapshot rule by construction; this row *tests* that rather than asserting it.

**A4 — Were valid 2021-effective policies necessary and retained?**
**They were NOT necessary, and none exists.** Filter 1's bound is
`min(YEARS) - 1`, which the pipeline resolved to **2021** on its own (shadow B
printed `policyEffectiveDate < 2021`). But of the 2,576,199 filtered policies in
force at 2022-12-31, **100.0% took effect in 2022**, every one with a term of
exactly 365 days (`08_2021_effective_policy_recovery.csv`). This is structural,
not a property of 2022: filter 19 keeps annual terms only, so a policy in force
on 31 December must have begun that year. The same holds at 2023 and 2024. The
lower bound is harmless but **not load-bearing**, and the old comment that "2021
dates are outside the analysis window" is not why it works.

**A5 — Does the 2022 snapshot use exactly the same substantive filters?**
**YES — all 26, in the same order, with the same NULL semantics.** A per-year
re-implementation of the chain (licensed only because it closes against
production) lands on production's count **exactly** for 2022, 2023 and 2024
(`10_filter_attrition_by_year.csv`, CHECK rows: VALIDATED ×4).

**A6 — Did any 2022 NFIP field reveal a new or unknown coding issue?**
**No UNKNOWN code, but a MATERIAL composition break.** Twenty-two code values are
present in 2022 and absent later — `occupancyType = 1`, eleven legacy
`rateMethod` codes, `subsidizedRateType` N/P/E, four deductible codes,
`condominiumCoverageTypeCode` L/U, five `policyTermIndicator` values. All are
known FEMA codes and all deductible codes are in the canonical map; what changes
is composition, not definition (`12_nfip_codebook_stability.csv`). This is the
single row in `55_implementation_checks.csv` marked
**REQUIRES_AUTHOR_DECISION**.

**A7 — Is the policy counting unit exactly comparable?**
**YES.** `07_snapshot_predicate_audit.csv` shows the predicate returned by
`in_force_predicate()` is identical for 2022, 2023 and 2024 up to the date
substitution: effective `<=` the date, termination strictly `>` the date,
cancellation NULL or strictly after. Left-closed on effective, right-open on
termination. Every 2022 artefact carries `counting_unit = snapshot`.

**A8 — Is the 2022 ACS vintage correctly constructed from the official 2018–2022
5-year estimates?**
**YES.** Verified against the live Census metadata endpoints, never inferred: the
dollar tables' own official concept strings name the **2022** price year, which
fixes the release as ACS 2022 5-year = **2018–2022**. Never 2017–2022
(`21_acs_variable_vintage_comparability.csv`, `25_acs_overlap_interpretation.md`).

**A9 — Are all required ACS tables and variables comparable?**
**YES — 77 of 77.** Sixty-one identical in label, concept and universe; sixteen
differing *only* by the stated inflation-adjustment year. **Zero blocked.** The
registry was read out of the running code (`04_acs_data_load.TABLE_DEFINITIONS`,
`04b_acs_race_load.RACE_TABLE`/`POP_TABLE`), not out of documentation
(`20_current_acs_dependency_registry.csv`).

A separate result strengthens this: a **fresh Census pull of the 2023 5-year
tables reproduced the frozen raw parquets exactly** — all eight tables, 48/48
value checks (`shadow_receipts/acs_raw_2023_repull_reproducibility.csv`). The
2022 pull came down the same route.

**A10 — Is owner-occupied SFH (D2) comparable?**
**YES.** In all three vintages the ten owner structure categories add to the
published owner total **in every tract**, and that total equals `B25003`'s
`owner_occupied` **in every tract**. The SFH share of owner-occupied stock is
0.8566 / 0.8567 / 0.8567 and the median relative MOE of the aggregated
denominator 0.197 / 0.197 / 0.196 (`22_b25032_2022_validation.csv`). The
construct was not altered to reduce ratios above 1.

**A11 — Are race, poverty and mortgage variables comparable?**
**YES.** B03002, B01001, B17001 and B25091 are identical in label, concept and
universe across the three vintages.

**A12 — Is Connecticut fully resolved?**
**YES — 0 genuinely unresolved tracts in any year.** ACS 2022 already uses the
nine planning regions (09110–09190), identical to 2023 and 2024, so the existing
`core_geo` rename applies unchanged. Of the 743 CT NFIP tracts in 2022, 703 are
covered by the 879-pair bijection and the remaining 40 are **retired 2010-vintage
GEOIDs** — verified present as `GEOID_TRACT_10` and absent as `GEOID_TRACT_20` in
the official relationship file — which the 2010↔2020 vintage machinery handles.
The same pattern, at 26 and 15 tracts, exists in the frozen 2023 and 2024 years.
Policy mass is conserved in every year (`28_connecticut_2022_audit.csv`).

**A13 — Are tract-vintage rescues comparable and conservative?**
**YES.** The production rescue criteria were not loosened. Every additive
quantity survives the harmonisation: 20 of 20 conservation checks pass at 1e-9
across policies, contents-covered policies, total coverage, and building and
contents deductible dollars, for all four snapshot-years
(`30_crosswalk_conservation.csv`).

**A14 — Is the underlying 2023 snapshot identical regardless of its partner?**
**YES — SAME UNDERLYING 2023 SNAPSHOT.** All 16 gate checks pass
(`32_2023_snapshot_pair_invariance.csv`): identical policy-id sets at stage 00
and stage 03 (0 ids in one pair only), identical tract counts, and max |difference|
of exactly 0 in per-tract policies, premium, building coverage and contents
coverage. `acs_analysis_2023.parquet` is value-identical across pairs.

**A15 — How much does pair-specific analytical eligibility change?**
**Materially, and by design.** The 2023 raw snapshot is identical (71,338 tracts,
2,497,756 policies in both pairs). The 2023 *final SQ1 analysis sample* is not:
25,505 tracts / 2,280,321 policies when paired with 2024, against 25,979 tracts /
2,283,759 policies when paired with 2022 — **+474 tracts, +3,438 policies**. The
mechanism is 07's Step C cross-year retention: 802 sub-floor 2023 tracts are
retained because they clear the floor in 2024, against 1,785 because they clear
it in 2022 (`31_cross_year_rescue_pair_dependence.csv`). Per-year identity and
pair-specific eligibility are different things, and only the first is a gate.

**A16 — Are CER / CDI / CTU / DII-building fully comparable for 2022→2023?**
**The FORMULAS are exact; the DII-building and CTU LEVELS carry a qualification.**
An independent recomputation from the saved tract primitives matches the
production indicators to ≤1e-16 with **0 mismatches** and 0 sign flips, inside
each indicator's own canonical panel; both sample flags reproduce exactly
(`34_indicator_formula_validation_22_23.csv`). The qualification is EQ22-008: the
building deductible code distribution moves an order of magnitude more across
2022→2023 (code `F` −3.41 pp, code `2` +3.64 pp) than across 2023→2024 (−0.11 pp,
−0.07 pp), and the movement sits exactly where the code menu changes.

**A17 — What differs in rating-regime composition?**
`rateMethod = RatingEngine`: **84.45% (2022), 99.9994% (2023), 99.9996% (2024)**.
`subsidizedRateType` is populated for 15.55% of 2022 records and 100% NULL in
both later years. `occupancyType = 1` is 15.55% of the 2022 filtered snapshot and
absent later. `grandfatheringTypeCode` NULL rises 11.24% → 19.61% → 26.98%, the
same series as `buildingReplacementCost` missingness;
`postFIRMConstructionIndicator = true` falls 54.50% → 49.08% → 44.51%
(`14_rating_regime_composition.csv`). **OFFICIAL TIMELINE NOT VERIFIED IN THIS
AUDIT** — no FEMA rollout date is asserted, and no record is described as having
switched rating method.

**Crucially, the recomposition is close to orthogonal to poverty.** The legacy
share by 2022 tract-poverty quintile is 0.149 / 0.157 / 0.160 / 0.159 / 0.155,
tract-level correlation **+0.0078** (`regime_context_by_poverty_2022.csv`). The
regime break therefore threatens the *level* of a 2022→2023 change far more than
it threatens a *poverty gradient* in that change.

**A18 — What differences are data, and what are pipeline artefacts?**

| difference | data or artefact | evidence |
|---|---|---|
| 15.55% legacy rating in 2022 | **DATA** | present in the raw extract before any filter |
| deductible menu shift | **DATA** | code shares measured on the raw structural snapshot |
| 2022 CT tracts on legacy county codes | **DATA**, resolved identically to 2023/24 | 28 |
| 167 unattributed records in shadow B's stage-03 report | **ARTEFACT** (reporting only) | EQ22-004 — the SQL is right, the printed breakdown is not |
| 2023 final sample larger in the 2022 pair | **ARTEFACT of the design, intended** | 31 |
| earlier "0 tracts with no NFIP in any snapshot" | **ARTEFACT of this audit, found and fixed** | universe was the SQ2 panel, not the ACS-valid set |
| earlier "crosswalk loses 0.04–0.13%" | **ARTEFACT of this audit, found and fixed** | baseline still included territories |
| earlier "16 ACS variables blocked in 2022" | **ARTEFACT of this audit, found and fixed** | metadata endpoint lists estimate variables only |

Four diagnostic defects were found in the audit's own code and fixed with
before/after evidence (EQ22-D01 … EQ22-D03 plus the two above). **No production
inconsistency was silently repaired.**

---

# C. RESEARCH-VALUE ANSWERS (B1–B11)

**B1 — Does 2022 add useful context to the Equity landscape? — YES, selectively.**
The valuable part is **persistence**, not another cross-section. Of ACS-valid
tracts, 75.31% have an observed NFIP policy in all three snapshots, **18.16% in
none**, 4.25% go positive → zero and 1.61% zero → positive
(`47_nfip_presence_persistence.csv`). The relative-presence *distribution* is
stable (median 0.0069 / 0.0065 / 0.0063) and adds little on its own.

**B2 — Does 2022 H6a add meaningful information beyond the 2024 levels? — YES.
This is the single highest-value item in the extension.**
Per +10 pp of tract poverty:

| margin | 2022 | frozen 2024 |
|---|---|---|
| any observed NFIP presence | −3.891 pp [−4.409, −3.373] | −3.781 pp [−4.350, −3.212] |
| coverage per policy | −$19,718 [−21,039, −18,398] | −$19,360 [−20,659, −18,061] |
| contents coverage share | −3.731 pp [−4.220, −3.242] | −3.955 pp [−4.472, −3.437] |
| building deductible per policy | +$93.38 [74.10, 112.65] | +$95.93 [75.40, 116.45] |

Every 2022 CI contains the 2024 point estimate and vice versa. That converts
"there is a socioeconomic gradient in 2024" into "**the gradient is a persistent
level difference, already fully present before the interval the thesis studies**".
(The outcome is still spelled `any_nfip_2024` in `45_h6a_2022_diagnostic.csv` —
the frozen code's column name; the `level_year` column disambiguates it.)

**B3 — Does 2022→2023 materially strengthen H6b? — YES, decisively for CDI and
usefully for CER.** See B4/B5.

**B4 — Which margin gains most? — CDI, then CER.** Per +10 pp baseline poverty:

| margin | 2022→2023 | 2023→2024 (frozen) |
|---|---|---|
| CER | **−0.405 [−0.708, −0.101]**, p=0.009 | −0.247 [−0.577, +0.082], p=0.141 |
| CDI | **−0.553 [−0.656, −0.450]**, p≈1e-25 | **−0.443 [−0.521, −0.366]**, p≈1e-28 |
| CTU | **−0.097 [−0.171, −0.024]**, p=0.009 | +0.062 [−0.012, +0.136], p=0.101 |
| DII_building | −0.105 [−0.285, +0.075], p=0.254 | +0.030 [−0.105, +0.166], p=0.659 |

Diagnostic Holm across the four 2022→2023 margins: 0.027 / <1e-24 / 0.027 / 0.254.
**DIAGNOSTIC INTERVAL-SPECIFIC ADJUSTMENT — NOT PROMOTED TO THE THESIS
MULTIPLICITY REGISTRY.**

**B5 — Does 2022→2023 help interpret the opposite-direction CDI result? — YES,
and this is the audit's most decision-relevant finding.**
The frozen 2023→2024 CDI poverty gradient runs against the directional
expectation. In 2022→2023 it has the **same sign, a similar magnitude and a
tighter interval** (−0.553 vs −0.443). The anomaly therefore **replicates in an
independent interval** and is not a one-window artefact. Two cautions stand: the
sign was not predicted, and a negative CDI gradient must not be called catch-up,
resilience or better protection without evidence this audit does not have.

**B6 — Are interval differences robust to common-sample restriction? — YES.**
Refitting both intervals on the tracts eligible in both changes no sign and moves
no effect by more than 0.05 pp (max |Δ| = 0.0498, CER 2022→2023); 8 of 8 signs
preserved (`44_h6b_common_sample_sensitivity.csv`). Retention is 94.6–96.3%
(`37_pair_specific_vs_balanced.csv`). **Interval differences are not sample
turnover.** The common sample is *not* recommended as primary: it discards
exactly the tracts whose policy book changed most.

**B7 — Does hotspot persistence add meaningful Equity insight? — YES.**
In the top decile of modelled expected annual flood loss, **706 tracts sit in the
lowest relative-presence quintile in all three snapshots**; 257 enter it and 185
leave between 2022 and 2024; 8.86% have no observed policy in any snapshot
against 18.16% of all tracts, and the median ratio falls 0.0120 → 0.0111 → 0.0103
(`48_hotspot_persistence.csv`). A *persistent* high-loss, low-presence set is an
object one cross-section cannot define. It is **not proven underinsurance**:
private cover is unobserved and the denominator is broader than the eligible
population.

**B8 — Is the Race 2022→2023 extension worth it? — NO, beyond an optional
appendix.** The variables are fully comparable and `sq3_race_core` runs
unmodified (the 2023→2024 fits reproduce the frozen block). But only **46.9% of
the 32 composition coefficients share a sign across the two intervals**
(`49_race_22_23_research_value.csv`). Doubling a block that is already supporting
and carries no verdict, for a replication that does not replicate, is estimate
proliferation.

**B9 — Is CRS 2022 worth adding? — NO.** `crsClassCode` missingness is stable
(25.68% / 25.30% / 24.80%), so the data are comparable. But the frozen CRS block
is 2024 *context* with no change hypothesis, and none is created here. A 2022 CRS
cross-section answers no question the thesis asks.

**B10 — Is H7 2022 worth adding? — NO.** B25118 is structurally identical in
2022: same 11 categories, same boundaries, same open top at $150,000, additive in
every one of 84,415 tracts, identical column set
(`23_b25118_2022_validation.csv`). Repeating the burden grid would show the
measurement discrepancy is not unique to the 2024 premium distribution — real but
modest evidence, against a substantial expansion of a block that is already
descriptive and carries no inference.

**B11 — Highest marginal scientific value per unit of thesis complexity:**

1. **2022 H6a levels** — four extra rows convert a cross-sectional gradient into
   a persistent one.
2. **CDI 2022→2023** — replicates the frozen anomaly in an independent interval.
3. **Hotspot persistence** — a new equity object, at almost no complexity cost.
4. **CER 2022→2023** — an interval where the erosion gradient is distinguishable
   from zero.
5. Presence persistence — one row.

Lowest: race 2022→2023, CRS 2022, H7 2022, FIAR 2022.

---

# D. RECOMMENDED ARCHITECTURE

## **TARGETED EXTENSION.**

* 2022 snapshot and context (levels, presence, hotspot persistence);
* 2022→2023 Protection Dynamics on the four frozen margins;
* side-by-side presentation with the frozen 2023→2024 block, never a test of one
  against the other.

Not MINIMAL: the H6b interval comparison is where the scientific value is, and it
costs almost nothing once the snapshot exists. Not BROAD: race, CRS and H7 add
volume without a conclusion, on this audit's own measurements.

**Pipeline option A — pair-specific shadow-style production extension** — is
recommended (`51_future_pipeline_architecture.csv`). Keep `[2023, 2024]` as the
primary pair and run a second, separately configured pass for `[2022, 2023]`,
writing to a parallel tree. Risk to frozen outputs: **very low**, demonstrated.
Option B (generalised `SNAPSHOT_YEARS` + `CHANGE_PAIRS`) is the correct long-term
target and the wrong move now: 60 executable sites derive the interval from
`min`/`max(YEARS)` (`04_pair_assumption_inventory.csv`). Option C is unnecessary.

**PRODUCTION THREE-YEAR CONFIGURATION REMAINS FORBIDDEN** until those 60 sites are
refactored. Stage 00's load window and stage 10's `Y0`/`Y1` would both silently
change meaning.

Required production changes are enumerated in `52_future_change_manifest.csv`;
the regression tests that make "2022 cannot move a frozen number" enforceable are
in `53_required_future_regression_tests.md`.

---

# E. FINAL DATA VERDICTS

| object | verdict |
|---|---|
| 31 December 2022 NFIP snapshot | **PRODUCTION-READY WITH QUALIFICATIONS** (mixed rating regime; two reference/registry rows required) |
| 2022 ACS 2018–2022 | **FULLY COMPARABLE** |
| CER 2022→2023 | **COMPARABLE WITH QUALIFICATION** (regime recomposition affects the level, not the gradient) |
| CDI 2022→2023 | **COMPARABLE WITH QUALIFICATION** (same) |
| CTU 2022→2023 | **COMPARABLE WITH QUALIFICATION** (contents deductible menu shifts sharply; the coverage *share* itself is comparable) |
| DII_building 2022→2023 | **COMPARABLE WITH QUALIFICATION — the strongest caveat of the four** (the code menu changes exactly where the distribution moves) |
| 2022 H6a levels | **HIGH VALUE** |
| 2022→2023 H6b | **HIGH VALUE** |
| 2022 landscape persistence | **HIGH VALUE** (hotspot persistence); **MODERATE** (presence persistence); **LOW** (relative-presence distribution) |
| Race 2022→2023 | **LOW VALUE** |
| H7 2022 | **LOW VALUE — DO NOT ADD** |
| CRS 2022 | **LOW VALUE — DO NOT ADD** |

---

# F. GO / NO-GO

## **2022 DATA EXTENSION: GO WITH SPECIFIC CONDITIONS**

**DATA CONSTRUCTION CONFIDENCE:** **HIGH.** The 2022 snapshot is built by the same
code, through the same 26 filters, under the same in-force predicate, on the same
geography machinery, with the same tract aggregation. The harness that produced it
reproduces the frozen pipeline exactly, and every conservation, completeness,
formula and invariance gate passed: 37 PASS, 1 REQUIRES_AUTHOR_DECISION, **0 FAIL**
(`55_implementation_checks.csv`).

**MAIN COMPARABILITY RISKS:**
1. Mixed legacy/RR2.0 rating regime in 2022 (15.55%) — EQ22-007.
2. Deductible code menu shift, hitting DII_building and contents hardest — EQ22-008.
3. Cross-year rescue makes 2023's *eligible* set pair-dependent (+474 tracts) —
   correct behaviour, but it must be stated wherever the two intervals appear together.
4. ACS dollar quantities on three different price years.
5. Overlapping 5-year vintages: an adjacent-vintage ACS difference is **not** a
   one-year socioeconomic change.

**PIPELINE CHANGES REQUIRED FOR PRODUCTION:**
1. `ACS_VINTAGE[2022] = 2022` — one line.
2. 2022 CPI-U annual average `292.655` in `data/reference/cpi_u_reference.csv`,
   with its retrieval date. *(The same BLS request returned 304.702 and 313.689 for
   2023 and 2024, reproducing the frozen rows exactly — which is what makes the
   2022 value evidence rather than an assumption.)*
3. Parameterise `sq3_equity_core.YEAR` / `YEAR_BASE` and derive `BASELINE_SUFFIX`.
4. An output-tree switch so the second pass cannot overwrite the frozen tree.
5. Pin `09_SQ1_national.PRIMARY_YEAR` so a `[2022, 2023]` pass cannot re-point the
   frozen H1 benchmark.
6. Re-point `config.NFIP_PATH` (EQ22-001) — currently a user profile that does not
   exist on this machine, so stages 00 and 03 cannot run in production at all.
7. Fix the stage-03 attrition breakdown's NULL handling (EQ22-004) — reporting only.

**HIGHEST-VALUE 2022 ANALYSES:** 2022 H6a levels; CDI 2022→2023; hotspot
persistence; CER 2022→2023; premium context.

**ANALYSES NOT WORTH ADDING:** H7 2022; CRS 2022; race R1/R2 2022→2023 (optional
appendix at most); FIAR 2022 as anything but appendix context.

**UNRESOLVED ISSUES:**
* Whether the 22 legacy-regime code values should change any analytical decision —
  the only **REQUIRES_AUTHOR_DECISION** row in the implementation checks.
* A formal test of β(22→23) = β(23→24). **NOT PERFORMED and must not be
  approximated.** The intervals share the 2023 snapshot and ~95% of their tracts,
  so `(b1−b2)/√(se1²+se2²)` assumes an independence the design does not have. A
  valid test needs joint estimation over a stacked tract-interval panel with the
  cross-interval covariance estimated by county-clustered resampling. **FUTURE
  AUTHOR DECISION.**
* The audit's reference state is a **dirty working tree** (EQ22-002); the frozen
  SQ3 tables cannot presently be tied to a commit.
* `buildingReplacementCost` missingness (11.24% → 19.61% → 26.98%) and the
  `postFIRM` / `grandfathering` drift are documented but not explained from any
  FEMA source. **NOT ESTABLISHED.**

---

# G. THE MOST IMPORTANT QUESTION

> *Can the 31 December 2022 NFIP snapshot be reconstructed by passing the data
> through the same substantive pipeline, filters, snapshot definition, ACS
> architecture, geography handling and tract-level aggregation used for the frozen
> 2023/2024 analysis, such that any observed 2022→2023 differences can reasonably
> be interpreted as differences in the data rather than differences introduced by
> the construction process?*

**Yes — with one qualification, and it is not about the construction.**

The construction is not merely equivalent, it is *identical*: the same seven
stages, the same 26 filters, the same single in-force predicate, the same
Connecticut rename, the same 2010↔2020 vintage machinery, the same tract
aggregation, the same indicator formulas, the same estimators. The claim is
demonstrated rather than argued — the harness reproduced the frozen pipeline
exactly before it was allowed to touch 2022, the 2023 snapshot is bit-identical
whichever year it is paired with, additive mass is conserved through every
crosswalk, and the four indicators reproduce to 1e-16 against an independent
recomputation. Differences observed across 2022→2023 are therefore **differences
in the data**.

The qualification is that *the data themselves changed in a way the 2023→2024
data did not*. Roughly one 2022 policy in six is legacy-rated, with a different
deductible code menu. That is a fact about the National Flood Insurance Program,
not about this pipeline — but it means a 2022→2023 change in a deductible-based
or contents-based quantity is **partly a recoding of the policy book, and must
never be read as a household adjusting its protection**. Two things keep this
from undermining the extension: the legacy share is nearly uncorrelated with
tract poverty (r = +0.008), so the *poverty gradients* are far better protected
than the *levels*; and the level effect is measured and reportable rather than
hidden.

**Which 2022 analyses would materially strengthen the thesis, and which would
merely add volume?**

Four things materially strengthen it. The **2022 H6a levels** are worth more than
anything else here: four coefficients, each statistically indistinguishable from
its 2024 counterpart, turn the thesis's central cross-sectional finding into a
statement about persistence — the inequality was already fully there before the
window the thesis studies, which is a stronger and more defensible claim than the
one currently made. The **2022→2023 CDI gradient** replicates the frozen
opposite-direction result in an independent interval, which moves it from
"anomaly in one window" to "a feature of the data", and that is exactly the kind
of evidence a reader will demand. The **2022→2023 CER gradient** supplies an
interval where the erosion association is distinguishable from zero, giving the
extensive margin something to say. And **hotspot persistence** defines a set of
tracts — high modelled expected loss, lowest observed presence, in all three
snapshots — that no single cross-section can identify.

Together these answer the question the thesis currently cannot: socioeconomic
inequality in NFIP protection is **primarily a persistent level difference**. The
level gradients are large, precisely estimated and essentially unchanged from
2022 to 2024. The change gradients are small, and where they are distinguishable
from zero they point the *opposite* way from the deterioration hypothesis, in
both intervals. That is a coherent, defensible and considerably sharper finding
than either interval supports alone.

The rest is volume. **H7 2022** would repeat a descriptive measurement exercise to
show a discrepancy is not unique to one year — true, but it expands a block that
already carries no inference. **CRS 2022** answers no question the thesis asks;
the frozen CRS block is 2024 context and has no change hypothesis, and inventing
one to justify a second year would be the tail wagging the dog. **Race R1/R2
2022→2023** is the clearest case: everything is comparable and the code runs, and
that is precisely why the result is informative — fewer than half the composition
coefficients agree in sign across intervals, so a second interval would add
thirty-two estimates and no replication. **FIAR 2022** carries a specific hazard
rather than mere volume: SQ1's primary year is derived as `max(YEARS)`, so a
`[2022, 2023]` pass would quietly make 2023 the H1 benchmark year, and the frozen
H1 result must not be re-pointed.

The extension is worth doing. It is worth doing narrowly.
