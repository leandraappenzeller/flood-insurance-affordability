# Preregistration — SQ4 equity

| | |
|---|---|
| Written | 2026-07-30 |
| Git commit at time of writing | `9a44eb73de42813425f1549527730ec23057d9c3` (`9a44eb7`, branch `h3-threshold-leveljump`) |
| Working tree at time of writing | clean at that commit; this file is the only addition |
| Status | **Written BEFORE any estimation code for H6–H9 exists.** `grep -c "H6\|H7\|H8\|H9" src/12_SQ4_equity.py` returns **0** at the commit above: no line of this project implements, tests or reports any of the seven hypotheses below. |
| Pre-existing SQ4 artefacts | `data/processed/equity_diagnostics_2024.parquet` and `equity_combined_diagnostics_2024.parquet`, both 2026-07-27. They predate this specification by three days and belong to the already-implemented S1.3 analysis (log-linear flood×income OLS, five-outcome poverty OLS). No hypothesis below reads them. |
| Source of the texts | `docs/decisions_sq4.md`, entry **D-SPEC** (commit `9a44eb7`). That entry is the single source; §1 and §2 here reproduce it verbatim and never reword it. |

---

## Current specification — read this first

This document is append-only: sections are never edited after the date they carry.
Corrections and decisions are therefore added at the end, and this index says what
currently holds. Where a later section supersedes an earlier one, the later one wins.

| # | Item | Currently in force | Fixed in | Superseded text |
|---|---|---|---|---|
| 1 | SQ4 lead question | as in §1 | §1 | — |
| 2 | H6 inferential character | descriptive, directional | §1 | — |
| 3 | H7a inferential character | **confirmatory**, directional | §1 | — |
| 4 | H7b inferential character | descriptive | §1 | — |
| 5 | H8a inferential character | descriptive, directional | §1 | — |
| 6 | H8b inferential character | descriptive, directional | §1 | — |
| 7 | H8c inferential character | descriptive | §1 | — |
| 8 | H9 inferential character | descriptive, directional | §1 | — |
| 9 | Confirmatory family in SQ4 | **H7a alone**; Holm family of size 1 | §4 | — |
| 10 | H7a test side and level | one-sided, α = 0.05 | §4 | — |
| 11 | H7a inference | county-cluster bootstrap | §4 | — |
| 12 | H7a household weights | B19001 household totals, independent of B25091 | §4 | — |
| 13 | H7a premium basis | `median_premium` on **both** sides (G1) | §4 | — |
| 14 | τ* sensitivity rows | 0.62 % and 1.48 % | §4 | — |
| 15 | H7b bin edges | 0–10 / 10–25 / 25–50 / > 50 percent | §5 | — |
| 16 | H7b bin reference quantity | income space: 100·(median_hh_income − Y\*)/Y\*, among median-unburdened tracts | **A1** | §5 "OPEN — one author sentence needed" |
| 17 | H8a protocol status | tercile splits known; decomposition shares not | §6 | — |
| 18 | H8a intensive-cushion question | exploratory, outcome reported either way | §6 | — |
| 19 | Reading rule | no final estimate read before this file is committed | §3 | — |
| 20 | H6 premium measure | `median_premium` primary, `mean_premium` sensitivity | §2 | — |
| 21 | H8b CDI direction | **not** preregistered | §2 | — |
| 22 | H9 tract measures | two, reported separately | §2 | — |
| 23 | H9 discount-depth metric | policy-weighted mean `crsClassCode` among participants (class ≤ 9); lower = deeper | **A2** | §7 "not yet fixed … depth measure is blocked" |
| 24 | H6 mechanism reading expectations | recorded before any estimate; expectations, not verdicts | **A3** | — |
| 25 | H8b interaction reading expectation | recorded before any estimate; expectation, not a verdict | **A4** | — |

**Nothing is open.** Item 16 was decided on 2026-07-31 in **A1**, and the depth
metric §7 left unfixed was decided the same day in **A2**; both entries are
appended below and supersede the earlier wording, which is left as written.
Neither decision touches H7a, the only confirmatory test.

## Purpose

SQ4 asks how the post-RR2.0 premium burden is distributed across the tract income
gradient, and how well a tract-median measure sees that distribution. One of its
seven hypotheses — H7a — is confirmatory. This file fixes the hypothesis texts,
their inferential character, the binding analysis choices and the H7a test in
advance of the estimation code, so that no specification choice can be selected on
the basis of the result it produces.

The hypothesis texts in §1 and the register in §2 are reproduced verbatim from
`docs/decisions_sq4.md` entry D-SPEC. Where this file adds anything — the H7a test
declaration, the H7b bin edges, the H8a protocol sentence, the reading rule — it is
marked as such and is itself preregistered.

**No result appears in this document.** Not one premium, income, burden share,
gradient, decomposition or verdict.

---

## 1. The seven hypotheses, with their inferential labels

The label is part of each text and is not assigned separately here.

### The SQ4 lead

> SQ4 (Equity). How is the post-RR2.0 premium burden distributed across the
> tract income gradient — and how well do we even see it? Specifically: is the
> burden regressive, and through which margin (H6); does tract-median
> measurement understate who is exposed (H7); who can adjust, and through which
> channel (H8); and who receives community-level premium relief (H9)?

### H6 — descriptive, directional

