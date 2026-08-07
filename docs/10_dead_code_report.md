# Dead-code report — `src/10_SQ2_threshold.py`

**EXECUTED, 2026-08-07.** The deletion decision this report left open since
2026-07-29 was taken by the author. Reachability was recomputed from `main()` on
the current file (same method as below, AST call/reference graph seeded from
`main()` plus module-level statements): **141 objects, 125 reachable, 16
unreached** — and all 16 were deleted. The file is now **125 of 125 reachable,
0 unreached**.

Before deleting, every one of the 16 was checked against the sibling modules that
load this one via `core_io.load_sibling` (`10b_SQ2_robustness`,
`11_SQ3_coastal_inland`, `11_SQ3_statecomparison`, `11b_SQ3_robustness`,
`13_figures`). Their full `tr.*` / `sq2.*` attribute set is 59 names; none of the
16 appears in it, so nothing downstream lost a symbol.

| Deleted | Kind | Why it was safe |
|---|---|---|
| `external_threshold_comparison` | function | no caller, **no test**; only ever named in `docs/provenance_inventory.md` |
| `income_tercile_interaction` | function | no caller; test-covered only — see the test note below |
| `EXTERNAL_PCTLS`, `SQ1_PRIMARY_TABLE_DIR`, `FIAR_NATIONAL_PCT_FILENAME` | consts | read **only** by `external_threshold_comparison`, so they died with it |
| `MULTIPLE_TESTING` | const | never read; its own comment asked why it existed |
| `N_BOOT_EXISTENCE` | const | never read — bootstrap draws come from `SMOKE_N_BOOT` / `FINAL_N_BOOT` |
| `FIAR_DEFINITIONS` | const | only surviving mention was a docstring. The `FIAR_DEFINITIONS` in `09c` is that file's own; `11_SQ3_statecomparison` reads `_SQ1.FIAR_DEFINITIONS`. `FIAR_DEFINITION_COLS` **stays** — four siblings use it |
| `H3_OUTCOME_POSITIVE_MEANS` | const | never read |
| `THRESHOLD_HBS_FILENAME`, `THRESHOLD_EXTERNAL_COMPARISON_FILENAME`, `THRESHOLD_INCOME_TERCILE_FILENAME`, `THRESHOLD_REGIME_PANEL_FILENAME`, `THRESHOLD_REGIME_PANEL_FS_FILENAME`, `THRESHOLD_REGIME_PANEL_OUTCOME_TMPL`, `THRESHOLD_REGIME_PANEL_OUTCOME_FS_TMPL` | consts | pre-`_h3`-rename filenames; confirmed **not** consumed by `11*` (their redirect dicts are their own string literals) |

The `EXTENSIONS — Section 6` banner went with its two functions; the module
docstring's brief-crosswalk row for Step F now says the extensions are deferred
to `10b_SQ2_robustness.py` rather than pointing at a section that no longer
exists.

**The one test that had to go.** `income_tercile_interaction` was the single
deletion candidate with a live test reference, which is the stop-and-report
condition — hence the author decision. Of the five tests in
`tests/test_threshold.py::TestIncomeTercileSingleSource`, exactly one
(`test_interaction_terms_present_and_finite`) tested the deleted function and was
removed with it, and `test_nan_income_excluded_from_all_bands` lost a two-line
tail that called it. That tail was replaced by a stronger assertion on the
surviving contract (the three masks must partition every tract with finite
income). The other four tests target `_income_tercile_masks`, which is **not**
dead — `hbs_by_income_tercile` reaches it from `main()`, and `10b` reaches it
directly after setting `tr._PROC_DIR` — so the boundary-tie, NaN and
quantile-engine contracts are all still pinned.

**No estimate changes.** Nothing deleted was reachable from `main()`, so no
number in `threshold_h3_summary.csv` or any downstream artefact moves.
`tests/test_threshold.py` + `tests/test_threshold_h3.py`: 177 passed.

---

**PARTLY OVERTAKEN, 2026-08-07 (`docs/decisions_sq2.md`, D2).** The bivariate
fully-switching change deleted three functions this report tracked or relied on:

- `switching_restriction_wald` — deleted. It tested the zero restrictions the
  partial-switching spec put on the controls' threshold effect; the model no
  longer imposes any. Its test class went with it.
