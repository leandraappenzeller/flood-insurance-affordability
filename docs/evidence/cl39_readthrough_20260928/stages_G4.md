# CL-3.9 stage survey, group G4 (READ-ONLY; HEAD a4a38c8)

Modules: sq2_core, sq2_hls, sq2_hls_mc, sq2_hls_diagnostics, sq2_slopes, sq2_eta_diagnostics,
sq2_trim_diagnostic, sq2_validate_hansen, sq2_build_durlauf_johnson, core_io, core_stats.
All paths repo-relative; `src/` omitted in file:line cites.

Cross-cutting fact: NONE of the eleven modules calls `core_io.require_clean_working_tree`, and none
has `--allow-dirty` or `--force` (grep over sq2_*.py, core_stats.py: no hits for
require_clean / allow.dirty / --force). Every numbered stage 00-15 in src/ does call it.

---

## sq2_core.py
- role: library (imported only). "the SINGLE canonical definition of ..." (sq2_core.py:4); "WHY THIS FILE CARRIES NO PIPELINE NUMBER ... it is not a stage, it produces no artefact" (:103-111). No `main`, no `__main__`.
- run order / prerequisites: none as a stage. Import executes 07_acs_nfip_match.py via core_io.load_sibling (:65-70, :146). `aggregate_outcome_year*` need the NFIP analysis parquet passed in by the caller.
- reads: only when CALLED: `aggregate_outcome_year` reads the NFIP parquet it is given (read_parquet in DuckDB SQL, :324; callers pass data/processed/nfip_sfh_analysis.parquet); `aggregate_outcome_year_ct_harmonised` additionally hands a crosswalk + CT relationship file to core_geo (:421-422).
- writes: nothing (:74-75). Prints one line per aggregated year (:336-337).
- runtime: not stated.
- flags: none. No require_clean_working_tree / --allow-dirty / --force.
- CONTRADICTIONS:
  1. "used by ... 11_SQ3_equity.py SQ3 equity models (the outcome aggregation), reached through the sq3_* cores" (sq2_core.py:99-100) and "sq3_equity_compat._h6_risk_controls" as the second opt-in caller (:389-398) vs code: no sq3_*.py exists in src/, and 11_SQ3_equity.py:68 says "Imports core_io only. No sq1_core, no sq2_core". Actual importers (grep): 10_SQ2_indicators, 10_SQ2_threshold, 14_casestudies (+ tests).
  2. Layering list "ONLY SQ2 / SQ3 stages (10, 10b, 11, 11b, 11c, 11e, 14) ... may import sq2_core" (:49) disagrees with the same rule in core_io.py:22 and core_stats.py:28 ("10, 10b, 11, 11b, 12, 12b"); 11b/11c/11e/12/12b do not exist in src/.
  3. mwu_normal_approx: "both 11er files (state comparison and coastal/inland, PARTS 2B and 2C alike) call it here" (:756-757) vs code: 11_SQ3_coastal_inland is retired (:28, :98) and the only src caller is 14_casestudies.py:207.