> H6 (descriptive, directional). Median premiums do not rise with tract-level
> economic disadvantage; FIAR rises because incomes fall. The flat premium
> gradient is expected to mask two offsetting channels — disadvantaged tracts
> carry more flood risk (raising their premiums), while better-off tracts insure
> higher building values (raising theirs) — which are separated by conditioning
> on risk and coverage.

### H7a — CONFIRMATORY, directional

> H7a (confirmatory, directional). Tract-median-based classification
> systematically understates burden exposure: the share of households whose
> premium would exceed τ* of their own income (HBS) is larger than the share
> implied by classifying whole tracts on their median (1{FIAR_median > τ*}).
> Burdened households in median-unburdened tracts outnumber unburdened
> households in median-burdened tracts.

### H7b — descriptive

> H7b (descriptive). The median classification overlooks burdened households
> mainly in mixed-income tracts near τ*. We measure how large this overlooked
> share is and how it varies with within-tract income dispersion. (Comparisons
> hold the distance of the tract's FIAR_median to τ* fixed, because distance and
> dispersion both drive the overlooked share: at a given dispersion, the further
> the median lies above the burden cutoff, the less of the income distribution
> can lie below it. Far from τ*, large overlooked shares would require extreme
> income mixing; near τ*, ordinary dispersion suffices.)

### H8a — descriptive, directional

> H8a (descriptive, directional). In low-income tracts, coverage decline means
> losing protection entirely; in high-income tracts, it means trimming it. The
> extensive margin's share of the decline falls with tract income — so the same
> aggregate dollar decline leaves more households fully unprotected where
> incomes are low.

### H8b — descriptive, directional

> H8b (descriptive, directional). Policy exit is concentrated in tracts with a
> high share of owner-occupied units held free and clear (B25091), where the
> mandatory purchase requirement does not bind (CER +). Where it binds,
> adjustment shifts to the only unconstrained margin, the deductible (DII −);
> the coverage margin (CDI) has no preregistered direction, since binding
> constrains thinning to the loan balance while free-and-clear owners exit
> instead. Deductible changes are reported as a separate channel outside the
> coverage-dollar decomposition.

### H8c — descriptive

> H8c (descriptive). Adjustment channels differ by choice set: where the
> mandatory purchase requirement can bind (SFHA), coverage decline runs through
> deductible increases rather than exit; where insurance is voluntary (non-SFHA)
> or ownership is free and clear, it runs through exit. Constrained tracts
> absorb the burden by retaining more risk at unchanged premiums.

### H9 — descriptive, directional

> H9 (descriptive, directional). Tracts with greater economic disadvantage are
> located in communities with weaker CRS classifications, so that the
> community-level premium discount accrues disproportionately to better-off
> communities.

---

## 2. Decision register — binding analysis choices

Reproduced verbatim from `decisions_sq4.md` D-SPEC. These are binding: a choice
changed after an estimate has been seen is post-hoc and is labelled as such
wherever it is reported.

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

"per D-M1" refers to `decisions_sq4.md` entry D-M1: `crsClassCode` NULL means the
community does not participate in the CRS; class 10 means participating without a
discount; both form the no-discount group.

---

## 3. Reading rule

Fixed in advance:

1. **No final estimate for any of H6–H9 is read before this file is committed.**
   The commit that adds this file is the boundary; anything read afterwards is
   read against the specification above, not alongside it.
2. **Smoke runs are wiring checks only.** A smoke run proves that a pipeline
   executes end to end and writes the artefacts it declares. Its numbers are not
   estimates, are never cited, and are not read as evidence for or against any
   hypothesis.
3. Every artefact cited in the thesis is produced in the author's environment
   (Python 3.12.13, conda-forge win-64). Agent-produced runs are provisional
   (`docs/decisions_sq1.md`, D9).
4. Any specification changed after an estimate has been seen is labelled
   **post-hoc** in the thesis, wherever it is reported.

---

## 4. H7a — the only confirmatory test in SQ4, declared in full

H7a is the sole confirmatory hypothesis in SQ4. Everything else among H6–H9 is
descriptive, and no descriptive result receives verdict language
("supported" / "contradicted").

| Element | Declaration |
|---|---|
| Quantity tested | HBS − (median-implied burdened share) |
| Direction | **one-sided**: HBS > median-implied share |
| Level | α = 0.05 |
| Inference | county-cluster bootstrap |
| Multiplicity | **Holm family of size 1** — H7a is the only member, so the Holm-adjusted p equals the raw one-sided p |
| Household weights | B19001 household totals. These are **independent of B25091**: the free-and-clear share enters H8b only and plays no part in the H7a weights |
| Premium basis | `median_premium` on **both** sides of the inequality (the G1 resolution: the comparison is median-consistent) |
| HBS construction | B19001 bracket mass below Y* = `median_premium`/τ* |
| Median-implied share | 1{`FIAR_median` > τ*}, aggregated on the same household weights |
| Sensitivity rows | τ* at **0.62 %** and **1.48 %** (the τ*-CI bounds), reported beside the primary τ* |
| Named sensitivity | Step E's mean-based, policy-weighted HBS — a sensitivity, **not** the primary |

**Why household weights and not policy weights.** Policy weights are endogenous
to the mechanism under study: burden suppresses policy counts, so weighting by
policies down-weights exactly the households the hypothesis is about. This is
fixed here, before the estimate, and is not revisited in the light of either
weighting's result.

**Both sensitivity rows are reported whatever they show.** A τ* bound that agrees
with the primary and one that disagrees receive the same prominence; neither may
be moved to an appendix on the ground of its outcome.

