# SQ3 Equity — baseline-vintage consistency patch

**Date:** 2026-08-20 · **Scope:** the two supporting change blocks left on 2024
contemporaneous controls by the 2026-08-19 result freeze.

---

## What the patch was for

The frozen temporal rule for tract-level protection-change models is

```
X(Y0)  ->  change in Y over (Y0 -> Y1)
```

so for the 2023→2024 analyses every **time-varying** contextual covariate is
measured at the 2023 baseline. H6b already followed it. Two supporting blocks
did not — not by oversight, but because the freeze brief explicitly forbade them
from moving while H6b was being frozen: flipping a shared constant would have
silently refitted sixteen models under a decision taken about a different block.
The freeze recorded the resulting inconsistency as an **open question for the
author**. The author has now answered it, and this patch applies that answer.

Two things deliberately did **not** move:

* the **2024 race LEVEL block** — it describes 2024 protection and legitimately
  uses 2024 composition. Re-vintaging "the race module" rather than "the race
  change models" would have been the more expensive mistake;
* the **modelled expected annual flood loss** (NRI v1.20.0, FLOOD_EALT = CFLD +
  IFLD). It is a fixed modelled expected-loss context, not an annual series, so
  a "2023 EAL" would be a quantity FEMA does not publish.

---

## A — Do all 2023→2024 change analyses now use baseline-year controls?

**YES.** Every tract-level change model in the stage takes its time-varying
contextual covariates at the 2023 baseline:

| analysis | kind | control timing |
|---|---|---|
| H6b primary margins (CER, CDI, CTU, DII_building) | CHANGE | BASELINE_YEAR |
| Race R1 / R2 change extension | CHANGE | BASELINE_YEAR |
| Mandatory-purchase appendix | CHANGE | BASELINE_YEAR |
| H6b contemporaneous-control **sensitivity** | CHANGE | ENDPOINT — retained on purpose, sensitivity only |
| Race 2024 LEVEL descriptives | CROSS_SECTION | CONTEMPORANEOUS |
| H6a 2024 protection levels | CROSS_SECTION | CONTEMPORANEOUS |

Recorded as data, not prose, in `synthesis/change_model_timing_registry.csv`,
which now carries an explicit `analysis_kind` and `control_timing` per row. The
registry builder itself raises if a change model is not on the baseline **or** if
a cross-section is — both halves, because over-applying the rule is as wrong as
under-applying it.

The single point of truth for how a baseline column is spelled is
`sq3_equity_core.baseline_name()`; `FIXED_CONTEXT_COLUMNS` is what stops it from
inventing a vintage for the NRI loss estimate.

## B — Did Race R1/R2 move from 2024 to 2023 contextual covariates?

**YES.** `RACE_CONTROL_VINTAGE` is now `CH.PRIMARY_VINTAGE` (2023 baseline).
Composition is itself time-varying, so it moved with the controls:
`CHANGE_COMPOSITION_VINTAGE = "2023"`, and the estimates are reported against
`*_share_2023` columns joined from `acs_race_2023.parquet`. The White
non-Hispanic share remains the omitted reference, at the same vintage.

## C — Did the mandatory-purchase appendix move?

**YES.** `CONTROL_VINTAGE = CH.PRIMARY_VINTAGE`. The exposure was already fixed
at 2023, so the appendix is now coherent end to end: baseline exposure and
baseline context against the subsequent change.

## D — Did the race 2024 level/descriptive block remain unchanged?

**YES, numerically.** `LEVEL_COMPOSITION_VINTAGE` is still `"2024"`. Two level
files moved their SHA-256 because a `composition_vintage` provenance column was
added; both were then compared **cell by cell** against their pre-patch copy:

| file | shared numeric columns changed | added |
|---|---|---|
| `race/01_risk_context_by_composition_2024.csv` | none | `composition_vintage` |
| `race/02_levels_by_composition_2024.csv` | none | `composition_vintage` |

A hash is a blunt instrument — one provenance column moves it exactly as a
changed coefficient would — so the receipt now settles every hash movement on
the cells rather than leaving it ambiguous.

## E — Did any H6a result change? **NO**

Every `h6a_levels/` file is byte-identical to its pre-patch hash.