- `chi2_sf` — deleted. Its ONLY caller was that Wald test, so it became dead the
  moment the Wald test did. Its test class went with it.
- `_switching_regressors` — deleted. Under fully switching the switching subset U
  is the whole null design, so `_prepare_incremental_concentration` calls
  `_null_design` directly.

`_regime_difference` is still reached (via `estimate_eta_hat_sq`) and its entry
below still stands. The reachability rows for `run_hansen_analysis` and
`income_tercile_interaction` are unaffected: both lost their `spec` parameter but
neither gained or lost a caller.

---

**SUPERSEDED IN PART, 2026-07-29 (later same day).** Option 3 of the TODO below
("keep, and relabel") was taken for the LR and HBS blocks, and taken by USE
rather than by comment: `main()` now reaches them, so they are no longer dead and
no longer a decision to make.

- `estimate_eta_hat_sq` + `lr_sequence_and_ci` are called once per outcome inside
  `estimate_outcome_h3` and their curve is written to
  `threshold_h3_lr_profile_{outcome}.parquet`. Also reached: `_regime_difference`,
  `LR_CONF_LEVEL`, `LR_CRITICAL_VALUE`.
- `compute_hbs` + `hbs_by_income_tercile` are called by the new `build_hbs_table`
  from `main()` (Step E), written to `threshold_h3_hbs.csv`. Also reached:
  `_income_tercile_masks`, `_national_income_tercile_cuts`, `B19001_MIDPOINTS`,
  `B19001_COLS`, `B19001_BOUNDS`, `HBS_LOW/MID/HIGH_COLS`.

Both are READOUTS: they re-fit nothing, re-search no threshold and enter no
verdict, and `tests/test_threshold_h3.py::TestSmokeRegression` confirms every
frozen estimate is unchanged. The primary tau interval is still the county-block
bootstrap — the LR interval is written alongside it, labelled as assuming
independence, never in place of it. What made them reachable was 13_figures.py's
SQ2 threshold block (`sq2t_fig1`, `sq2t_fig5`), which had no inputs without them.

Everything else below still stands: the scope helpers, `run_hansen_analysis`,
`income_tercile_interaction`, `external_threshold_comparison`,
`test_h2_year_change` and the `THRESHOLD_*_FILENAME` constants remain unreached,
and the deletion decision on those is still open.

---

**Status 2026-07-29: PARTLY EXECUTED, and the rest is BLOCKED pending an author
decision.** `_national_income_tercile_cuts` was MOVED (not deleted). The
deletions were NOT carried out: the reachability analysis was re-run against the
current file and almost every deletion candidate is referenced by a test, which
is the condition the implementation brief names as a stop-and-report.

## What was executed

| Object | Action | Where it went |
|---|---|---|
| `_national_income_tercile_cuts` | **MOVED** | `core_stats.national_income_tercile_cuts`, taking the fiar_tract path instead of `proc_dir`. `10_SQ2_threshold` keeps a two-line path-resolving wrapper of the same name; `10_SQ2_indicators._canonical_income_cuts` calls core_stats directly and no longer loads `10_SQ2_threshold.py` by file path. |
| `B19001_MIDPOINTS`, `B19001_COLS` | **MOVED** | `core_stats`, imported back into `10_SQ2_threshold` under their own names. The self-containment comment that justified the copy was deleted with it. |
| `_load_sibling` | **MOVED** | `core_io.load_sibling`. |

Nothing was deleted. `HBS_LOW_COLS` / `HBS_MID_COLS` / `HBS_HIGH_COLS` are still
derived locally from the imported midpoints.

## Method (re-run 2026-07-29)

Reachability was recomputed from `main()` — the only entry point — over a name
level call/reference graph of every module-level `def`, `class` and assignment,
seeded from `main()` plus every name referenced by module-level statements
outside a definition (which is what picks up the `__main__` block). Line numbers
below are from the file as of this re-run and will shift again.

**155 module-level objects; 103 reachable from `main()`; 52 unreached.**

The three objects the previous version of this report corrected the brief on
(`print_attrition_report`, `outcome_ratio_to_pp`, `policy_weighted_quantiles`)
are confirmed **reachable** — they do not appear in the unreached set.

