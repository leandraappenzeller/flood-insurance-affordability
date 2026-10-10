# SQ4 decision record

Companion to `decisions_sq1.md`, `decisions_sq2.md` and `decisions_sq3.md`.
Records the author decisions taken for SQ4 (the equity analysis, SQ3 since 2026-08-14; its later decisions are in `decisions_sq1.md`), and the measurements that settle
them, **as ratified**. Not generated: appended by hand; each entry carries its date and, where it records code, the commit it describes.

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

---

## D-CPP — coverage per policy: approved primary model and $350k robustnesses (AUTHOR DECISION, 2026-08-13)

**Append-only, as this file requires.** No entry above is edited. This entry
adds a THIRD tract-level equity outcome beside the two D1 margins and two
targeted robustness blocks. It changes nothing about H6a, H6b, H7, H8 or H9.

### The decision

> The coverage-per-policy model is approved as a raw-dollar OLS with a linear
> poverty term, D1's B1 controls, State fixed effects and county-clustered
> standard errors, on all NFIP-positive eligible tracts, with tracts at the
> $350,000 statutory ceiling RETAINED in the primary sample. Excluding those
> tracts is approved as a targeted robustness, and the analogous targeted
> sample robustness is approved for H6b.

### Status — and what it is NOT

| | |
|---|---|
| role | **additional associational intensive-margin equity outcome** |
| hypothesis number | **none** |
| confirmatory | **no** — H7a remains SQ4's single confirmatory test |
| H6c | **not created.** The label is retired (D-H6C-APPENDIX) and is not reused here |
| H7 / H8 / H9 | **not renumbered** |

The thesis-facing H6 block remains exactly two members:

- **H6a** — NFIP market presence (Section D1 Part 1)
- **H6b** — total observed NFIP coverage (Section D1 Part 2)

Coverage per policy is a supplementary primary SQ4 equity outcome, not a
numbered H6 hypothesis, unless the author later decides otherwise.

**This model was not preregistered.** It was specified, diagnosed and approved
on 2026-08-13, after the D1 architecture closed. Nothing in this entry claims or
implies otherwise. Its status is exactly what is written above: an approved,
associational, non-confirmatory additional outcome.

### The approved primary specification

    coverage_per_policy_i = b0 + b1*poverty_pct_i + b2*log_owner_occ_i
                            + b3*flood_eal_i + State FE + e_i

| element | value |
|---|---|
| outcome | `coverage_per_policy = cov_sum_y1 / n_policies_y1` — the audited Step-0 construction |
| scale | **raw dollars**; no log, no other transformation |
| population | all eligible tracts with an observed NFIP policy |
| minimum-policy floor | **none** |
| observation | the census tract; no weighting by policy count |
| focal variable | `poverty_pct`, **linear** |
| controls | `log_owner_occ` = log1p(owner_occupied), `flood_eal` = log1p(FLOOD_EALT), State FE — **D1's B1 set exactly** |
| excluded controls | `owner_share`, `mortgage_share`, `log_pop`, `sfha_share`, `prefirm_share`, policy count, FIAR, median income, premium, total coverage |
| inference | county-clustered SE |
| $350,000 tracts | **retained in the primary** |

The sample is D1 Part 2's frame, reached through `compute_d1_section`'s
`part2_frame` rather than rebuilt, so the three equity outcomes describe one set
of tracts by construction. The design comes from `_d1_design(df, D1_PRIMARY)`,
and `compute_coverage_per_policy` refuses to run if the non-FE design columns are
anything other than `const + D1_PRIMARY` or if any name in
`D1_EXCLUDED_FROM_PRIMARY` appears.

### Why a linear poverty term — and what did NOT decide it

Retained on the full diagnostic evidence
(`scripts/sq4_coverage_per_policy_final_diagnostic.py`):

- raw poverty-decile **means** decline monotonically;
- raw poverty-decile **medians** decline monotonically;
- **within-State** means and medians decline monotonically;
- **no kink and no slope reversal** in any view — zero sign flips across decile
  segments, raw and within-State;
- flexible specifications (quadratic; poverty-decile factor) show only smooth,
  moderate curvature, and the poverty-decile factor — which is free to bend
  anywhere — produces no turning point;
- the fitted quadratic's vertex sits at ≈41% poverty with ≈1.5% of tracts beyond
  it, i.e. **no turning point where the data are**;
- **no substantively interpretable breakpoint**: none is preregistered, none is
  theorised, and the apparent shape tracks the ceiling share across deciles;
- the cap-exclusion robustness **preserves the substantive conclusion**.

> **NO numeric functional-form cutoff was used as a scientific decision rule.**
> An earlier draft of the diagnostic compared the flexible-form departure to 15%
> of the decile spread and branched on it. That comparison has been removed from
> the decision logic: there is no established academic basis for such a cutoff,
> and the observed value sat within a rounding error of it. The departure is
> still measured and reported — in dollars and as a share of the decile spread —
> as a **description of the size of the curvature**, never as a criterion.

**No segmented regression, no breakpoint estimation and no spline** is
implemented. Graphical and flexible-form diagnostics showed mild smooth
curvature but no stable or substantively interpretable poverty threshold, so the
linear term remains the parsimonious primary specification.

**No Tobit, censored or bounded model** is fitted, here or anywhere in SQ4.

### The $350,000 statutory ceiling — limitation, recorded with the result

$350,000 is the combined statutory maximum for a single-family NFIP policy
(building + contents). A tract's average coverage per policy equals it exactly
when every policy in its book is written at the maximum: a **contractual fact
about an observed book of business**, not a measurement instrument truncating a
latent variable. Cap tracts are **not errors**.

- approximately **19%** of tracts lie exactly at $350,000 average coverage per
  policy;
- the ceiling **compresses the upper outcome distribution** and occurs somewhat
  **more often in lower-poverty / higher-income tracts**;
- the linear model can predict **slightly above the statutory maximum** for a
  very small share of tracts;
- the **targeted cap-exclusion robustness preserves the substantive
  conclusion**.

Not to be overstated: cap membership is also **strongly associated with very
small policy books** — capped tracts hold a much lower median policy count — so
it is not simply a socioeconomic phenomenon.

### Heteroskedasticity and influence

Heteroskedasticity is present; primary inference uses **county-clustered
standard errors**, which address it. Residual non-normality is **not** treated as
a model-selection criterion at this sample size. Influence diagnostics showed
**no small set of tracts driving the poverty coefficient**. **No observation is
removed**, and the estimator was not changed because a Breusch-Pagan or RESET
test rejects.

### The two approved robustness blocks

Both live in `12b_SQ4_robustness.py` as **standalone [PRIMARY ROBUSTNESS]
blocks**, deliberately outside the legacy R1-R9 metric battery, and both are
labelled **TARGETED SAMPLE ROBUSTNESS TO THE $350,000 STATUTORY COVERAGE
CEILING**. Neither is a censoring correction.

**A. Coverage per policy.** The identical model refitted after excluding only
tracts with `coverage_per_policy == 350000` (exact equality). Outcome, raw dollar
scale, poverty term, controls, State FE and county clustering all unchanged.