| test | outcome | effect | 95% CI | p (Holm) |
|---|---|---|---|---|
| H6a-1 | observed NFIP presence | −3.780651 pp | [−4.349591, −3.211711] | 1.78e−38 |
| H6a-2 | coverage per policy | −$19,360.320036 | [−20,659.32, −18,061.32] | 2.41e−164 |
| H6a-3 | contents coverage share | −3.954471 pp | [−4.472334, −3.436609] | 3.64e−50 |
| H6a-4 | building deductible | +$95.925305 | [+75.397068, +116.453542] | 9.29e−20 |

## F — Did any H6b result change? **NO**

Every `h6b_changes/` file is byte-identical, including the primary margins, the
coefficient table, the freeze-validation and sample-invariance receipts and the
retained contemporaneous sensitivity.

| test | outcome | effect (pp) | 95% CI | p (Holm) | n |
|---|---|---|---|---|---|
| H6b-1 | CER | −0.247466 | [−0.577424, +0.082491] | 0.3034 | 24,432 |
| H6b-2 | CDI | −0.443293 | [−0.520542, −0.366045] | 6.69e−28 | 23,304 |
| H6b-3 | CTU | +0.062042 | [−0.012141, +0.136225] | 0.3034 | 23,304 |
| H6b-4 | DII_building | +0.030393 | [−0.104756, +0.165542] | 0.6592 | 23,304 |

CDI still runs opposite to expectation and is preserved untouched. No omnibus
H6b verdict is issued, because none was prespecified.

## G — Did any H7 number or status change? **NO**

`h7_measurement/` is byte-identical. Status remains STRUCTURED DESCRIPTIVE
MEASUREMENT, inference NONE, guarded by `assert_no_inference()`.

## H — Did CRS primary results change? **NO**

`crs/` is byte-identical: CRS incidence −2.821001, CRS strength −0.048049.

The CRS module's own `contrast_units` was hardened alongside the Equity core's
(see J), but every column that block passes is unsuffixed, so the change is a
no-op there — which the byte-identical hashes confirm rather than assume.

## I — Did the affected race / mandatory samples change? **Quantified.**

Yes, and the movement is fully attributed. Receipt:
`06_sample_drift_receipt.csv`, causes in `07_sample_drift_causes.csv`.

* **CER models:** 24,465 → 24,432 tracts (race), 24,460 → 24,427 (appendix) — 33 lost.
* **CDI / CTU / DII_building models:** 23,336 → 23,304 (race), 23,335 → 23,303 (appendix) — 32 lost.
* **No model gained a single tract**, in either block, at any margin.

**Why they drop:** 227 tracts in the change frame have no 2023 ACS row at all, so
they carry neither 2023 poverty nor 2023 owner-occupied SFH stock. The binding
constraint is the ACS 2023 frame itself, **not** the 2023 race table — 226 of
those 227 do have usable 2023 composition, and only one tract lacks it. Every
dropped tract is missing a named 2023 covariate; none drops for a reason the
receipt cannot state.

**Where they land:** all eight race models are now on **exactly the frozen H6b
primary tract set** (24,432 / 23,304 × 3) — FIPS-set identical, not merely equal
in count. The eight appendix models are that same set minus the tracts with no
defined 2023 mandatory-purchase exposure (5 at CER, 1 at the others), a
restriction the appendix carried before the patch too. Zero of sixteen models
show drift the alignment does not explain.

That is the substantive gain: the supporting blocks are now estimated on the
same set of tracts as the primary they sit beside.

## J — What did the vintage correction do to the supporting numbers?

Reported without judging by significance. Receipt:
`05_changed_supporting_results_summary.csv` (40 models: 32 race, 8 appendix).

* **Direction changed on 0 of 40.** No sign flipped anywhere.
* **Magnitudes moved modestly:** median relative move 5.7%, 90th percentile
  22.3%, maximum 54.2%.
* **Whether the interval covers zero changed on 3 of 40**, all in the race R2
  specification:

| model | before | after |
|---|---|---|
| CDI · R2 · Hispanic share | −0.054199, [−0.106974, −0.001423] — excludes zero | −0.053033, [−0.107363, +0.001297] — covers zero |
| CTU · R2 · Asian non-Hispanic share | −0.063614, [−0.141862, +0.014635] — covers zero | −0.077268, [−0.150702, −0.003834] — excludes zero |
| DII_building · R2 · Asian non-Hispanic share | −0.142554, [−0.299339, +0.014231] — covers zero | −0.163194, [−0.318485, −0.007904] — excludes zero |