## The current unreached set

### Unreached functions and classes (18)

| Object | Line | Referenced outside the call graph? |
|---|---|---|
| `_scope_label` | 383 | **`tests/test_threshold.py::TestScopeHelpers`**; named in `11_SQ3_coastal_inland.py` comments |
| `_scope_mask` | 397 | **`tests/test_threshold.py::TestScopeHelpers`**; named in `11_SQ3_coastal_inland.py` comments |
| `_expand_report_scopes` | 406 | **`tests/test_threshold.py::TestScopeHelpers`** |
| `_validate_scopes` | 426 | **`tests/test_threshold.py::TestScopeHelpers`** (10 assertions) |
| `_print_scope_table` | 470 | no |
| `_coef_getter` | 636 | no |
| `_regime_difference` | 710 | **`tests/test_threshold.py::TestEtaHatSq`** |
| `estimate_eta_hat_sq` | 1338 | **`tests/test_threshold.py::TestEtaHatSq`** (4 assertions) |
| `lr_sequence_and_ci` | 1476 | **`tests/test_threshold.py::TestEtaHatSq`** |
| `cluster_bootstrap_tau_ci` | 1520 | **`tests/test_threshold.py::TestClusterBootstrapTauCI`** (3 assertions) |
| `run_hansen_analysis` | 1570 | **`tests/test_threshold.py::TestThresholdSampleTooThin`** |
| `_national_income_tercile_cuts` | 2108 | **`10_SQ2_indicators.py`** — MOVED, see above |
| `_income_tercile_masks` | 2131 | **`tests/test_threshold.py::TestIncomeTercileSingleSource`**; `10b` sets `tr._PROC_DIR` for it |
| `compute_hbs` | 2169 | **`tests/test_threshold.py::TestComputeHBS`** (3 assertions) |
| `hbs_by_income_tercile` | 2220 | no |
| `income_tercile_interaction` | 2260 | **`tests/test_threshold.py::TestIncomeTercileSingleSource`** |
| `external_threshold_comparison` | 2305 | named in `docs/provenance_inventory.md` |
| `test_h2_year_change` | 2379 | no |

Only **four** of the eighteen — `_print_scope_table`, `_coef_getter`,
`hbs_by_income_tercile`, `test_h2_year_change` — are unreferenced anywhere.

### Unreached constants and assignments (34)

`REPORT_SCOPES`, `PRIMARY_SCOPE`, `N_BOOT_EXISTENCE`, `N_BOOT_TAU_CI`,
`N_BOOT_H2`, `MIN_SCOPE_TRACTS`, `MIN_H2_GROUP_TRACTS`,
`INCOME_TERCILES_NATIONAL`, `MULTIPLE_TESTING`, `EXTERNAL_PCTLS`,
`SPEC_DEFAULT`, `LR_CONF_LEVEL`, `LR_CRITICAL_VALUE`, `B19001_MIDPOINTS`,
`B19001_COLS`, `HBS_LOW_COLS`, `HBS_MID_COLS`, `HBS_HIGH_COLS`,
`FIAR_DEFINITIONS`, `FIAR_NATIONAL_PCT_FILENAME`, `SQ1_PRIMARY_TABLE_DIR`,
`THRESHOLD_H2_FILENAME`, `THRESHOLD_ESTIMATES_FILENAME`,
`THRESHOLD_HBS_FILENAME`, `THRESHOLD_EXTERNAL_COMPARISON_FILENAME`,
`THRESHOLD_INCOME_TERCILE_FILENAME`, `THRESHOLD_REGIME_PANEL_FILENAME`,
`THRESHOLD_REGIME_PANEL_FS_FILENAME`, `THRESHOLD_REGIME_PANEL_OUTCOME_TMPL`,
`THRESHOLD_REGIME_PANEL_OUTCOME_FS_TMPL`, `Scope`, `B19001_BOUNDS`,
`H2_OUTCOMES`, `H3_OUTCOME_POSITIVE_MEANS`.

Plus the `OUTPUT_FIGURES_DIR` import, which is imported and never used.

Referenced outside the call graph:

- `REPORT_SCOPES`, `PRIMARY_SCOPE` — monkeypatched in 15 assertions of
  `tests/test_threshold.py::TestScopeHelpers`, including two that assert the
  module's own values are `["NATIONAL"]` / `"NATIONAL"`.
