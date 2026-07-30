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
