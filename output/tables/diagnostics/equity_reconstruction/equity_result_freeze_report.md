# SQ3 Equity — RESULT FREEZE report

Agent run, **2026-08-19**, branch `sq-analysis`, parent commit `29a22d3`.
Interpreter: conda env `python_course`, Python **3.12.13** (verified at run
time), the canonical environment.

This report records the application of the three remaining author decisions to
the reconstructed Equity stage. The architecture itself was not redesigned, and
no new methodological choice was introduced. The reconstruction report
(`equity_reconstruction_report.md`) is left intact as the record of how the
stage was built; this document records what was frozen on top of it.

---

## 1. The three decisions, as applied

| decision | frozen choice | where it now lives |
|---|---|---|
| **H6B_MODEL_FAMILY** | linear associational specification | `sq3_changes_core.PRIMARY_SPEC_STATUS` = "AUTHOR APPROVED — PRIMARY H6b SPECIFICATION" |
| **H6B_CONTROL_VINTAGE** | **2023 baseline** | `sq3_changes_core.PRIMARY_VINTAGE` = `"2023_baseline"` |
| **H7_INFERENCE** | structured descriptive measurement analysis; no inferential test | `sq3_h7_core.STATUS` = `STRUCTURED_MEASUREMENT`, `MEASUREMENT_STATUS` = `FROZEN` |

Machine-readable record: `output/tables/sq3/synthesis/author_freeze_decisions.csv`
— exactly three rows, `decision_date = 2026-08-19`, `author_decision_open =
False`.

---

## 2. H6b — the frozen primary

Raw-outcome OLS, linear poverty term, State fixed effects, county-clustered
standard errors, equal-tract weighting. Controls at the **2023 baseline**:
`poverty_pct_2023 + log_owner_occ_sfh_2023 + flood_eal + State FE`. The design
reads **X(2023) → Δ Protection (2023→2024)**.

Effects are per **+10 percentage points of the 2023 tract poverty rate**.

| id | outcome | n tracts | n counties | effect | 95% CI | p raw | p Holm | observed | classification |
|---|---|---|---|---|---|---|---|---|---|
| H6b-1 | CER | 24,432 | 1,986 | **−0.247 pp** | [−0.577, +0.082] | 1.41e−01 | 3.03e−01 | negative | no clear association |
| H6b-2 | CDI | 23,304 | 1,928 | **−0.443 pp** | [−0.521, −0.366] | 1.67e−28 | 6.69e−28 | negative | **opposite-direction association** |
| H6b-3 | CTU | 23,304 | 1,928 | **+0.062 pp** | [−0.012, +0.136] | 1.01e−01 | 3.03e−01 | positive | no clear association |
| H6b-4 | DII_building | 23,304 | 1,928 | **+0.030 pp** | [−0.105, +0.166] | 6.59e−01 | 6.59e−01 | positive | no clear association |

**Directional expectations, and what was observed**

| margin | expected | observed |
|---|---|---|
| CER | positive (higher poverty → more erosion) | interval covers zero — no clear poverty gradient detected |
| CDI | positive (higher poverty → more coverage decline) | **negative, interval excludes zero — opposite to the expectation** |
| CTU | positive (higher poverty → greater contents-share decline) | interval covers zero |
| DII_building | **two-sided by design** — no direction predicted | interval covers zero; no direction to report |

**No omnibus verdict is issued.** No prespecified rule for "H6b supported"
exists, so none was manufactured at the freeze. The four margins are classified
individually, and the classification vocabulary is fixed in code
(`CATEGORY_EXPECTED` / `CATEGORY_OPPOSITE` / `CATEGORY_NONE` /
`CATEGORY_TWO_SIDED_POS` / `CATEGORY_TWO_SIDED_NEG`) so the table and the
synthesis cannot drift apart.