## sq2_hls.py
- role: library that is ALSO runnable for one artefact. "A LIBRARY THAT CAN ALSO BE RUN. `sq2_hls` is imported by the later HLS parts for its primitives; this entry point exists so that the one artefact Part B owns is produced by the same module" (sq2_hls.py:785-788). Imported by 10_SQ2_threshold.py:88 (Stage 2b: load_mandatory_points + hls_confidence_set, 10_SQ2_threshold.py:4310-4313), 10e_SQ2_slopes.py:121, 13_figures.py:240, sq2_hls_mc, sq2_hls_diagnostics.
- run order / prerequisites: main() loads 10_SQ2_threshold as a library and builds the panel from data/processed (:800-812), so 03 (nfip_sfh_analysis), 06 (acs_analysis), 09 (fiar_tract) must have run. main() must run BEFORE 10_SQ2_threshold's Stage 2b: load_mandatory_points raises "Run sq2_hls.main() (Part B) before Stage 2b." (:937-940).
- reads (main): data/processed/fiar_tract_B19013_{2023,2024}.parquet, data/processed/nfip_sfh_analysis.parquet, data/processed/acs_analysis_2023.parquet, data/raw/tab20_tract20_tract10_natl.txt + the CT relationship file (input list :868-874; names from 10_SQ2_threshold.py:269-281; years from core_io.run_context). proc_dir = repo data/processed via tr.resolve_out_dirs("final", base_dir) (:802-803). load_mandatory_points reads output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv (:936). Algorithm reference docs/sq2_hls_grid_bootstrap_algorithm.md (cited only).
- writes (main): output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv (:686-687, :856-858); manifest output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points_manifest.json via stage_manifest/write_manifest (:680-681, :875-906); ALSO an undeclared side file %TEMP%/hls_partB_diag.csv (:860-861), not listed in the manifest outputs (:882-883). No log file.
- runtime: committed manifest records "runtime_seconds": 36.341 (output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points_manifest.json, executed 2026-09-14). Docstring: not stated.
- flags: none (main() takes no argv; :782, :910-911). No require_clean_working_tree / --allow-dirty / --force.
- CONTRADICTIONS:
  1. Writer/reader root mismatch: main() writes the CSV under core_io.run_root() (:856), but the only production reader, 10_SQ2_threshold.py:4307-4311, passes the REPO root to load_mandatory_points (:936 joins base_dir). Under FIA_PAIR/FIA_UNIVERSE the artefact is written into pairs/... or universes/... while Stage 2b reads the primary one. Likewise main()'s proc_dir is repo data/processed (:802-803), not the pass tree. (Code vs code; no docstring claims otherwise.)
  2. Module docstring "WHAT PART A PROVIDES" (:13-22) describes only Part A; Part B (main, :782) and Stage 2b (:914-1194) are not mentioned. Missing detail rather than contradiction; noted only.

## sq2_hls_mc.py
- role: one-off diagnostic, runnable. "ARCHIVED METHOD EVIDENCE, NOT A PIPELINE STAGE (CL-1 B3, 2026-09-16). Nothing in the pipeline imports this module's results; its committed coverage table ... is the validation record A.7 cites, and docs/decisions_sq2.md says it is not re-run." (sq2_hls_mc.py:5-8). Imported as a library by sq2_hls_diagnostics.py:68.
- run order / prerequisites: none upstream (simulation). Asserts the 30 literal cells against docs/sq2_hls_grid_bootstrap_algorithm.md by checksum before any arithmetic (:595-598, :178-192).
- reads: docs/sq2_hls_grid_bootstrap_algorithm.md (:152, :186).
- writes: output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_coverage.csv (:527-528, :667-669); manifest output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_manifest.json (:529-530, :677-732). Both under core_io.run_root(). No log.
- runtime: docstring "at n = 23,000 a replication costs ~9 s, so 1,000 would be 2.6 h" (:517-518); committed manifest "runtime_seconds": 9915.851 (output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_manifest.json, executed 2026-08-21).
- flags (hand-parsed argv, not argparse; :581-589): `--trim <float>`, `--r <int>`, `--cells <list>`, `--no-large-n`. No require_clean_working_tree / --allow-dirty / --force.
- CONTRADICTIONS:
  1. main() docstring: "`--r` and `--cells` exist so a single cell can be rerun from its own recorded seed without rerunning the other twenty-nine" (:576-577) vs code: `--cells` matches on design+n ("%s%d", :603-605), which selects 4 cells for designs A/B (phi x gamma0) and 2 for C, not one; and the run then OVERWRITES the whole coverage CSV and manifest with only the selected rows (:666-669, :731-732).
  2. (Self-flagged history, not counted) "This project uses leave-one-out CV on the r2 regression instead" (:20-25) and "the scale estimator and its CV bandwidth come from sq2_hls" (:16) vs the rule-of-thumb bandwidth actually used; the docstring itself says to read these paragraphs as history (:9-11), and the manifest says CV "is retained in sq2_hls but not called" (:709-712).