**B. H6b.** The **unchanged** D1 Part-2 model — log(total observed coverage) on
poverty, `log_owner_occ`, `flood_eal` and State FE, county-clustered — refitted
on the Part-2 sample minus the same exact-cap tracts.

> *Does the H6b poverty gradient persist among tracts whose average observed NFIP
> coverage per policy is below the combined statutory maximum?*

**Caveat, which must travel with the H6b number:** the exclusion is defined
using coverage **per policy**, while H6b explains tract-**total** coverage.
It is therefore a targeted **sample** robustness, **not a correction to the H6b
primary model**, and the H6b primary is unchanged.

### R-number namespace

Neither block takes an R number. R19 and R20 belong to the retired R17-R25
income-specific threshold sensitivities, whose leftovers 12b's `main()` still
deletes by glob; reusing them would be actively confusing. Descriptive filenames
are used instead, in the `r_<name>` form `r_policy_count_log1p_ols` already uses.

### Outputs

    output/tables/sq4/primary/03_coverage_per_policy_equity_2024.csv
    output/tables/sq4/primary/03_coverage_per_policy_coefficients_2024.csv
    output/tables/sq4/robustness/r_coverage_per_policy_cap_exclusion_2024.csv
    output/tables/sq4/robustness/r_h6b_cap_exclusion_2024.csv

Every row of all four carries `confirmatory = False`; the primary rows also carry
`analysis_role` and `hypothesis_label = "none (not a numbered H6 hypothesis;
there is no H6c)"`.

### Final summary

The SQ4 final summary reports the result on its **own labelled line**, outside
the numbered H6a/H6b sentences, as *"Additional intensive-margin equity result
(NOT a numbered H6 hypothesis)"*. Everything printed is recomputed; nothing is
hard-coded.

### Not changed

H6a and every D1 Part-1 quantity; the H6b primary model, outcome,
transformation, controls, sample and estimate; Section 1.3; H7a's confirmatory
status; H7, H8 and H9; the R12 NB2-vs-OLS divergence warning; the legacy R1-R9
battery and its LEGACY / SUPERSEDED / PENDING labelling; the FIAR appendix in
`12c_SQ4_appendix_fiar_decomposition.py`.

---

## D-CCS — contents coverage share: approved primary model and robustness (AUTHOR DECISION, 2026-08-13)

**Append-only.** No entry above is edited. This entry adds a FOURTH tract-level
equity outcome beside the two D1 margins and coverage per policy, closes the
contents specification review that D-H6-SPLIT left open, and changes nothing
about H6a, H6b, coverage per policy, H7, H8 or H9.

### The decision

> The contents coverage share is approved as a Papke-Wooldridge fractional
> logit with a linear poverty term, D1's B1 controls, State fixed effects and
> county-clustered standard errors, on all NFIP-positive eligible tracts, with
> exact 0 and exact 1 retained, equal-tract weighting and no minimum-policy
> floor. Raw-share OLS is the estimator-form robustness; a >= 5 observed-policy
> sample is the targeted small-denominator robustness, with >= 10 as a stronger
> sensitivity.

### Name and terminology — load-bearing

**Thesis-facing name: Contents coverage share** (abbreviation **CCS** where one
is useful). Internal column keeps the legacy name `contents_takeup`; renaming it
across the SQ2 panel and `METRICS` would be churn for no gain.

    CCS_i = n_contents_y1 / n_policies_y1

**Do NOT describe this as household take-up.** Not "the probability a household
buys contents insurance", not "household take-up", not "household insurance
adoption". Contents coverage is a **coverage component within an observed NFIP
policy**, so the population at risk is **policies, not households**, and
private-market contents cover is unobserved.

Approved wording: *"share of observed NFIP policies carrying contents coverage"*
or *"contents coverage share among observed NFIP policies"*.

Also avoid *"contents coverage is chosen by policyholders"* — behaviour is not
observed. Safer: *"contents coverage is a coverage component within an observed
NFIP policy"*.

### Status

| | |
|---|---|
| role | **additional associational intensive-margin equity outcome** |
| hypothesis number | **none** |
| H6c | **not created** — the label is retired and is not reused |
| confirmatory | **no** — H7a remains SQ4's single confirmatory test |
| H7 / H8 / H9 | **not renumbered** |
| preregistered | **no** — specified, diagnosed and approved 2026-08-13 |

Thesis-facing structure:

- **H6a** — NFIP market presence
- **H6b** — total observed NFIP coverage
- *Additional equity outcomes*: coverage per policy; **contents coverage
  share**; later deductible outcomes

### The approved primary specification

    E[CCS_i | X_i] = Lambda( b0 + b1*poverty_pct_i + b2*log_owner_occ_i
                             + b3*flood_eal_i + State FE )

| element | value |
|---|---|
| model | fractional logit, Bernoulli quasi-MLE with a logit mean |
| basis | Papke, L. E. and Wooldridge, J. M. (1996), *Journal of Applied Econometrics* 11(6), 619-632 |
| response | the raw fraction in [0,1]; **exact 0 and exact 1 retained** — no clipping, no squeezing, no epsilon |
| population | all eligible tracts with an observed NFIP policy; zero-policy tracts are UNDEFINED, never coded 0 |
| minimum-policy floor | **none** |
| weighting | **equal tract** — no policy weighting, no denominator weights |
| controls | `log_owner_occ`, `flood_eal`, State FE — **D1's B1 set exactly** |
| excluded | policy count as a covariate, `owner_share`, `mortgage_share`, `log_pop`, `sfha_share`, `prefirm_share`, FIAR, median household income, premium, total coverage, coverage per policy |
| inference | county-clustered sandwich |
| **headline quantity** | the **average partial effect (APE)** of poverty, in percentage points of the share. The raw logit coefficient is technical output and is never the substantive number |

The sample is D1 Part 2's frame, so the four equity outcomes describe one set of
tracts by construction. `compute_contents_coverage_share` refuses to run if the
non-FE design columns are anything other than `const + D1_PRIMARY` or if a
forbidden name appears.

**Estimator location.** `_frac_logit` moved from `12b_SQ4_robustness.py` to
`12_SQ4_equity.py` on this date, unchanged, because 12b imports 12 and not the
reverse. 12b now aliases it, so R6 calls the identical function and the project
holds exactly one fractional logit.

### Why a fractional logit

The response is a proportion bounded in [0,1] with enormous boundary mass —
about 45% of tracts at exactly 1 and about 3% at exactly 0. A quasi-likelihood
admits those as ordinary observations, needs only the conditional mean to be
correctly specified, and keeps every fitted value inside the unit interval. Raw
OLS agrees on the substance but places a small share of fitted values above 1.

### The denominator, and why there is no binomial likelihood

The policy counts are **crosswalk-adjusted**: a 2010-vintage tract split across
2020 boundaries has its policies allocated fractionally between successor tracts.
Measured on this tree, **15.95% of `n_policies_y1` and 14.33% of
`n_contents_y1` are non-integer**, up to 0.5 from the nearest integer. They are
expected counts under an allocation rule, **not numbers of Bernoulli trials**.