**The CDI result is preserved exactly as it came out.** Nothing was transformed,
trimmed, re-clustered, re-sided or moved to supporting to make it agree with the
expectation. The artefact's own interpretation sentence states that the result
is *not* evidence of better protection, improved coverage, resilience or
catch-up — none of which this design can establish — and a test fails if that
disclaimer is ever removed or if the margin is reclassified while the interval
still excludes zero on the opposite side.

**Interpretation boundary.** The window sits *inside* the fully implemented Risk
Rating 2.0 period. Nothing here identifies a causal RR2.0 effect, and the
artefacts carry no "RR2.0 caused" / "the reform increased" language.

### The retained sensitivity

`h6b_changes/supporting/01_h6b_contemporaneous_control_sensitivity.csv` —
the same four outcomes, same sample, same estimator, controls at the 2024
endpoint. Labelled **contemporaneous-control sensitivity**, never "alternative
primary model". It carries `enters_holm_family = False`,
`enters_synthesis = False`, `enters_primary_figure = False`.

| outcome | 2023 baseline (PRIMARY) | 2024 contemporaneous (sensitivity) | relative difference | signs agree |
|---|---|---|---|---|
| CER | −0.247 | −0.374 | 51.3% | yes |
| CDI | −0.443 | −0.454 | 2.3% | yes |
| CTU | +0.062 | +0.054 | 13.1% | yes |
| DII_building | +0.030 | +0.049 | 61.2% | yes |

Signs agree on all four, and the one margin whose interval excludes zero (CDI)
does so under both. The vintage choice therefore moves magnitudes, not the
qualitative reading — which is worth knowing, and is *not* why the choice was
made: it was made on the conceptual ground that baseline conditions precede the
change they are read against.

---

## 3. Validation receipts

**Promotion reproduced the stored candidate.** Before anything was written, the
run read the previous run's `04_h6b_control_vintage_comparison.csv` and compared
it against an independent refit.

`h6b_changes/05_h6b_baseline_freeze_validation.csv` — **4 of 4 PASS**, maximum
absolute difference **6.6e−17** on the effect, with the interval bounds and the
raw p-value agreeing to the same tolerance.
`h6b_changes/supporting/02_h6b_contemporaneous_sensitivity_validation.csv` —
**4 of 4 PASS**, so the promotion did not disturb the comparison either.

**Sample invariance.** `h6b_changes/06_h6b_sample_invariance.csv` — the tract
SETS are identical between the two vintages for all four margins (not merely the
counts: 24,432 / 23,304 / 23,304 / 23,304, with zero tracts on either side
only). Both are fitted on one frame built from the union of every covariate
either needs, so the comparison is of specifications and not of populations; the
stage raises rather than reports if that ever stops holding.

---

## 4. H7 — frozen structured descriptive measurement analysis

```
status              STRUCTURED_MEASUREMENT
measurement_status  FROZEN
inference           NONE
multiplicity_family NONE
verdict             NOT ISSUED
author_decision_open FALSE
```

**No inferential quantity was added, and none can be added quietly.**
`sq3_h7_core.assert_no_inference()` refuses any H7 table carrying a p-value,
standard error, confidence interval or test statistic, matching on
underscore-separated tokens so that `measurement_status` is not mistaken for
`t_stat`. It runs over the primary grid, the sensitivity grid, the cancellation
decomposition and the universe comparison on every run. The interpolation-bound
columns are exempt by name, because **measurement bounds are not confidence
intervals** — they are the full range the within-bracket assumption can move the
answer over, and they carry no coverage probability. The artefacts say so.

**Numerically nothing moved.** Design, universes and grid are unchanged: B25118
owner-occupied primary, B19001 all-household sensitivity, grid
0.5 / 1 / 2 / 3 / 4 / 5 %. The grid levels are **alternative premium-to-income
burden reference levels** and the artefacts carry the disclaimer that they are
not normative, official or FEMA affordability thresholds. H / T / U / O / D /
MR / OR are all reported; net H − T remains a **supporting diagnostic column**
and is not restored as the central result. The 0.5 % level keeps its open-top
caveat. **21 of 21 implementation checks pass.**