## sq2_hls_diagnostics.py
- role: one-off diagnostic, runnable. "A ONE-OFF DIAGNOSTIC, NOT A PIPELINE STAGE. It carries no stage number, no other module imports it, and nothing downstream reads what it writes. ARCHIVED METHOD EVIDENCE (CL-1 B3, 2026-09-16)" (sq2_hls_diagnostics.py:4-7).
- run order / prerequisites: none upstream (simulation via sq2_hls_mc). Default invocation only VALIDATES committed CSVs against their manifests' csv_sha256 (:30-40, :401-421).
- reads: default: the three committed CSVs + their manifests under output/tables/sq2/diagnostics/hls_mc/ (:405-414). `--run`: docs/sq2_hls_grid_bootstrap_algorithm.md recorded as input (:378-379).
- writes (only with --run): output/tables/sq2/diagnostics/hls_mc/{e7_grid_resolution,e8_bandwidth_constant,e9_step2_multiplier}.csv and each `<name>_manifest.json` (:70, :74-76, :365-398). Written under base_dir = repo root (:426, :369), NOT RUN_ROOT. No log.
- runtime: "Re-running the three diagnostics costs about seven hours" (:30-31). Committed E7/E8/E9 manifests record "runtime_seconds": NaN.
- flags (hand-parsed; :425-429): none (validate), `--run {e7|e8|e9|all}`, `--r <int>`. No require_clean_working_tree / --allow-dirty / --force.
- CONTRADICTIONS:
  1. The module comment says the RUN_ROOT constant exists because "this stage's data/processed, output/tables and output/logs move under the pass or universe tree" (:62-66), but RUN_ROOT is never used; write_artefact and validate join base_dir (repo root) (:369, :406, :426).
  2. "no other module imports it" (:4-5) vs tests/test_sq2_hls_diagnostics.py:25 (`import sq2_hls_diagnostics as D`). Minor (a test, not a pipeline module).

## sq2_slopes.py
- role: library (imported only). Driven by 10e_SQ2_slopes.py ("The logic lives in src/sq2_slopes.py and this file only drives it", 10e_SQ2_slopes.py:30; `import sq2_slopes as slopes`, 10e:82). No main, no `__main__`.
- run order / prerequisites (for its runner 10e): 10_SQ2_threshold --mode final (summary, HLS set/grid, per-cell intermediates), which needs sq2_hls.main() first. Loads 10_SQ2_threshold as a library (sq2_slopes.py:197-205).
- reads: per-cell data/processed/threshold_h3_lr_profile_{stem}.parquet (:94, :248-249) and data/processed/threshold_h3_panel_{stem}.parquet (:95, :410-412), stem = `{outcome}_{threshold_variable}_{specification}` from 10's intermediates_stem (:208-216); CSVs handed in by the caller through read_exact (round-trip floats, :175-185): output/tables/sq2/primary/threshold_h3_{summary,hls_set,hls_grid}.csv (per 10e_SQ2_slopes.py:42-44).
- writes: nothing itself. Defines the artefact names 10e writes: threshold_h3_slopes_over_set.parquet, threshold_h3_slopes_summary.csv, threshold_h3_second_threshold.csv (:80-84) + header comments (:113-168). 10e writes them to output/tables/sq2/primary/ with manifest output/tables/sq2/primary/sq2_slopes_manifest.json and log output/logs/sq2_slopes.log (10e_SQ2_slopes.py:50-56, :91-92).
- runtime: not stated in sq2_slopes.py. (10e's committed manifest output/tables/sq2/primary/sq2_slopes_manifest.json records "runtime_seconds": 345.313 - that is 10e's run.)
- flags: none (library). No require_clean_working_tree (10e has --allow-dirty per 10e_SQ2_slopes.py:61).
- CONTRADICTIONS:
  1. Stale cross-reference: "See the note at 13_figures.py:6545" (sq2_slopes.py:64) and "(13_figures.py:6545)" (:182). 13_figures.py has 3826 lines; the round-trip reader it refers to is 13_figures.py:3153-3157 (`_read_exact`).

