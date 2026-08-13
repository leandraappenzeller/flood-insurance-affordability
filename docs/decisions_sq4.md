# SQ4 decision record

Companion to `decisions_sq1.md`, `decisions_sq2.md` and `decisions_sq3.md`.
Records the author decisions taken for SQ4, and the measurements that settle
them, **as ratified**.

| | |
|---|---|
| Created | 2026-07-30 |
| Created by | the D-M1 ratification below — this entry is the reason the file exists |
| Outstanding | the SQ4 **specification** entry (SQ4 lead Variant 1, H6–H9 verbatim texts, the H6-1…H9-3 register, the G1 resolution) is **not yet written**: the verbatim hypothesis texts were not available when this file was created |

This file records what was decided and what the code did at the moment each entry
was written. It is **not** the pre-registration: `docs/preregistration_sq4.md` is
the author's, and it does not exist yet. This file is append-only — corrections
belong in a new dated entry, never in an edit to an entry above.

---

## D-M1 — crsClassCode NULL semantics (ratified by the author, 2026-07-30)

**Decision, in the author's words:**

> In the NFIP extract, `crsClassCode` NULL means the policy's community does not
> participate in the CRS (no discount); class 10 means participating without a
> discount. Both form the no-discount group. H9's "share of discounted policies"
> is defined as crsClassCode <= 9; "discount depth" is measured among
> participants (class <= 9) only. This ratifies the agent's P1/M1 interpretation
> after the fact — the STOP rule fired late, the interpretation is confirmed
> against the OpenFEMA field documentation and adopted as the author's decision.

Recorded before any H9 estimate is read.

---

## D-SPEC — SQ4 specification as fixed by the author (2026-07-30)

**Status.** This entry discharges the `Outstanding` row of the header table
above: the SQ4 lead, the seven hypothesis texts and the decision register are
now on record. The header's statement that `docs/preregistration_sq4.md` does
not exist is superseded by the next commit, which creates it. Neither line above
is edited — this file is append-only.

**The specification, in the author's words**, reproduced verbatim. This entry is
the single source for the thesis text; no downstream document rewords it.

### The SQ4 lead

> SQ4 (Equity). How is the post-RR2.0 premium burden distributed across the
> tract income gradient — and how well do we even see it? Specifically: is the
> burden regressive, and through which margin (H6); does tract-median
> measurement understate who is exposed (H7); who can adjust, and through which
> channel (H8); and who receives community-level premium relief (H9)?

### The seven hypotheses

> H6 (descriptive, directional). Median premiums do not rise with tract-level
> economic disadvantage; FIAR rises because incomes fall. The flat premium
> gradient is expected to mask two offsetting channels — disadvantaged tracts
> carry more flood risk (raising their premiums), while better-off tracts insure
> higher building values (raising theirs) — which are separated by conditioning
> on risk and coverage.

> H7a (confirmatory, directional). Tract-median-based classification
> systematically understates burden exposure: the share of households whose
> premium would exceed τ* of their own income (HBS) is larger than the share
> implied by classifying whole tracts on their median (1{FIAR_median > τ*}).
> Burdened households in median-unburdened tracts outnumber unburdened
> households in median-burdened tracts.

> H7b (descriptive). The median classification overlooks burdened households
> mainly in mixed-income tracts near τ*. We measure how large this overlooked
> share is and how it varies with within-tract income dispersion. (Comparisons
> hold the distance of the tract's FIAR_median to τ* fixed, because distance and
> dispersion both drive the overlooked share: at a given dispersion, the further
> the median lies above the burden cutoff, the less of the income distribution
> can lie below it. Far from τ*, large overlooked shares would require extreme
> income mixing; near τ*, ordinary dispersion suffices.)

> H8a (descriptive, directional). In low-income tracts, coverage decline means
> losing protection entirely; in high-income tracts, it means trimming it. The
> extensive margin's share of the decline falls with tract income — so the same
> aggregate dollar decline leaves more households fully unprotected where
> incomes are low.

> H8b (descriptive, directional). Policy exit is concentrated in tracts with a
> high share of owner-occupied units held free and clear (B25091), where the
> mandatory purchase requirement does not bind (CER +). Where it binds,
> adjustment shifts to the only unconstrained margin, the deductible (DII −);
> the coverage margin (CDI) has no preregistered direction, since binding
> constrains thinning to the loan balance while free-and-clear owners exit
> instead. Deductible changes are reported as a separate channel outside the
> coverage-dollar decomposition.

> H8c (descriptive). Adjustment channels differ by choice set: where the
> mandatory purchase requirement can bind (SFHA), coverage decline runs through
> deductible increases rather than exit; where insurance is voluntary (non-SFHA)
> or ownership is free and clear, it runs through exit. Constrained tracts
> absorb the burden by retaining more risk at unchanged premiums.

> H9 (descriptive, directional). Tracts with greater economic disadvantage are
> located in communities with weaker CRS classifications, so that the
> community-level premium discount accrues disproportionately to better-off
> communities.

### Decision register (binding)

> H6: median_premium primary / mean_premium sensitivity; poverty-rate axis
> (terciles descriptive); year 2024; FIAR panel; mechanism block = three
> specifications (raw / + sfha_share, prefirm_share, NRI FLOOD_EALT / + log
> coverage-per-policy); Chen-Roth-anchored, non-causal; coverage-cap proxy
> limitation documented.
> H7a: household-weighted primary (policy weights endogenous: burden suppresses
> policy counts); G1 = median-consistent primary computed from B19001 bracket
> mass below Y* = median_premium/τ*; Step E mean-based policy-weighted HBS as
> named sensitivity; test as declared in P0.2.
> H7b: bracket-CV primary (B19001 midpoints incl. documented top-bracket
> convention), entropy sensitivity; bins-by-CV-tercile table primary + one
> regression companion; near-mechanical-direction sentence in methods.
> H8a: decomposition per tercile in the indicators factory (additive ledger);
> bootstrap CI on extensive-share(low) − extensive-share(high).
> H8b: outcomes CER (+), DII (−), CDI (no preregistered direction, loan-balance
> reasoning); regressors free_clear_share × sfha_share + SQ2 control set; CER
> sample 2023→2024; ecological caveat.
> H8c: zone dimension measured at POLICY level in the indicators factory
> (Option B); choice-set matrix as the reporting form.
> H9: per D-M1; two tract measures — share of discounted policies (class ≤ 9)
> and mean discount depth among participants — reported separately; gradient
> regression + tercile descriptives; policy-weighted aggregation within tract.

Recorded before any SQ4 estimate is read. H7a is the only confirmatory
hypothesis in SQ4; its test is declared in `docs/preregistration_sq4.md`.

---

## D-zone — SFHA definition for H8c (2026-07-30)

**Decision, in the author's words:**

> SFHA is defined on `ratedFloodZone` LIKE 'A%' OR LIKE 'V%' — the SAME rule the
> project already uses everywhere (02_nfip_quality_check; 10_SQ2_threshold
> sfha_share, with documented NULL rate 0 in the in-force years). Grounds: single
> SFHA definition project-wide; zero NULLs. `floodZoneCurrent` is NOT the primary;
> it may serve as a later sensitivity only with explicit NULL handling — not built
> in this phase.