**Methods note carried on the artefacts** (documentation only): *formal
inferential treatment was not imposed because H7 is designed as a deterministic
measurement-discrepancy analysis over a prespecified burden-reference grid;
whether additional inferential treatment would add value may be discussed with
the methods professor without changing these frozen descriptive results.*

**Wording pinned on the artefacts:** the analysis evaluates how strongly a
tract-median affordability classification can disagree with the within-tract
household-income distribution implied by ACS income brackets, under a common
representative tract premium. MR is the share of households implied to exceed a
given premium-burden reference level that are located in tracts the tract-median
rule does not classify as burdened. No claim is made about actual policyholder
household burdens or actual household premium–income pairs.

---

## 5. What moved, and what did not

`equity_result_freeze_numerical_diff.csv` — **43 rows, 0 failures.**

**Changed, expected:** the canonical H6b primary (promotion of the 2023-baseline
controls), the H6b sensitivity (relocated to `supporting/`), the H6b and H6a
robustness blocks that follow H6b, and the PART VII synthesis. Six artefacts are
new: the decision record, the vintage registry, the two validation receipts, the
sample-invariance table and the relocated sensitivity.

**Unchanged, verified column by column:** across the six must-not-move blocks —
73 files, **887 numeric columns** — **zero numeric changes**. The only additions
are metadata columns the freeze writes (`measurement_status`, `inference`,
`verdict_allowed`, the H7 wording fields, and the race block's
`control_vintage_note`).

H6a, spot-checked against the reconstruction values and pinned by test:

| margin | pre-freeze | post-freeze |
|---|---|---|
| H6a-1 presence | −3.780651 pp | **−3.780651 pp** |
| H6a-2 coverage per policy | −$19,360.320036 | **−$19,360.320036** |
| H6a-3 contents coverage share | −3.954471 pp | **−3.954471 pp** |
| H6a-4 building deductible | +$95.925305 | **+$95.925305** |

### The two blocks that had to be pinned deliberately

The racial/ethnic block and the mandatory-purchase appendix both read the H6b
control-vintage constant. Flipping that constant would have silently refitted
eight R1/R2 models and eight appendix models under a decision taken about a
different block. Both are now **pinned explicitly** to the 2024 contemporaneous
vintage they were built on, with the reason recorded on the artefacts and
enforced by test.

**This leaves a recorded inconsistency, and it is deliberate rather than
hidden:** the H6b primary now conditions on 2023 baseline controls while the
supporting racial/ethnic block and the mandatory-purchase appendix condition on
2024 contemporaneous controls. Aligning them would be a substantive change to
two blocks the freeze brief required not to move, so it is **an open question
for the author**, not something resolved here.

> **RESOLVED 2026-08-20 — baseline-vintage consistency patch.** The author
> answered the question above: both supporting blocks now take 2023 baseline
> controls, so the whole change family reads `X(2023) -> change (2023->2024)`.
> The paragraph above is left standing as the record of what the freeze knew at
> the time, not as a live open item. The 2024 race LEVEL block was **not**
> re-vintaged — it describes 2024 protection and keeps 2024 composition — and
> the modelled expected annual flood loss was not re-vintaged either. Receipts:
> `output/tables/diagnostics/equity_baseline_vintage_patch/`, report
> `equity_baseline_vintage_patch_report.md`.

---

## 6. A defect found and fixed during the freeze

**The CRS dominant-community robustness row was not reproducible.**

`sq3_h9_core.community_dependence_diagnostic()` picked each tract's dominant
rated community by sorting on `(fips, n_policies)` alone. Where two communities
held the same number of policies, the tie was broken by whichever row DuckDB's
parallel `GROUP BY` happened to emit first — which is not stable across runs.

Demonstrated, not inferred: **two consecutive identical runs of the CRS stage,
with no code change between them, produced 12,800 and 12,807 dominant-community
clusters**, moving that robustness row's p-values in the fourth decimal.