---

## 5. H7b — distance-bin edges, fixed before first estimation

**Edges, fixed now:** 0–10 / 10–25 / 25–50 / > 50 percent. Four bins, closed on
the left, and no edge is chosen or moved after any overlooked share has been seen.

**#16 is OPEN, and is recorded rather than resolved.** The brief that fixed these
edges states the reference quantity as "tract `FIAR_median` … percent above Y*".
That phrase cannot be executed as written, and the two available readings do not
give the same bins:

* `FIAR_median` is a premium-to-income **ratio**; Y* = `median_premium`/τ* is an
  **income level**. A ratio cannot be a percentage above an income.
* H7b's own text measures distance as "the distance of the tract's `FIAR_median`
  to τ*" — i.e. percent above **τ***, not above Y*.
* The direction also differs: a tract is median-burdened iff `FIAR_median` > τ*,
  which is equivalent to `median_hh_income` **below** Y*. So a bin "above Y*"
  would select the unburdened side.
* The readings are monotonically related but not equal: `FIAR_median` 10 % above
  τ* corresponds to income ≈ 9.09 % below Y*, so the bin boundaries land on
  different tracts.

**Consequence.** The edges are preregistered; the reference quantity needs one
sentence from the author before H7b's distance-bin table is estimated. Until then
**H7b's distance-bin table and its regression companion are blocked.** Nothing
else in SQ4 depends on this, and H7a is unaffected. The resolution is appended as
a dated entry to this file, never written into this section.

---

## 6. H8a — protocol sentence

Recorded verbatim as the protocol statement for H8a:

> Tercile marginal splits (Step 8) were known before H8a was fixed; the
> decomposition shares were not.

**Consequence, fixed here.** H8a's directional claim concerns the decomposition
shares — the extensive margin's share of the decline, by tercile — and those were
unseen when the hypothesis was fixed. The marginal splits were not, so no claim
about them is preregistered and none is made.

**The intensive-cushion question is exploratory**, and its outcome is reported
either way. It carries no verdict language and is not converted into a
confirmatory test after the fact, whichever direction it comes out.

---

## 7. What this preregistration does not cover

Out of scope and unchanged: the FIAR formulas; the SQ1 counting unit and its
snapshot definition; the SQ2 indicator definitions (CER / CDI / DII / CTU) and the
canonical income terciles; the Hansen threshold machinery and its H3 verdict rule;
the SQ3 coastal/inland cut; the existing S1.3 analysis in `12_SQ4_equity.py` and
its 2026-07-27 artefacts; and the filters in `00`–`07`.

Not covered because it is not yet fixed: the metric for H9's "discount depth". The
population is fixed by D-M1 (participants, class ≤ 9), but the extract carries no
discount field, so whether depth is the class number itself or a class-to-discount
percentage mapping — and which mapping vintage, given that Risk Rating 2.0 changed
how CRS discounts apply — is an open author decision. H9's depth measure is
blocked until it is fixed; H9's participation measure (share with class ≤ 9) is
not.

---

# Appends — 2026-07-31

| | |
|---|---|
| Written | 2026-07-31 |
| Git commit at time of writing | `43b253284986877560264a5b7fac9226c2150ea7` (`43b2532`, branch `h3-threshold-leveljump`) |
| Working tree at time of writing | clean at that commit; this file is the only change |
| Status | **Written BEFORE any SQ4 estimate is read.** A1 and A2 decide the two items §5 and §7 left open; A3 and A4 record reading expectations in advance of the estimates they concern. §5 and §7 are left exactly as written — the index table above says what now holds. |

## A1 — H7b distance-bin reference quantity

H7b distance-bin reference quantity (decided 2026-07-31, resolves index row
16 and the §5 block): distance = 100 · (median_hh_income − Y*)/Y*, with
median_hh_income from B19013 (the FIAR_median denominator) and
Y* = median_premium/τ* as defined for H7a. Computed among median-unburdened
tracts, where it is nonnegative by construction; the preregistered edges
0–10/10–25/25–50/>50% apply to this quantity. The FIAR-space transformation
100·(τ*−FIAR_median)/τ* is monotone-equivalent but bins differently; it is
not used.

## A2 — H9 depth metric

H9 depth metric (decided 2026-07-31, resolves the §7 block on depth;
participation is unchanged): discount depth = policy-weighted mean
crsClassCode among participating policies (crsClassCode ≤ 9) per tract;
lower class = deeper discount, stated at every table. crsClassCode is the
credit used to rate the individual policy, so policy-level exceptions
(rate-cap interaction, floodplain-management violations, GFIP/provisionally
rated policies, Emergency Program communities — FEMA CRS Discount FAQ,
Sept 2024, Q3/Q6) are reflected in the field to the extent FEMA encodes them;
how exceptions are encoded (class 10 vs NULL) is not documented and is stated
as a limitation. Translation to percentages appears in text only, as nominal
upper bounds: under RR2.0 the schedule is uniform across zones at up to 5
percentage points per class (FEMA FAQ Sept 2024, Q4). The metric stays in
class units; a mapped percentage column may later be added as a named
sensitivity.

## A3 — H6 mechanism block, reading expectations

