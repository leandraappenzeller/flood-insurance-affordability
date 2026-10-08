# SQ4 D1 diagnostics — provenance status (2026-08-12)

Everything in this tree is **DIAGNOSTIC PROVENANCE**. Nothing here is a final
thesis result, and **nothing here is read by canonical** `12_SQ4_equity.py` /
`12b_SQ4_robustness.py`.

These files are **retained on purpose**: they record how the D1 model-family
decision was reached. They must not be deleted.

## SUPERSEDED BY AUTHOR DECISION — rejected estimands

The author closed D1 on 2026-08-12 as **two separate margins, never recombined**
(see `docs/decisions_sq4.md`, "D1 — poverty x observed NFIP coverage"). Duan
smearing, retransformation to dollar-scale conditional means, and the combined
two-part prediction were evaluated during development and **explicitly
rejected**. The artefacts below therefore report quantities that are **NOT part
of the final specification** and must not be cited as results:

| artefact | rejected content |
|---|---|
| `d1_final/d1_final_combined_calibration.csv` | combined P x M dollar calibration |
| `d1_final/d1_final_combined_decomposition.csv` | extensive / intensive decomposition |
| `d1_final/d1_final_combined_fit.csv` | combined two-part dollar fit |
| `d1_final/d1_final_combined_poverty_effect.csv` | combined dollar +1 pp / +10 pp effect |
| `d1_final/d1_final_retransformation.csv` | Duan smearing factor |
| `d1_revised/d1_revised_retransformation.csv` | Duan smearing factor |
| `d1_revised/d1_revised_recombination_feasibility.csv` | two-part recombination feasibility |

Additionally, these otherwise-live diagnostics carry **individual columns** that
are superseded (`duan_factor`, `dollar_rmse`, `dollar_mae`, `*_calib_gap`,
retransformed prediction error). The rest of each file remains valid provenance:

- `d1_final/d1_final_part2_d0_b0_b1.csv`
- `d1_final/d1_final_part2_diagnostics.csv`
- `d1_final/d1_final_part2_functional_form.csv`
- `d1_final/d1_final_part2_levels_vs_log.csv`
- `d1_final/d1_final_size_proxy_sensitivity.csv`
- `d1_revised/d1_revised_part2_*.csv`

Superseded local figures (all under `output/figures/sq4/`, all already stamped
`DIAGNOSTIC - NOT A THESIS FIGURE`, all gitignored):
`sq4_d1_final_combined_calibration.png`,
`sq4_d1_two_part_combined_calibration.png`,
`sq4_d1_revised_calibration.png`.

**STALE — FINAL RERUN REQUIRED AFTER CODE FREEZE** applies to no canonical
thesis figure on D1's account: `13_figures.py` reads none of D1's outputs, and
D1's canonical tables (`output/tables/sq4/primary/03_d1_*_2024.csv`) are new and
have not been generated yet. The pending SQ4 figure re-run is the one already
recorded under D-SQ4-CT.

## Still live

`d1_final/d1_final_part1_*.csv` and the sample/validation tables remain the
validation targets for canonical D1 and are asserted in `tests/test_sq4_d1.py`.

`spatial_inference/` is the completed Part-2 spatial-HAC diagnostic, retained as
**diagnostic / provenance only**. As of 2026-08-12 **no canonical code reads it**
— the short-lived `12b_SQ4_robustness.py` R19 block that did was removed, because
canonical robustness must not depend on an untracked artefact or on a
tract-geometry stack the canonical stages do not carry. It may be promoted to an
official appendix robustness block later if its pipeline is formalised and
tracked. County clustering remains primary; no bandwidth is preferred.

Note `spatial_inference/d1_spatial_decision_card.csv` matched the scan for
"combined" only through its `combined_bootstrap_modified: NO` field — it records
that nothing was changed, and is not itself a superseded estimand.