Two moved one way and one the other. **This changes no conclusion**: the race
extension is SUPPORTING ASSOCIATIONAL, declares no multiplicity family and
issues no verdict, so an interval's relationship to zero there is descriptive,
not a decision. The movement is the consequence of correcting the temporal
alignment; the vintage was not chosen by looking at these numbers, and no result
was promoted, demoted or reframed because of them.

The eight appendix estimates moved by at most 6.0% and not one changed its
reading (CER −0.2532→−0.2469 and −0.2349→−0.2350, both covering zero; CDI
−0.3110→−0.3103 and −0.2832→−0.2811, both excluding; CTU −0.0415→−0.0391 and
−0.0453→−0.0440, both covering; DII_building −0.1691→−0.1706 and
−0.1740→−0.1749, both excluding).

### One defect the patch introduced, found and fixed

Re-vintaging renamed the composition columns to `*_share_2023`, and
`contrast_units()` decided the "+10 percentage point" scale by testing
`endswith("_share")`. The renamed columns failed that test, so **every race
composition contrast was reported a hundred times too large** — precisely the
inflation the function's own docstring warns about (a −0.054 pp estimate
printed as −5.30). The units rule now strips a trailing vintage suffix before
testing, in the Equity core and in the CRS copy alike, because the unit belongs
to the quantity and not to the year it was measured in. All race outputs and
the race figure were regenerated; four tests pin the rule, including a scale
check on the published estimates.

It is worth being plain that this was caught by the receipt and not by the
tests: the first summary silently matched **zero** race rows, because the model
key contains the composition variable and the rename broke it. A completeness
receipt that quietly covers less than it claims is worse than one that fails, so
the summary now normalises the key across the rename and **raises** if a block
matches nothing.

## K — Is the documented temporal-alignment inconsistency resolved? **YES**

The freeze report's open-question paragraph is now marked
`RESOLVED 2026-08-20` in place. The historical text is left standing as the
record of what the freeze knew at the time; it is not deleted and not rewritten.
The two superseded freeze tests that asserted the 2024 pins were **inverted, not
removed**, each keeping a docstring explaining why the pin existed.

---

## Receipts

| file | what it holds |
|---|---|
| `01_affected_model_inventory.csv` | the affected models, enumerated from production code |
| `02_pre_patch_result_freeze.csv` | every pre-patch quantity (48 n_tracts, 48 n_counties, 40 effects + CIs + SEs + p, 40 Wald) |
| `03_must_not_move_hashes.csv` | SHA-256 of everything the patch must leave alone |
| `04_numerical_diff_receipt.csv` | 797 unchanged · 88 changed (expected) · 4 hash-moved, all settled as metadata-only · **0 failures, 0 unverified** |
| `05_changed_supporting_results_summary.csv` | 40 models, before and after, direction and reading |
| `06_sample_drift_receipt.csv` | 16 models: n before/after, tracts lost, cause, alignment with the H6b sample |
| `07_sample_drift_causes.csv` | the frame-wide data facts behind the losses |

## Tests

`tests/test_sq3_baseline_vintage_alignment.py` — new, 32 tests in eight groups:
the rule and its selector; the contrast unit surviving the rename; the fixed
context refusing a vintage; the change models moving; **the level analyses not
moving**; the timing registry; sample drift; and everything else not moving.

Full suite: **1,974 passed · 41 failed · 18 skipped · 14 xfailed**.
Baseline before the patch: 1,926 passed · 41 failed · 18 skipped · 14 xfailed.
Compared by failing-test **identity**, not by count:

```
NEW failures caused by this patch : 0
Pre-existing failures fixed       : 0
```

All 41 are the same pre-existing `test_sq1_regression.py::test_only_declared_changes`
ledger entries, untouched by this task.

---

```
SQ3 CHANGE-MODEL TEMPORAL ALIGNMENT:
FROZEN

TEMPORAL RULE:
For every tract-level protection-change model, time-varying contextual
covariates are measured at the beginning of the change interval.

2023 controls -> 2023->2024 change

RACE CHANGE BLOCK:
BASELINE 2023 — ALIGNED

MANDATORY-PURCHASE APPENDIX:
BASELINE 2023 — ALIGNED

H6b PRIMARY:
UNCHANGED

H6a:
UNCHANGED

H7:
UNCHANGED

CRS PRIMARY:
UNCHANGED

NEW TEST FAILURES:
0
```

The frozen 2023/2024 Equity analysis is now temporally consistent and ready to
serve as the immutable reference for the 2022 / 2022→2023 extension audit.
