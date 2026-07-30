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