Therefore **no binomial likelihood is implemented**: not a binomial GLM
pretending the counts are trials, not a successes/trials likelihood, not
deviance-based binomial inference. **Counts are never rounded** to manufacture
one. The diagnostic's variance-weighted quasi-binomial (Candidate C) remains
**diagnostic-only** and is not promoted to primary or robustness.

### Weighting

The primary estimand is the **equal-tract** association. Policy weighting —
`n_policies`, `sqrt(n_policies)`, policy exposure — answers a **different,
policy-weighted question**, and SQ4's equity architecture is tract-focused
throughout. No denominator weights appear in the primary.

### Why no minimum-policy floor in the primary

43.4% of tracts hold fewer than 5 policies and 62.5% fewer than 10. Small
denominators do increase noise and produce many exact 0/1 outcomes — but
excluding them **changes the estimand** and disproportionately removes smaller,
somewhat poorer tracts. A >= 10 floor keeps only 37.5% of tracts. The answer to
noise in a correctly specified mean model is robust inference, not deletion, and
the county-clustered sandwich already provides it.

### Functional form

Poverty is **linear**. No quadratic, decile, spline or segmented primary, and no
threshold search. The diagnostic evidence: mean CCS declines monotonically across
poverty deciles; the within-State mean does the same; flexible forms show only
smooth, modest curvature; the top-decile median / share-at-one reversal coincides
with the very smallest denominators in the data; and no substantive breakpoint
exists. **No arbitrary numeric cutoff was used.**

### Boundary interpretation — descriptive, not a new hypothesis

Higher poverty is associated with a lower probability that CCS == 1, a higher
probability that CCS == 0, and a lower CCS among interior tracts. **The most
important reading: the negative poverty gradient is not solely produced by the
large exact 0/1 masses** — the interior tracts alone, which hold 91% of all
policies, show a strong negative gradient. This is retained as descriptive
supporting evidence in the diagnostic provenance; it creates no new hypothesis
and no new primary regression.

### The approved robustness blocks

All three live in `12b_SQ4_robustness.py` as one standalone **[PRIMARY
ROBUSTNESS]** block, deliberately outside the legacy R1-R9 metric battery and
without an R number (R19/R20 belong to the retired R17-R25 threshold
sensitivities).

1. **Raw-share OLS** — estimator-form robustness. Same sample, same controls,
   same clustering, share regressed directly. **Not an equally preferred model.**
2. **>= 5 observed policies** — *TARGETED SMALL-DENOMINATOR SAMPLE ROBUSTNESS*.
   The same fractional logit on a **different population** (larger NFIP books).
   Not cleaning, not a correction, not a preferred sample.
3. **>= 10 observed policies** — *STRONGER SMALL-DENOMINATOR SENSITIVITY*,
   reported beneath the >= 5 check and never as its equal.

### R6 and the old PENDING status

`contents_takeup` is **no longer PENDING**. The distinction now recorded
everywhere:

| | |
|---|---|
| the OUTCOME | **CURRENT ADDITIONAL ASSOCIATIONAL OUTCOME** — the approved Contents coverage share block in 12 |
| Section 1.4's OLS fit of it | **SUPERSEDED** (`SUPERSEDED_BY_CONTENTS_COVERAGE_SHARE`) — an OLS on the LEGACY control set, retained as labelled provenance and as the transitional 13_figures input |
| 12b's R6 fractional-logit row | **SUPERSEDED DIAGNOSTIC / historical candidate** (`superseded_diagnostic`) — the family was approved, but R6 fits it on the LEGACY control set, so R6 is not the approved model |

12b gained a fourth status value, `ARCH_SUPERSEDED_DIAGNOSTIC`, precisely so
"the outcome was dropped" and "this fit of it was superseded" cannot be confused.
`PENDING_SPEC_REVIEW_METRICS` is now empty; `PENDING_LABEL` still describes the
**per-policy** contract-term estimands, which genuinely remain unfitted.

### Outputs

    output/tables/sq4/primary/03_contents_coverage_share_2024.csv
    output/tables/sq4/primary/03_contents_coverage_share_coefficients_2024.csv
    output/tables/sq4/robustness/r_contents_coverage_share_ols_2024.csv
    output/tables/sq4/robustness/r_contents_coverage_share_floor5_2024.csv
    output/tables/sq4/robustness/r_contents_coverage_share_floor10_2024.csv

`03_` because the outcome shares D1 Part 2's sample and conditioning set, as
coverage per policy does; `04_` is H8's and `05_` is H9's.

### Limitation, recorded with the result

Many exact 0 and exact 1 observations occur in very small NFIP books — tracts at
the boundaries hold a median of one and two policies respectively — so
tract-level shares are imprecise at the low end. The >= 5 sample robustness
assesses that without redefining the primary population.

### Not changed

H6a and every D1 Part-1 quantity; the H6b primary; the coverage-per-policy
primary and its cap robustnesses; Section 1.3; H7a's confirmatory status; H7, H8
and H9; the R12 NB2-vs-OLS divergence warning; the legacy R1-R9 battery; the
tract-total deductible models, which stay superseded and are not reactivated;
the FIAR appendix in `12c_SQ4_appendix_fiar_decomposition.py`.


---

## D-BD — building deductible per policy: approved primary model, log robustness and tier descriptives (AUTHOR DECISION, 2026-08-13)

**Status:** implemented. Append-only entry; nothing above it is edited.

### The thesis-facing outcome

**Building deductible per policy** — more fully, *average observed building
deductible per policy with valid building-deductible information*:

    bd_per_policy = ded_b_sum_y1 / n_ded_b_y1

`ded_b_sum_y1` sums the observed building deductible over the policies carrying
a valid building-deductible code. `n_ded_b_y1` is the crosswalk-adjusted count
of exactly those contributing policies.

### The denominator, and why the argument is definitional

The primary denominator is `n_ded_b_y1`, **never** `n_policies_y1`.

The numerator covers only validly coded policies, so the denominator must cover
the same policies. Using the full policy count would:

* attenuate the affected tract averages;
* create **59 artificial observations with a deductible of exactly $0**, in
  tracts where no valid deductible was observed at all;
* change the estimand from *average among contributing policies* to a
  numerator/denominator mismatch.

**The reason is estimand validity, not coefficient bias.** The pre-approval
diagnostic measured the coefficient difference at −0.99% across all tracts and
−0.07% once the fabricated zeros are removed. That is small, and it is not the
argument. A $0 building deductible is not a contract that exists.

### Undefined tracts

Where `n_ded_b_y1 == 0` the outcome is **UNDEFINED**, not 0. Those **59 tracts**
are absent from the estimation sample. They are not imputed, not retained by an
epsilon, not coded zero and not carried by a missing-indicator control.

They are somewhat poorer (mean poverty 16.5% vs 11.9%) and hold much smaller
policy books (median 1 policy vs 6), and they are about **0.09%** of the
NFIP-positive tract sample. No separate primary sensitivity is built for them.

### Primary model

    bd_per_policy = b0 + b1*poverty_pct + b2*log_owner_occ + b3*flood_eal
                    + State FE + e