- `LR_CONF_LEVEL`, `LR_CRITICAL_VALUE` — `tests/test_threshold_h3.py::TestLRCriticalValue`
  asserts the critical value is DERIVED from the confidence level and equals
  Hansen (2000) Table I's 7.35.
- `B19001_COLS` — `tests/test_threshold.py::TestComputeHBS`.
- `B19001_MIDPOINTS`, `B19001_COLS`, `HBS_*_COLS` — feed `compute_hbs`, which is
  test-covered.
- `EXTERNAL_PCTLS` — `docs/provenance_inventory.md` line 113 explains the
  interface between this constant and SQ1's percentile table.
- The `THRESHOLD_*_FILENAME` / `*_TMPL` constants — **not** consumed by `11*`.
  `11_SQ3_statecomparison._FLAZ_OUTPUT_REDIRECTS` and
  `11_SQ3_coastal_inland._COASTAL_INLAND_THRESHOLD_REDIRECTS` are their own
  literal dicts, keyed by strings that merely match these names, and
  `11b_SQ3_robustness` reads `_SQ3._FLAZ_OUTPUT_REDIRECTS`, not this module.
  Both `11*` threshold re-runs are currently DISABLED with a `TODO (SQ3/H3
  rebase)`, whose stated plan is to drive this module's per-state H3 pipeline
  again. Deleting the constants breaks nothing today and removes nothing the
  rebase needs (it would write its own names), but the rebase does intend to
  reuse `ANALYSIS_STATES` and the scope machinery.

  > **CORRECTED, 2026-08-06.** The paragraph above is wrong on its central
  > point, and the error mattered: it is the reason `THRESHOLD_H2_FILENAME` was
  > kept. There is **no `TODO (SQ3/H3 rebase)` marker** — grep over `src/` and
  > `docs/` finds the string only in this report, at the line that claims it
  > exists. And the arms were not DEFERRED pending a rebase: author decision
  > **D-E3** STRUCK the per-STATE Hansen threshold estimates **entirely**, as
  > `docs/11_dead_code_report.md` records at its head ("the per-STATE Hansen
  > threshold estimates are struck entirely, not deferred"; AZ has ~540 tracts
  > across ≤15 counties, below any defensible floor for a county-cluster
  > bootstrap). There is no rebase to reserve the constants for.
  >
  > Consequence: the only reason to keep `THRESHOLD_H2_FILENAME` was that the
  > `_FLAZ_OUTPUT_REDIRECTS` / `_COASTAL_INLAND_THRESHOLD_REDIRECTS` dicts named
  > it. D-E3 deleted those dicts, so the constant became unreferenced and was
  > deleted on 2026-08-06 in commit `3ce21d2`. See the resolution note on the
  > `THRESHOLD_H2_FILENAME` item below.

## Why the deletion is blocked

The brief's own guard is explicit: *"Stop and report if any object you are about
to delete is referenced anywhere outside the call graph — a test, another
script, or a document."* It fires for 14 of the 18 functions and for most of the
constants.

Executing the deletion means deleting roughly 700 lines of production code
**and** about 250 lines of tests across six test classes — `TestScopeHelpers`,
`TestEtaHatSq`, `TestClusterBootstrapTauCI`, `TestComputeHBS`,
`TestIncomeTercileSingleSource`, `TestThresholdSampleTooThin`, plus
`TestLRCriticalValue` in the H3 file. Some of that is not incidental coverage:
`TestEtaHatSq` verifies `estimate_eta_hat_sq` against Hansen's `thr_est.R`
h==1 formula and pins the WLS scaling correction whose earlier absence collapsed
every robust CI, and `TestLRCriticalValue` pins the derivation of Hansen's
Table I constant. Those tests are the record that this project implemented
Hansen correctly, on a thesis where reproducibility outranks every other
criterion.

**TODO(author decision).** Three options, none of which this pass takes:

1. **Delete code and tests together.** Cleanest file; loses the Hansen-fidelity
   evidence for the LR-inversion CI and the eta-hat scaling, and forecloses the
   SQ3/H3 rebase's stated plan to reuse the scope machinery.