## sq2_eta_diagnostics.py
- role: one-off diagnostic, runnable. "STANDALONE DIAGNOSTIC. Not a pipeline stage: it carries no numeric prefix, is never invoked by a stage, and NOTHING downstream reads what it writes." (sq2_eta_diagnostics.py:5-7).
- run order / prerequisites: "Every input is READ from a frozen artefact of `10_SQ2_threshold.py --mode final`" (:36-37, :110). Loads 10 as a library (:578).
- reads: data/processed/threshold_h3_panel_{CER,CDI,DII}_FIAR_bivariate.parquet, data/processed/threshold_h3_residual_diagnostics_{outcome}_FIAR_bivariate.parquet, data/processed/threshold_h3_lr_profile_{outcome}_FIAR_bivariate.parquet (:120-129), read from BASE_DIR (repo root) (:233, :246-248, :588).
- writes: output/tables/sq2/diagnostics/eta_bandwidth/sq2_eta_bandwidth_{outcome}.csv (via core_io.write_table, :593-594), output/figures/diagnostics/sq2_eta_diag_{outcome}.png (:595-597), manifest output/tables/sq2/diagnostics/eta_bandwidth/sq2_eta_diagnostics_manifest.json (:146, :605-626). Tables+manifest under RUN_ROOT (:582), figures under BASE_DIR (:583). No log.
- runtime: committed manifest "runtime_seconds": 4.873 (executed 2026-09-15). Docstring: not stated.
- flags (argparse, :571-574): `--outcomes` (default "CER,CDI,DII"). No require_clean_working_tree / --allow-dirty / --force.
- CONTRADICTIONS:
  1. Module comment: "Identical to BASE_DIR unless FIA_PAIR or FIA_UNIVERSE is set, in which case this stage's data/processed, output/tables and output/logs move under the pass or universe tree" (:103-106) vs code: inputs under data/processed are read from BASE_DIR (:233 default base_dir=BASE_DIR, :588), so under a pass it reads primary intermediates and writes pass-tree tables.

## sq2_trim_diagnostic.py
- role: one-off diagnostic, runnable. "STANDALONE DIAGNOSTIC. Not a pipeline stage: it carries no numeric prefix, is never invoked by a stage, and NOTHING downstream reads what it writes." (sq2_trim_diagnostic.py:5-6).
- run order / prerequisites: "10_SQ2_threshold.py --mode final -> 10b_SQ2_robustness.py -> sq2_trim_diagnostic.py" (:91-99); raises if the `trim_0.15_legacy` row is missing, naming 10b (:223-230).
- reads: data/processed/threshold_h3_panel_{outcome}_FIAR_bivariate.parquet (:148-150, :196), output/tables/sq2/robustness/threshold_h3_robustness.csv row `trim_0.15_legacy` (:151-152, :157, :223-224); both under RUN_ROOT. Loads 10 as a library (:181-187).
- writes (unless --no-write): output/tables/sq2/diagnostics/trim/sq2_trim_sse_profile_{CER,CDI,DII}.parquet, .../trim/sq2_trim_local_minima.csv, .../trim/sq2_trim_sensitivity.csv (under RUN_ROOT, :137, :550-554); output/figures/diagnostics/sq2_trim_lr_profile.png (under BASE_DIR, :138, :555). NO manifest, no log.
- runtime: not stated.
- flags (argparse, :562-566): `--no-write`. No require_clean_working_tree / --allow-dirty / --force.
- CONTRADICTIONS:
  1. "Every number starts from the FROZEN panels data/processed/threshold_h3_panel_{CER,CDI,DII}.parquet" (:76-77) vs code reading threshold_h3_panel_{outcome}_FIAR_bivariate.parquet (:148-150). The outcome-only filenames no longer exist as a producer spelling (10_SQ2_threshold.py:3094, :3112-3133).
  2. Stale line cite "the primary model is bivariate (10:3081)" (:194-195); 10_SQ2_threshold.py:3081 is inside the HLS-set header string, not the model specification.

## sq2_validate_hansen.py
- role: one-off diagnostic / external validation, runnable. "NO PIPELINE DIGIT in the filename, deliberately: this script has no position in the data-dependency order" (sq2_validate_hansen.py:13-14). Loads 10_SQ2_threshold as a library (:429, :684).
- run order / prerequisites: sq2_build_durlauf_johnson.py first: "Missing {REF_CSV}. Build it first: python src/sq2_build_durlauf_johnson.py" (:216-218).
- reads: data/reference/dur_john_python.csv (:103, :219) and its manifest data/reference/dur_john_python.manifest.json (:104, :222-231); hansen/dur_john.dat (hashed for the manifest check and recorded, :105, :227, :481, :698).
- writes: `--emit legacy` (default): output/tables/sq2/diagnostics/hansen_replication/hansen_replication.csv + hansen_replication.manifest.json (bespoke json.dump, NOT stage_manifest; :106-108, :762-768, :467-488). `--emit validation`: output/tables/sq2/diagnostics/hansen_validation/hansen_validation.csv (with header comment) + hansen_validation_manifest.json via stage_manifest/write_manifest (:142-145, :690-732). Both under RUN_ROOT. No log.
- runtime: committed legacy manifest "runtime_seconds": 39.265886100009084 (mode "final", n_boot 1000); validation manifest "runtime_seconds": 3.054 (executed 2026-08-24). Docstring: not stated.
- flags (argparse, :786-799): `--mode {smoke,final}` (default smoke; legacy only; n_boot 200/1000, :428), `--emit {legacy,validation}` (default legacy), `--n-boot <int>` (validation only). No require_clean_working_tree / --allow-dirty / --force.
- CONTRADICTIONS:
  1. "(it reads only `data/reference/`)" (:14) vs code also opening hansen/dur_john.dat to hash it (:227 in load_reference, :481, :698, :705).