H6 mechanism block, reading expectations (recorded 2026-07-31, before any
estimate is read): expectations, not verdicts — H6 remains descriptive, and
non-occurrence is itself a reportable finding. Specification 2 (adding
sfha_share, prefirm_share, NRI FLOOD_EALT): the poverty gradient on log
premium is expected to attenuate toward zero if the raw gradient mainly
reflects risk sorting; a persistent negative coefficient indicates a
within-risk pricing gradient. Specification 3 (adding log total coverage per
policy): further attenuation toward zero is expected if the remaining
gradient reflects coverage volume rather than price.

## A4 — H8b interaction, reading expectation

H8b interaction, reading expectation (recorded 2026-07-31, before any
estimate is read): expectation, not a verdict — H8b remains descriptive and
ecological. The free_clear_share association with CER is expected to be
strongest within high-sfha_share tracts, where the mandatory-purchase
requirement separates constrained (mortgaged) from unconstrained
(free-and-clear) owners; a flat interaction is itself a reportable finding.

---

# Appends — 2026-08-13

| | |
|---|---|
| Written | 2026-08-13 |
| Git commit at time of writing | `37609a548649b40e89c9272ee0486a63ac1c2848` (`37609a5`, branch `sq-analysis`) |
| Working tree at time of writing | dirty: the SQ4 D1 implementation is staged for the author's review and is not yet committed |
| Status | A5 records the **final thesis-facing formulations** of the SQ4 D1 hypotheses and the H6 → H6c relabelling. Unlike A1–A4, this append makes **no timing claim**: it neither asserts nor implies anything about when any estimate was read. §1 and §2 above are untouched, and H7a's confirmatory status is unchanged. |

## A5 — SQ4 D1: final thesis formulations H6a / H6b / H6c

**Status: FINAL THESIS FORMULATION — author decision, 2026-08-13.**

### How these relate to §1

The H6 text in §1 above is a hypothesis about **premiums, income and FIAR**. It
is unchanged in substance and is relabelled **H6c**.

**H6a and H6b do not appear in §1.** They are the final thesis-facing
formulations of the two SQ4 **D1** margins — presence and conditional coverage
(poverty × observed NFIP coverage; the model-family decision was closed
2026-08-12, see `docs/decisions_sq4.md`). §1 fixed the hypothesis texts that
existed when it was written and is left exactly as written; this append records
the wording the thesis uses, so a reader comparing §1 with the thesis finds the
difference explained here rather than unaccounted for.

### H6a — NFIP presence  (PRIMARY, ASSOCIATIONAL, NOT CONFIRMATORY)

> Higher tract-level poverty is associated with a lower probability of observing
> any NFIP policy in the census tract, conditional on owner-occupied
> housing-stock size, modeled flood risk, and State fixed effects.

### H6b — Insurance protection  (PRIMARY, ASSOCIATIONAL, NOT CONFIRMATORY)

> Among census tracts with positive observed NFIP coverage, higher tract-level
> poverty is associated with lower total observed NFIP coverage, conditional on
> owner-occupied housing-stock size, modeled flood risk, and State fixed
> effects.

### H6c — Affordability gradient  (DESCRIPTIVE / DIRECTIONAL, NOT CONFIRMATORY)

> The higher FIAR observed in more economically disadvantaged tracts is expected
> to arise primarily from the income gradient rather than from higher median
> premiums; conditioning on modeled flood risk and insured coverage is used to
> assess whether risk and insurance value account for part of the observed
> premium gradient.

H6c is the preregistered H6, restated in thesis-facing terms. The preregistered
wording in §1 governs where the two differ; the mechanism-block reading
expectations in **A3** continue to apply unchanged, including that non-occurrence
is itself a reportable finding.

### Inferential character — unchanged where it matters

**H7a remains the single confirmatory test in SQ4, with a Holm family of size 1.**
None of H6a, H6b or H6c is confirmatory, and splitting H6 into three does not
create a multiplicity family: index row 9 above is untouched.

### Index-table effect

Row 2 of the "Current specification" table (H6 inferential character:
descriptive, directional) continues to describe **H6c**. H6a and H6b are
additions recorded by this append and carry the labels above.

---

# Append — 2026-08-13 (second append of the day)

| | |
|---|---|
| Written | 2026-08-13 |
| Git commit at time of writing | `cf2182d` (`cf2182dc`, branch `sq-analysis`) — the tip after "Align SQ4 robustness with finalized D1 architecture" |
| Working tree at time of writing | dirty: the H6c-to-appendix refactor is staged for the author's review and is not yet committed |
| Status | A6 records an AUTHOR DECISION about the **status** of an analysis. Like A5, it makes **no timing claim**: it neither asserts nor implies anything about when any estimate was read, and it does not say or imply that H6 / H6c was formulated after seeing results, was result-driven, or was not preregistered. Section 1 and section 2 above are untouched, A1-A5 are untouched, and H7a's confirmatory status is unchanged. |

## A6 — the former H6c is removed from the primary SQ4 hypothesis structure

**Status: FINAL THESIS STRUCTURE — author decision, 2026-08-13.**

### The decision

> The former H6c premium/income/FIAR gradient analysis is removed from the final
> primary SQ4 hypothesis structure and retained only as a supplementary appendix
> decomposition. It does not affect H6a, H6b, or any SQ4 hypothesis verdict.

### The final thesis-facing H6 block

**H6a — NFIP market presence  (PRIMARY, ASSOCIATIONAL, NOT CONFIRMATORY)**

> Higher tract-level poverty is associated with a lower probability of observing
> any NFIP policy in the census tract, conditional on owner-occupied
> housing-stock size, modeled flood risk, and State fixed effects.