**Measurement** (`data/processed/nfip_sfh_analysis.parquet`, the indicators
factory's own input, measured 2026-07-30 with the module's in-force predicate):

| | whole file | in-force 2023 | in-force 2024 |
|---|---|---|---|
| rows | 7,696,049 | 2,497,756 | 2,463,139 |
| `ratedFloodZone` NULL | **0 (0.0000 %)** | **0 (0.0000 %)** | **0 (0.0000 %)** |
| `floodZoneCurrent` NULL | 1,498,683 (19.4734 %) | 490,105 (19.6218 %) | 664,837 (26.9915 %) |
| SFHA share on `ratedFloodZone` | — | 49.9761 % | 51.7065 % |

`ratedFloodZone` takes 58 distinct values; every one starting `A` or `V` is SFHA,
and the only non-SFHA codes that occur are `B`, `C`, `D`, `X`.

**The `floodZoneCurrent` missingness is not merely large, it MOVES**: 19.62 % of
in-force 2023 policies against 26.99 % of in-force 2024. An indicator whose entire
content is a 2023→2024 change would inherit that 7.4-point swing in coverage as if
it were a change in behaviour. That is the decisive argument against it as the
primary, beyond the level of the NULL rate.

**Implementation.** `10_SQ2_indicators.py` carries the rule once, as
`zone_expr_sql()`, and never applies it without `assert_no_null_zone()` having run
for the same year — a NULL zone would otherwise fall into the CASE's ELSE branch
and be counted silently as non-SFHA. The assert raises and stops the run.

**What this supersedes, stated precisely.** Measurement M1–M4 of the Phase-1
report (2026-07-30) measured both candidate columns and, under that phase's STOP
rule, deliberately did **not** choose between them, leaving the choice to the
author. D-zone is that choice. Two points of record, so the provenance trail stays
accurate: the column name `floodZone`, on which the first W3 attempt was blocked,
originates in the Phase-3 brief and has never existed in any file — M3 reported the
two real names, `ratedFloodZone` and `floodZoneCurrent`, and its figures for both
agree with the re-measurement above. The Phase-3b brief's figure of "≈16 %" for
`floodZoneCurrent` NULLs does not reproduce; the measured values are those in the
table.

---

## D4, D5 + reading expectations — pointers to the preregistration appends (2026-07-31)

Four decisions of 2026-07-31 are recorded in full in `docs/preregistration_sq4.md`
under "Appends — 2026-07-31", because they are preregistration items: two close
what that file left open, two record expectations before the estimates they
concern. Pointers only here; the appended text is the record.

| Ref | Decision | Recorded in |
|---|---|---|
| **D4** | H7b distance is measured in INCOME space: 100·(median_hh_income − Y\*)/Y\*, among median-unburdened tracts. Resolves index row 16 / §5. The FIAR-space transformation is monotone-equivalent but bins differently and is not used. | `preregistration_sq4.md` **A1** |
| **D5** | H9 discount depth = policy-weighted mean `crsClassCode` among participants (class ≤ 9); lower class = deeper discount. Resolves the §7 depth block. Percentage translation is text-only, as nominal upper bounds. | `preregistration_sq4.md` **A2** |
| — | H6 mechanism reading expectations for specifications 2 and 3 — expectations, not verdicts; non-occurrence is itself reportable. | `preregistration_sq4.md` **A3** |
| — | H8b interaction reading expectation — the free_clear_share/CER association is expected strongest within high-`sfha_share` tracts; a flat interaction is itself reportable. | `preregistration_sq4.md` **A4** |

Recorded before any SQ4 estimate is read. D5 supersedes nothing in D-M1: that
entry fixed the participation split (NULL and class 10 = no discount), and A2
adds only the depth metric it deliberately left open.

---

## R1–R3 — Tranche-1 judgements, ratified by the author (2026-07-31)

Three implementation judgements were made while building the H6 block (M-1,
commit `ab505c2`) and reported rather than assumed. The author has ratified all
three; they are recorded here in her words.

> R1 (2026-07-31, ratified by the author): H6 spec 1 excludes flood_eal from
> the standard control set; it enters in spec 2's risk block, so the spec-1→2
> attenuation is interpretable per A3.

> R2 (2026-07-31, ratified by the author): sfha_share/prefirm_share for H6
> spec 2 are obtained by importing 10_SQ2_threshold.aggregate_outcome_year
> (single D-zone SFHA definition); the added sibling dependency is logged
> under P4 for the sq2_core extraction.

> R3 (2026-07-31, ratified by the author): H6 spec-2 risk covariates use
> vintage 2024, matching the cross-section year; 10's baseline-year convention
> serves a change design and does not transfer. A 2023-vintage variant of
> spec 2 is reported as a named sensitivity row.

R3's sensitivity row is implemented in `12_SQ4_equity.py` as specification
`2s_risk_2023`, labelled "sensitivity: spec 2, 2023-vintage risk controls".
One point of fact recorded with it: only `sfha_share` and `prefirm_share` carry
a year. `flood_eal` derives from `08_NRI.py`'s tract artefact, which is a single
NRI release with no year dimension, so it is vintage-invariant and identical in
both the primary and the sensitivity row.

---

## W4/W5 phase — plus-one alignment, W4, W5 (2026-07-31)

Plus-one alignment (2026-07-31, author-ratified in the Prüfschritt): the
H7a one-sided p is aligned to the project plus-one convention (1+k)/(1+B).
This makes p minimally larger (0.0445 → ~0.0450 at the observed k=89,
B=2000) and cannot flip the verdict; a convention correction toward the
more conservative form, decided after the Prüfschritt with the verdict's
robustness to both variants established beforehand.

W4 (2026-07-31, decided in the Prüfschritt after reading the
preregistered H8a share-gap CI [−8.28, +8.21]): baseline-normalised rate
differences (extensive and cushion components over P0·C̄0 of the tercile,
low−high) are added as post-hoc companion statistics on the same bootstrap
draws. The preregistered share-gap line remains fully reported; the
companion exists because the share statistic is ill-conditioned
(net-change denominator), not because of its result.

W5 (2026-07-31, decided in the Prüfschritt after reading the H8c zone
contrast; zone dimension pre-noted 30.07.2026, semi-anticipated):
exploratory extensions — E1 zone × income-tercile matrix (canonical cuts
primary, zone-internal cuts as robustness; composition row on canonical
cuts; pipeline cell floor primary for summability to the reported H8c
row, floor-1 sensitivity added because only 33% of SFHA and 23% of
non-SFHA cells pass the pipeline floor), E2 within-tract zone contrast
(computed in 12), E3 aggregate premium drift per zone with composition
caveat (both-variant reporting per W5.3b). All labelled exploratory,
motivated by the observed contrast; no confirmatory weight.

---

## R4–R9 and R12 — ratified (2026-08-03)

