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
