# Dead-code report — `src/10_SQ2_threshold.py`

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