R4–R9 (2026-08-03, ratified by the author; agent judgement calls from the
W4/W5 execution, listed in the acceptance report): R4 preregistered
share-gap row carries an explicit 'preregistered' selection label; R5 E3
universe = the CER sample (baseline floor, exits included), aligned with
E2's 'pass the CER flags' so both-zones means one thing across stages; R6
the policy-weighted E2 mean also carries a CI from the same draws; R7
composition rows at both floors; R8 E1 rows carry tercile_cut_lo/hi; R9
E2 uses 100 smoke / 2,000 final draws mirroring H7A_SMOKE_N_BOOT. R12
(2026-08-03, option b): the income heterogeneity of the flood-exposure
association is reported as model-dependent/inconclusive (OLS joint p 0.16
vs NB2 p 0.00023, identical ordering); neither model receives verdict
authority; no model switch.

---

## D-H7-REF — the H7 reference is the national 2024 policy-weighted median FIAR (AUTHOR DECISION, 2026-08-09)

**This entry REPLACES the earlier H7 use of the SQ2 estimated threshold
τ\*.** It is a change of the reference quantity taken after the SQ2 threshold
results had been read, and it is **not** part of the original preregistration:
`docs/preregistration_sq4.md` §4/§5 and the D-SPEC hypothesis texts above still
state H7a and H7b in terms of τ\*, and are deliberately left as written. This
file is the record of the departure; the preregistration is not edited to
match it.

**Decision, in the author's words:**

> H7 must no longer use the SQ2 estimated threshold τ\*. The H7 reference is
> the **national policy-weighted median FIAR in 2024**, read dynamically from
> the canonical SQ1 table
> `output/tables/sq1/primary/02_fiar_distribution_2024.csv`, selecting exactly
> the unique row with `year == 2024`, `weighting == "policy_count"`,
> `statistic == "P50"`, and using its exact `estimate` value. This is an
> **empirical relative reference, not a normative affordability threshold**.

Write b²⁰²⁴_PW for that value. On the tree of 2026-08-09 it is
0.009617377997823633 (0.9617 %), over 25,486 tracts and 2,304,728 in-force
policies — recorded here for the reader, and **not** copied into the source:
`read_h7_reference()` reads it, `tests/test_sq4_equity.py` asserts no such
literal appears in `src/12_SQ4_equity.py`.

### What the estimand now is

H7a, confirmatory and directional, on the same FIAR cross-section as before:

* a tract *j* is **classified above reference** iff `FIAR_median_j` > b²⁰²⁴_PW;
* a household in tract *j* is **above reference** iff
  `median_premium_j` / household income > b²⁰²⁴_PW, i.e. iff its income is
  below the tract-specific cutoff Y\*_j = `median_premium_j` / b²⁰²⁴_PW;
* **HBS** = household-weighted share of households above reference, estimated
  from the B19001 16-bracket counts with the existing linear within-bracket
  interpolation (unchanged);
* **tract_classification_share** = household-weighted share of households
  living in tracts classified above reference;
* **δ** = HBS − tract_classification_share, with H1: δ > 0.

Both sides keep the same household weights, the same `median_premium` basis
(the G1 resolution) and the same fixed reference, so δ remains a statement
about the unit of classification and nothing else.

H7b uses **exactly the same** b²⁰²⁴_PW, restricted to tracts with
`FIAR_median` ≤ b²⁰²⁴_PW, with the overlooked share and the income-space
distance 100·(median_hh_income − Y\*)/Y\* both unchanged in construction. Those
tracts are described as **classified at or below the reference** — never as
affordable or unburdened.

### Bootstrap (author decision A)

The county-block bootstrap is unchanged in structure: counties resampled as
complete blocks, B = 2,000 final, seed 42, one-sided plus-one p, Holm family
size 1. **The national reference is FIXED across all bootstrap draws** and is
not re-estimated inside them; the interval and the p therefore describe
uncertainty in δ *conditional on* the canonical SQ1 reference value. This is
stated in `h7a_bootstrap`'s docstring, printed with the H7a console block
(`H7A_FIXED_REFERENCE_NOTE`), and carried in the H7a table as
`reference_treatment`.

### What was removed

The τ\*-CI sensitivity rows (`"tau* CI low"` / `"tau* CI high"`, role
`"sensitivity: tau*"`) are **deleted**. The new reference is a fixed upstream
quantity with no estimated confidence interval, and no interval around it is
invented to replace them. `read_tau_star()`, `H7A_TAU_OUTCOME`, the read of
`output/tables/sq2/threshold_h3_summary.csv` and the `tau_pct` output column
are gone from the H7 path; the output column is now `reference_fiar_pct`
(with `reference_fiar` on the ratio scale beside it), and
`median_implied_share` is now `tract_classification_share`.

The **Step-E** row is RETAINED and relabelled
`"sensitivity (non-confirmatory): Step E, mean premium x policy weights"`. It
never depended on τ\*: it varies the premium basis (mean) and the weights
(policy counts) at whatever the reference is, so it remains a statement about
measurement choices. One property to read it with: because b²⁰²⁴_PW *is* the
policy-weighted median of `FIAR_median` over this same panel, the
policy-weighted tract-classification share is ≈ 0.5 by construction — a
coherence check on the reference, not a finding.

### Provenance

`stage_inputs()` now declares
`output/tables/sq1/primary/02_fiar_distribution_2024.csv` as a StageInput of
12_SQ4_equity.py, produced by `09_SQ1_national.py` and **depending on**
`data/processed/fiar_tract_B19013_2024.parquet`, so the existing staleness
guard refuses a reference table that predates its own FIAR panel. The SQ2
threshold table is no longer an H7 input.

---

## D-GEO-25486 — final-geography sample count (verified 2026-08-09)

`FIAR_PANEL_EXPECTED_N` moves from 26,280 to **25,486**. This is a
compatibility repair, not a methodological change: 26,280 was measured before
the final Stage-07 geography repair and no longer describes any artefact on
the tree.

Verified before the constant was touched, and re-verified by
`TestFinalGeographyAgreement`:

| artefact | value |
|---|---|
| `data/processed/fiar_tract_B19013_2024.parquet` rows | 25,486 (all with non-null `FIAR_median`) |
| `02_fiar_distribution_2024.csv` → `n_tracts` (2024) | 25,486 |

The guard stays **static**. Its purpose is to make future denominator drift
fail loudly, so the number is pinned rather than derived from the parquet at
run time; a derived guard would agree with any drift by construction.

---

## D-SQ4-CT — H6 risk controls join Connecticut (AUTHOR DECISION, 2026-08-11)

**Post-diagnostic implementation decision.** Nothing here was preregistered: the
defect was found by the readiness diagnostic of 2026-08-11, and this entry
records what the author decided once it was found.

### Problem

`12_SQ4_equity._h6_risk_controls()` built `sfha_share` / `prefirm_share` from
`sq2_core.aggregate_outcome_year`, the **unharmonised** aggregate, and
left-merged the result onto the FIAR panel.