**H6b — Insurance protection  (PRIMARY, ASSOCIATIONAL, NOT CONFIRMATORY)**

> Among census tracts with positive observed NFIP coverage, higher tract-level
> poverty is associated with lower total observed NFIP coverage, conditional on
> owner-occupied housing-stock size, modeled flood risk, and State fixed
> effects.

**There is no H6c.** The final H6 block has exactly two members. The label is
retired and is not reused — in particular it is not assigned to the contract-term
/ per-policy block, whose hypothesis architecture remains a later author
decision.

### How this relates to section 1 and to A5 — nothing is rewritten

Section 1's preregistered H6 text stands exactly as recorded on 2026-07-31, and
A3's reading expectations stand exactly as recorded on the same date, **before
any estimate was read**. A5, which relabelled that preregistered H6 as the
thesis-facing H6c, also stands as written. None of them is edited, deleted or
re-dated.

What changes is a STATUS, and only a status: an analysis that section 1
preregistered and A5 relabelled is no longer part of the **primary** hypothesis
structure the thesis reports. Preregistering an analysis is a commitment about
how it would be conducted and read, not a commitment that it must be presented as
a primary hypothesis; moving it to a supplementary appendix narrows what is
claimed from it and claims nothing new.

A reader comparing section 1 with the thesis therefore finds three entries rather
than an unexplained gap: section 1 (what was preregistered), A5 (the thesis-facing
relabelling to H6c) and A6 (its removal from the primary structure).

### Where it now lives, and what it may be read as

The analysis is retained, unchanged in estimator, sample and specifications, as a
supplementary appendix decomposition in
`src/12c_SQ4_appendix_fiar_decomposition.py`, writing only to
`output/tables/sq4/appendix/`. Its narrower question is:

> Is the observed socioeconomic gradient in FIAR associated primarily with
> variation in its premium numerator or its income denominator?

That is a decomposition / interpretation exercise. It is not a causal mechanism
test, not a test of insurance take-up, not a test that poverty causes income or
that premiums cause NFIP participation, not a robustness check of H6a/H6b, not a
new hypothesis and not confirmatory. The A3 expectations continue to be recorded
as historical context in that file, verbatim, but no appendix output is read
against them: the appendix states no expectation and no verdict.

Because FIAR is premium divided by income, the three coefficients satisfy
`beta_FIAR = beta_premium - beta_income` exactly on identical samples and
designs. That identity is reported as a **wiring diagnostic** — evidence that the
regressions ran on one sample and one join — and not as a decomposition of a
causal effect. Because the tract poverty rate and median household income are
closely related socioeconomic measures, and income is FIAR's denominator by
construction, the income-side association is primarily interpretive.

### Reason, stated neutrally

- the income component is closely tied to the socioeconomic regressor and is
  partly definitional in FIAR, because income is the denominator;
- the decomposition remains useful for transparency about the FIAR
  numerator/denominator structure;
- it is therefore supplementary rather than a primary equity hypothesis.

### Inferential character — unchanged where it matters

**H7a remains the single confirmatory test in SQ4, with a Holm family of size 1.**
Neither H6a nor H6b is confirmatory, and removing an analysis from the H6 block
neither creates nor dissolves a multiplicity family: index row 9 above is
untouched, as are H7, H8 and H9.

### Index-table effect

Row 2 of the "Current specification" table (H6 inferential character:
descriptive, directional) described the preregistered H6 and, after A5, H6c.
After this append it describes an analysis that is **appendix / supplementary**
rather than a primary SQ4 hypothesis. H6a and H6b, recorded by A5, are unchanged
and remain the primary H6 block.

---

# Append — 2026-08-13 (third append of the day)

| | |
|---|---|
| Written | 2026-08-13 |
| Git commit at time of writing | `f48a29a` ("Refactor SQ4 H6 decomposition to appendix"), branch `sq-analysis` |
| Working tree at time of writing | dirty: the coverage-per-policy implementation is staged for the author's review and is not yet committed |
| Status | A7 records an analysis that is **NOT preregistered** and says so plainly. It is an additional associational outcome approved on 2026-08-13, after the D1 architecture closed. It makes no timing claim about any other analysis, section 1 and section 2 above are untouched, A1-A6 are untouched, the H6 block is unchanged at H6a + H6b, H7/H8/H9 are not renumbered, and H7a's confirmatory status is unchanged. |

## A7 — coverage per policy: an additional, NOT preregistered, associational equity outcome

**Status: APPROVED ADDITIONAL OUTCOME — author decision, 2026-08-13. NOT
PREREGISTERED. NOT CONFIRMATORY. NO HYPOTHESIS NUMBER.**

### Why this append exists

The preregistration exists so a reader can tell what was fixed in advance from
what was not. This outcome was **not** fixed in advance: it was specified,
diagnosed and approved on 2026-08-13, after Section D1 was closed. Recording it
here — under its own append, labelled as not preregistered — is how that
distinction survives into the thesis. It is not being smuggled into section 1,
and no claim is made that it was foreseen.

### The outcome and what is claimed about it

> Among census tracts with an observed NFIP policy, the association between the
> tract poverty rate and the **average observed NFIP coverage carried per
> policy**, conditional on owner-occupied housing-stock size, modeled flood
> expected annual loss and State fixed effects.

    coverage_per_policy = total observed building + contents coverage
                          / observed NFIP policies in the tract

