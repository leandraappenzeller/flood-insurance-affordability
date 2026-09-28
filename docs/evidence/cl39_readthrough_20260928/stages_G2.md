# CL-3.9 stage survey, group G2 (READ-ONLY; HEAD a4a38c8)

Scope: src/09_SQ1_national.py, 09b_SQ1_robustness.py, 09c_FIAR_response_link.py,
09d_benchmark_appendix.py, 09e_income_basis_comparison.py, sq1_core.py, 11_SQ3_equity.py,
14_casestudies.py, 14b_casestudies_robustness.py, 15_nfip_long_run_policy_count.py.
Every claim below comes from reading the code at the cited file:line. Nothing was executed.
Runtimes are quoted only from the committed manifests (`runtime_seconds`) or a docstring.
Common to all ten stage modules: each calls `core_io.require_clean_working_tree` and has
`--allow-dirty` and `--force`. `--force` overrides the staleness or producer-input check.
"Log" means a console tee unless noted otherwise.

---

## 09_SQ1_national.py
- **role**: pipeline stage. It is the SQ1 primary analysis: the post-RR 2.0 FIAR distribution, the CBO (2017) benchmark and the H1 verdict (09:1-33). It has a main at 09:3101 behind `__main__` (09:3163).
- **run order / prereqs**: run 07 first (09:166-169). The docstring gives this chain: "07 (one run, both bases), then 09 and 09b per basis, then 09c and 09d (B19013 only), then 09e" (09:178-179). The code enforces it:
  - `validate_inputs(stage_inputs(...))` (09:3116);
  - `assert_producer_inputs_current` against 07's manifest (09:3117-3119);
  - it refuses a primary year below 99.9% RR 2.0 (09:2910-2915).
- **reads** (stage_inputs 09:3037-3066):
  - data/processed/matched_tract_{BASIS}_{2023,2024}.parquet (07);
  - data/processed/fiar_sample_counts_{BASIS}.csv and fiar_unmatched_tracts_{BASIS}.csv (07; both optional, 09:3056/3059);
  - data/processed/nfip_sfh_analysis.parquet (03; read with duckdb, 09:1695, 09:2199);
  - data/reference/cpi_u_reference.csv (tracked reference);
  - 07_acs_nfip_match.py is loaded as a module for its definitions (09:242).
- **writes**:
  - data/processed/fiar_tract_{BASIS}_{2023,2024}.parquet (09:2873-2876; the shared tract file).
  - `<tree>`/primary/01_…07_*.csv (09:3003-3009). `<tree>` is output/tables/sq1/ for B19013 and output/tables/sq1/owner_income_B25119/ for B25119_owner (sq1_core:546-557, 697-711).
  - `<tree>`/appendix/illustrative/top_fiar_tracts_2024.csv and top_premium_tracts_2024.csv (09:3010-3011).
  - `<tree>`/diagnostics/: the no-floor UNSTABLE ranking, the attrition table, and (only if non-empty) income_denominator_precision.csv and income_weighting_replication.csv (09:3012-3016).
  - Manifest: `<tree>`/primary/sq1_primary_manifest.json (09:2583; sq1_core:707).
  - Log: output/logs/sq1_national.log, or sq1_B25119.log for the owner basis (09:3192; sq1_core:549/554).
  - It also deletes up to two retired files in data/processed/ (fiar_national_percentiles.csv, fiar_h1_benchmark_test.csv), and only when the replacement exists (09:2759-2835, called at 09:3151).
- **runtime**: manifest `"runtime_seconds": 39.084` (output/tables/sq1/primary/sq1_primary_manifest.json:8). The B25119 run shows 39.076 (output/tables/sq1/owner_income_B25119/primary/sq1_primary_manifest.json:8).
- **flags**: `--report-mode {summary,full,debug}`, `--income-basis {B19013,B25119_owner}`, `--allow-dirty`, `--force` (09:3165-3185). It calls require_clean_working_tree (09:3110).
- **CONTRADICTIONS**:
  1. The docstring says of 06_fiar_percentiles_by_year.csv: "downstream interface (10/13 read this)" (09:157). Only 13_figures.py:3366 references the file. No 10_* module reads it (grep of `fiar_percentiles` over 10_*.py returns nothing).