Raw NFIP `censusTract` carries Connecticut's **legacy county** GEOIDs
(09001–09015). `07_acs_nfip_match.py` renames its tract key through
`core_geo.harmonize_ct_tracts`, so `fiar_tract_B19013_{year}.parquet` carries the
2022 **planning-region** GEOIDs (09110–09190). The two sides of the merge
therefore never met in Connecticut: the risk controls arrived as `NaN`, and the
per-specification `dropna()` in `compute_h6_gradients` then removed those tracts
from every specification that contains a risk control.

Unlike the SQ2 occurrence of the same mismatch, nothing raised.
`10_SQ2_threshold._assert_cer_denominator_agrees` caught it there and the stage
could not run; here a left merge that finds nothing simply produces `NaN`, which
is indistinguishable from "this tract has no risk data" unless something asks.

**Affected:** H6 specifications `2_risk`, `3_coverage` and `2s_risk_2023` — and
H8b, which reads the same helper by design (one D-zone SFHA rule, never a second
derivation). H6 `1_raw` and every other SQ4 block were unaffected.

### Diagnostic evidence (measured 2026-08-11, tree `cde8a01`)

| Quantity | Value |
|---|---|
| FIAR-panel tracts with no row in the unharmonised aggregate | **282** |
| …of which Connecticut planning-region | **282** (100 %) |
| …of which anywhere else | **0** |
| Their county prefixes | 09190 ×76, 09170 ×56, 09120 ×43, 09110 ×36, 09180 ×25, 09130 ×21, 09140 ×18, 09160 ×6, 09150 ×1 |
| H6 `1_raw` n | 24,852 |
| H6 `2_risk` / `3_coverage` / `2s_risk_2023` n | 24,570 = 24,852 − 282 |

The gap between the base specification and the risk-controlled ones was
therefore **exactly** the Connecticut planning-region set, and nothing else.

### Author decision

> **Use `sq2_core.aggregate_outcome_year_ct_harmonised()` in H6 risk-control
> construction.** Repair the geography mismatch; do not accept the smaller
> sample as the primary design.

### Rationale

The exclusion is a **technical key mismatch, not an intended scientific sample
criterion**. Connecticut tracts have flood-zone and pre-FIRM information; they
were dropped because two files spell the same tract differently, and a
specification ladder that silently omits one entire state cannot support the
sequential attenuation reading the H6 figure asks a reader to make.

The harmonised entry point already existed, was already used by
`10_SQ2_threshold.assemble_outcomes`, and is a **rename of the key column over a
mapping `core_geo` asserts is a bijection** on the 879 non-water Connecticut
tracts. It creates no row, drops no row, allocates nothing and reads no numeric
column, so it cannot be a route by which a quantity changes.

### What was NOT changed

No statistical choice moves: outcomes, the poverty coefficient, the control
sets, state fixed effects, county-clustered SEs, the log transformations, the
coverage control, specification order and names, the coefficient transformation
and the output schema are all untouched. `aggregate_outcome_year` itself is
**not** harmonised — the opt-in stays per-caller so that no caller's sample can
move without a decision, which is the property that made this repair auditable.

### Rejected alternative

*Restrict `1_raw` to the 24,570 tracts common to the risk-controlled
specifications.*

Rejected because it makes the ladder mechanically common-sample while
**preserving a preventable, geography-induced exclusion of Connecticut**. It
would have removed the confound from the comparison by removing the state from
the analysis, which is the wrong direction: the tracts are eligible and their
data exist.

### Verified consequence

After the repair, all four H6 specifications estimate on the **same 24,852
tracts** — spec 1 minus spec 2 and spec 2 minus spec 1 are both **empty**, as
tract sets and not merely as counts. The primary ladder is a common sample
without any `dropna` being forced over the union of the controls; it became one
because the missingness was never real. Connecticut contributes all 282
planning-region tracts to every specification, and all six risk / coverage
controls are observed for all of them in both vintages. Non-Connecticut rows are
bit-identical before and after, and Connecticut's state-level policy count and
the policy-weighted SFHA and pre-FIRM numerators are conserved exactly.

The three residual **legacy**-GEOID Connecticut tracts (`09001050300`,
`09007680100`, `09009194100`) are a separate, pre-existing matter: they are in
the FIAR panel but absent from `acs_analysis_{year}`, so they never reached any
H6 specification, including `1_raw`. This decision does not change them.

### Status

**Implementation authorised and complete; canonical SQ4 re-run DEFERRED.**

H6's risk-controlled coefficients will move when the stage is next run — that is
the intended effect, since they are currently estimated without Connecticut.
H8b's sample will move for the same reason. No canonical output was regenerated
here: the remaining SQ4 **primary-universe** decision (§1.3's 82,386 vs §1.4's
64,015) is still open, and `12_SQ4_equity.py`, `12b_SQ4_robustness.py` and
`13_figures.py` are to be re-run **once**, after it is locked.

Until that re-run, `output/tables/sq4/` still holds the pre-repair H6 and H8b
numbers, and the figures still draw them.

> **Superseded 2026-08-12 (see the D1 entry below).** The "primary-universe
> decision (82,386 vs 64,015) is still open" sentence above is no longer
> accurate. Those two counts are the two estimand-specific D1 populations —
> all eligible tracts for the extensive margin, positive-coverage tracts for the
> conditional-amount margin — and the split is **intentional and settled**, not
> an open sample-selection question. The re-run-once-together sequencing for
> `12_`, `12b_` and `13_figures.py` still stands; only the "still open"
> characterisation is withdrawn.

### Guards

`tests/test_sq2_ct_harmonisation.py` gains an H6 section. The load-bearing test
is the scientific one — *adding H6 risk controls must not remove a tract solely
because its Connecticut GEOID uses the planning-region convention* — stated
independently of how it is met, so a future re-implementation that reintroduced
the loss by another route would still fail it. Source-level checks that the
caller opts in are kept as a second line, never the only line. An anti-vacuity
test asserts the unharmonised aggregate still loses exactly the 282, so the
suite cannot quietly stop measuring anything.

`stage_inputs()` now declares both Census relationship files, non-optional, as
`10_SQ2_threshold.py` does — the H6 sample genuinely depends on them, so the
staleness guard must be able to see them. The declaration is shared with
`12b_SQ4_robustness.py`, which reads `stage_inputs()` from this module.

---

## D1 — poverty x observed NFIP coverage: two separate margins (AUTHOR DECISION, 2026-08-12)

### The decision

D1 was the open model-family decision for *tract poverty rate x tract-total
observed NFIP coverage*. It is now closed. The final D1 analysis is **two
separate margin analyses, reported side by side and never recombined**:

| | Part 1 — extensive / market presence | Part 2 — conditional positive coverage |
|---|---|---|
| population | all eligible tracts (**82,386**, 3,142 counties) | tracts with positive observed coverage (**64,015**, 2,927 counties) |
| outcome | `any_nfip` = 1 if observed NFIP policy count > 0 | `log(total observed building + contents coverage)` |
| estimator | binomial logit | OLS |
| reported estimand | average partial effect, probability points | exact semi-elasticity `100*(exp(10*beta) - 1)` |
| inference | county-clustered | county-clustered |