It is an **intensive-margin** quantity that neither D1 margin measures: D1 Part 1
asks whether a tract has an NFIP market at all, D1 Part 2 asks how much coverage
the tract holds in total, and a total moves with how many policies a tract has.
This asks what a **typical policy** carries.

**The claim is associational.** No causal effect, impact or mechanism is
asserted. The approved reporting sentence is:

> *A 10-percentage-point higher tract poverty rate is associated with
> approximately $X lower average observed NFIP coverage per policy, conditional
> on owner-occupied housing-stock size, modeled flood expected annual loss and
> State fixed effects.*

### Where it sits in the hypothesis structure — nowhere

**It carries no hypothesis number.** It is **not H6c**: that label is retired
(append A6; `docs/decisions_sq4.md`, D-H6C-APPENDIX) and is not reused. The
thesis-facing H6 block remains exactly:

- **H6a** — NFIP market presence
- **H6b** — total observed NFIP coverage

**H7, H8 and H9 are not renumbered.** **H7a remains the single confirmatory test
in SQ4, with a Holm family of size 1** — an additional associational outcome
neither joins that family nor creates a second one.

### Specification, fixed by the author on 2026-08-13

Raw-dollar OLS; linear poverty term; D1's B1 controls (`log_owner_occ`,
`flood_eal`) plus State fixed effects; county-clustered standard errors; all
NFIP-positive eligible tracts; no minimum-policy floor; tracts at the $350,000
combined statutory maximum retained in the primary. Full rationale, including
why the poverty term is linear and why no numeric functional-form cutoff was
used, is in `docs/decisions_sq4.md`, entry **D-CPP**.

### Limitations recorded with the result

About 19% of tracts sit exactly at the $350,000 combined statutory maximum; the
ceiling compresses the upper outcome distribution and occurs somewhat more often
in lower-poverty and higher-income tracts; the linear model can predict slightly
above the maximum for a very small share of tracts; cap membership is also
strongly associated with very small policy books, so it is not simply a
socioeconomic phenomenon. A targeted cap-exclusion robustness is reported and
preserves the substantive conclusion. Heteroskedasticity is present and is
handled by county-clustered inference.

### Effect on section 1, section 2 and the index table

**None.** No preregistered hypothesis text is edited, added to or reinterpreted.
The index table's rows continue to describe the hypotheses they always described.
This append adds an outcome beside them and records, in the same breath, that it
was not part of the preregistered plan.

---

# Append — 2026-08-13 (fourth append of the day)

| | |
|---|---|
| Written | 2026-08-13 |
| Git commit at time of writing | `f48a29a` ("Refactor SQ4 H6 decomposition to appendix"), branch `sq-analysis` |
| Working tree at time of writing | dirty: the contents coverage share implementation is staged for the author's review and is not yet committed |
| Status | A8 records an analysis that is **NOT preregistered** and says so plainly. It closes the contents specification review that append A5 / entry D-H6-SPLIT left open, and it does so with a model chosen on 2026-08-13. It makes no timing claim about any other analysis; section 1 and section 2 above are untouched, A1-A7 are untouched, the H6 block is unchanged at H6a + H6b, H7/H8/H9 are not renumbered, and H7a's confirmatory status is unchanged. |

## A8 — contents coverage share: an additional, NOT preregistered, associational equity outcome

**Status: APPROVED ADDITIONAL OUTCOME — author decision, 2026-08-13. NOT
PREREGISTERED. NOT CONFIRMATORY. NO HYPOTHESIS NUMBER.**

### Why this append exists

The contents outcome was carried through the SQ4 work as a **pending
model-specification review**: the quantity was measured and reported, but no
model family for a bounded share had been approved, so nothing was presented as
a result. That review closed on 2026-08-13. This append records the closure, the
model chosen, and — plainly — that neither the model nor the outcome's role was
fixed in advance.

### The outcome and what is claimed about it

> Among census tracts with an observed NFIP policy, the association between the
> tract poverty rate and the **share of that tract's observed NFIP policies
> carrying contents coverage**, conditional on owner-occupied housing-stock
> size, modeled flood expected annual loss and State fixed effects.

    CCS = n_contents_y1 / n_policies_y1

**Thesis-facing name: Contents coverage share.**

**This is not household take-up.** Contents coverage is a **coverage component
within an observed NFIP policy**, so the population at risk is **policies, not
households**; private-market contents cover is unobserved; and what is seen is
which policies carry the component, not the decision that produced it. The
thesis does not write "the probability a household buys contents insurance",
"household take-up", "household insurance adoption", or "contents coverage is
chosen by policyholders".

**The claim is associational.** No causal effect, impact or mechanism is
asserted. The approved reporting sentence is:

> *A 10-percentage-point higher tract poverty rate is associated with
> approximately X percentage points lower contents coverage share among observed
> NFIP policies, conditional on owner-occupied housing-stock size, modeled flood
> expected annual loss and State fixed effects.*

### Where it sits in the hypothesis structure — nowhere

**No hypothesis number.** **Not H6c** — that label is retired (append A6) and is
not reused. The thesis-facing H6 block remains **H6a** (market presence) and
**H6b** (total observed coverage). **H7, H8 and H9 are not renumbered.** **H7a
remains the single confirmatory test in SQ4, with a Holm family of size 1** — an
additional associational outcome neither joins that family nor creates another.

It sits alongside coverage per policy (append A7) as an *additional equity
outcome*.

### Specification, fixed by the author on 2026-08-13