* **raw-dollar OLS**, poverty **linear**;
* D1's **B1** conditioning set exactly — `log_owner_occ = log1p(owner_occupied)`,
  `flood_eal = log1p(FLOOD_EALT)` — and nothing else;
* **county-clustered** standard errors;
* **equal-tract** weighting;
* population: eligible NFIP-positive tracts with `n_ded_b_y1 > 0` and complete
  approved covariates. **No minimum-policy floor.** No observation removed for
  outcome magnitude, residual or influence.

Sample: **n = 63,956**, 2,927 county clusters, 51 States.

Result: **+$8.697 per +1 pp poverty** (cluster SE 0.998, p 4.8e-18), i.e.
**+$87 per +10 pp** [+$67, +$107]; R² 0.0691, adj R² 0.0683.

### Why the poverty term stays linear

Not because of any numeric cutoff, and explicitly not because a departure
statistic fell below some threshold:

* the raw decile mean rises across most of the poverty distribution;
* the within-State view shows the same broad positive gradient;
* the highest-poverty reversal is modest relative to the broader movement
  between deductible tiers;
* quadratic and decile-factor fits change neither direction nor the broad
  substantive reading;
* **no substantive or theoretically motivated poverty breakpoint exists**, so a
  segmented model would add complexity without a defensible threshold estimand.

No segmented regression, threshold search, spline or polynomial primary is
fitted for this outcome, in `12_SQ4_equity.py` or in `12b_SQ4_robustness.py`.

### The relationship is NOT strictly monotonic, and the code says so

The decile mean rises from ≈$1,988 (decile 1) to ≈$2,364 (decile 9) and then
**declines to ≈$2,323 in decile 10**; the within-State profile turns down the
same way. The tract **median pins at exactly $2,000 from decile 6 onward**,
because deductibles are written at a small number of standard amounts.

The linear estimate is therefore a **parsimonious summary of the average
gradient**, never a claim of monotonicity. `_bd_shape_statement()` generates the
shape sentence from the decile profile on every run and can only print a
monotonic claim when the profile is actually monotone.

### Raw-dollar limitation, recorded rather than used to reject the model

The raw model produces **15 negative fitted values (0.023%)**, which are
inadmissible as contract amounts. Raw dollars is retained because the estimand
is a contracted dollar amount, because it is directly comparable with coverage
per policy on the same sample and conditioning set, and because the raw and log
specifications give effectively the same substantive association. The model
fits a conditional mean; it does not predict individual contract deductibles.

### Named robustness

**Log-dollar OLS** — `log(bd_per_policy)`, using **`log()` not `log1p()`**
because the outcome's minimum is $1,000. Same sample, poverty term, controls,
State FE, clustering and weighting; only the scale differs, which the code makes
true by construction by building the sample once and handing it to both fits.

    beta +0.003739 (SE 0.000383, p 3.5e-22)
    +10 pp poverty: +3.810%  [+3.033%, +4.592%]   — exact 100*(exp(10b) - 1)
    ≈ +$85 at the sample mean, against the raw model's +$87 (a gap of -1.8%)

**Sign agrees. Substantive conclusion agrees.** The log fit is the named
estimator-form robustness and is **not** an equally preferred model.

### Descriptive support

Deductible-tier shares by poverty decile — `<=1000`, `1000-1999`, `2000-2499`,
`2500-4999`, `>=5000` — plus the poverty-decile and within-State profiles.
**Descriptive only: no ordinal, multinomial or categorical model is fitted.**

The tier table carries the shape information the coefficient cannot: the
`1000-1999` share falls from 64.8% (decile 1) to 45.5% (decile 9) into the
middle and upper tiers, and at decile 10 the `2500-4999` share falls back
(27.5% → 24.2%) while `2000-2499` rises (22.4% → 24.4%) — which is what produces
the top-decile mean reversal.