Covariates in both parts, poverty entering **linearly** (author locked):

    poverty_pct + log_owner_occ + flood_eal + State FE
        log_owner_occ = log1p(ACS B25003_002E owner-occupied units)
        flood_eal     = log1p(FLOOD_EALT), FLOOD_EALT = CFLD_EALT + IFLD_EALT

`B0` (poverty + `log_owner_occ` + State FE) is retained as the nested reference;
`B1` is the primary.

### No retransformation — the load-bearing part

> The final D1 analysis does not retransmit log-linear Part-2 predictions to
> dollar-scale conditional means. Part 1 and Part 2 are therefore reported as
> separate extensive- and conditional-positive-coverage margins. Duan smearing
> and the associated combined dollar-scale two-part prediction were evaluated
> during model development but explicitly rejected by the author and are not
> part of the final specification.

This is a **post-diagnostic author decision, not a preregistered choice.**

Concretely, canonical D1 does not compute: `exp(Xb) * smearing_factor`,
`exp(Xb + sigma^2/2)`, any dollar-scale fitted value or conditional mean from
the Part-2 model, `E[Y|X] = P(Y>0|X) * E[Y|Y>0,X]`, a combined dollar poverty
association, an extensive/intensive decomposition, or a bootstrap of any of
those. `tests/test_sq4_d1.py::TestNoRetransformation` enforces this against the
executable source (comments and docstrings are stripped first, so recording the
rejection in prose stays legal).

The exact semi-elasticity `100*(exp(10*beta) - 1)` is **not** a retransformation:
it is the interpretation of a log-linear coefficient and involves no prediction.
The linear approximation `100*10*beta` is carried in a separate, explicitly named
column and is never the headline.

### What is excluded from the primary, and why it stays excluded

`owner_share`, `mortgage_share`, `log_pop`, `sfha_share`, `prefirm_share` and the
observed policy count are **not** primary D1 regressors. `sfha_share`
additionally must not constrain the **sample**: requiring it dropped 583
positive-coverage tracts, and Part 2 is now built without it (63,432 -> 64,015).
Earlier control-selection and curvature diagnostics under
`output/tables/sq4/diagnostics/` are **provenance only**.

### Interpretation discipline

Part 1 measures tract-level **observed NFIP market presence** — not household
take-up, not total flood-insurance participation, and not the probability that a
household is insured; private flood insurance is unobserved. The unit is the
census tract and both parts are **associational**. Permitted phrasing: *"Among
NFIP-positive tracts, a 10-percentage-point higher poverty rate is associated
with approximately X% lower observed NFIP coverage, conditional on the included
covariates and State fixed effects."* Not permitted: *"poverty reduces
coverage"*, *"poorer households buy less insurance"*, or any combined statement
of the form *"total expected coverage falls by $X"*.

### Inference

County-clustered standard errors remain primary in both parts: they allow
arbitrary residual dependence among tracts in the same county. They are **not**
claimed to account for all geographic dependence. The project's block Moran
statistic uses **county co-membership** weights, so it is described as
*county-block residual dependence* / *within-county residual association*, never
as a tract-neighbour spatial autocorrelation test.

The completed Part-2 spatial-HAC diagnostic
(`scripts/sq4_d1_spatial_inference.py`) is retained as a **separate diagnostic**
outside the canonical path — see "Spatial-HAC" below. The point estimate is
identical across covariance estimators by construction; only estimated
uncertainty moves, and no bandwidth is preferred. Part-1 spatial HAC is **not**
implemented, and no spatial error or spatial lag model is introduced.

### Intentionally different populations — NOT an open decision

The Part-1 sample (82,386 tracts) and the Part-2 sample (64,015) differ because
the two estimands are different:

> The difference between the Part-1 and Part-2 samples is intentional and
> follows from the two distinct estimands; it is not an unresolved sample
> selection decision.

Part 1 asks whether any NFIP policy is observed, which is only answerable on the
full eligible universe — restricting it to positive-coverage tracts would delete
the outcome's entire zero class. Part 2 asks how much coverage there is, which
is undefined where none is observed. Part 1's positive class is exactly Part 2's
population, and `build_d1_samples` raises if that ever stops being true.

### Estimator implementation (2026-08-12)

**statsmodels is explicitly permitted for canonical SQ4 estimators.** The earlier
blanket prohibition in `tests/test_sq4_equity.py::TestNoCountFamilies` is
retired; what that class protects — no count-model *family selection* in the
primary stage — is unchanged and still asserted.

Part 1 is therefore fitted with **statsmodels `GLM`, `Binomial` family (canonical
logit link), `cov_type='cluster'` on county**. statsmodels applies the same
finite-sample factor `G/(G-1) * (n-1)/(n-k)` that this module's `ols` uses, so
both D1 parts share one clustering convention. The reported APE comes from
`GLMResults.get_margeff(at='overall', method='dydx')` — the mean over tracts of
`dP/d(poverty_pct)`, in probability points. `get_margeff` omits the detected
constant column, so the poverty position is shifted by `k_constant` rather than
assumed, and the length is asserted. `tests/test_sq4_d1.py` pins that definition
against the explicit delta-method formula `mean(mu(1-mu)) * beta`, which it
reproduces to ~1e-18.

The interim hand-rolled `_logit_irls` / `_cluster_cov` pair existed only to keep
the old prohibition true. Both are **removed**; a test asserts they stay removed.

### Where it lives

Primary: `src/12_SQ4_equity.py`, "SECTION D1" — `build_d1_samples`,
`compute_d1_part1`, `compute_d1_part2`, `compute_d1_section`, `print_d1_section`;
outputs `output/tables/sq4/primary/03_d1_*_2024.csv`.
Robustness: `src/12b_SQ4_robustness.py` — **R18** (Part-1 LPM, estimator form
only). Guards: `tests/test_sq4_d1.py`.

### Spatial-HAC: diagnostic, outside the canonical path

The Part-2 spatial-HAC grid (`scripts/sq4_d1_spatial_inference.py`, 25/50/100/
200/500 km) stays a **separate diagnostic / provenance analysis**. It is
deliberately **not** wired into `12b_SQ4_robustness.py`: canonical robustness
must not depend on an untracked artefact, nor on a tract-geometry stack the
canonical stages do not carry. It may be promoted to an official appendix
robustness block later, if the author chooses to formalise and track its
pipeline. Either way the point estimate is identical across covariance
estimators and **county clustering remains primary**.

The canonical residual diagnostic is the **county-block Moran's I** (county
co-membership weights) — a *within-county residual association* statistic. It is
not a tract-neighbour or geographic-contiguity Moran's I and is not evidence of
cross-county spatial dependence; the separate spatial diagnostic carries that
evidence.

### Status

**Code complete and ready for the AUTHOR-RUN. No canonical table has been
written.**

Final execution is reserved for the author's activated `(python_course)`
terminal (Python 3.12.13). Nothing was frozen under any other interpreter;
development checks were run only to confirm the refactor is numerically
equivalent, and wrote nothing.