## 09b_SQ1_robustness.py
- **role**: pipeline stage. It is the SQ1 robustness battery ROB1-ROB7 and "NEVER … produces a second, competing H1 verdict" (09b:1-16). It has a main at 09b:3140.
- **run order / prereqs**: "09_SQ1_national.py --income-basis B19013 (must succeed first)" (09b:135). `--income-basis` must match the primary tree; this is checked against the tract files and the primary manifest (09b:141-143; assert_primary_manifest_basis 09b:574, called 09b:3170). The code also runs producer-input checks against both 09's and 07's manifests (09b:487-498, 3156-3158).
- **reads** (stage_inputs 09b:454-485 plus geography_inputs 09b:429-451):
  - nfip_sfh_analysis.parquet (03);
  - data/reference/acs_income_reference.csv and data/reference/cpi_u_reference.csv;
  - fiar_unmatched_tracts_{BASIS}.csv (07);
  - data/raw/tab20_tract20_tract10_natl.txt and the CT relationship file (downloads);
  - data/processed/acs_analysis_{2023,2024}.parquet (06);
  - data/raw/`<basis raw income>`_{2023,2024}.parquet (04);
  - fiar_tract_{BASIS}_{2023,2024}.parquet (09);
  - all seven `<tree>`/primary/*.csv (09b:375-377);
  - `<tree>`/primary/sq1_primary_manifest.json.
- **writes**:
  - `<tree>`/robustness/r01, r01b, r02, r03, r04, r04_tract, r05, r07, r08, r06 *.csv (09b:380-391, 3089-3098). The local write_table skips empty frames, so a check with no rows writes no file (09b:2853-2863).
  - Manifest: `<tree>`/robustness/sq1_robustness_manifest.json (09b:2873).
  - Log: output/logs/sq1_robustness.log or sq1_robustness_B25119.log (09b:3228; sq1_core:550/555).
  - It deletes up to seven legacy data/processed/fiar_robustness_*.csv, fiar_concentration_full_sample.csv and fiar_panel_dispersion*.csv (09b:2826-2851, called 09b:3088).
  - It re-hashes the primary tree after the run (assert_primary_unchanged, 09b:3188).
- **runtime**: manifest `"runtime_seconds": 51.62` (output/tables/sq1/robustness/sq1_robustness_manifest.json:8). The B25119 run shows 47.61 (…/owner_income_B25119/robustness/sq1_robustness_manifest.json:8).
- **flags**: `--report-mode`, `--income-basis`, `--allow-dirty`, `--force` (09b:3208-3222). It calls require_clean_working_tree (09b:3147). The docstring RUN ORDER (09b:136-139) does not list `--force`. That is a missing detail, not a contradiction.
- **CONTRADICTIONS**:
  1. Mild. The heading reads "OUTPUT (robustness directory ONLY)" (09b:118), but the stage also deletes up to seven files under data/processed/ (09b:2826-2851). assert_robustness_only (09b:631) checks only what was written, not what was deleted. The data/processed deletions are not mentioned in the module docstring; only the function's own docstring (09b:2828-2833) records them.
  - Not contradictions, but the docstring INPUT block hard-codes B19013 paths (09b:99-100, 105), while the code is basis-parametrised (09b:350-362).

## 09c_FIAR_response_link.py
- **role**: pipeline stage. It is the SQ1 FIAR × coverage-response dose-response link, "NOT a robustness check" and national only (09c:4-17). It has a main at 09c:1398. Its `run_dose_response` is also reused by 14_casestudies (09c:19-22).
- **run order / prereqs**: 07, then 09 `--income-basis B19013`, then 09c (09c:61-66). It is B19013 only and asserted (09c:33-38, 195-210). It is primary pass only: `require_primary_run` (09c:1404). The staleness guard `assert_inputs_not_stale` (09c:1419-1420) uses depends_on to the matched_tract files and nfip (09c:344-354).
- **reads** (stage_inputs 09c:324-366):
  - data/processed/fiar_tract_B19013_{2023,2024}.parquet (09);
  - nfip_sfh_analysis.parquet (03; duckdb, 09c:751);
  - data/raw/tab20_tract20_tract10_natl.txt and data/raw/acs22_cousub22_tract22_st09.txt (read by core_geo);
  - 07 is loaded only for its in-force definition helpers (09c:68-73).
- **writes**, all under output/tables/sq1/primary/response/ (09c:302, 1215-1216, 1232-1234):
  - fiar_response_gradient.csv, fiar_response_association.csv, fiar_response_slope_diagnostics.csv;
  - fiar_response_slope_residuals.parquet, which is gitignored (.gitignore:91);
  - Manifest: output/tables/sq1/primary/response/sq1_response_link_manifest.json (09c:317).
  - Log: output/logs/sq1_response_link.log (09c:316, 1450).
- **runtime**: manifest `"runtime_seconds": 155.845` (output/tables/sq1/primary/response/sq1_response_link_manifest.json:8).
- **flags**: `--allow-dirty`, `--force` (09c:1438-1444). It calls require_clean_working_tree (09c:1411).
- **CONTRADICTIONS**:
  1. The `run_dose_response` docstring says *verbose* leaves "the computation, the two CSV writes and the return value" identical (09c:1308-1309). The function writes FOUR files: the two CSVs plus the slope-diagnostics CSV and the residual parquet (09c:1331-1332 → 1232-1234). That matters for contradiction 1 under 14_casestudies.py below.
  2. The committed manifest lists the residual export at `output/tables/sq1/response/fiar_response_slope_residuals.parquet` (manifest `outputs`, last entry). The code writes it to `output/tables/sq1/primary/response/` (09c:302, 1117-1128, 1233). The manifest and the current code disagree on this path. VERIFIED by reading the JSON.

## 09d_benchmark_appendix.py
- **role**: pipeline stage, appendix only. It is the supplementary Choi et al. (2024) mean-premium comparison and "does NOT state, restate … the H1 verdict" (09d:5-16). It has a main at 09d:1715.
- **run order / prereqs**: 07, then 09 `--income-basis B19013` (must succeed first), then 09b (optional, section D), then 09d (09d:100-107). It is primary pass only (09d:1719). It runs producer-input checks against 09's manifest, and against 09b's manifest only when a robustness table is present (09d:1740-1746). The basis is read back from the primary manifest (09d:322-346).
- **reads** (stage_inputs 09d:424-450):
  - fiar_tract_B19013_{2023,2024}.parquet;
  - output/tables/sq1/primary/01_sample_and_rr2_audit.csv and 03_benchmark_comparison_2024.csv (required);
  - output/tables/sq1/robustness/r02_*.csv and r03_*.csv (optional);
  - output/tables/sq1/primary/sq1_primary_manifest.json.
- **writes**:
  - output/tables/sq1/appendix/a01…a05 *.csv (09d:366-370, 1700-1704).
  - Manifest: output/tables/sq1/appendix/sq1_choi_appendix_manifest.json (09d:252).
  - Log: output/logs/sq1_choi_appendix.log (09d:253).
  - `--output-dir DIR` moves all seven files into DIR (09d:270-306, 1799-1805).
  - Upstream hashes are compared before and after the run (09d:674, 1777).
- **runtime**: manifest `"runtime_seconds": 5.219` (output/tables/sq1/appendix/sq1_choi_appendix_manifest.json:8).
- **flags**: `--report-mode`, `--allow-dirty`, `--force`, `--output-dir` (09d:1788-1805). It calls require_clean_working_tree (09d:1727).
- **CONTRADICTIONS**: none found. Missing details only:
  - The docstring INPUT block (09d:73-80) omits the primary manifest, which is read (09d:309-346) and declared (09d:448-449).
  - The header title is misspelled "09D_BENCHMARKAPPENDIX.PY" (09d:2).

## 09e_income_basis_comparison.py
- **role**: diagnostic stage in the chain. It compares the B19013 and B25119_owner denominators, "states NO hypothesis verdict … This file is a DIAGNOSTIC" (09e:15-21). It has a main at 09e:738.
- **run order / prereqs**: 09 with B19013 and 09 with B25119_owner must both succeed first (09e:93-97). It runs last in the chain (09e:99-102). It is primary pass only (09e:742). It runs producer-input checks on both primary manifests and 07's, plus assert_shared_inputs_agree (09e:760-766).
- **reads**: data/processed/fiar_tract_{B19013,B25119_owner}_{2023,2024}.parquet (stage_inputs 09e:255-265). 07 is loaded for its definitions (09e:154).
- **writes**:
  - output/tables/sq1/diagnostics/09e_income_basis_comparison.csv and 09e_income_basis_excluded_tracts.csv (09e:201-202, 779-780).
  - Manifest: output/tables/sq1/diagnostics/sq1_income_basis_manifest.json (09e:203).
  - Log: output/logs/sq1_income_basis_comparison.log (09e:204, 819).
- **runtime**: manifest `"runtime_seconds": 32.476` (output/tables/sq1/diagnostics/sq1_income_basis_manifest.json:8).
- **flags**: `--report-mode {summary,full}`, `--allow-dirty`, `--force` (09e:804-815). It calls require_clean_working_tree (09e:750).
- **CONTRADICTIONS**:
  1. The docstring says "B25119_owner instead falls back to an AREA-WEIGHTED AVERAGE of its successors' medians … 07_acs_nfip_match.py says so in its own docstring" (09e:36-39). Three places say the opposite:
     - The code's own manifest text says B25119_owner "receives no vintage reconstruction (07_acs_nfip_match VINTAGE_RESCUE_BASES): its retired-key tracts are absent from its file" (09e:690-694).
     - 07 restricts rescue to `VINTAGE_RESCUE_BASES = {"B19013"}` and calls the area-weighted estimator "withdrawn" and "not used" (07:538-543, 1219-1220, 1259).
     - 09's sample definition says the same (09:439-442).
  The docstring's "CONFOUND" section (09e:22-47) therefore describes an estimator that no longer runs. The code's NOTE_CONFOUND_ZERO_BY_CONSTRUCTION (09e:188-192) reflects the current behaviour.

## sq1_core.py
- **role**: library, imported only. It is the "pure, side-effect-free helpers shared by the SQ1 scripts" with no main and no `__main__` (sq1_core:1-3, 45-70). Its import contract says it reads no file and prints nothing (sq1_core:66-70).
- **run order / prereqs**: n/a.
- **reads / writes**: none. It defines:
  - the filename templates (sq1_core:525-529);
  - the per-basis output tree and log names (`_BASIS_TREE`/BasisPaths, sq1_core:546-711), which 09 and 09b use for every path.
- **runtime**: not stated. **flags**: none.
- **CONTRADICTIONS**:
  1. The "used by" list names 09, 09b, 09c, 09d, 09e and one test (sq1_core:36-43). Two more stages also import it: 03b_counting_unit_diagnostic.py:115 (`from sq1_core import CBO_…`) and 13_figures.py:1140 (`import sq1_core`). The layering rule in core_io.py:21 ("ONLY SQ1 stages (09, 09b, 09c, 09d, 09e) may import sq1_core") is also contradicted by those two imports. This is a cross-module finding; the rule text is in core_io.

## 11_SQ3_equity.py
- **role**: pipeline stage. It is SQ3 equity, H4-H7 with standard models (11:1-12). It has a main at 11:609. Importing it "reads no file, prints nothing" (11:71-74).
- **run order / prereqs**: there is no RUN ORDER section. The prereqs come from stage_inputs (11:599-606): 06, 04b, 10_SQ2_indicators (DYN_PRODUCER, 11:137) and the fiar tract file. It uses `assert_inputs_not_stale` (11:619). There is no `require_primary_run`.
- **reads**:
  - data/processed/acs_analysis_2024.parquet;
  - data/processed/acs_race_2024.parquet;
  - data/processed/dyn_panel_tract.parquet;
  - data/processed/fiar_tract_B19013_2024.parquet (11:94-97, 624-627).
- **writes**:
  - output/tables/sq3/primary/sq3_coefficients.csv, sq3_diagnostics.csv, sq3_h7_misclassification.csv, sq3_sample.csv (11:100-106, 676-679).
  - Figures in output/figures/sq3/: diagnostics/{hyp}_{outcome}.png for each model (11:666-667), plus sq3_H7_misclassification.png, sq3_H4_poverty.png, sq3_H5_poverty.png and sq3_H6_shares.png (11:681-690).
  - Manifest: output/tables/sq3/primary/sq3_manifest.json (11:107, 709).
  - Log: output/logs/11_SQ3_equity.log (11:102, 728).
- **runtime**: manifest `"runtime_seconds": 8.691` (output/tables/sq3/primary/sq3_manifest.json:8).
- **flags**: `--allow-dirty`, `--force` (11:717-724). It calls require_clean_working_tree (11:616).
- **CONTRADICTIONS**:
  1. stage_inputs declares fiar_tract_B19013_2024.parquet with `produced_by="07_acs_nfip_match.py"` (11:605). That file is written by 09_SQ1_national.py (09:2873-2876; 09:119-121). 09c:359, 09d:436-438 and 14:1941-1944 all declare 09 as its producer. The declared producer is wrong.

## 14_casestudies.py
- **role**: pipeline stage, appendix. It holds the illustrative FL vs AZ/IL case studies, "not a core subquestion" (14:3-10). It has a main at 14:1956. There is no console tee: it logs through `logging` (14:2143-2148).
- **run order / prereqs**: 07 → 08_NRI → 09 → 10_SQ2_indicators → 14 → 14b. 10_SQ2_threshold is not an input (14:125-128). It is primary pass only (14:1972). It uses `assert_inputs_not_stale` (14:1988-1989). It loads 09c (14:169) and 10_SQ2_indicators (14:215) as modules, and imports sq2_core (14:204).
- **reads**:
  - Declared in stage_inputs (14:1923-1953): data/processed/dyn_panel_tract.parquet (10_SQ2_indicators), fiar_tract_B19013_{2023,2024}.parquet (09), nri_flood_index_tract.parquet and nri_flood_index_state.parquet (08). None is optional.
  - Undeclared, read through 09c's run_dose_response (14:1605): nfip_sfh_analysis.parquet and the two Census geography files in data/raw.
- **writes**:
  - In output/tables/casestudies/fl_az_il/: casestudies_flazil_flood_risk_profile.csv, fiar_h4_state_rank_summary.csv, fiar_h4_fl_az_il_rank_test.csv, fiar_h4_state_rank_levels_ci.csv, fiar_h4_state_rank_eal_corr.csv, dyn_fl_az_il.csv, and the 01_/02_/03_ report tables (14:2019-2056, 1876-1893).
  - Through 09c, in output/tables/sq1/primary/response/: fiar_response_gradient_flazil.csv and fiar_response_association_flazil.csv (14:1493-1496).
  - Manifest: output/tables/casestudies/fl_az_il/casestudies_manifest.json (14:378).
  - Logs: output/logs/casestudies_fl_az_il_detailed.log and casestudies_fl_az_il_summary.txt (14:396-398, 1993-1996).
- **runtime**: manifest `"runtime_seconds": 66.817` (output/tables/casestudies/fl_az_il/casestudies_manifest.json:8).
- **flags**: `--allow-dirty`, `--force` only (14:2135-2142). There is no `--report-mode`: REPORT_MODE is a module constant (14:449). It calls require_clean_working_tree (14:1984).
- **CONTRADICTIONS**:
  1. **Overwrites a 09c output.** 14 redirects only GRADIENT_FILENAME and ASSOCIATION_FILENAME (14:1493-1496, 1601-1604) and then calls `_SQ1.run_dose_response` (14:1605). That function unconditionally writes SLOPE_DIAGNOSTICS_FILENAME and SLOPE_RESIDUALS_FILENAME, which are not redirected (09c:1331-1332, 1232-1234). A 14 run therefore overwrites the tracked output/tables/sq1/primary/response/fiar_response_slope_diagnostics.csv, and the gitignored residual parquet, with FL/AZ/IL-scope rows.
     - The docstring says 09c writes only the two *_flazil files on 14's behalf (14:110-112). 14's manifest lists only those two (casestudies_manifest.json `outputs`).
     - VERIFIED from code, not executed. The committed CSV is currently NATIONAL-only: 8 rows, scope {NATIONAL}. That is consistent with 09c having run last (09c manifest executed 2026-09-25T12:17:10 vs 14 at 12:08:43). The documented run order puts 14 after 09c, which would leave state rows in 09c's file.
  2. The docstring and a comment name 09_SQ1_national.py as the dose-response source (14:56 "09_SQ1_national.py's FIAR x coverage-response link"; 14:78-79 "09_SQ1_national.run_dose_response"). The code loads 09c (14:169, 1577).
  3. The docstring says the "SQ2 threshold pipeline (10_SQ2_threshold.main() …) has its console output redirected into the detailed log file" (14:79-81). The comment at 14:2016 says "The reused SQ1 dose-response and SQ2 threshold pipelines run here". The code never calls 10_SQ2_threshold: that caller "went away with the per-state Hansen arm" (14:726), and "10_SQ2_threshold is NOT an input" (14:128).
  4. The retired coastal/inland file is described as runnable: "Run it separately when the coastal/inland results are needed" (14:33-34) and "The COASTAL vs INLAND cut is a separate file — run 11_SQ3_coastal_inland.py (retired 2026-08-14)" (14:1965-1966). The same docstring says the file was "RETIRED and deleted" (14:30), and it is not in src/.
  5. `_load_dyn_panel` says a missing dyn panel returns None and "each contrast can be skipped gracefully" (14:1853-1866). stage_inputs declares the panel non-optional (14:1936-1939), and `validate_inputs` (14:1987) runs first. So a missing panel raises before the loader is reached.
  6. A comment says "The physical output filenames keep the fixed "*_flaz" / "sq3_flaz" stems" (14:319-322). The code builds every name from the `flazil`/`fl_az_il` slug (14:344-345, 348-368).
  - Minor text defects: "RENAMED 2026-08-14, from 14_casestudies.py" names itself as its own predecessor (14:6). "the tree moved from output/tables/casestudies/ to output/tables/casestudies/" gives the same path twice (14:387-388).

## 14b_casestudies_robustness.py
- **role**: pipeline stage, appendix. It is the robustness companion to 14, and the only check is NRI tsunami inclusion (14b:9-23). It has a main at 14b:343. There is no console tee: it logs through `logging` (14b:473-478).
- **run order / prereqs**: the docstring gives "07 → 09 → 10_SQ2_indicators → 11_SQ3_statecomparison → 11b_SQ3_robustness" (14b:56). The in-code error message gives "08_NRI.py -> 09_SQ1_national.py -> 10_SQ2_indicators.py -> 14_casestudies.py -> 14b_casestudies_robustness.py" (14b:183-184). It is primary pass only (14b:358). It uses `assert_inputs_not_stale` (14b:388-389).
- **reads**: all of 14's stage_inputs, reused (14b:375): dyn_panel_tract, fiar_tract_B19013_{2023,2024}, nri_flood_index_{tract,state}.parquet. It adds output/tables/casestudies/fl_az_il/fiar_h4_state_rank_summary.csv, which is required and produced by 14 (14b:376-386).
- **writes**:
  - output/tables/casestudies/fl_az_il/06_tsunami_robustness_ranks.csv and 06_tsunami_robustness_correlation.csv (14b:133-134, 419-426).
  - Manifest: output/tables/casestudies/fl_az_il/casestudies_robustness_manifest.json (14b:142).
  - Logs: output/logs/casestudies_fl_az_il_robustness.log and casestudies_fl_az_il_robustness_summary.txt (14b:135-136, 393-396).
- **runtime**: manifest `"runtime_seconds": 1.029` (output/tables/casestudies/fl_az_il/casestudies_robustness_manifest.json:5).
- **flags**: `--allow-dirty`, `--force` (14b:465-472). It calls require_clean_working_tree (14b:373).
- **CONTRADICTIONS**:
  1. The docstring's run order (14b:56) names two scripts that do not exist, 11_SQ3_statecomparison and 11b_SQ3_robustness, and omits 08_NRI. The code's own message (14b:183-184) gives 08 → 09 → 10 → 14 → 14b. Stale names also appear at 14b:125 ("11_SQ3_statecomparison.state_rank_summary_path") and 14b:368 ("This report READS 11's output"); the output meant is 14's.
  2. The docstring INPUT block (14b:35-43) lists three files. The code validates every input of 14 as non-optional (14b:375-387), so the dyn panel and both fiar_tract files are also hard requirements.
  3. The code docstrings say a missing 08_NRI artefact makes the section "genuinely optional" and "skips the whole section" (14b:203-206, 350-351, 208-211). Both NRI parquets are non-optional in `_CS.stage_inputs` (14:1946-1950), and `validate_inputs` (14b:387) raises before `compute_tsunami_robustness` runs. The skip path cannot be reached from main.
  4. A comment says "BOTH flood-EAL margins are recomputed here from the raw NRI" (14b:251). The code reads 08's prepared parquet (14b:215-216), and the module states they are "never re-derived from the raw CSV" (14b:119-120).

## 15_nfip_long_run_policy_count.py
- **role**: pipeline stage, descriptive context. It builds the national NFIP policies in force 2009-2025, "No hypothesis is tested here" (15:1-7). It has a main at 15:954.
- **run order / prereqs**: none upstream in the repository. The only declared input is the raw extract, with empty depends_on (15:266-278). 07 is loaded for the in-force predicate (15:141). It is primary pass only (15:962). It requires snapshot mode (15:965, 315). It needs network access to the OpenFEMA API unless `--no-api` or `--offline` is given (15:1021-1024).
- **reads**:
  - data/raw/FimaNfipPoliciesV2.parquet (15:171; duckdb).
  - The OpenFEMA v2 API, cached at data/raw/openfema_v2_api/nfip_snapshot_partitions.json (15:248-249, 1023).
  - Undeclared: output/tables/pipeline/nfip_long_run/feasibility_2000_2025/annual_policy_snapshot_counts_2000_2025.csv, used for the reproduction check, which STOPs on any mismatch (15:1206-1222).
- **writes**:
  - Nine CSVs in output/tables/pipeline/nfip_long_run/ (15:1266-1286).
  - The figure output/figures/diagnostics/nfip_policies_in_force_2009_2025.png (15:159, 1288-1290).
  - Manifest: output/tables/pipeline/nfip_long_run/nfip_long_run_policy_count_manifest.json (15:156, 1396), with a duplicate copy as provenance.json in the same directory (15:1398).
  - Log: output/logs/nfip_long_run_policy_count.log (15:155, 1433).
- **runtime**: the docstring says a cached re-run "resumes rather than restarts and costs seconds" (15:109-110). The manifest shows `"runtime_seconds": 981.805` (output/tables/pipeline/nfip_long_run/nfip_long_run_policy_count_manifest.json:5).
- **flags**: `--allow-dirty`, `--force`, `--no-api`, `--offline`, `--api-all-years` (15:1410-1428). It calls require_clean_working_tree (15:967). The docstring RUN block does not mention `--offline` or `--force`.
- **CONTRADICTIONS**:
  1. The manifest text says the local extract's role is "cross-check for 2009-2024" (15:1366). The docstring (15:87-89) and the code (15:1114-1120, "2009-2024 come from the local extract") make the local extract the SOURCE for 2009-2024. The API is the cross-check (`--api-all-years`, 15:96-101).
  - Missing detail, not a contradiction: the OUTPUT block (15:36-49) omits the figure (written outside that directory), the stage manifest and the log. The INPUT block (15:21-28) omits the feasibility CSV the reproduction gate reads.
  - HYPOTHESIS, for the author: the docstring and hard-coded strings (15:24, 90, 1005, 1140, 1155, 1366) describe the local extract as "right-censored at approx 2025-09". The committed manifest (executed 2026-08-19) hashes the extract as sha256 7f7a1b27…. Project memory records a 2026-08 re-pull with a different sha256 (99926636…) that covers 2025. If that re-pull is now in data/raw, those strings are stale, and the reproduction gate (15:1206-1222) may STOP. This cannot be checked here: data/raw/ does not exist in this worktree.
