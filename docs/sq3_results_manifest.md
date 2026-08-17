# SQ3 results manifest — frozen 2026-08-14

> Frozen and titled "SQ4 results manifest" on 2026-08-14; the equity analysis
> was renumbered SQ4 -> SQ3 in `173fcf2` with no statistical change. The freeze
> commit and every value below are unchanged.

Freeze commit: `f4b4e3f70f53`

Generated from the canonical artefacts, not typed by hand. Every figure
below is read from the CSV a reader would cite.

Companion to `docs/decisions_sq4.md` (entry **D-SQ4-FREEZE**) and
`docs/preregistration_sq4.md` (append **A11**).

## Current results

| Component | Output | Status | Estimand | n | Headline estimate | Role | Tree |
|---|---|---|---|---|---|---|---|
| H6a — observed NFIP market presence | `03_d1_part1_presence_logit_2024.csv` | CURRENT PRIMARY | Pr(any observed in-force NFIP policy) | 82,386 | -3.783 pp per +10 pp poverty (APE) | primary hypothesis | canonical |
| H6b — total observed NFIP coverage | `03_d1_part2_coverage_log_ols_2024.csv` | CURRENT PRIMARY | log(cov_sum_y1) among positive-coverage tracts | 64,015 | -17.84% per +10 pp poverty | primary hypothesis | canonical |
| Coverage per policy | `03_coverage_per_policy_equity_2024.csv` | CURRENT | `cov_sum_y1 / n_policies_y1` | 64,015 | -18,791 $ per +10 pp poverty | CORE protection-depth (no H number) | canonical |
| Contents coverage share | `03_contents_coverage_share_2024.csv` | CURRENT | `n_contents_y1 / n_policies_y1` | 64,015 | -3.68 pp of share per +10 pp (APE) | CORE protection-composition (no H number) | canonical |
| Building-only policy composition | `03_contents_composition_by_poverty_2024.csv` | CURRENT | `1 − (Σ n_contents / Σ n_policies)` by group | 64,015 | 10.89% (lowest-poverty decile) → 22.64% (highest) | CORE interpretation of the contents coverage share | canonical |
| Combined deductible per policy | `03_combined_deductible_per_policy_2024.csv` | CURRENT | `ded_k_strict_sum / n_ded_k_strict` (strict valid-code) | 63,955 | +38.82 $ per +10 pp poverty | PRIMARY RETAINED-RISK METRIC (no H number) | canonical |
| Building deductible per policy | `03_building_deductible_per_policy_2024.csv` | CURRENT | `ded_b_sum_y1 / n_ded_b_y1` | 63,956 | +86.97 $ per +10 pp poverty | DECOMPOSITION of the combined result | canonical |
| Contents deductible | `descriptive/contents_deductible_descriptive_2024.csv` | AUTHOR-REVIEWED — APPENDIX DESCRIPTIVE ONLY | `ded_c_sum_y1 / n_ded_c_y1` | 61,830 | no coefficient promoted (mean $1,410, median $1,052, 48.5% at exactly $1,000) | appendix descriptive | descriptive |
| H7a — FIAR burden threshold (confirmatory) | `03_h7a_confirmatory_2024.csv` | CURRENT PRIMARY | see stage docstring | 2 row(s) | unchanged at the freeze | SQ4's only confirmatory test | canonical |
| H8 — free-and-clear / SFHA and zone extensions | `04_h8*_2024.csv` | CURRENT PRIMARY | see stage docstring | — | unchanged at the freeze | primary hypothesis | canonical |
| H9 — CRS participation gradient | `05_h9_crs_gradient_2024.csv` | CURRENT PRIMARY | see stage docstring | — | unchanged at the freeze | primary hypothesis | canonical |
| Section 1.3 — policy counts × income group | `01_policy_count_*_2024.csv` | CURRENT PRIMARY | log1p(policy count) × income group | — | unchanged at the freeze | primary | canonical |
| 12c — FIAR socioeconomic decomposition | `appendix/a0*_2024.csv` | CURRENT APPENDIX | premium / income / FIAR gradient decomposition | — | supplementary; states no hypothesis verdict | appendix | appendix |

## Robustness (all `output/tables/sq3/robustness/`)

| Check | Output |
|---|---|
| Coverage per policy — $350k cap exclusion | `r_coverage_per_policy_cap_exclusion_2024.csv` |
| H6b — $350k cap exclusion | `r_h6b_cap_exclusion_2024.csv` |
| Contents coverage share — raw-share OLS | `r_contents_coverage_share_ols_2024.csv` |
| Contents coverage share — ≥5 observed policies | `r_contents_coverage_share_floor5_2024.csv` |
| Contents composition — ≥5 observed policies | `r_contents_composition_floor5_2024.csv` |
| Contents coverage share — leave-one-State-out | `r_contents_composition_leave_one_state_out_2024.csv` |
| Combined deductible — log-dollar OLS | `r_combined_deductible_log_2024.csv` |
| Building deductible — log-dollar OLS | `r_building_deductible_log_2024.csv` |

## Descriptive / supporting (all `output/tables/sq3/descriptive/` unless noted)

| Table | Output | Role |
|---|---|---|
| Building vs combined deductible decomposition | `building_deductible_decomposition_2024.csv` | arithmetic / compositional |
| CCS boundary decomposition | `contents_composition_boundary_2024.csv` | supporting / appendix |
| Contents deductible — poverty profile | `contents_deductible_poverty_profile_2024.csv` | appendix descriptive |
| Contents deductible — tiers | `contents_deductible_tiers_2024.csv` | appendix descriptive |
| Building deductible — poverty profile / within-State / tiers | `building_deductible_*_2024.csv` | descriptive support |
| Multi-margin margins by poverty decile | `primary/03_multi_margin_by_poverty_2024.csv` | figure input |

## Retired at the freeze

| Retired | Reason |
|---|---|
| `r_contents_composition_floor10_2024.csv` | the ≥10-policy sensitivity restated the ≥5 result on a smaller share of the book |
| `r_contents_coverage_share_floor10_2024.csv` | same |
| `primary/03_contents_composition_boundary_2024.csv` | moved to the descriptive tree; fitted values unchanged |
| `03_h6_premium_income_gradients_2024.csv`, `03_h6_identity_diagnostic_2024.csv` | former H6c, moved to the 12c appendix on 2026-08-13 |
| `r10_pooled_consistency_2024.csv` | no current cross-outcome pooled synthesis exists |

All are removed on every write path by the stages' own stale-output mechanism. Historical evidence for the ≥10 views remains in `output/tables/sq4/diagnostics/` and the pre-approval scripts.

## Not in the analysis

* **CTU** (2023→2024 contents-share change) — descriptive diagnostic bridge only; no model, no hypothesis.
* **FIAR / premium contents link** — descriptive diagnostic only; the FIAR join covers part of the sample and no affordability mechanism is claimed.
* **Race / ethnicity** — the ACS pipeline carries no validated racial or ethnic composition variable, so nothing was computed.
* **H6c** — does not exist.