Expected tie-outs when the author runs it — Part 1: n = 82,386 / 3,142 clusters,
+10 pp APE = -0.037833 [-0.043445, -0.032222], Brier = 0.130300. Part 2:
n = 64,015 / 2,927 clusters, beta = -0.019647, cluster SE = 0.001736,
+10 pp = -17.84%, R^2 = 0.372719. These are asserted by
`tests/test_sq4_d1.py::TestNumericalReproduction`, not hard-coded into any
estimator.

---

## D-1.4-ALIGN — Section 1.4 realigned to the D1 outcome architecture (2026-08-12)

### Problem

The author-run smoke test showed legacy Section 1.4 still fitting a **tract-total
coverage** model in parallel with canonical D1, so SQ4 reported two competing
primary poverty-coverage associations:

| | model | sample | +10 pp poverty |
|---|---|---|---|
| legacy Section 1.4 | `log1p(cov_sum_y1)` ~ poverty + owner_share + mortgage_share + flood_eal + log_pop + State FE | tracts with observed policies | **-15.4%** |
| **canonical D1 Part 2** | `log(cov_sum_y1)` ~ poverty + log_owner_occ + flood_eal + State FE | positive-coverage tracts | **-17.84%** |

Section 1.4 also reported three **tract-total dollar deductible** models, which
are not contract-term estimands: a tract total moves with how many policies a
tract has, i.e. with the extensive margin D1 Part 1 owns.

### Locked outcome architecture

    extensive / market presence  ->  D1 Part 1 logit    (all eligible tracts)
    community-level coverage     ->  D1 Part 2 log-OLS  (positive-coverage tracts)
    contract-term intensive      ->  PER-POLICY estimands:
                                       coverage per policy
                                       building deductible per policy
                                       contents deductible per contents policy
                                       combined deductible per policy

### Decision

Section 1.4 keeps only outcomes that neither D1 nor the contract-term definition
claims. Of its five legacy outcomes:

| outcome | status |
|---|---|
| `total_coverage` | **SUPERSEDED_BY_D1** — removed from the primary path |
| `building_ded`, `contents_ded`, `combined_ded` | **NOT_CONTRACT_TERM_ESTIMAND** — removed from primary equity interpretation |
| `contents_takeup` | **PRIMARY** — a per-policy composition share, neither a tract total nor superseded |

The four superseded models are still fitted but written ONLY to
`01_superseded_tract_total_models_2024.csv`, every row carrying `status` and
`superseded_by`. They are absent from the narrative, from
`01_primary_poverty_models_2024.csv`, and from the FINAL SUMMARY.

**No replacement contract-term model was invented.** The four per-policy
estimands are printed under `PENDING MODEL-SPECIFICATION REVIEW` with their
existing descriptive companion columns named; none is fitted, because none has
an author-approved specification.

### Consequences

- FINAL SUMMARY item 3 now reports **D1** (presence APE and Part-2
  semi-elasticity) and no longer quotes the legacy -15.4%.
- The pooled cross-outcome synthesis is skipped when fewer than two outcomes
  remain — averaging across one outcome would be a synthesis in name only.
- `_gradient_direction()` had no call sites left and was removed.
- **Part-1 APE reporting units.** The APE is stored on the probability (0-1)
  scale (`poverty_ape_per_pp` = -0.003783) and REPORTED in percentage points
  (`poverty_ape_pp_per_pp` = **-0.378 pp**, `poverty_ape_pp_per_10pp` =
  **-3.783 pp**), with CI columns converted the same way. The ambiguous single
  `ape_unit` label is replaced by `ape_unit_stored` / `ape_unit_reported`. The
  estimand is unchanged — this is a units/reporting fix only.

### Transitional dependency, to retire in the figure task

`13_figures.py` SECTION 12 indexes `equity_individual_2024.csv` by a hard-coded
five-metric `_EQ_ORDER` and would raise if a metric disappeared. The two compat
copies (`equity_individual_*`, `equity_combined_*`) therefore still carry the
tract-total rows, now with the `status` column so a superseded model cannot be
read as primary. **The figure panels that draw the superseded tract-total
coefficients must be updated or dropped when the figure suite is rebuilt.**

### Not changed

D1 samples, covariates, estimators, poverty functional form, State FE, county
clustering, the statsmodels implementation, the Duan/smearing rejection and the
spatial-robustness status are all untouched. `12b_SQ4_robustness.py` is
unaffected: its batteries iterate `METRICS` (all six) and its primary-CSV
consistency check intersects on shared metrics.

---

## D-H6-SPLIT — H6 organised into H6a / H6b / H6c (AUTHOR DECISION, 2026-08-13)

Documentation and status alignment only. No estimator, sample, specification or
number changed. The preregistered texts are untouched; the final thesis-facing
formulations are recorded in `docs/preregistration_sq4.md` **append A5**, which
makes no timing claim about when any estimate was read.

### SQ4 lead question — both formulations on record

| status | wording |
|---|---|
| **PREREGISTERED** (2026-07-30, D-SPEC §1) | *SQ4 (Equity). How is the post-RR2.0 premium burden distributed across the tract income gradient — and how well do we even see it? Specifically: is the burden regressive, and through which margin (H6); does tract-median measurement understate who is exposed (H7); who can adjust, and through which channel (H8); and who receives community-level premium relief (H9)?* |
| **FINAL THESIS FORMULATION** (2026-08-13) | *SQ4 — Equity: How does socioeconomic disadvantage relate to observed NFIP market presence, insurance protection, and affordability burden across U.S. census tracts under fully implemented Risk Rating 2.0, and through which measurement and adjustment channels do these inequalities arise?* |

The preregistered lead is not replaced or edited. The final formulation widens
the frame from premium burden alone to presence + protection + burden, which is
what the implemented analyses actually cover.

### Hypothesis status table

| Hypothesis | Claim | Population | Outcome | Estimator | Status |
|---|---|---|---|---|---|
| **H6a** NFIP presence | higher tract poverty ↔ lower probability of observing any NFIP policy, given housing-stock size, modeled flood risk, State FE | all eligible tracts (82,386 / 3,142 counties) | `any_nfip` (policy count > 0) | binomial logit (statsmodels GLM), county-clustered; APE in percentage points | **PRIMARY · ASSOCIATIONAL · NOT CONFIRMATORY** |
| **H6b** Insurance protection | among positive-coverage tracts, higher tract poverty ↔ lower total observed NFIP coverage, same conditioning | positive observed NFIP coverage (64,015 / 2,927 counties) | `log(building + contents coverage)` | OLS, county-clustered; exact `100·[exp(10β)−1]` | **PRIMARY · ASSOCIATIONAL · NOT CONFIRMATORY** |
| **H6c** Affordability gradient | higher FIAR in disadvantaged tracts arises primarily from the income gradient, not from higher median premiums | FIAR panel tracts | log median premium, log median household income, log FIAR | OLS ladder (raw → + risk → + coverage), county-clustered | **DESCRIPTIVE / DIRECTIONAL · ASSOCIATIONAL · NOT CONFIRMATORY** |