2. **Delete only the four genuinely unreferenced functions**
   (`_print_scope_table`, `_coef_getter`, `hbs_by_income_tercile`,
   `test_h2_year_change`) and the `OUTPUT_FIGURES_DIR` import. Small, safe, no
   test touched — and it leaves the bulk of the block in place.
3. **Keep, and relabel.** Mark the LR-inversion CI / eta-hat / HBS / scope
   blocks as retained-and-tested-but-not-on-the-primary-path, which the module
   docstring already says of the first two, and stop calling them dead.

The choice is about what the thesis wants to be able to show, so it is not one
this pass should make.

---

## Appended 2026-07-29 — one function retired after its measurement was taken

Not part of the unreached set above, and not blocked: `policy_weighted_quantiles`
was **reachable and used** when this report was written. It is recorded here so
the deletion is traceable from the repository alone.

**What went.** `policy_weighted_quantiles`, the project's last unstable-sort
weighted-quantile implementation, together with the read-only diagnostic built to
measure what its tie order was worth (`_grid_pieces`, `_tie_stats`,
`weighted_quantile_implementation_diagnostic`, `_print_quantile_impl`) and their
test class. `build_threshold_grid` and the `_income_tercile_masks` fallback now
call `core_stats.weighted_quantiles`, so the module has one quantile engine.

**Why it is not a loss of evidence.** The diagnostic existed to answer one
question, and it answered it before being removed. On the real baseline panel,
ties in q are present (98 / 95 / 95 tied values across CER / CDI / DII, largest
group 14) and the candidate grids the two implementations produce differ by 4 / 2
/ 2 of 300 points — **and tau_hat is identical under both for all three
outcomes.** The trim bounds were identical too, so the difference came from the
`> GRID_MAX_POINTS` fallback grid, not from the trim. Its output CSV
(`output/tables/sq2/diagnostics/sq2_weighted_quantile_implementations.csv`)
remains on disk, uncommitted and provisional like every smoke artefact.

**Why it was removed rather than kept.** After the substitution the diagnostic's
"old implementation" side no longer exists in the module, so `_grid_pieces` would
be a copy of nothing and the comparison would compare a function against itself.
A diagnostic that cannot fail is worse than no diagnostic.

The decision is preregistered: `docs/preregistration_sq2.md` §3, committed at
`6dcec9d` before the run that implemented it.

**TODO(author decision).** `10_SQ2_indicators._weighted_quantiles`' docstring
names `10_SQ2_threshold.policy_weighted_quantiles` when contrasting the fraction
and percent conventions, and `core_stats.national_income_tercile_cuts`' docstring
records that it used to call it. Both now name a function that no longer exists.
Neither is wrong as history and neither moves a number; both files were out of
scope for the pass that did the deletion, so the references are recorded rather
than edited.

> **PARTLY RESOLVED, 2026-08-06 (commit `291d79f`).** The first of the two is
> fixed: `10_SQ2_indicators._weighted_quantiles`' docstring keeps its
> fraction-vs-percent contrast but no longer claims a third implementation
> exists, and records that the name it used to cite was deleted on 2026-07-29.
> Two further sites in `10_SQ2_threshold.py` (the quantile-engine notes at the
> trim-bound and fallback-tercile call sites), not listed in this item, were
> repointed in the same commit.
>
> **STILL OPEN: `core_stats.national_income_tercile_cuts`' docstring**, which
> still reads "This used to call `10_SQ2_threshold.policy_weighted_quantiles`".
> `core_stats.py` was outside the scope of that commit's brief, so the second
> half of this item stands. It is history, and it moves no number.
>
> **BOTH NAMED SITES NOW FIXED, 2026-08-06 (the commit that also repointed
> `10_SQ2_threshold`'s `threshold_h3_manifest.json` OUTPUT line) — BUT THE ITEM
> STAYS PARTLY RESOLVED.** `core_stats.national_income_tercile_cuts`' docstring
> was rewritten: it now leads with the current implementation and marks the
> deleted helper as deleted. A literal substitution was NOT possible — writing
> "This used to call `core_stats.weighted_quantiles`, whose np.argsort defaults
> to an UNSTABLE sort" would have attributed the retired helper's defect to the
> stable-mergesort function two lines below it. The paragraph is reordered so
> the point about sort stability survives and is attributed correctly.
>
> **A THIRD SITE, NOT LISTED IN THIS ITEM, IS STILL DANGLING:**
> `tests/test_dynamic_indicators.py:510-512` says, in the PRESENT tense, that
> "the project's other two implementations (`core_stats.weighted_quantiles` and
> `10_SQ2_threshold.policy_weighted_quantiles`) take PERCENT". There is only one
> other implementation now. It is the exact twin of the `10_SQ2_indicators`
> docstring fixed in `291d79f`, and it was outside the scope of the pass that
> found it. The item therefore remains PARTLY RESOLVED rather than closed.
> A full sweep of `src/` and `tests/` on 2026-08-06 found no other dangling
> reference: every remaining occurrence is either a live alias of
> `core_stats.weighted_quantiles` (09c, 11_SQ3_statecomparison,
> 11_SQ3_coastal_inland, and the tests exercising them), a test's own private
> helper (`tests/test_fiar.py::_policy_weighted_quantiles`), or history that
> already says the name is retired.
---

