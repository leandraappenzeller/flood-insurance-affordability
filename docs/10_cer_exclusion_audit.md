# CER missing-control exclusion audit — `src/10_SQ2_threshold.py`

**Item 1.** Evidence for how the CER estimation sample goes from 40,052 baseline
tracts to 36,500 (−3,552), and what the three complete market-exit tracts are.
Reproduced by running `build_base_panel -> assemble_outcomes -> build_controls`
(the module's own functions) and inspecting the frame that `prepare_outcome_sample`
feeds to `drop_incomplete`.

## The 3,552 exclusions are ACS join misses, not suppression

Every excluded tract is missing **both** ACS-derived controls and is **absent
from the 2023 ACS tenure/poverty extract** — none is a present-but-suppressed
value.

| Missing variable | # missing (of 40,052) | Source |
|---|---|---|
| `homeownership_rate` (B25003) | 3,552 | ACS |
| `poverty_rate` (B17001) | 3,552 | ACS |
| `sfha_share` | 0 | NFIP baseline aggregate |
| `prefirm_share` | 0 | NFIP baseline aggregate |
| `CER` | 0 | — |
| `FIAR_median` | 0 | — |

Mechanism decomposition of the 3,552 tracts missing an ACS control:

| Mechanism | Count |
|---|---|
| **ACS join miss** — `fips11` absent from `acs_analysis_2023.parquet` | **3,552 (100%)** |
| present-but-suppressed value (row exists, rate NaN) | 0 |
| present-but-zero denominator (`tenure_total`/`poverty_total` = 0) | 0 |
| non-zero ACS suppression flag on a matched row | 0 |

Vintage cross-tab (`acs_vintage`): the 36,500 retained tracts **all** carry
`acs_vintage = 2023`; the 3,552 excluded tracts have **no** ACS vintage (they are
not in the file). These are tracts that exist in the FIAR panel — 07_fiar rescued
their **income** (`median_hh_income`/`FIAR_median` are present) via its
2010↔2020 crosswalk — but are absent from the 2023 ACS **tenure/poverty** universe.
This is a **tract-universe / vintage mismatch**, consistent with rescued
retired-2010 codes, **not** ACS value suppression.

## The three complete market-exit tracts (CER = 1, zero later-year policies)

| fips11 | State | baseline policies | later policies | in ACS 2023 | missing controls |
|---|---|---|---|---|---|
| `04015950600` | AZ | 11 | 0 | no | `homeownership_rate`, `poverty_rate` |
| `36071013300` | NY | 13 | 0 | no | `homeownership_rate`, `poverty_rate` |
| `48041002007` | TX | 10 | 0 | no | `homeownership_rate`, `poverty_rate` |

All three are ACS join misses (both ACS controls NaN, `tenure_total` /
`poverty_total` absent), so `drop_incomplete` removes all three. **No complete
tract-level exit survives into the CER estimation sample** — see Item 2 for the
realised-estimand consequence.

## Consequence

- The previous console note ("N tracts have a missing control value (ACS
  suppression)") was **not supported by the data** and has been replaced by the
  mechanism decomposition above (`build_controls` / `_report_control_exclusions`).
- Because the extensive-margin observations (the three full exits) are all removed
  by the ACS control filter, the estimated CER relationship is identified off
  **partial** policy-count decline only. Item 2 relabels the realised estimand.
