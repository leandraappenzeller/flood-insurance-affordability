# Required future regression tests

**DIAGNOSTIC — NOT FOR THESIS REPORTING**

These tests exist to make one guarantee enforceable: **adding 2022 cannot move a
frozen 2023/2024 number.** Each is written as a property of an artefact, so it
fails on a run rather than on a reading.

The audit already executed every one of them once, against the shadow. What
follows is how they become permanent.

## 0. The general form

Capture a BASELINE of the frozen artefacts before any 2022 work begins
(`tests/baseline/` already holds such a mechanism), then compare **values, not
file digests** — parquet row order, row-group boundaries and writer metadata all
move without any value changing. The comparison primitives used here are in
`scripts/equity_2022_audit/a03_compare.py`: row count, column set, key set,
per-column order-independent digest, and numeric aggregates at an explicit
tolerance.

## 1. NFIP snapshots

* `test_2023_snapshot_policy_ids_unchanged` — the set of `id` values in
  `nfip_sfh_analysis.parquet` satisfying `in_force_predicate(2023)` is
  bit-for-bit the frozen set. **Already demonstrated**:
  `32_2023_snapshot_pair_invariance.csv` shows 0 ids present in only one pair.
* `test_2024_snapshot_policy_ids_unchanged` — same at 2024.
* Guard against the subtle failure: assert the ids, not the count. Two different
  sets of the same size would pass a count test.

## 2. Tract aggregates

* `test_2023_tract_aggregates_unchanged` / `test_2024_...` — per-tract
  `n_policies`, `premium_sum`, `cov_sum`, `ded_b_sum`, `ded_c_sum` identical.
  **Already demonstrated** for 2023 across both pairs (max |difference| = 0).

## 3. ACS

* `test_acs_analysis_2023_unchanged` / `_2024_unchanged` — value-level identity
  of `acs_analysis_{year}.parquet`. **Already demonstrated** (48/48 checks).
* `test_acs_raw_repull_is_identical` — a fresh Census pull of a published
  5-year vintage reproduces the frozen raw parquet. **Already demonstrated**
  for all eight 2023 tables. Keep it marked slow/network-gated.
* `test_acs_vintage_registry_covers_every_configured_year` — a missing year must
  raise, never default.

## 4. Indicators

* `test_CER_23_24_unchanged`, `test_CDI_23_24_unchanged`,
  `test_CTU_23_24_unchanged`, `test_DII_building_23_24_unchanged` — tract-level
  identity against the frozen `dyn_panel_tract.parquet`-derived indicators.
  **Already demonstrated**: `dyn_panel_tract` reproduces exactly.
* `test_indicator_formulas_match_an_independent_recomputation` — recompute the
  four from the component sums and require agreement to 1e-12 **inside each
  indicator's own canonical panel**. The panel scoping is load-bearing: comparing
  outside it produces 1,339 spurious mismatches (see
  `34_indicator_formula_validation_22_23.csv`).

## 5. Frozen model blocks

* `test_h6a_frozen_coefficients_unchanged` — the four rows of
  `01_h6a_primary_margins_2024.csv`, on `effect`, `ci_low`, `ci_high`, `p_raw`,
  `n_tracts`, `n_counties`, at 1e-9 relative tolerance.
* `test_h6b_frozen_coefficients_unchanged` — the same for
  `01_h6b_primary_margins_2023_2024.csv`, restricted to
  `control_vintage == "2023_baseline"`.
* `test_h7_unchanged`, `test_crs_unchanged`, `test_race_23_24_unchanged` — value
  identity of the frozen tables in `h7_measurement/`, `crs/` and `race/`.
* **All three model tests are already implemented in effect** by
  `a40_equity_adapter.positive_control`, `a44` and `a49`; they need only be
  moved into `tests/` and pointed at the production artefacts.

## 6. The pair-safety tests, which are NEW

* `test_no_three_year_years_configuration` — assert `len(config.YEARS) == 2`
  while stage 00's load window and stage 10's `Y0`/`Y1` still derive from
  `min`/`max(YEARS)`. This is the guard that makes issue EQ22-003 harmless
  instead of silent.
* `test_sq1_primary_year_is_pinned` — once `09_SQ1_national.PRIMARY_YEAR` stops
  being `max(YEARS)`, assert it equals 2024 regardless of configuration, so a
  [2022, 2023] pass cannot re-point the frozen H1 benchmark.
* `test_equity_frame_year_parameters_round_trip` — `build_equity_frame(YEAR=2024,
  YEAR_BASE=2023)` must return exactly today's frame after the parameterisation
  in EQ22-005.
* `test_stage03_attrition_report_reconciles` — the per-filter 13-26 breakdown's
  final count equals the applied conjunction's, for EVERY configured pair. This
  is the test that would have caught EQ22-004.

## 7. What a test must NOT do

Do not assert file hashes of parquet artefacts, and do not assert on a printed
log line. Both fail for reasons unrelated to any number, which trains the author
to ignore them.
