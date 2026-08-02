# CER missing-control exclusion audit — `src/10_SQ2_threshold.py`

**Item 1.** Evidence for how the CER estimation sample shrinks from the baseline
panel, and what the complete market-exit tracts are.
Reproduced by running `build_base_panel -> assemble_outcomes -> build_controls`
(the module's own functions) and inspecting the frame that `prepare_outcome_sample`
feeds to `drop_incomplete`.

**Re-derived 2026-07-29.** Every number in the previous version of this file was
measured BEFORE package A corrected the CER counting unit — a snapshot
denominator against an annual-window numerator — so the panel it described no
longer exists. The mechanism finding survived the re-derivation; the counts and
one conclusion did not. What changed:

| | before (pre-package-A) | now |
|---|---|---|
| baseline panel | 40,052 tracts | **26,309** |
| CER estimation sample | 36,500 | **24,579** |
| excluded for a missing control | 3,552 | **1,730** |
| all exclusions are ACS join misses | yes | **yes (unchanged)** |
| complete market exits in the panel | 3 | **23** |
| complete exits surviving into CER | 0 | **2** |

## The 1,730 exclusions are ACS join misses, not suppression

Every excluded tract is missing **both** ACS-derived controls and is **absent
from the 2023 ACS tenure/poverty extract** — none is a present-but-suppressed
value.

| Missing variable | # missing (of 26,309) | Source |
|---|---|---|
| `homeownership_rate` (B25003) | 1,730 | ACS |
| `poverty_rate` (B17001) | 1,730 | ACS |
| `sfha_share` | 0 | NFIP baseline aggregate |
| `prefirm_share` | 0 | NFIP baseline aggregate |
| `CER` | 0 | — |
| `FIAR_median` | 0 | — |

Mechanism decomposition of the 1,730 tracts missing an ACS control:

| Mechanism | Count |
|---|---|
| **ACS join miss** — `fips11` absent from `acs_analysis_2023.parquet` | **1,730 (100%)** |
| present-but-suppressed value (row exists, rate NaN) | 0 |
| present-but-zero denominator (`tenure_total`/`poverty_total` = 0) | 0 |

These are tracts that exist in the FIAR panel — `07_acs_nfip_match.py` rescued
their **income** (`median_hh_income`/`FIAR_median` are present) via its
2010↔2020 crosswalk — but are absent from the 2023 ACS **tenure/poverty**
universe. This is a **tract-universe / vintage mismatch**, consistent with
rescued retired-2010 codes, **not** ACS value suppression.

## The complete market-exit tracts (CER = 1, zero later-year policies)

There are **23** in the panel. Two survive the control filter into the CER
estimation sample; the other 21 are ACS join misses and are removed by
`drop_incomplete`.

| fips11 | State | baseline policies | later policies | in ACS 2023 | survives |
|---|---|---|---|---|---|
| `49027974200` | UT | 16 | 0 | yes | **yes** |
| `49035103300` | UT | 13 | 0 | yes | **yes** |
| `05143010506` | AR | 13 | 0 | no | no |
| `12011110342` | FL | 14 | 0 | no | no |
| `12031014411` | FL | 11 | 0 | no | no |
| `12081000803` | FL | 10 | 0 | no | no |
| `12083001207` | FL | 10 | 0 | no | no |
| `12085000700` | FL | 16 | 0 | no | no |
| `12086008306` | FL | 12 | 0 | no | no |
| `12099006300` | FL | 11 | 0 | no | no |
| `13075960300` | GA | 12 | 0 | no | no |
| `16013960100` | ID | 14 | 0 | no | no |
| `35001000710` | NM | 10 | 0 | no | no |
| `37053110402` | NC | 14 | 0 | no | no |
| `39095005600` | OH | 18 | 0 | no | no |
| `41025960100` | OR | 14 | 0 | no | no |
| `48091310704` | TX | 11 | 0 | no | no |
| `48091310902` | TX | 13 | 0 | no | no |
| `48215020404` | TX | 13 | 0 | no | no |
| `48215021303` | TX | 12 | 0 | no | no |
| `48215021305` | TX | 10 | 0 | no | no |
| `51095080301` | VA | 20 | 0 | no | no |
| `51810045406` | VA | 13 | 0 | no | no |

## Consequence

- The console note "N tracts have a missing control value (ACS suppression)" is
  **not supported by the data** and was replaced by the mechanism decomposition
  above (`build_controls` / `_report_control_exclusions`).
- **The pre-package-A conclusion "no complete tract-level exit survives into the
  CER estimation sample" no longer holds.** Two do. `_realised_estimand()`
  therefore reports CER as "policy-count decline including 2 complete
  tract-level exit(s) (CER=1): extensive + intensive margin", not as the
  proportional-decline-only estimand Item 2 described. The code needed no
  change: it reads the realised count at runtime rather than asserting either
  branch.
- Two exits out of 24,579 tracts is a thin extensive margin. That the estimand
  label is now technically correct does not make CER a well-identified exit
  model; how to describe that in the thesis is an author decision.