## sq2_build_durlauf_johnson.py
- role: one-off builder, runnable (reference-data prep for sq2_validate_hansen). "NO PIPELINE DIGIT ... it reads `hansen/` and writes `data/reference/`, touching no analysis stage" (sq2_build_durlauf_johnson.py:8-10).
- run order / prerequisites: none; needs tracked hansen/dur_john.dat (:104-110). Must precede sq2_validate_hansen.py.
- reads: hansen/dur_john.dat (:75, :111).
- writes: data/reference/dur_john_python.csv (:76-77, :209-210); data/reference/dur_john_python.manifest.json (bespoke json.dump, not stage_manifest; :78, :213-241). Written under BASE_DIR (repo root, :205). No log. Raises before writing if the row count != 96 (:183-189).
- runtime: not stated (manifest has no runtime field).
- flags: none (no argparse). No require_clean_working_tree / --allow-dirty / --force.
- CONTRADICTIONS: none found.

## core_stats.py
- role: library (imported only). "the neutral numerical layer" (core_stats.py:2); import contract: no print/IO at import (:111-116). No main.
- run order / prerequisites: none. national_income_tercile_cuts needs the baseline fiar_tract file and says "run `python src/09_SQ1_national.py` first" (:301-306) (correct: 09 writes fiar_tract, 09_SQ1_national.py:2875).
- reads: only when called: the fiar_tract parquet passed to national_income_tercile_cuts (columns median_hh_income, n_policies; :308), lru_cached by path (:257).
- writes: nothing.
- runtime: not stated.
- flags: none.
- CONTRADICTIONS:
  1. "Three stages in three question-families call it - 09c (SQ1), the threshold family (SQ2) and 11b_SQ3_robustness (SQ3)" (:97-98) vs code: 11b_SQ3_robustness.py does not exist; only 09c_FIAR_response_link.py:609 and 10_SQ2_threshold.py:3770 call morans_i_block_residuals.
  2. national_income_tercile_cuts "Consumers: ... 14_casestudies.py" (:283-285) vs code: 14_casestudies.py contains no reference to the tercile cut (grep "tercile" empty); callers are 10_SQ2_indicators.py and 10_SQ2_threshold.py.
  3. Layering list "(10, 10b, 11, 11b, 12, 12b) may import sq2_core" (:28) vs actual importer 14_casestudies.py:204 (not listed) and non-existent 11b/12/12b; also disagrees with sq2_core.py:49.
  4. "sq3_h7_core.py ... spell no B19001 table of their own ... sq3_h7_core its edge arrays" (:206-209, :227-228) - sq3_h7_core.py does not exist in src/.

## core_io.py
- role: library (imported only). "the neutral provenance and I/O layer" (core_io.py:2); import contract (:62-66). No main.
- run order / prerequisites: none.
- reads: only when called (hashing inputs, git subprocesses, data/provenance.json if present :718-721, data/reference/cpi_u_reference.csv via load_cpi_u :1154, :1190).
- writes: only when called: write_table (CSV, :1077-1096), write_manifest (JSON, :1129-1136), Tee log (:751-780).
- runtime: not stated.
- flags: none itself; provides the guards behind the stages' `--allow-dirty` / `--force`.
- CONTRADICTIONS:
  1. Layering rule "ONLY SQ2/SQ3/SQ4 stages (10, 10b, 11, 11b, 12, 12b) may import sq2_core" (:22) vs actual importer 14_casestudies.py:204 and non-existent 11b/12/12b; disagrees with sq2_core.py:49. "stages (00-13)" (:18, :20) while stages 14, 14b, 15 exist and import core_io.