Papke-Wooldridge fractional logit; the raw share in [0,1] with exact 0 and exact
1 retained; linear poverty; D1's B1 controls plus State fixed effects;
county-clustered inference; all NFIP-positive tracts; equal-tract weighting; no
minimum-policy floor; the **average partial effect** as the headline quantity.
Raw-share OLS is the estimator-form robustness and a >= 5 observed-policy sample
the targeted small-denominator robustness, with >= 10 as a stronger sensitivity.
Full rationale is in `docs/decisions_sq4.md`, entry **D-CCS**.

### A measurement fact recorded here because it constrains the method

The NFIP policy counts in the SQ2 tract panel are **crosswalk-adjusted** and are
therefore **fractional for roughly one tract in six** — about 16% of the
denominator and 14% of the numerator. They are expected counts under a
geographic allocation rule, not numbers of Bernoulli trials, so **no binomial
likelihood is used anywhere for this outcome** and no count is rounded to make
one available. This is a property of the data, not a modelling preference.

### Limitations recorded with the result

About 45% of tracts sit at exactly 1 and about 3% at exactly 0, overwhelmingly
in very small books — tracts at the boundaries hold a median of one and two
policies respectively — so tract-level shares are imprecise at the low end. The
>= 5 sample robustness assesses this without redefining the primary population,
and is reported as a **different population** rather than as a correction.

### Effect on section 1, section 2 and the index table

**None.** No preregistered hypothesis text is edited, added to or reinterpreted.
This append adds an outcome beside them and records, in the same breath, that it
was not part of the preregistered plan.


---

## A9 — building deductible per policy: an additional, NOT preregistered, associational equity outcome

**Appended 2026-08-13. Append-only: no preregistered hypothesis text above this
line is edited, renumbered or reinterpreted.**

### What was added

A **supporting main-text associational equity outcome**, the *average observed
building deductible per policy with valid building-deductible information*:

    bd_per_policy = ded_b_sum_y1 / n_ded_b_y1

It carries **no hypothesis number**. There is **no H6c**, H7/H8/H9 are **not
renumbered**, and this outcome is **not confirmatory**. SQ4's only confirmatory
test remains **H7a**. The H6 block remains H6a (NFIP market presence) and H6b
(total observed NFIP coverage).

### This was not preregistered

The preregistered SQ4 plan does not contain this outcome, this estimand or this
model. It is reported as an **additional associational result**, decided after
the data were seen, and it is labelled that way in every artefact it produces:
`analysis_role` says *supporting main-text associational equity outcome (no
hypothesis number; NOT confirmatory)*, `confirmatory` is `False`, and
`hypothesis_label` says there is none.

### The approved specification

Raw-dollar OLS; linear poverty term; D1's B1 controls
(`log_owner_occ`, `flood_eal`) plus State fixed effects; county-clustered
inference; equal-tract weighting; every eligible NFIP-positive tract whose
denominator exists; **no minimum-policy floor**; no observation removed for
outcome magnitude, residual or influence. A **log-dollar OLS** on the same
sample is the named estimator-form robustness, using `log()` and not `log1p()`
because the outcome's minimum is $1,000. Full rationale is in
`docs/decisions_sq4.md`, entry **D-BD**.

### A measurement fact recorded here because it defines the estimand

`ded_b_sum_y1` sums the building deductible over **only** those policies that
carry a valid building-deductible code — about **0.12%** of policies do not. The
denominator is therefore `n_ded_b_y1`, the count of the contributing policies,
and **not** the full policy count.

Where **no** policy in a tract carries a valid code, the average is
**UNDEFINED**. Those **59 tracts** are excluded. They are **not coded $0**: a $0
building deductible is not a contract that exists, and dividing by the full
policy count would have manufactured exactly that value for them. This is a
property of the data and of what the quantity means, not a modelling preference.

### The relationship is not claimed to be monotonic

The descriptive poverty profile rises across most of the distribution
(decile 1 ≈ $1,988 to decile 9 ≈ $2,364), **plateaus in the upper deciles and
declines slightly in the highest** (≈ $2,323); the within-State profile behaves
the same way, and the tract median is pinned at exactly $2,000 across the upper
half of the distribution because deductibles are written at a small number of
standard amounts.

The linear estimate is reported as a **parsimonious summary of the broad average
gradient**, and the qualification travels with the number in the console, in the
result table and in the final summary. No segmented regression, threshold
search, spline or polynomial primary is fitted, and no monotonic claim is made.

### Limitations recorded with the result

* The raw-dollar model produces **15 negative fitted values (0.023%)**, which are
  inadmissible as contract amounts. The model fits a conditional mean; it does
  not predict individual contract deductibles.
* The **59 excluded tracts** are somewhat poorer and hold much smaller policy
  books than average, so the excluded population is not random with respect to
  poverty — though the tract-level valid-code share varies by only ~0.2
  percentage points across poverty deciles.
* The data record the **contracted amount only**. They do not identify who
  selected the deductible, whether it was freely chosen, what premium trade-off
  accompanied it, whether program or insurer rules constrained it, or any
  household motive. **No behavioural or causal claim is made.**

### Effect on section 1, section 2 and the index table

**None.** This append adds an outcome beside the preregistered hypotheses and
records, in the same breath, that it was not part of the preregistered plan.

---

## A10 — the final protection-margin architecture: NOT preregistered