The tie is now broken by the community number (`kind="mergesort"` for a stable
sort). **No estimand changed:** the dominant community is still the one holding
the most policies, `cid` only decides which of two *equally* dominant
communities is named, the point estimates were identical to 1e−15 across runs
either way, and the county-clustered **primary** CRS rows are bit-identical
(incidence −2.821001, strength −0.048049). Two consecutive runs now agree
exactly.

This is recorded in the numerical diff receipt as a file-level override with the
full reason, rather than allowed to read as an unexplained movement caused by
the freeze.

**Also corrected:** the change half of the R7/R8 robustness blocks was dropping
missing values on its own vintage's columns, giving it 33 more tracts than the
model it is the robustness *of*. It now uses the primary's common frame, so all
four change margins match the primary sample exactly.

---

## 7. Tests

| | before the freeze | after |
|---|---|---|
| passed | 1,853 | **1,926** |
| failed | 41 | **41** |
| errors | 0 | **0** |
| skipped / xfailed | 18 / 14 | 18 / 14 |

**Zero new failures.** The failing set is identical module by module and count
by count: `test_sq1_regression` (33), `test_sq1_appendix` (5),
`test_ct_geography` (2), `test_figure_registry` (1) — all documented as
pre-existing in the reconstruction report and untouched by this work.

New: `tests/test_sq3_equity_result_freeze.py`, **72 tests**, covering the three
frozen decisions, the validation receipts, sample invariance, the H7
no-inference guard, and the invariance of every block that had to stay still.

Four assertions in `tests/test_sq3_equity_reconstruction.py` described the state
of the open decisions. They were **inverted, not deleted** — what each was
protecting still matters, it simply points the other way now — and the module
docstring records why.

---

## 8. Forward-compatible rule (documentation only)

Frozen in code as `sq3_changes_core.FUTURE_PAIR_RULE` and carried on the vintage
registry:

> For a future change pair (Y0, Y1), take the contextual socioeconomic and
> housing controls at **Y0**. This freeze fixes the 2023→2024 pair; a 2022
> extension would take 2022 controls for 2022→2023 changes, by the same rule and
> without re-deciding it.

The 2022 extension is **not implemented**, `config.YEARS` is **not modified**,
and no 2022 data were read.

---

## 9. Answers to the required questions

**A. Is the H6b linear specification now author-approved and primary?**
**YES.** `PRIMARY_SPEC_STATUS` = "AUTHOR APPROVED — PRIMARY H6b SPECIFICATION";
every primary row carries it and `freeze_date = 2026-08-19`.

**B. Does every H6b primary model use baseline-year 2023 contextual controls?**
**YES.** `poverty_pct_2023 + log_owner_occ_sfh_2023 + flood_eal + State FE`.
`flood_eal` is deliberately not re-vintaged — FEMA expected annual loss is a
fixed modelled context, not an annual series, and manufacturing a 2023 EAL would
invent a quantity that does not exist. Tests assert that no bare 2024 control
appears in the canonical design or coefficients table.

**C. Is the 2024 contemporaneous version retained only as sensitivity?**
**YES.** It lives under `h6b_changes/supporting/`, is labelled
"contemporaneous-control sensitivity", and carries explicit flags that it enters
no Holm family, no synthesis and no primary figure.

**D. Does the H6b Holm family contain exactly four 2023-baseline primary tests?**
**YES.** Four tests, all from the baseline fits — asserted by matching the
registry's raw p-values against the primary table to 1e−15 — and the
multiplicity registry contains no reference to the sensitivity.

**E. Did any H6a result move?** **NO.** All four effects identical to the
pre-freeze values; the whole of `h6a_levels/` shows zero numeric change.

**F. Did any H7 numerical quantity move?** **NO.** Only status metadata columns
were added. The B19001 sensitivity grid still reproduces the measurement audit
exactly.

**G. Is H7 now a frozen structured descriptive measurement analysis?**
**YES.** `STRUCTURED_MEASUREMENT` / `FROZEN`, inference NONE, multiplicity NONE,
verdict NOT ISSUED, `author_decision_open = False`.