The `<=1000` bin is effectively empty (the outcome's minimum is $1,000); it is
retained for continuity with the diagnostic provenance and as an explicit record
that nothing lies below.

### Role in SQ4

**Supporting main-text equity outcome.** No hypothesis number, **no H6c**, no
renumbering of H7/H8/H9, **not confirmatory**, and not equally prominent to
H6a/H6b. The H6 block remains H6a (presence) and H6b (total observed coverage);
H7a remains SQ4's only confirmatory test.

Architecture:

    H6a  NFIP market presence
    H6b  total observed NFIP coverage
    additional equity / financial-protection outcomes:
        coverage per policy
        contents coverage share
        building deductible per policy

It is the only one of the three additional outcomes that represents **retained
financial exposure**.

### Interpretation, and the limit on it

A higher deductible implies that a larger portion of an insured loss must be
borne before insurance coverage begins to pay, conditional on policy terms —
greater **retained financial exposure under the observed contract**.

The data do **not** identify who selected the deductible, whether it was freely
chosen, what premium trade-off accompanied it, whether program or insurer rules
constrained it, or any household motive. **No behavioural claim is made** — in
particular, nothing here says poorer households choose higher deductibles to
save premium.

Everything reported is **associational**.

### Missing-code selection — documented, not overbuilt

Missing building-deductible codes are **0.12% of policies**; the tract-level
valid-code share spans only **0.215 pp** across poverty deciles (99.615%–99.830%)
and is not monotone. The 59 fully excluded tracts are the patterned part, and
they are described above.

This is a **Methods/limitation note**. No missingness weight, imputation,
missingness model or dedicated robustness is built.

### Legacy tract-total building deductible

The Section 1.4 metric `building_ded` — the **tract total** — remains
`NOT_CONTRACT_TERM_ESTIMAND` in `12_SQ4_equity.py` and `ARCH_SUPERSEDED` in
`12b_SQ4_robustness.py`, for the unchanged reason that a tract total moves with
how many policies a tract has.

What changed is only the **note** beside it: the contract term now HAS a current
model, and the map `REPLACED_TRACT_TOTAL_METRICS` names it. The tract total is a
**different quantity**, not an earlier version of the per-policy one, so it is
not promoted and **its coefficient is never reused or quoted**.

The four contract-term estimands now carry per-estimand status in
`CONTRACT_TERM_ESTIMANDS`: coverage per policy and the building deductible per
policy are `AUTHOR-APPROVED AND FITTED`; the contents deductible per contents
policy and the combined deductible per policy remain `PENDING MODEL-SPECIFICATION
REVIEW`. `PENDING_CONTRACT_TERM_ESTIMANDS` is now derived from that map instead
of being maintained separately, so the console and the CSV metadata cannot say
that an outcome printed forty lines earlier is unfitted.

### Outputs

    output/tables/sq4/primary/03_building_deductible_per_policy_2024.csv
    output/tables/sq4/primary/03_building_deductible_per_policy_coefficients_2024.csv
    output/tables/sq4/primary/03_building_deductible_sample_2024.csv
    output/tables/sq4/robustness/r_building_deductible_log_2024.csv
    output/tables/sq4/descriptive/building_deductible_tiers_by_poverty_2024.csv
    output/tables/sq4/descriptive/building_deductible_poverty_profile_2024.csv
    output/tables/sq4/descriptive/building_deductible_within_state_profile_2024.csv

`03_` because the outcome shares D1 Part 2's sample and conditioning set, as the
other two additional outcomes do. `output/tables/sq4/descriptive/` is new: the
three descriptive tables are neither primary results nor robustness, and putting
them in either of the other trees would misrepresent what they are. No R number
is assigned to the log robustness — it is named descriptively, as the
cap-exclusion and contents-share robustnesses are.

### Preregistration

**Not preregistered.** Recorded in `docs/preregistration_sq4.md`, append **A9**.

### Not changed

H6a and every D1 Part-1 quantity; the H6b primary and its cap robustness; the
coverage-per-policy primary and robustness; the contents coverage share primary
and its robustnesses; Section 1.3; H7a's confirmatory status; H7, H8 and H9; the
legacy R1-R9 battery; the R12 NB2-vs-OLS divergence warning; the tract-total
deductible fits, which stay superseded; the FIAR appendix in
`12c_SQ4_appendix_fiar_decomposition.py`.


---

## D-PROTECTION-MARGINS — the final SQ4 protection-margin architecture (AUTHOR DECISION, 2026-08-14)

**Status:** implemented. Append-only entry; nothing above it is edited.

This entry consolidates the additional SQ4 financial-protection outcomes into
one architecture. It is **not** a redesign of H6a, H6b, H7, H8 or H9, none of
which is touched.

### The architecture

| question | outcome | role |
|---|---|---|
| **How much protection?** | coverage per policy | CORE protection-depth result |
| **What is protected?** | contents coverage share + protection composition | CORE protection-composition result |
| **How much risk remains?** | **combined deductible (strict valid-code)** | **PRIMARY RETAINED-RISK METRIC** |
| **What drives retained risk?** | building deductible | DECOMPOSITION |
| — | contents deductible | APPENDIX DESCRIPTIVE ONLY |

`H6a` (market presence) and `H6b` (total observed coverage) are unchanged. **No
hypothesis number is created, there is no H6c, H7/H8/H9 are not renumbered, none
of these outcomes is confirmatory, and H7a remains SQ4's only confirmatory
test.** No composite index is constructed.

---

### 1. Combined deductible — the estimand

**The SQ4 equity estimand is the STRICT VALID-CODE definition:**

> A policy is strict-eligible when its **building** deductible code is valid
> **and**, if it carries contents coverage, its **contents** deductible code is
> valid too. A policy with **no contents coverage** is eligible and contributes a
> contents component of **zero**, because no contents contract exists. A policy
> **with** contents coverage but an unreadable contents deductible code is
> **excluded from numerator and denominator alike**, because its contents
> deductible is unknown and unknown is not zero.

    combined_deductible_per_policy = ded_k_strict_sum / n_ded_k_strict

**Why not SQ2's convention.** `10_SQ2_indicators.aggregate_year` builds

    ded_k_sum = SUM(ded_b + CASE WHEN has_contents
                                 THEN COALESCE(ded_c, 0) ELSE 0 END)

so two different situations reach the same "+ 0": a policy with **no contents
contract** (where zero is correct) and a policy with a contents contract whose
deductible **cannot be read** (where the value is unknown). The equity estimand
keeps the first and refuses the second.

**The reason is MEASUREMENT / ESTIMAND VALIDITY, not material coefficient bias.**
The strict rule removes about **80 policies nationwide — roughly 33 per million**
of the relevant book, across **80 tracts**, and moves the poverty coefficient by
about **0.05%**. Adopting the correct convention is therefore essentially free.
That is why it costs nothing to be right; it is **not** why the legacy convention
would have been right.

### 2. SQ2 is protected

`10_SQ2_indicators.py`, `sq2_core.py`, the DII definitions, the SQ2 output
artefacts and the SQ2 tests are **unmodified**. SQ2 keeps the legacy convention
deliberately: its own internal comparability rests on it.

The strict quantity is built **inside the SQ4 path**, by
`sq4_contract_term_aggregate()` in `12_SQ4_equity.py` — one policy-level DuckDB
pass over `nfip_sfh_analysis.parquet`, harmonised through
`10_SQ2_indicators.crosswalk_harmonize` so the project's crosswalk allocation is
respected exactly. Its recomputed policy, contents and valid-building-code counts
are **tied out against the SQ2 panel per tract on every run**, and a mismatch
raises rather than warns.

The two are **different estimands**, documented as such. Neither overwrites the
other.

### 3. Combined deductible — model

    combined_deductible_per_policy = b0 + b1*poverty_pct + b2*log_owner_occ
                                     + b3*flood_eal + State FE + e

Raw-dollar OLS; poverty linear; D1's B1 controls exactly; county-clustered SE;
equal-tract weighting; no minimum-policy floor; no outlier deletion; no rounding
of the crosswalk-adjusted denominator; `n_policies` is never the denominator.

Sample **n = 63,955**, 2,927 county clusters, 51 States, 2,453,084
strict-eligible policies.

Result: **+$3.882 per +1 pp poverty** (cluster SE 1.108, p 4.7e-04), i.e.
**+$38.8 per +10 pp** [+$17.1, +$60.5]; R² 0.0324.

**Named robustness:** log-dollar OLS on the same sample, using `log()` and not
`log1p()` — β +0.001024, **+1.029% per +10 pp**, exact `100·(exp(10β) − 1)`.
Sign and substantive conclusion agree. It is **not** an equally preferred model.

### 4. Combined deductible — shape

The decile mean rises from ≈$3,124 to ≈$3,407 (decile 9) and then **declines to
≈$3,335 in decile 10**; the median pins near $3,000 across the upper poverty
distribution. The thesis wording is therefore:

> *Combined deductibles are generally higher in higher-poverty tracts, although
> the relationship plateaus in the upper poverty distribution and slightly
> reverses in the highest decile.*

The linear term is a **parsimonious average association**, never a monotonic
claim. `_bd_shape_statement()` generates the sentence from the profile on every
run and can only print a monotonic claim when the data are monotone. **No
segmented model, no threshold, no quadratic primary, no spline.**

### 5. Interpretation limits

Allowed: *a higher combined deductible represents greater retained financial
exposure under the observed policy contract.*

**Not** claimed anywhere: that poverty causes deductible increases, that poorer
households choose higher deductibles, or that anyone optimises premiums through
deductible choice. The data record contracted terms, not motives.

### 6. Building deductible — role changed, model unchanged

**Not one coefficient, standard error, sample rule, control, denominator or
transformation moved.** Same `ded_b_sum_y1 / n_ded_b_y1`, same n = 63,956, same
linear poverty term, same D1 B1 controls, same State FE, same county clustering,
same raw-dollar primary, same log robustness — **+$87.0 per +10 pp** as approved
on 2026-08-13.

What changed is the **analytical role**: from standalone supporting outcome to
**DECOMPOSITION of the combined retained-risk result**. `BD_ROLE_CHANGE_NOTE`
records exactly that.

**The finding it carries:** the retained-risk gradient is concentrated in the
**building** component. Building is +$335 across the poverty deciles while
combined is +$211, because the contents component *falls* by $124 as contents
coverage becomes less prevalent.

This is an **arithmetic / compositional** decomposition — the combined amount is
the building amount plus a contents component that exists only where contents
coverage does. It is **not mediation, not an indirect effect and not a causal
pathway**, and no such model is fitted.

### 7. Contents coverage — the approved model is untouched

The approved CCS primary (Papke–Wooldridge fractional logit, D1 B1 controls,
county-clustered, equal tract, no floor, exact 0 and 1 retained) is unchanged:
**−3.678 pp of share per +10 pp poverty**.

What is **promoted to CORE interpretation** is the contents-composition block
that decomposes it.

**The building-only identity, VERIFIED not assumed.** From the policy-level file:
no observed policy carries **neither** coverage, so every policy without contents
coverage necessarily carries building coverage, and `n_policies − n_contents` is
**exactly** the building-only count. The identity is re-asserted **per tract on
every run** and raises if it fails.

**The caveat that travels with it.** About 0.12% of observed policies carry
contents coverage and **no** building coverage. They sit inside CCS's numerator,
so **CCS means "share carrying contents coverage", not "share carrying both"**.
Its *complement* is unambiguous. Numerically tiny; conceptually worth stating.

**Policy composition across poverty** (policy-weighted, from counts): the share
of observed policies that are building-only rises **10.89% → 22.64%** from the
lowest to the highest poverty decile — **+11.75 pp**.

**Income terciles** (the project's existing policy-weighted national bands,
$75,313 / $106,392, reused unchanged — no new method): building-only share
**22.40% (low) / 15.87% (medium) / 11.55% (high)**.

**Two estimands, never conflated.** Equal-tract answers "what does the average
tract look like"; policy-weighted answers "what does the average observed policy
look like". Both are reported in separately named columns, and the
policy-weighted share is always built from policy **counts**, never from a mean
of tract shares.

**Supporting boundary decomposition** (labelled supporting; not hypotheses, not
confirmatory, no inference family declared): Pr(CCS = 0) **+0.83 pp**,
Pr(CCS = 1) **−2.67 pp**, and the level among strictly interior tracts
**−4.50 pp**, all per +10 pp poverty.

**Within-State support:** CCS 87.4% → 74.1% across residual-poverty deciles —
about **93%** of the national decile range survives State demeaning, so the
gradient is not a between-State artefact.

**≥5-policy sensitivity** (a **targeted sample sensitivity** describing a
**different population**, not cleaning, not a corrected sample, not a preferred
population): retains **97.6% of policies**, building-only share still
**10.72% → 22.59%**. The ≥10 view is secondary only. The boundary *states* are
small-book sensitive; the policy-weighted composition gradient is not.

**Leave-one-State-out** over the approved CCS specification: APE range
**[−3.834, −3.516]**, median −3.679, **zero sign reversals**, all 51 fits
significant. Stored as a robustness table, not printed into the main text.

### 8. Contents deductible — appendix descriptive only

Status: **AUTHOR-REVIEWED — APPENDIX DESCRIPTIVE ONLY.** Not pending: the review
is closed. Not dropped: the outcome keeps descriptive value.

    contents deductible = ded_c_sum_y1 / n_ded_c_y1

**No regression coefficient is promoted.** About **48.5%** of tracts sit at
exactly $1,000 and that share does not move across the poverty distribution, so
the tract median is effectively immovable and any mean gradient describes the
upper tail alone; a linear coefficient would report a tail movement as a shift in
the typical contract.

**Selection caveat, recorded with the result:** the outcome is undefined wherever
no contents-covered policy exists (**2,183 tracts**, absent and never coded $0),
and that absence is patterned by poverty through exactly the quantity the
approved contents coverage share measures directly.

Retained: the poverty-decile profile with availability, and the deductible-tier
table. No ordinal model.

### 9. CTU — not promoted

The static contents-composition evidence is strong; the dynamic
`share_contents_2023 − share_contents_2024` pattern is weak and non-monotone
across poverty deciles. CTU stays a **descriptive dynamic diagnostic**. No
regression, no hypothesis, not in the core block.

### 10. FIAR / premium — not promoted

The diagnostic correlations are descriptive and the FIAR join covers only part of
the sample. They are **not** in the main equity result and **no affordability
mechanism is claimed**.

### 11. Flood EAL

The approved D1 control architecture is kept for every model:
`poverty_pct + log_owner_occ + flood_eal + State FE`, county-clustered.
`FLOOD_EALT` is described as **modelled flood expected annual loss** — never as
pure flood hazard, a flood probability, or physical exposure. The nested
with/without comparisons remain **methods support only**; EAL is not removed.

### 12. Status map

| | |
|---|---|
| **CURRENT / FITTED** | coverage per policy · contents coverage share · combined deductible (strict) · building deductible |
| **CURRENT DESCRIPTIVE** | contents protection composition · contents deductible (appendix) |
| **NOT CURRENT** | legacy tract-total deductible metrics · SQ2's legacy combined convention as an SQ4 equity primary |
| **PENDING** | **none** |

`CONTRACT_TERM_ESTIMANDS` now carries three `AUTHOR-APPROVED AND FITTED` entries
and one `AUTHOR-REVIEWED — APPENDIX DESCRIPTIVE ONLY`.
`PENDING_CONTRACT_TERM_ESTIMANDS` is derived from that map and is **empty**; the
new `DESCRIPTIVE_LABEL` exists precisely so "not decided yet" and "decided, and
the decision was not to fit a coefficient" cannot collapse into each other.

The tract-total `combined_ded` and `contents_ded` rows in 12b stay
`ARCH_SUPERSEDED`, with notes naming what replaced each and stating that neither
legacy coefficient is reused or quoted.

### Outputs

    output/tables/sq4/primary/03_combined_deductible_per_policy_2024.csv
    output/tables/sq4/primary/03_combined_deductible_coefficients_2024.csv
    output/tables/sq4/primary/03_combined_deductible_strict_rule_2024.csv
    output/tables/sq4/primary/03_contents_composition_by_poverty_2024.csv
    output/tables/sq4/primary/03_contents_composition_income_terciles_2024.csv
    output/tables/sq4/primary/03_contents_composition_identity_audit_2024.csv
    output/tables/sq4/primary/03_contents_composition_boundary_2024.csv
    output/tables/sq4/primary/03_contents_composition_within_state_2024.csv
    output/tables/sq4/primary/03_multi_margin_equity_summary_2024.csv
    output/tables/sq4/primary/03_multi_margin_by_poverty_2024.csv
    output/tables/sq4/descriptive/building_deductible_decomposition_2024.csv
    output/tables/sq4/descriptive/contents_deductible_descriptive_2024.csv
    output/tables/sq4/descriptive/contents_deductible_poverty_profile_2024.csv
    output/tables/sq4/descriptive/contents_deductible_tiers_2024.csv
    output/tables/sq4/robustness/r_combined_deductible_log_2024.csv
    output/tables/sq4/robustness/r_contents_composition_floor5_2024.csv
    output/tables/sq4/robustness/r_contents_composition_floor10_2024.csv
    output/tables/sq4/robustness/r_contents_composition_leave_one_state_out_2024.csv

Descriptive filenames throughout; **no R number is invented**.
`03_multi_margin_by_poverty_2024.csv` is prepared as a **table input** for the
later multi-margin, contents-composition and deductible-decomposition figures;
`13_figures.py` is not redesigned in this task.

### Preregistration

**Not preregistered.** Recorded in `docs/preregistration_sq4.md`, append **A10**.

### Not changed

H6a and every D1 Part-1 quantity; H6b; the coverage-per-policy primary and its
cap robustness; the contents-coverage-share primary and its robustnesses; the
building-deductible model in every respect except its stated role; Section 1.3;
H7a's confirmatory status; H7, H8, H9; the legacy R1-R9 battery; the tract-total
deductible fits; the FIAR appendix in `12c_SQ4_appendix_fiar_decomposition.py`;
and the whole of SQ2.


---

## D-SQ4-FREEZE — final SQ4 equity architecture frozen (AUTHOR DECISION, 2026-08-14)

**Status:** frozen. Append-only entry; nothing above it is edited. This entry
closes the SQ4 equity analysis. It records no new model.

### What is frozen

| block | outcome | role | headline |
|---|---|---|---|
| H6a | observed NFIP market presence | confirmatory-adjacent primary, unchanged | −3.783 pp per +10 pp poverty |
| H6b | total observed NFIP coverage | primary, unchanged | −17.84% per +10 pp |
| A | coverage per policy | CORE protection-depth | −$18,791 per +10 pp |
| B | contents coverage share | CORE protection-composition | −3.678 pp APE per +10 pp |
| B | policy-weighted building-only share | CORE interpretation of B | 10.89% → 22.64% across poverty deciles |
| C | combined deductible (strict valid-code) | **PRIMARY RETAINED-RISK METRIC** | +$38.82 per +10 pp |
| D | building deductible | DECOMPOSITION of C | +$86.97 per +10 pp |
| E | contents deductible | APPENDIX DESCRIPTIVE ONLY | no coefficient promoted |
| F | CTU | diagnostic bridge only | not promoted |

H7, H8 and H9 are unchanged. H7a remains SQ4's only confirmatory test. There is
no H6c and nothing is renumbered.

### Changes made at the freeze

**1. The ≥ 10-policy sensitivities were retired.** BOTH of them: the
contents-composition floor added on 2026-08-14 and the contents-coverage-share
floor added on 2026-08-13. Each restated what its ≥ 5 twin says on a smaller
share of the book — ~94% of policies against ~98% — so each added a number
without adding a fact.

**≥ 5 is now the single targeted small-denominator sensitivity** for the
contents outcomes. `CCS_FLOORS` and `CCP_FLOORS` are both `(5,)`, and
`RETIRED_ROBUSTNESS_OUTPUTS` in `12b_SQ4_robustness.py` names the two retired
files so any canonical copy an earlier run wrote is deleted on the next run
through the project's existing stale-output mechanism.

The historical evidence remains in the pre-approval diagnostic scripts and their
`output/tables/sq4/diagnostics/` tables. It is allowed to show that ≥ 10 was
examined; what it may not do is appear as part of the final analysis.

**2. The CCS boundary decomposition moved out of the primary tree.**
Pr(CCS = 0), Pr(CCS = 1) and the level among strictly interior tracts are
supporting evidence about the approved CCS result, and leaving the file beside
the primaries invited a reader to weigh it against them. **The fitted values are
unchanged**; only the destination changed, from
`primary/03_contents_composition_boundary_2024.csv` to
`descriptive/contents_composition_boundary_2024.csv`. The stale primary copy is
removed on every write path.

**3. Stale current-architecture status claims were corrected.** Five present-
tense statements still said contract-term estimands were pending, or that the
Section-1.4 contents fit was "pending" rather than superseded:

* `12_SQ4_equity.py` module docstring (Section 1.4 under "PENDING MODEL-SPECIFICATION REVIEW");
* the `PENDING_LABEL` comment ("still describes the per-policy estimands, which genuinely remain unfitted");
* `compute_pooled_models`' docstring ("one pending diagnostic");
* `12b_SQ4_robustness.py`'s header ("contents take-up is pending");
* R10's console block ("Section 1.4 holds one PENDING MODEL-SPECIFICATION REVIEW outcome (contents take-up)").

Each was corrected to say what is true: the Section-1.4 contents fit is
SUPERSEDED by the approved fractional-logit primary, and **no contract-term
estimand awaits a model decision**. Historical entries — anything phrased "until
then", "was", "since" — were left exactly as they are.

`PENDING_LABEL` and `PENDING_CONTRACT_TERM_ESTIMANDS` are retained but now
describe nothing, so the three-way status vocabulary stays expressible and 12b's
re-export keeps working.

### The final reporting hierarchy for contents protection

1. **Policy-weighted building-only interpretation.** The share of observed NFIP
   policies carrying building coverage but no contents coverage rises from
   ≈10.9% in the lowest-poverty decile to ≈22.6% in the highest.
2. **Adjusted CCS primary.** +10 pp poverty is associated with ≈3.68 percentage
   points lower contents coverage share.
3. **Income-tercile descriptive comparison.** ≈22.4% building-only in the
   low-income tercile against ≈11.6% in the high-income tercile.
4. **Supporting:** within-State persistence, the ≥ 5 sensitivity,
   leave-one-State-out, and the boundary decomposition.

Equal-tract and policy-weighted estimands stay explicitly separate throughout.

### Terminology preserved

`1 − CCS` **is** the building-only share: the policy-level identity — no
observed policy carries neither coverage — is verified from the analysis file and
re-asserted per tract on every run. The caveat travels with it: a small number of
contents-only policies exist, so **CCS is the share carrying contents coverage,
not the share carrying both components**. This is not silently simplified.

`FLOOD_EALT` is described as **modelled flood expected annual loss** everywhere;
never as pure flood hazard, a flood probability, or physical exposure alone.
Coefficients are read as socioeconomic associations *conditional on* modelled
flood expected annual loss. The nested M0/M1 comparisons stay diagnostic /
methodological support and are not a robustness family.

### Canonical run

All three stages were run in FINAL mode in the canonical environment
(`miniforge3/envs/python_course`, Python 3.12.13):

    python src/12_SQ4_equity.py --mode final --allow-dirty --force
    python src/12b_SQ4_robustness.py --mode final --allow-dirty --force
    python src/12c_SQ4_appendix_fiar_decomposition.py --mode final --allow-dirty --force

`--allow-dirty` was necessary because the canonical outputs are themselves
version-controlled: the code and the artefacts it produces are committed
together in one commit, so the tree cannot be clean at the moment of the run.
The manifests therefore record `working_tree_dirty: true` for this run. The
outputs and the code that produced them are nonetheless in the same commit, which
is what the reproducibility claim rests on.

### Numerical freeze

Every approved value was re-verified against the canonical artefacts and none
drifted. The full table is in `docs/sq4_results_manifest.md`.

### Not changed

`10_SQ2_indicators.py`, `sq2_core.py`, every SQ2 definition and artefact, the SQ3
files, and the SQ1 files. `13_figures.py` was not redesigned.

### Commit

Freeze commit `f4b4e3f7` — *Freeze SQ4 equity protection margins*. It carries
the code, the docs, the tests and the canonical artefacts together; the hash
itself is recorded in the follow-up documentation commit, because a commit
cannot contain its own hash.


---

## Migration note — Equity renumbered SQ4 → SQ3 (2026-08-14)

The analysis recorded in this file is the thesis's **SQ3** as of 2026-08-14. It
was numbered **SQ4** throughout the decisions above, and those entries keep that
label: they were taken under it, and rewriting them would falsify the record.

What changed on 2026-08-14 was **structural only**:

| was | is |
|---|---|
| `src/12_SQ4_equity.py` | `src/11_SQ3_equity.py` |
| `src/12b_SQ4_robustness.py` | `src/11b_SQ3_robustness.py` |
| `src/12c_SQ4_appendix_fiar_decomposition.py` | `src/11c_SQ3_appendix_fiar_decomposition.py` |
| `output/tables/sq4/{primary,robustness,descriptive,appendix}/` | `output/tables/sq3/...` |
| `docs/sq4_results_manifest.md` | `docs/sq3_results_manifest.md` |

The former coastal/inland SQ3 was retired in the same change; its decision
record is `docs/decisions_sq3.md`, banner-marked as retired. The FL/AZ/IL state
comparison survives as appendix case studies (`src/14_casestudies.py`).

**No statistical change.** Every canonical Equity output was regenerated under
the new namespace and compared against the frozen artefacts at commit
`f4b4e3f7`: 95 files, 1,906 columns, **zero mismatches**, and all eighteen
explicit freeze pins exact. H6a, H6b, H7, H8 and H9 keep their numbers.

`docs/decisions_sq4.md` and `docs/preregistration_sq4.md` keep their filenames
for the same reason their contents keep the SQ4 label. `scripts/sq4_*.py` and
`output/tables/sq4/diagnostics/` likewise: they are the record of decisions taken
while the analysis was SQ4, and frozen provenance strings name them.

## 2022 targeted extension and the 2025 change window (2026-08-25)

Decided by the author, 2026-08-25, before any 2022 or 2025 equity estimate is read.

1. 2022, targeted extension (audit recommendation D, adopted): a second pass with
   YEARS = [2022, 2023] in a parallel output tree produces (i) H6a levels 2022 on the
   four prespecified margins, (ii) H6b changes 2022→2023 on the same four margins,
   (iii) NFIP presence and hotspot persistence across the three snapshots.
   Not added: H7 2022, CRS 2022, race 2022→2023, FIAR 2022 (audit §E, low value).
2. Presentation: side by side with the frozen 2023→2024 block, never a test of one
   interval against the other. The 15.55 % legacy-rated share of the 2022 book and the
   deductible-menu shift (EQ22-007/008) are stated wherever a 2022→2023 level appears;
   the poverty gradients are reported as the protected quantity (r = +0.008 between
   legacy share and tract poverty).
3. Required production changes, from 52_future_change_manifest.csv: ACS_VINTAGE[2022] =
   2022; CPI-U 2022 annual average 292.655 with retrieval date in
   data/reference/cpi_u_reference.csv; parameterise sq3_equity_core.YEAR / YEAR_BASE
   and derive BASELINE_SUFFIX; output-tree switch; pin 09_SQ1_national.PRIMARY_YEAR.
   NFIP_PATH re-pointed 2026-08-25 (done).
4. 2025 in SQ3: OPEN. Candidate is H6b 2024→2025 on the four margins (baseline-2024
   controls, no ACS 2025 required); H6a 2025 levels are excluded (no ACS match).
   Decision after the re-pull, before any 2025 estimate is read.
5. The one REQUIRES_AUTHOR_DECISION row of the audit (22 legacy-regime code values,
   55_implementation_checks.csv) is resolved as: no analytical change; composition
   reported, not modelled.

## D-J — SQ3 scope of the time passes (2026-08-25)

Decided by the author, 2026-08-25, before any 2022 or 2025 equity estimate is read,
after reading 11_SQ3_equity.py, 11b, 11c, 11d, 11e against the 2022 audit (B1–B11).

1. Part I landscape: presence and hotspot persistence over the four year-ends
   2022-12-31 … 2025-12-31, as a separate stage reading the primary and both pass
   trees; the 2025 relative-presence ratio uses the 2024 owner-occupied SFH
   denominator and is flagged as such.
2. Part II H6a levels: 2022 added (four margins); 2025 NOT added (no ACS covariates
   for 2025; a level model on 2024 covariates would be a different design).
3. Part III H6b changes: 2022→2023 added and 2024→2025 added (four margins each),
   controls at each interval's baseline year per the frozen rule
   X_base -> Delta(base -> base+1). The 2025 contemporaneous-control sensitivity
   does not exist and is not approximated. The three intervals are reported side
   by side; no test of equality across intervals is performed (shared snapshots,
   ~95 % overlapping tracts).
4. Not extended in either pass: Part IV CRS (11d), Part V race, Part VI H7, the
   11c FIAR decomposition, the 11e mandatory-purchase appendix.
5. 11b robustness for the added H6b windows: R7 (inference / fixed-effect variants
   of the change margins) and R8 (county-block Moran's I) only.
6. The 2022→2023 levels carry the regime-mix caveat (15.55 % legacy-rated policies,
   deductible-menu shift, EQ22-007/008) wherever they appear; poverty gradients are
   the protected quantity (r = +0.008).

## D-K — Universes mobile_home and rental_sfh (2026-08-25)

Recorded in docs/decisions_sq1.md: D-K — Universes mobile_home and rental_sfh (universes are an SQ1-first object; SQ3 uses them for level descriptives by poverty tercile only, per K1/K2).

## Run-context architecture (A3) and pass decisions of 2026-09-14 (2026-09-14)

1. A3, recorded retroactively (decided 2026-08-25, implemented in commit
   7213aeb, no prose entry until now): the A1/A2 design question (resolution
   layer in core_io vs import-time config override) was resolved as neither.
   Implemented: a resolution layer in core_io — run_context() driven by the
   FIA_PAIR / FIA_UNIVERSE environment variables, repo_root() split from
   run_root(), every re-rooted path routed through run_root(). Reasons:
   config.py is gitignored and personal, so the selector must not live
   there; an import-time override makes primary-pass invariance hard to
   prove statically, while the resolution layer allowed the invariance
   measurement of REPORT_passes_universes.md §8 to be pinned by tests.
2. D-H (pass-specific vs primary-restricted eligibility): deferred, not
   decided. The pass-specific implementation stands; the decision will be
   taken on pair_eligibility_delta.csv after the first pass run, before any
   pass estimate is read.
3. X-004 timing: RunContext.as_manifest_block() is wired into
   core_io.stage_manifest BEFORE the author's final runs, so the re-frozen
   manifests carry pair/universe/pass_role/years from the start. Manifest
   metadata only; no estimate, table, or figure value moves.
4. X-005, implementing D3: in a [2024, 2025] pass, q = FIAR 2024 is READ
   from the primary tree with the source file recorded in the manifest; if
   the primary file is absent, the pass fails loudly. Never rebuilt inside
   the pass tree. To be implemented after the re-freeze, before any
   [2024, 2025] run.