### core_io: the requested specifics
- require_clean_working_tree(base_dir, allow_dirty, script_label) (core_io.py:594-639): calls git_state (:611); records `allow_dirty_flag` (:613). git unavailable -> returns state with reproducibility_status "UNKNOWN ..." (:615-619, does not raise). Clean -> "clean working tree ..." (:621-624). Dirty and allow_dirty -> returns with "DIRTY working tree, permitted by --allow-dirty ... must not be cited as reproducible from that commit" (:626-631). Dirty and not allow_dirty -> RuntimeError "[label] refusing to run: the git working tree is dirty ... Commit or stash the changes, or pass --allow-dirty" (:633-639). Bypass flag: `--allow-dirty` (the stage passes it as allow_dirty). "Dirty" excludes UNTRACKED files under ARTEFACT_TREES = ("output/", "data/", "pairs/", "universes/") (:366-377, :572-581); a modified/deleted tracked file anywhere, or an untracked file elsewhere, still counts (:374-376, :568-571).
- How --allow-dirty and --force are meant to be used (docstrings):
  - `--allow-dirty`: deliberate override of the clean-tree refusal; the returned state lets "the caller ... record in its manifest both whether the tree was dirty and whether the run was explicitly permitted to proceed anyway" (:607-609); artefact trees are excused so "the chain could never run without --allow-dirty" is avoided (:366-369, :564-567).
  - `--force` (two guards): assert_inputs_not_stale (:834-893) refuses when a StageInput's depends_on file has a newer mtime, "Pass --force to run anyway (the manifest will record that these inputs were stale)" (:890-891); returns the stale records "so a --force run records in its manifest exactly what it overrode" (:851-852), carried by stage_manifest(stale_inputs=...) as `stale_inputs_overridden` (:1038, :1069). assert_producer_inputs_current (:927-1020) re-hashes every file the producer manifest recorded under /inputs; "changed" -> refused unless force; "absent" recorded not raised; missing/malformed producer manifest raises regardless of force (:953-959, :961-981, :1007-1019). Reaches one producer deep (:943-944).
- Manifests: stage_manifest(...) (:1027-1074) builds a dict with analysis, script, pair/universe/pass_role (run_context().as_pass_block(), :1059), executed_utc, runtime_seconds (rounded to 3 dp), environment (python/platform/numpy,pandas,duckdb,pyarrow,scipy,matplotlib versions, :650-662), git (as passed), inputs [{path (project-relative), sha256}] for existing input paths (:1064-1065), provenance (provenance_block: per-input path/sha256/size/modified_utc/status, environment.yml + requirements.lock.txt digests, data/provenance.json verbatim or an "absent" block listing unrecorded acquisition facts; :692-744), seed (explicit null if none, :1049-1051), warnings, stale_inputs_overridden, outputs; then `extra` merged at top level (:1072-1073, can override). write_manifest(path, manifest, base_dir) (:1129-1136) mkdirs, adds `manifest_path` (project-relative), writes indented JSON with default=str, returns the project-relative path. It writes wherever the caller's path points; core_io fixes no manifest directory (callers use run_root()/repo-root paths as shown per module above).
- FIA_PAIR / FIA_UNIVERSE and run_root (:117-363): run_context() (:272-320) reads the env vars at each call (not cached, :275-277). FIA_PAIR in {primary (default), 2022_2023, 2024_2025} (:158-162); FIA_UNIVERSE in {owner_sfh (default), mobile_home, rental_sfh} (:165); unknown value -> ValueError (:286-293); a non-owner_sfh universe with a non-primary pair -> ValueError (D-K K6, :295-301). run_root = `<repo>/pairs/<pair>` for a non-primary pair, `<repo>/universes/<universe>` for a non-primary universe, else the repo root (identity, :303-312). Only data/processed, output/tables, output/logs are re-rooted (REROOTED_TREES :177-184); data/raw, data/reference shared and output/figures primary-only (:177-179). Years: pair's fixed tuple or config.YEARS for primary, exactly two required (:207-221, :258-269). repo_root() never moves (:248-251). assert_not_primary_tree refuses a primary-tree path from a non-primary run (:341-363). require_primary_run aborts the nine PRIMARY_ONLY_STAGES under a pass/universe (:380-409); each of the nine stage files calls it (grep count >= 1 each).