**Appended 2026-08-14. Append-only: no preregistered hypothesis text above this
line is edited, renumbered or reinterpreted.**

### What was added

A consolidated **multi-margin protection architecture** over the additional SQ4
financial-protection outcomes:

| question | outcome | role |
|---|---|---|
| how much protection? | coverage per policy | core |
| what is protected? | contents coverage share + protection composition | core |
| how much risk remains? | **combined deductible (strict valid-code)** | **primary retained-risk metric** |
| what drives retained risk? | building deductible | decomposition |
| — | contents deductible | appendix descriptive only |

**None of this was preregistered.** No hypothesis number is created, there is no
H6c, H7/H8/H9 are not renumbered, none of these outcomes is confirmatory, and
SQ4's only confirmatory test remains **H7a**. Every artefact carries
`confirmatory = False` and a `hypothesis_label` that says there is none.

### The one genuinely new quantity

    combined_deductible_per_policy = ded_k_strict_sum / n_ded_k_strict

A policy is **strict-eligible** when its building deductible code is valid and,
if it carries contents coverage, its contents deductible code is valid too. A
policy with **no contents coverage** is eligible with a contents component of
zero — no contents contract exists. A policy **with** contents coverage but an
unreadable contents deductible code is **excluded from numerator and denominator
alike**: its contents deductible is unknown, and unknown is not zero.

Raw-dollar OLS on D1's B1 controls with State fixed effects, county-clustered
inference, equal-tract weighting, no minimum-policy floor. A log-dollar fit on
the same sample is the named estimator-form robustness, using `log()` and not
`log1p()`. Full rationale: `docs/decisions_sq4.md`, entry **D-PROTECTION-MARGINS**.

### A measurement fact recorded here because it defines the estimand

The upstream SQ2 aggregation records an **unknown** contents deductible as **$0**
whenever the policy carries contents coverage. That convention is preserved
upstream and is **not** used as the SQ4 equity primary. The strict rule affects
about **80 policies nationwide — roughly 33 per million** of the relevant book —
and moves the poverty coefficient by about **0.05%**. It was adopted for
**measurement validity**, not because it changes the answer.

### The relationship is not claimed to be monotonic

The combined-deductible poverty profile rises across most of the distribution,
**plateaus in the upper deciles and reverses slightly in the highest**. The
linear estimate is reported as a parsimonious summary of the average gradient,
and the qualification travels with the number in the console, the result table
and the final summary. No segmented model, threshold search, spline or quadratic
primary is fitted.

### Limitations recorded with the results

* **Contract terms, not motives.** No claim is made that poverty causes
  deductible increases, that poorer households choose higher deductibles, or
  that anyone optimises premiums through deductible choice.
* **Composition, not households.** The building-only share is a statement about
  tracts and observed policy composition. Nothing says anyone chose
  building-only coverage or dropped contents coverage.
* **CCS means "carrying contents coverage", not "carrying both".** About 0.12%
  of observed policies carry contents coverage and no building coverage. Its
  *complement* is unambiguously the building-only share.
* **Contents deductible selection.** The outcome exists only where a
  contents-covered policy exists, and that availability is itself patterned by
  poverty — which is why no coefficient is promoted for it.
* **Arithmetic, not mediation.** The combined-versus-building decomposition
  describes how the sum is constructed. It is not a mediation analysis, an
  indirect effect or a causal pathway.

### Effect on section 1, section 2 and the index table

**None.** This append records an architecture placed beside the preregistered
hypotheses, and states in the same breath that it was not part of the
preregistered plan.

---

## A11 — SQ4 equity analysis frozen (2026-08-14)

**Appended 2026-08-14. Append-only: no preregistered hypothesis text above this
line is edited, renumbered or reinterpreted.**

This append records a **freeze**, not a new analysis. No model, estimand,
sample, control set or inference rule changed at the freeze.

### Current architecture

Preregistered and unchanged: **H6a**, **H6b**, **H7**, **H8**, **H9**. H7a
remains SQ4's only confirmatory test.

Not preregistered, recorded in appends **A7**–**A10** and unchanged here:
coverage per policy; contents coverage share and its protection-composition
interpretation; the strict valid-code combined deductible as the primary
retained-risk metric; the building deductible as its decomposition; and the
contents deductible as appendix descriptive evidence only.

### What the freeze changed

* The **≥10-policy sensitivities were retired** — both the contents-composition
  one and the contents-coverage-share one. **≥5 is the single targeted
  small-denominator sensitivity.** Historical evidence that ≥10 was examined
  remains in the pre-approval diagnostics.
* The **CCS boundary decomposition** moved from the primary tree to the
  descriptive tree. **Its fitted values are unchanged**; it is supporting
  evidence about the approved CCS result and is now filed as such.
* Five stale present-tense status claims that still described contract-term
  estimands as pending were corrected. **No contract-term estimand awaits a
  model decision.**

### Confirmed unchanged at the freeze

Every approved value was re-verified against the canonical artefacts: H6a
(n = 82,386; −3.783 pp), H6b (n = 64,015; −17.84%), coverage per policy
(−$18,791), contents coverage share (−3.678 pp APE), the building-only
composition gradient (10.89% → 22.64%), the combined deductible (n = 63,955;
+$38.82), the building deductible (n = 63,956; +$86.97), and H7 / H8 / H9 /
Section 1.3. None drifted. The verification table is in
`docs/sq4_results_manifest.md`.

### Effect on section 1, section 2 and the index table

**None.**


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