**None of H6a–H6c is confirmatory.** H7a remains the single confirmatory test in
SQ4 (one-sided, α = 0.05, county-block bootstrap, Holm family of size 1) — that
status is unchanged by this entry. Splitting H6 into three creates no
multiplicity family.

H6c maps to the existing H6 premium/income/FIAR block in `12_SQ4_equity.py`
(`H6_SPECS`, `compute_h6_gradients`) — the project's own terminology for it is the
**mechanism block / gradient ladder**, retained. Its `log FIAR = log premium −
log income` identity check stays a **wiring diagnostic**, not a decomposition of
a causal effect: risk and coverage controls are NOT mediators, and the analysis
identifies no mechanism.

### D1 method decisions (confirmed, unchanged)

| decision | value |
|---|---|
| poverty functional form | linear |
| housing-stock control | `log_owner_occ` = log1p(B25003_002E) |
| flood-risk control | `flood_eal` = log1p(FLOOD_EALT), FLOOD_EALT = CFLD_EALT + IFLD_EALT |
| State FE | yes |
| primary inference | county-clustered |
| statsmodels | allowed |
| Part-1 estimator / estimand | binomial logit / average partial effect |
| Part-2 estimator / estimand | log-OLS / exact multiplicative association |
| Duan · smearing · retransformation | no · no · no |
| combined P×M model | no |
| spatial-HAC | separate diagnostic; possible later appendix robustness |

### Sample definitions — CLOSED

Part 1: all eligible tracts. Part 2: positive observed NFIP coverage tracts.

> The difference between the Part-1 and Part-2 samples is intentional and
> follows from the two distinct estimands; it is not an unresolved sample
> selection decision.

### APE reporting units

Thesis-facing reporting is in **percentage points**: +1 pp poverty ≈ **−0.378
percentage points**, +10 pp poverty ≈ **−3.783 percentage points**
(95% CI ≈ [−4.344, −3.222] pp). The probability-scale value (−0.03783 for a
+10 pp shift) is retained as internal storage only — `ape_unit_stored` vs
`ape_unit_reported` — and is never quoted as "percentage points".

### Section 1.4 status — nothing there is a final primary result

| outcome | status |
|---|---|
| `contents_takeup` (contents-coverage share) | **PENDING MODEL-SPECIFICATION REVIEW** |
| `total_coverage` | SUPERSEDED_BY_D1 (D1 Part 2) |
| `building_ded`, `contents_ded`, `combined_ded` | NOT_CONTRACT_TERM_ESTIMAND |
| coverage / building ded / contents ded / combined ded **per policy** | **PENDING MODEL-SPECIFICATION REVIEW** — not fitted |

`contents_takeup` was the sole survivor of the 2026-08-12 Section 1.4 realignment
and was briefly labelled PRIMARY. It is **not** a final primary result: the model
family for a bounded share (OLS on a percentage-point share vs fractional logit
vs beta regression vs something else) has not been author-approved. It is
therefore retained as a **diagnostic** — still fitted, still written, printed
under a PENDING heading, and removed from the FINAL SUMMARY's primary claims. No
estimator was selected for it in this entry.

The four **per-policy** contract-term estimands are named and left unfitted: no
transformation, no denominator change, no hypothesis. They are the next
analytical block.

Superseded tract-total models remain as labelled provenance in
`01_superseded_tract_total_models_2024.csv` and in the transitional
`equity_individual_*` figure copy; nothing was deleted.

### Methods-ready text

**H6a.** For all eligible census tracts we estimate a binomial logit for whether
any NFIP policy is observed in the tract, on the tract poverty rate entering
linearly, the log of owner-occupied housing units, log flood expected annual
loss, and State fixed effects, with standard errors clustered by county. The
reported quantity is the average partial effect of poverty, in percentage points
of the probability of observed presence. The outcome measures observed NFIP
market presence at tract level, not household take-up; estimates are
associational.

**H6b.** Among tracts with positive observed NFIP coverage we regress the log of
total observed building plus contents coverage on the same covariates, with
county-clustered standard errors. The poverty association is reported as the
exact multiplicative association 100·[exp(10β) − 1] for a 10-percentage-point
difference in the tract poverty rate. Predictions are not retransformed to
dollar-scale conditional means, and the two margins are reported separately
rather than combined. Estimates are associational.

**H6c.** On the FIAR panel we regress log median premium, log median household
income and log FIAR on the tract poverty rate and State fixed effects, in a
three-step ladder that adds modeled flood risk and then insured coverage per
policy, with county-clustered standard errors. Because FIAR is premium divided
by income, the three coefficients satisfy log FIAR = log premium − log income
exactly; that identity is reported as a wiring diagnostic. The added controls are
adjustment sets, not mediators: the analysis is descriptive and identifies no
mechanism.

### Results-ready hypothesis decision template  (TEMPLATE — no results here)

Support is not decided by significance alone: direction, magnitude and interval
width are read together, and a null or opposite finding is reportable.

    H6a   Direction predicted:    negative (lower presence probability)
          Point estimate:         [APE per +10 pp poverty, percentage points]
          CI:                     [95% CI, percentage points]
          Hypothesis assessment:  [supported / not supported / inconclusive + reasoning]

    H6b   Direction predicted:    negative (lower conditional coverage)
          Point estimate:         [exact % per +10 pp poverty]
          CI:                     [95% CI, %]
          Hypothesis assessment:  [supported / not supported / inconclusive + reasoning]

    H6c   Directional expectation: FIAR gradient driven by income, not premiums
          Premium gradient:        [beta on log median premium]
          Income gradient:         [beta on log median household income]
          FIAR identity:           [beta_FIAR - (beta_premium - beta_income), expect ~0]
          Interpretation:          [which channel carries the gradient; ladder
                                    behaviour vs the A3 expectations; non-occurrence
                                    is itself reportable]

---

## D-H6C-APPENDIX — the former H6c leaves the primary hypothesis structure (AUTHOR DECISION, 2026-08-13)

**Append-only, as this file requires.** `D-H6-SPLIT` above is left exactly as
written: it recorded a real decision, taken earlier the same day, and editing it
would destroy the analysis trail. This entry supersedes the H6c row of that
entry's hypothesis-status table, its H6c methods-ready paragraph and its H6c
decision-template block; nothing else in it is affected.

### The decision

> The former H6c premium/income/FIAR gradient analysis is removed from the final
> primary SQ4 hypothesis structure and retained only as a supplementary appendix
> decomposition. It does not affect H6a, H6b, or any SQ4 hypothesis verdict.

### The final thesis-facing H6 block

| Hypothesis | Claim | Status |
|---|---|---|
| **H6a** NFIP market presence | Higher tract-level poverty is associated with a lower probability of observing any NFIP policy in the census tract, conditional on owner-occupied housing-stock size, modeled flood risk, and State FE. | **PRIMARY · ASSOCIATIONAL · NOT CONFIRMATORY** |
| **H6b** Insurance protection | Among census tracts with positive observed NFIP coverage, higher tract-level poverty is associated with lower total observed NFIP coverage, conditional on owner-occupied housing-stock size, modeled flood risk, and State FE. | **PRIMARY · ASSOCIATIONAL · NOT CONFIRMATORY** |