## Appended 2026-07-29 — `test_h2_year_change` deleted; H2 now has a live test

**What this report got right, and what a source comment got wrong.** The table
above lists `test_h2_year_change` as unreferenced anywhere, which was accurate.
The false claim was in the code: `10_SQ2_threshold.py`'s PROVENANCE comment on
that function read "superseded by 10b_SQ2_robustness.py", and **no H2 test existed
in 10b** — verified by search before the work began. The function was not
superseded; H2 simply had no live test at all. That comment is deleted with the
function it sat on.

**What changed.** H2 now has a real test, in `10b_SQ2_robustness.h2_year_change`,
implementing `docs/preregistration_sq2.md` Entry 5 (preregistered first, in
commit `ae9d7bc`). The "lives in 10b" reading is true as of these commits rather
than being corrected in a third place. Its output is
`output/tables/sq2/threshold_h2_year_change.csv`.

**Deleted from `10_SQ2_threshold.py`**, all verified unreferenced by repo-wide
search first: `test_h2_year_change`, its section banner, and the private
constants `H2_OUTCOMES`, `N_BOOT_H2` and `MIN_H2_GROUP_TRACTS`. `H2_OUTCOMES` was
not named in the deletion brief; it is removed because its only consumer was the
deleted function, and keeping it would have created fresh dead code for this
report to list.

**KEPT: `THRESHOLD_H2_FILENAME`.** It is listed among this report's unreached
constants, but it is NOT unreferenced: `11_SQ3_statecomparison.py` and
`11_SQ3_coastal_inland.py` both name it as a key in their `_FLAZ_OUTPUT_REDIRECTS`
mapping, applied by `setattr`. Both files are out of scope, so the constant stays.

**TODO(author decision).** `THRESHOLD_H2_FILENAME` names
`threshold_h2_outcome_change.csv`, a file nothing writes and never wrote — the
deleted function returned a frame and had no caller to save it. The new H2 table
uses a different name and directory. Whether to retire the constant and its two
SQ3 redirect entries, or to repoint them at the new table, is a decision that
touches two out-of-scope files.

> **RESOLVED, 2026-08-06 (commit `3ce21d2`): the constant is retired.** The
> question this item posed — retire it, or repoint it — was settled by author
> decision **D-E3** before it could be answered on its own terms: the per-STATE
> Hansen arms were struck entirely, and the `_FLAZ_OUTPUT_REDIRECTS` /
> `_COASTAL_INLAND_THRESHOLD_REDIRECTS` dicts that held the two SQ3 redirect
> entries went with them. With no redirect entries left there was nothing to
> repoint, and grep over `src/*.py` and `tests/*.py` found exactly one
> occurrence of `THRESHOLD_H2_FILENAME` — its own definition — so it was
> deleted. The only surviving mention of those dicts is a historical comment at
> `11_SQ3_coastal_inland.py:504-505` describing their removal.

**A dropped feature, recorded rather than lost.** The deleted function also
reported each year-change by income tercile (low/medium/high). That breakdown is
**deliberately not carried over**: Entry 5 fixes the confirmatory scope as
overall-only, and tercile splits of these changes belong to SQ4's territory. If
the breakdown is wanted back it is a new decision, not a restoration.
