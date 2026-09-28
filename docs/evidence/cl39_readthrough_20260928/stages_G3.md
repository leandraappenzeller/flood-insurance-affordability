# CL-3.9 stage survey - group G3 (SQ2 stages + figures)

Worktree C:\wt_cl1, HEAD a4a38c8. READ-ONLY survey; nothing in the worktree was touched.
Paths are repo-relative. "Primary root" means RUN_ROOT == repo root (FIA_PAIR / FIA_UNIVERSE unset).
Runtimes come only from the committed manifests (`runtime_seconds`, line 8 of each).

---

## src/10_SQ2_indicators.py

- **role**: pipeline stage. It has `main()` + `__main__` (10_SQ2_indicators.py:3496, :3528). Docstring: "This stage MEASURES the margins; it does not conclude on them" (:41); manifest `states_hypothesis_verdict: False` (:3474).
- **run order / prerequisites**: 03 (nfip_sfh_analysis, hard `FileNotFoundError` "run 03_nfip_filters_applied.py first", :2984-2985). 06 for acs_analysis_{Y} (optional, :391-395). 09_SQ1_national `--income-basis B19013` for fiar_tract (declared optional, :386-390; a missing file means the Step I3 local-cut fallback with a warning, :2318-2323). Raw Census crosswalk + CT relationship file (manual downloads, :370-381).
- **reads**:
  - data/processed/nfip_sfh_analysis.parquet (duckdb view, :782)
  - data/raw/tab20_tract20_tract10_natl.txt (:991)
  - data/raw/acs22_cousub22_tract22_st09.txt (via core_geo, declared :377-381)
  - data/processed/acs_analysis_{2023,2024}.parquet (Y0 file used for income, state abbr and poverty, :2287, :2473, :2489)
  - data/processed/fiar_tract_B19013_2023.parquet (tercile cuts :2295-2324; FIAR_median in Step 8.2 :2481)
- **writes**: 15 files under data/processed/ (RUN_ROOT, :2978, :3356-3370):
  - dyn_{indicators,distribution,deductible_dist,spatial}_tract_national.csv
  - dyn_robustness_grid_national.csv
  - dyn_income_group_national.csv, dyn_income_levels_national.csv (only when the ACS file is present)
  - dyn_lowinc_cdi_{states,tracts,summary,bldgcont}_national.csv (only when Step 8 runs)
  - dyn_decomposition_tercile_national.csv, dyn_zone_contrast_national.csv
  - dyn_panel_tract_zone.parquet, dyn_panel_tract.parquet

  Manifest: output/tables/sq2/primary/sq2_indicators_manifest.json (:347, written under base_dir, :3461). Log: output/logs/sq2_indicators.log (:346, Tee under RUN_ROOT, :3542).