**H. Does H7 contain any inferential p-value, bootstrap or false confirmatory
verdict?** **NO** — and a guard now refuses one, verified both to bite on a real
violation and not to bite on the measurement bounds.

**I. Are all three former author decisions now resolved in registries and
documentation?** **YES.** No SQ3 registry or output still carries
`REQUIRES_AUTHOR_FREEZE` or `PROVISIONAL_MEASUREMENT`; the stale pre-freeze
`03_h6b_baseline_vintage_diagnostic.csv` was removed. `REQUIRES_AUTHOR_DECISION`
survives only in the FIAR appendix, where it names that appendix's own unrelated
open items and was deliberately left alone.

**J. Is the Equity stage ready to serve as the frozen 2023/2024 reference for
the subsequent 2022-extension diagnostic?** **YES.** The stage reproduces
exactly across runs (the last non-deterministic component was found and fixed),
every primary quantity carries its provenance manifest, and the baseline-year
control rule generalises to any (Y0, Y1) pair without re-deciding it.

---

# EQUITY RESULT STATUS:
# FROZEN

    H6B_MODEL_FAMILY:
    LINEAR ASSOCIATIONAL — AUTHOR APPROVED

    H6B_CONTROL_VINTAGE:
    2023 BASELINE — AUTHOR APPROVED

    H7_STATUS:
    STRUCTURED DESCRIPTIVE MEASUREMENT ANALYSIS — FROZEN
    NO CONFIRMATORY INFERENCE

    FILES MODIFIED:
      src/sq3_changes_core.py        statuses frozen; PRIMARY_VINTAGE = 2023
                                     baseline; classify_margin(); sensitivity
                                     role; forward-compatible pair rule
      src/sq3_h7_core.py             STRUCTURED_MEASUREMENT / FROZEN; inference
                                     NONE; assert_no_inference() guard; wording
      src/sq3_equity_core.py         STRUCTURED_MEAS status; REQUIRES_AUTHOR_
                                     FREEZE annotated as retired
      src/11_SQ3_equity.py           freeze validation, sample invariance, the
                                     decision record, the vintage registry,
                                     registry and synthesis updates
      src/11b_SQ3_robustness.py      R7/R8 follow the frozen vintage and the
                                     primary's sample
      src/sq3_race_core.py           control vintage PINNED, with the reason
      src/11e_SQ3_appendix_mandatory_purchase.py   control vintage PINNED
      src/sq3_h9_core.py             deterministic dominant-community tie-break
      src/13b_SQ3_figures.py         frozen captions; retired language removed
      tests/test_sq3_equity_reconstruction.py   four assertions inverted
      scripts/equity_result_freeze_diff.py      NEW
      tests/test_sq3_equity_result_freeze.py    NEW (72 tests)

    CANONICAL RESULTS CHANGED:
      H6b primary — all four margins
        CER          -0.374 -> -0.247 pp
        CDI          -0.454 -> -0.443 pp
        CTU          +0.054 -> +0.062 pp
        DII_building +0.049 -> +0.030 pp
      the H6b Holm-adjusted p-values, the H6b robustness blocks, and the change
      column of the Equity synthesis
      CRS dominant-community ROBUSTNESS row (determinism fix; no estimand moved)

    WHY:
      Promotion of the 2023-baseline control specification. While the vintage
      decision was open, the displayed canonical H6b result was the 2024
      contemporaneous fit; the author has now frozen the 2023 baseline, so the
      canonical values are the baseline ones. Both fits existed on the same
      sample before the freeze and the promotion reproduced the stored candidate
      to 6.6e-17. No sign changed and no interval changed its relationship to
      zero. Nothing else in the Equity stage moved: 887 numeric columns across
      the six must-not-move blocks are unchanged.

    NEW TEST FAILURES:
      0

---

The frozen 2023/2024 Equity analysis is now the reference state against which
any subsequent 2022 / 2022→2023 extension must be validated.