**There is no H6c.** The final H6 block has exactly two members. H7, H8 and H9
are untouched by this entry, and **H7a remains the single confirmatory test in
SQ4** (one-sided, alpha = 0.05, county-block bootstrap, Holm family of size 1).
Removing an analysis from the H6 block creates and dissolves no multiplicity
family, because none of H6a-H6c was confirmatory in the first place.

The label `H6c` is retired and is **not** reused. In particular it is not
assigned to the contract-term / per-policy block; that architecture remains a
later author decision.

### Why, stated neutrally

- the income component is closely tied to the socioeconomic regressor and is
  partly **definitional** in FIAR, because income is FIAR's denominator;
- the decomposition remains useful for transparency about the FIAR
  numerator/denominator structure;
- it is therefore **supplementary** rather than a primary equity hypothesis.

No claim is made here about *when* any estimate was read. The preregistered H6
text (`docs/preregistration_sq4.md` section 1) and the A3 reading expectations
were recorded 2026-07-31, before any estimate was read, and remain on record
unchanged; append **A6** of the preregistration records this removal and makes no
timing claim either. Nothing in this entry says or implies that H6 / H6c was
formulated after seeing results, was result-driven, or was not preregistered —
none of those statements would be true.

### Where the analysis now lives

`src/12c_SQ4_appendix_fiar_decomposition.py` -> `output/tables/sq4/appendix/`

    a01_fiar_decomposition_sample_2024.csv        sample and per-specification n
    a02_fiar_decomposition_gradients_2024.csv     poverty gradients, all outcomes
    a03_fiar_decomposition_identity_2024.csv      the identity diagnostic
    a04_fiar_decomposition_sensitivity_2024.csv   non-core rows vs the core row
    sq4_fiar_decomposition_manifest.json          provenance
    output/logs/sq4_appendix_fiar_decomposition.log

The appendix question is narrower than the retired hypothesis:

> Is the observed socioeconomic gradient in FIAR associated primarily with
> variation in its premium numerator or its income denominator?

It is a decomposition / interpretation exercise. It is **not** a causal mechanism
test, not a test of insurance take-up, not a test that poverty causes income or
that premiums cause NFIP participation, not a robustness check of H6a/H6b, not a
new hypothesis and not confirmatory. The identity

    log FIAR = log premium - log income   =>   beta_FIAR = beta_premium - beta_income

remains a **wiring diagnostic** on identical samples and designs — it shows the
three regressions ran on one sample and one join — not a decomposition of a
causal effect. The added risk and coverage covariates are adjustment sets, not
mediators; the analysis identifies no mechanism. The manifest records
`states_hypothesis_verdict: false` and `affects_primary_hypothesis: false`, and
the stage refuses to write outside its own directory.

Because the tract poverty rate and median household income are closely related
socioeconomic measures, and income is FIAR's denominator by construction, the
income-side association is primarily interpretive rather than evidence of an
independent behavioural channel.

### What moved, what was retained, what was retired

**Estimator, sample and specifications are unchanged.** 12c reaches
`12_SQ4_equity` for `prepare_analysis_universe()`, `_design()`, `ols()` and the
CT-harmonised risk controls, so no estimate moves because of the move. Every
former specification and outcome is preserved and computed; each is *labelled*
rather than silently kept or silently dropped:

| component | appendix classification |
|---|---|
| spec `1_raw` x {log median premium, log median household income, log FIAR} + the identity | **CORE DECOMPOSITION** |
| spec `2_risk` (+ `sfha_share`, `prefirm_share`, NRI `FLOOD_EALT`) | **APPENDIX SENSITIVITY** — does the premium-side association change after conditioning on modeled flood risk? |
| spec `3_coverage` (+ log coverage per policy) | **REQUIRES AUTHOR DECISION** |
| spec `2s_risk_2023` (2023 risk-control vintage) | **REQUIRES AUTHOR DECISION** |
| outcome `log_mean_premium` (mean-premium numerator) | **REQUIRES AUTHOR DECISION** |

**RETIRED — framing and scaffolding, not numbers:**

- the "mechanism block" / "gradient ladder" language and the sequential
  1 -> 2 -> 3 attenuation reading. The appendix reports one core specification
  and labelled sensitivities beside it;
- the A3 expectations as *live* expectations. They are reproduced verbatim in
  12c under an explicit HISTORICAL heading, because they were written before any
  estimate was read and deleting them would erase that fact — but no appendix
  output is read against them;
- the 16 H6 rows of the W6 family-A diagnostic battery (R17 in
  `12b_SQ4_robustness.py`). Family A is the uniform sweep over the Phase-4
  **primary** models and is now H7b + H8b + H9 (6 models, was 22);
- the 4 H6 rows of R16 (`r16_new_primary_se_comparison_2024.csv`). That table
  says "primary" in its own filename; rows for an analysis that is no longer
  primary would misstate their status. The appendix reports the county-clustered
  SE the project uses everywhere.

Neither retirement changes an estimate: no H8b, H7b, H9, H7a, D1 or Section 1.3
number depends on the removed rows. If diagnostics for the appendix
decomposition are wanted later they belong in 12c, not in 12b.

### Primary-output cleanup

`12_SQ4_equity.py` no longer computes, prints or saves the block, and no longer
writes

    output/tables/sq4/primary/03_h6_premium_income_gradients_2024.csv
    output/tables/sq4/primary/03_h6_identity_diagnostic_2024.csv

Copies written by earlier runs are still on disk and are indistinguishable from
current results by name or location, so both filenames were added to the
stale-output list that `save_primary_outputs()` already clears on every final
write — beside the superseded `03_extreme_*` and orphaned `02_threshold_*`
entries. 12 does not touch `output/tables/sq4/appendix/`, which it does not own.

### Figure consumers

Four figures read the moved artefacts: `sq4_h6_poverty_fiar_deciles`,
`sq4_h6_poverty_fiar_relationship`, `sq4_h6_premium_income_fiar_gradient`,
`sq4_h6_fiar_gradient_presentation`. `13_figures.py` gained a separate
`_sq4_appendix_read()` reader; the four now read `output/tables/sq4/appendix/`
and **never** fall back to the stale primary copies — a missing appendix file is
an explicit skip naming 12c, not a silent plot of an old artefact. Their figure
keys, on-image captions and ladder framing are deliberately unchanged and are
deferred to the figure task, together with the question of which of the four
survive as appendix figures. No number is affected either way.

### Not changed

H6a, H6b and every D1 quantity; Section 1.3; H7a's confirmatory status and every
H7/H8/H9 estimate; samples, transformations, controls, county clustering and
bootstrap settings anywhere; the contract-term / per-policy Step-0 work, which is
out of scope of this entry and keeps its own status.