- **runtime**: docstring states none. Manifest: `"runtime_seconds": 105.935` (output/tables/sq2/primary/sq2_indicators_manifest.json:8).
- **flags**: `--allow-dirty`, `--force` (:3530, :3534). Calls `core_io.require_clean_working_tree` (:3504), `validate_inputs` (:3507) and `assert_inputs_not_stale` (:3508).
- **CONTRADICTIONS**:
  1. The READ STATUS tags in the OUTPUT section are given as "a statement of fact" (:87-89), but several do not match src/ (VERIFIED by grep over src/*.py):
     - dyn_indicators is tagged "[read by 11_SQ3_equity, 13_figures]" (:94). 11_SQ3_equity.py has no `dyn_indicators` string; its only dyn_ input is dyn_panel_tract.parquet (11_SQ3_equity.py:96).
     - dyn_income_group is tagged "[read by 11_SQ3_equity, 13_figures, core_stats]" (:108). 11 does not read it. core_stats only names it in docstrings (core_stats.py:74, :284); it does not read it.
     - dyn_decomposition_tercile (:125), dyn_zone_contrast (:139) and dyn_panel_tract_zone (:144) are each tagged "[read by 11_SQ3_equity]". No src/ file other than 10 contains these names.
     - dyn_panel_tract is tagged "[read by 14_casestudies, 11_SQ3_equity, 13_figures]" (:151-152), and the comment at :3428-3429 repeats the 13_figures claim. 13_figures.py has no dyn_panel_tract input: its registry is at 13_figures.py:3340-3690 and contains no such path.
  2. fiar_tract is called optional, with the docstring saying "if absent, Step I3 falls back to a local cut with a loud warning" (:81-82), and it is declared `optional=True` (:386-390). But Step 8.2 (`low_income_cdi_focus`, called at :3257 whenever Step 8 runs) calls `_load_tract_fiar` (:2558). That function does an unguarded `pd.read_parquet` of fiar_tract_B19013_{Y0}.parquet (:2478-2483). So with the ACS file present and fiar_tract absent, the run would raise at Step 8.2 instead of falling back. This is PROBABLE: it comes from reading the code and was not executed.
  3. Comment vs code: the RUN_ROOT comment says output/tables and output/logs "move under the pass or universe tree" (:242-245). But stage_inputs/validation use `base_dir` (:3506-3508), and the manifest is written to `base_dir/OUT_MANIFEST` (:3461), not under RUN_ROOT. The data outputs and the log do use RUN_ROOT. This only matters when FIA_PAIR/FIA_UNIVERSE is set (PROBABLE).

---

## src/10_SQ2_threshold.py

- **role**: pipeline stage and also a library. It has `main()` + `__main__` (:5047, :5199), and 10b/10d/10e import it through `core_io.load_sibling` (10b:996, 10d:242, 10e:120). Docstring: "this file is the whole primary analysis" (:5).
- **run order / prerequisites**: declared, non-optional, through `validate_inputs` (:4983-5010, :5084):
  - 03 (nfip_sfh_analysis)
  - 09_SQ1_national `--income-basis B19013` (fiar_tract_B19013_{BASELINE_YEAR})
  - 06 (acs_analysis_{BASELINE_YEAR})
  - the two manual Census files
- **reads**:
  - data/processed/nfip_sfh_analysis.parquet (duckdb, :1772)
  - data/processed/fiar_tract_B19013_{2023,2024}.parquet. The 2024 file is read only for a diagnostic intersection print (:1533-1551).
  - data/processed/acs_analysis_2023.parquet (:1973-1974)
  - data/raw/tab20_tract20_tract10_natl.txt and data/raw/acs22_cousub22_tract22_st09.txt (via core_geo / sq2_core)
- **writes** (final mode; `resolve_out_dirs`, :2946-2960, based on base_dir):
  - output/tables/sq2/primary/:
    - threshold_h3_summary.csv
    - threshold_h3_hls_set.csv (with '#' header)
    - threshold_h3_hls_grid.csv
    - threshold_h3_candidate_comparison.csv
    - threshold_h3_poverty_missing_profile.csv
    - threshold_h3_hbs.csv (only if CER estimated)
    - threshold_h3_manifest.json

    (:5099-5153, :5190)
  - data/processed/, per estimated cell (12 stems `{outcome}_{variable}_{spec}`):
    - threshold_h3_panel_{stem}.parquet
    - threshold_h3_lr_profile_{stem}.parquet
    - threshold_h3_residual_diagnostics_{stem}.parquet
    - threshold_h3_regime_vif_{stem}.csv

    (:4205-4237)
  - Smoke mode mirrors both directories under data/processed/smoke/ (:2957-2960).
  - Log: output/logs/sq2_threshold.log (:93, Tee under RUN_ROOT, :5217).
  - `write_pair_eligibility_delta` (pair_eligibility_delta.csv) is never called: "NEVER WIRED INTO main()" (:2968).
- **runtime**: the module docstring states none. A code comment (not the docstring) gives the existence test alone: "at a measured ~26 minutes for three outcomes at 2,000 draws" (:152). Manifest: `"runtime_seconds": 3508.486` (output/tables/sq2/primary/threshold_h3_manifest.json:8).
- **flags**: `--mode {smoke,final}` (default final), `--n-boot`, `--allow-dirty`, `--force` (:5201-5209). Calls `require_clean_working_tree` (:5081), `validate_inputs` (:5084) and `assert_inputs_not_stale` (:5085).
- **CONTRADICTIONS**:
  1. The `main()` docstring says it writes "one regime panel, one bootstrap distribution and one LR profile per outcome" (:5051-5053). No bootstrap-distribution file is written anywhere: the only intermediates are panel / lr_profile / residual_diagnostics / regime_vif (:4205-4237; filename constants :3094-3111). The files are also per cell (12), not per outcome (3), as the module docstring itself says (:31-33).
  2. The `main()` docstring says `mode="final"` gives "canonical outputs under data/processed" (:5056). The citable tables and the manifest go to output/tables/sq2/primary/ (`results_dir`, :5066-5068, :5099-5190). The module comment at :2930-2941 documents that move ("Before 2026-08-02 both went to data/processed/").
  3. The module docstring says "EVERY input, output and per-cell intermediate is declared in ... threshold_h3_manifest.json" (:41-42). fiar_tract_B19013_{OUTCOME_YEARS[1]}.parquet (2024) is read at :1550-1551 but is in neither `stage_inputs` (:4983-5010) nor the manifest `inputs` dict (:5183-5187).
  4. Comment vs code: the same RUN_ROOT comment as stage 10 (:72-75) conflicts with the code. Inputs are read from RUN_ROOT (:5067), but outputs, the manifest and input validation use base_dir (:5072, :5082-5085). PROBABLE; only matters under a pass.

---

## src/10b_SQ2_robustness.py

- **role**: pipeline stage (`main()` + `__main__`, :994, :1116). Robustness battery, and it also hosts the PRIMARY H2 test: "NOT a robustness output: a PRIMARY hypothesis test, hosted here" (:74-75). Manifest `states_hypothesis_verdict: True` (:1099).
- **run order / prerequisites**: docstring "Run order: 09 -> 10_SQ2 -> 10b" (:56). The code validates 10_SQ2_threshold's own `stage_inputs` (03, 09, 06, raw Census; :1022-1026). It rebuilds the panel itself (:168-180) and reads no output of 10_SQ2_threshold. The "10 before 10b" order is not enforced and not needed by the code.
- **reads**: the same inputs as 10_SQ2_threshold, through `tr.build_base_panel` / `assemble_outcomes` / `build_controls` (:168-180):
  - data/processed/nfip_sfh_analysis.parquet
  - data/processed/fiar_tract_B19013_{2023,2024}.parquet
  - data/processed/acs_analysis_2023.parquet
  - data/raw Census crosswalk + CT file
- **writes**:
  - output/tables/sq2/robustness/threshold_h3_robustness.csv and threshold_h3_hls_set_b999.csv (`results_dir` from base_dir, :1005-1006, :1033-1043)
  - output/tables/sq2/robustness/threshold_h2_year_change.csv (RUN_ROOT, :774-775, :1060-1063)
  - Manifest: output/tables/sq2/robustness/sq2_robustness_manifest.json (RUN_ROOT, :130, :1109-1110)
  - Log: output/logs/sq2_robustness.log (:128)
- **runtime**: docstring states none. Manifest: `"runtime_seconds": 417.392` (output/tables/sq2/robustness/sq2_robustness_manifest.json:8).
- **flags**: `--mode {smoke,final}`, `--n-boot` (default 100 smoke / 500 final, :119-120, :1011), `--allow-dirty`, `--force` (:1117-1125). Calls `require_clean_working_tree` (:1021), `validate_inputs` (:1024) and `assert_inputs_not_stale` (:1025).
- **CONTRADICTIONS**:
  1. The OUTPUT section describes a column filled "for no_controls only -- the tau_hat location comparison against the primary" (:68-69). No `no_controls` variant exists: the variant list is primary, choi_fiar, regime_floor_0.025, regime_floor_0.10, trim_0.15_legacy, imposed_cer_tau, building_only (:549-583), and "no_controls" appears nowhere else in the file.
  2. The comment at :999-1001 says "smoke mirrors the layout under data/processed/smoke/, as everywhere else". In smoke mode only the robustness and b999 CSVs are mirrored. threshold_h2_year_change.csv (:1060-1063) and the manifest (:1109-1110) are always written to the canonical output/tables/sq2/robustness/ path, so a `--mode smoke` run overwrites the citable H2 table and manifest. PROBABLE (read, not executed).

---

## src/10d_SQ2_regime_coefficients.py

- **role**: pipeline stage (`main()` + `__main__`, :238, :346). Descriptive post-selection decomposition: "IT IS NOT AN EXISTENCE TEST" (:24); manifest role "estimates nothing new" (:310-311).
- **run order / prerequisites**: 10_SQ2_threshold must run first. There is a hard stop if threshold_h3_summary.csv is missing: "run 10_SQ2_threshold.py first" (:251-254). It also needs 10's panel inputs (03, 09, 06, raw Census), but `validate_inputs` / staleness are not called for them.
- **reads**:
  - output/tables/sq2/primary/threshold_h3_summary.csv (:250-256)
  - Through 10's builders (:264-266): data/processed/nfip_sfh_analysis.parquet, fiar_tract_B19013_{2023,2024}.parquet, acs_analysis_2023.parquet, and the raw Census crosswalk + CT file
- **writes**:
  - output/tables/sq2/primary/threshold_h3_regime_coefficients.csv and threshold_h3_control_means.csv (:292-295)
  - Manifest: output/tables/sq2/primary/sq2_regime_coefficients_manifest.json (:318)
  - Log: output/logs/sq2_regime_coefficients.log (:93, :357)
  - Always the final layout: `resolve_out_dirs("final", ...)` (:247)
- **runtime**: docstring states none. Manifest: `"runtime_seconds": 2.567` (output/tables/sq2/primary/sq2_regime_coefficients_manifest.json:8).
- **flags**: `--allow-dirty` only (:351). Calls `require_clean_working_tree` (:240). There is no `--force`, no `validate_inputs` and no `assert_inputs_not_stale`.
- **CONTRADICTIONS**: none found.
  - Notes, not contradictions: the docstring INPUT (:48-50) omits acs_analysis_2023 and fiar_tract_2024, which 10's builders read.
  - The manifest `input_paths` lists only summary + nfip (:304), not fiar_tract/acs, and its outputs omit the log.
  - :264-270 is its own copy of the panel build rather than `tr.build_analysis_frame`. 10_SQ2_threshold.py:5017-5021 calls that "ONE definition (CL-1 B4)" but names only main() and 10e as former copy-holders. 10b:168-180 is a copy of the same kind.

---

## src/10e_SQ2_slopes.py

- **role**: pipeline stage (`main()` + `__main__`, :114, :415). It drives src/sq2_slopes.py (library). "IT ASSIGNS NO VERDICT AND RESTATES NONE" (:19).
- **run order / prerequisites**: 10_SQ2_threshold must run first. There is a hard stop if threshold_h3_summary / hls_set / hls_grid is missing: "run 10_SQ2_threshold.py first" (:147-158). The cell panels and LR profiles from 10 are needed for the pin (:219-222). There is no `validate_inputs` / staleness call.
- **reads**:
  - output/tables/sq2/primary/threshold_h3_{summary,hls_set,hls_grid}.csv (:151-163)
  - data/processed/threshold_h3_lr_profile_{stem}.parquet and threshold_h3_panel_{stem}.parquet (sq2_slopes.py:94-95, :248, :411)
  - The panel through `tr.build_analysis_frame` (:133): nfip_sfh_analysis, fiar_tract_B19013_{2023,2024}, acs_analysis_2023, and the raw Census files
- **writes**:
  - output/tables/sq2/primary/threshold_h3_slopes_over_set.parquet (:246-248)
  - output/tables/sq2/primary/threshold_h3_slopes_summary.csv ('#' header, :247-250)
  - output/tables/sq2/primary/threshold_h3_second_threshold.csv ('#' header, :293-295)
  - Manifest: output/tables/sq2/primary/sq2_slopes_manifest.json (:91, :365)
  - Log: output/logs/sq2_slopes.log (:92, :426)
- **runtime**: docstring states none. Manifest: `"runtime_seconds": 345.313` (output/tables/sq2/primary/sq2_slopes_manifest.json:8).
- **flags**: `--allow-dirty`, `--n-boot` (Scope B draws, default 10's FINAL_N_BOOT; :419-422). Calls `require_clean_working_tree` (:118). There is no `--force` and no staleness guard.
- **CONTRADICTIONS**: none found. The docstring's "nine slope columns" matches `PIN_COLUMNS` (sq2_slopes.py:369-373, 9 entries) and "< 1e-10" matches `PIN_TOLERANCE` (:374).

---

## src/13_figures.py

- **role**: pipeline stage, and the last in the chain (`main()` + `__main__`, :3801, :3825). It is primary-pass only (`core_io.require_primary_run`, :3738).
- **run order / prerequisites**: it is registry-driven. Every declared input is optional (:3698-3708). A figure whose inputs are missing is recorded as not drawn, and the exit code is 1 (`run()` :3735-3798, exit code :3797-3798).
- **reads**: summarised by producing stage, as declared in the registry (:3345-3441):
  - **03**: data/processed/nfip_sfh_analysis.parquet
  - **04**: data/raw/acs_{B19001,B19013,B25003,B25091,B17001}_{2023,2024}.parquet
  - **07**: data/processed/fiar_unmatched_tracts_B19013.csv
  - **09** (registry says 07; see CONTRADICTIONS):
    - data/processed/fiar_tract_B19013_{2023,2024}.parquet
    - output/tables/sq1/primary/{01_sample_and_rr2_audit, 06_fiar_percentiles_by_year, 03_benchmark_comparison_2024}.csv
  - **09b**: output/tables/sq1/robustness/r05_upper_tail_concentration.csv
  - **09c**: output/tables/sq1/primary/response/fiar_response_gradient.csv
  - **10_SQ2_indicators**: data/processed/dyn_{indicators,distribution}_tract_national.csv, dyn_{income_group,income_levels,robustness_grid,lowinc_cdi_states,lowinc_cdi_summary}_national.csv
  - **10_SQ2_threshold**:
    - output/tables/sq2/primary/threshold_h3_{summary,hls_set,hls_grid,hbs}.csv
    - data/processed/threshold_h3_panel_{CER,CDI,DII}_FIAR_bivariate.parquet
    - data/processed/threshold_h3_lr_profile_{12 stems}.parquet
  - **10b**: output/tables/sq2/robustness/threshold_h3_{robustness,hls_set_b999}.csv
  - **sq2_hls.py** (diagnostic): output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
  - **tracked reference**: data/reference/cpi_u_reference.csv
  - **manual downloads**:
    - data/raw/tab20_tract20_tract10_natl.txt
    - data/raw/geo/{us_tracts/cb_2020_us_tract_500k, fl_tracts/cb_2020_12_tract_500k}.shp
    - data/raw/geojson-counties-fips.json
    - data/raw/us-states.geojson
  - **code, excluded from stage_inputs**: src/sq1_core.py; 07 loaded for its in-force predicate (:224-227)
  - It reads nothing from 10d, 10e or 11/14.
- **writes**: output/figures/<group>/<stem>.png (:18, :204-206). Counts come from the FIGURES registry (:3463-3690) with YEARS = [2023, 2024]:
  - **diagnostics**: 10. State shares (3), acs_mismatch_by_state_{2023,2024} (2), plus 5 single figures.
  - **sq1**: 18. Including nfip_coverage_by_income_tercile ×2 and fiar_response_{CER,CDI,DII}_CBO ×3.
  - **sq2**: 31.
    - Indicators (sq2I_*): 13
    - Threshold (sq2t_*): 18 = fig1-fig5 (5) + 12 HLS-set figures + 1 b999 figure
  - **casestudies**: 0. The group is declared in GROUPS (:90) but no figure uses it.
  - **Total**: 59 figures. This matches the committed manifest `"n_figures_registered": 59` (figures_manifest.json:1719), whose figure_groups count 10 / 18 / 31.

  Manifest: output/tables/provenance/figures_manifest.json (:89). It is written only if at least one figure was drawn (:3775-3791). Log: none (no Tee; console only).
- **runtime**: docstring states none. Manifest: `"runtime_seconds": 28.82` (output/tables/provenance/figures_manifest.json:8).
- **flags**: `--force` (overwrite existing PNGs), `--allow-stale` (this stage's name for the staleness override), `--allow-dirty` (:3803-3808). Calls `require_clean_working_tree` (:3740), `validate_inputs` (:3742) and `assert_inputs_not_stale` (:3743). Note: here `--force` means "overwrite PNGs", not "stale inputs" as in the 10-series.
- **CONTRADICTIONS**:
  1. The registry declares `_FIAR = Input("data/processed/fiar_tract_B19013_{year}.parquet", (), _P07)`, i.e. produced by 07_acs_nfip_match.py (13_figures.py:3362, `_P07` :3347). The file is written by 09_SQ1_national.py (09_SQ1_national.py:2872-2876; its OUTPUT docstring is at :119). 07's own docstring says 09 "writes the shared fiar_tract_{basis}_{year}.parquet" (07_acs_nfip_match.py:11-15), and 10/10_threshold declare it produced by "09_SQ1_national.py --income-basis B19013". This `produced_by` string feeds stage_inputs and the manifest's declared_inputs.
  - Otherwise none found. The docstring's "no draw function names a path" holds: the only path literals outside the registry section are FIGURE_ROOT and MANIFEST_PATH (:88-89).
