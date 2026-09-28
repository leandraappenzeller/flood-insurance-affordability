# CL-3.9 stage survey, group G1 (00-08 + nfip_universes + core_geo)

Worktree C:\wt_cl1 at HEAD a4a38c8, read-only. Nothing in the worktree was changed, no stage and no pytest was run.
All paths are repo-relative. "RUN_ROOT" means `core_io.run_root()`. It is the repo root unless FIA_PAIR / FIA_UNIVERSE is set, in which case it moves `data/processed`, `output/tables` and `output/logs` under the pass or universe tree (core_io.py:177-184). `data/raw` is always shared.
Runtimes: no docstring in this group states a runtime. Where a committed manifest records `runtime_seconds` (last run only), the value is quoted with its file:line. Nothing is estimated.
Common to every runnable stage: a `__main__` that tees stdout to its LOG_PATH under RUN_ROOT through `core_io.Tee`, and a call to `core_io.require_clean_working_tree` before any work. The CONTRADICTIONS entries are tagged VERIFIED (read directly in the code) or PROBABLE (follows from reading the code, not executed).

---

## src/00_nfip_data_load.py
- **Role:** pipeline stage (head of the NFIP chain). The docstring says it applies "two structural pre-filters before the iterative quality checks" (00:7).
- **Run order:** first NFIP stage. Nothing upstream (`stage_inputs` has empty depends_on, 00:76-87). It also calls `assert_inputs_not_stale` (00:224), which has nothing to check.
- **Reads:** `data/raw/FimaNfipPoliciesV2.parquet` (config.NFIP_PATH, 00:160). Selects rows with `nfip_universes.occupancy_predicate(UNIVERSE)` plus the in-force window of both analysis years (00:114, 173-184).
- **Writes:** `{RUN_ROOT}/data/processed/nfip_sfh_primary.parquet` (00:215, 191). Manifest `output/tables/provenance/nfip_data_load_manifest.json` (00:68). Log `output/logs/nfip_data_load.log` (00:67).
- **Runtime:** not stated in the docstring. The manifest records `"runtime_seconds": 66.27` (output/tables/provenance/nfip_data_load_manifest.json:8) and `"n_records_kept": 9302133` (:762).
- **Flags:** `--allow-dirty`, `--force` (00:267-273). Calls require_clean_working_tree (00:220).
- **CONTRADICTIONS:**
  - VERIFIED: the docstring gives the input as "71,194,889 records" (00:4), but the committed manifest records the raw extract's `"row_count": 73601802` (nfip_data_load_manifest.json:72, and again at :86 and :98). The docstring count belongs to the pre-re-pull extract.
  - VERIFIED (minor): pre-filter (1) is described as `occupancyType IN (1, 11)` (00:9), but the code applies the universe selector (00:114, 173). For owner_sfh that selector also excludes the legacy mobile-home proxy (nfip_universes.py:139-142). For mobile_home it is `occupancyType = 14 OR proxy` (nfip_universes.py:143-144).

## src/01_nfip_explore.py
- **Role:** one-off diagnostic. In the docstring's words it "PRODUCES NO ARTEFACT AND FEEDS NOTHING. It is a one-off EVIDENCE stage", and it is "not part of the SQ1 chain" (01:4-16). It prints measurements that justify filters 13-26 in stage 03.
- **Run order:** the docstring says "run 00_nfip_data_load.py before this script" (01:57). See CONTRADICTIONS.
- **Reads:** `data/raw/FimaNfipPoliciesV2.parquet` only (01:478, 173, 299).
- **Writes:** no file. Log `output/logs/nfip_explore.log` (01:97). No manifest, by design (01:91-96).
- **Runtime:** not stated.
- **Flags:** `--allow-dirty` only (01:484). Calls require_clean_working_tree (01:472). No `--force` and no staleness guard (01:469-471 gives the reason).
- **CONTRADICTIONS:**
  - VERIFIED: "Please make sure to run 00_nfip_data_load.py before this script" (01:57), but the code reads only the raw extract (01:478 passes NFIP_PATH) and never reads 00's output. The stage's own ROLE text says the same: "it reads the raw extract" (01:5).
  - VERIFIED: the docstring says filters (2)-(15) are the "same filters" that stage 03 renumbers as 13-26 (01:50-55). Two of them differ on NULLs:
    - Filter 18: `numberOfFloorsInInsuredBuilding NOT IN (5)` (01:123) drops NULLs, while stage 03 applies `(!= 5 OR IS NULL)` and keeps them (nfip_universes.py:192-195).
    - Filter 23: `buildingDescriptionCode IN (1, 20, 0)` (01:128) drops NULLs, while stage 03 applies `(IN (1,20,0) OR IS NULL)` (nfip_universes.py:203-204).

    So the measured cumulative chain is not the chain that 03 applies. nfip_universes.py:71 puts buildingDescriptionCode at 50 % NULL in the mobile-home universe, so the gap is not cosmetic.
  - VERIFIED: the input is given as "71,194,889 records" (01:18). The current extract has 73,601,802 rows (nfip_data_load_manifest.json:72).
  - PROBABLE (non-primary universes only): `build_base_filter` "mirrors 00_nfip_data_load.py exactly" (01:138), but it hard-codes the owner_sfh selector (01:141-142). Stage 00 uses `nfip_universes.occupancy_predicate(UNIVERSE)`. Under FIA_UNIVERSE=mobile_home or rental_sfh the log moves to the universe tree, but it still contains owner_sfh measurements.
  - Naming slip: the docstring says "03_filters_applied.py" (01:23). The file is 03_nfip_filters_applied.py.

## src/02_nfip_quality_check.py
- **Role:** one-off diagnostic: a quality check that prints only. Its header says "OUTPUT: no file output — results printed to console" (02:6), and it has no manifest (02:51-55). Its findings motivate filters 1-12 in stage 03 (02:10-11).
- **Run order:** after 00 (02:18). `stage_inputs` declares `nfip_sfh_primary.parquet`, produced by 00, depending on the raw extract (02:64-69). Staleness guard at 02:899.
- **Reads:** `{RUN_ROOT}/data/processed/nfip_sfh_primary.parquet` (02:891, 907). `data/raw/FimaNfipPoliciesV2.parquet`, read by `check_policy_cost` (02:926 → 02:284).
- **Writes:** no file. Log `output/logs/nfip_quality_check.log` (02:57).
- **Runtime:** not stated.
- **Flags:** `--allow-dirty`, `--force` (02:960-965). Calls require_clean_working_tree (02:895).
- **CONTRADICTIONS:**
  - VERIFIED: the docstring INPUT names only `nfip_sfh_primary.parquet` (02:3-5), but the stage also reads the raw extract (02:926, 284). The raw file is declared only as a `depends_on` and is never validated as an input (02:67-69).
  - VERIFIED (non-primary runs): `stage_inputs` builds its path from `base_dir`, the repo root (02:65, 897). `main` reads the file from RUN_ROOT (02:891). The RUN_ROOT comment says this stage's `data/processed` moves under the pass tree (02:43-46). Under a pass, the guards therefore check the primary-tree file, not the one that is read. The same pattern is in 03 and 07.

## src/03_nfip_filters_applied.py
- **Role:** pipeline stage. It builds the analysis-ready NFIP sample (03:2-6).
- **Run order:** after 00. `stage_inputs` declares `nfip_sfh_primary.parquet` (produced_by 00, depends_on the raw extract) at 03:88-94. The docstring also cites 01 and 02 as the source of the filters (03:8-13), but they are not run-time prerequisites.
- **Reads:**
  - `{RUN_ROOT}/data/processed/nfip_sfh_primary.parquet` (03:461, 471)
  - `data/raw/FimaNfipPoliciesV2.parquet`, joined on `id` for filters 13-26 (03:478, 346, 381)
  - filters 13-26 come from `nfip_universes.explore_filter_sql` / `explore_filter_clauses` (03:341, 371)
- **Writes:** `{RUN_ROOT}/data/processed/nfip_sfh_analysis.parquet` (03:462, 483). Manifest `output/tables/provenance/nfip_filters_applied_manifest.json` (03:80). Log `output/logs/nfip_filters_applied.log` (03:79).
- **Runtime:** not stated in the docstring. The manifest records `"runtime_seconds": 176.094` (output/tables/provenance/nfip_filters_applied_manifest.json:8).
- **Flags:** `--allow-dirty`, `--force` (03:513-519). Calls require_clean_working_tree (03:456).
- **CONTRADICTIONS:**
  - VERIFIED: the `stage_inputs` docstring says "The pre-filtered extract, plus the raw file some checks re-read" (03:89). Only one StageInput is returned, and the raw file appears only as `depends_on` (03:91-94). The raw file that 03 reads (03:346, 381) is never existence-checked or hashed as an input.
  - VERIFIED: the filter history gives Filter 18 as `NOT IN (5)` (03:35) and Filter 23 as `IN (1, 20, 0)` (03:40). The code applies both with `OR ... IS NULL`, which keeps NULLs (nfip_universes.py:192-195, 203-204). The docstring semantics would drop NULLs.
  - VERIFIED (minor): "Filter 1: entries before 2022" (03:18). The code uses `min(YEARS) - 1` (03:112), which is 2022 only on the primary pair.
  - VERIFIED (non-primary runs): the same base_dir vs RUN_ROOT split as 02. `stage_inputs(_base)` (03:457) against the RUN_ROOT read at 03:461.
  - Naming slips: "02_quality_check.py" and "01_explore.py" (03:18-43).

## src/03b_counting_unit_diagnostic.py
- **Role:** one-off diagnostic. The docstring says "READ-ONLY. This script writes nothing into data/, produces no analysis sample ... its numbers belong in the methods appendix" (03b:52-54). It writes CSVs and a manifest. It refuses non-primary runs (`core_io.require_primary_run`, 03b:891).
- **Run order:** after 03. It declares `nfip_sfh_analysis.parquet` (produced_by 03, depends_on `nfip_sfh_primary.parquet`) at 03b:167-173. It also needs 00's `nfip_sfh_primary.parquet`, checked separately at 03b:910-915. It reads 03's source file to assert the Filter 7 cap (03b:196-223, called at 03b:922).
- **Reads:**
  - `data/processed/nfip_sfh_analysis.parquet`
  - `data/processed/nfip_sfh_primary.parquet` (part E)
  - `data/reference/cpi_u_reference.csv`, via `core_io.load_cpi_u` (03b:920)
  - `src/03_nfip_filters_applied.py` (the source file itself)
- **Writes:** `output/tables/pipeline/counting_unit/03b_counting_unit_{A_window_vs_snapshot,B_cancellation,C_consequence,D_phantom_snapshot,E_coverage_caps,schema}.csv` (03b:128, 937-951). Manifest `output/tables/provenance/counting_unit_diagnostic_manifest.json` (03b:159). Log `output/logs/counting_unit_diagnostic.log` (03b:158).
- **Runtime:** not stated. The manifest file is not on disk: the six CSVs exist but `find output -name counting_unit_diagnostic_manifest.json` returns nothing.
- **Flags:** `--allow-dirty`, `--force` (03b:986-992). Calls require_clean_working_tree (03b:895) and require_primary_run (03b:891).
- **CONTRADICTIONS:**
  - VERIFIED: "07_acs_nfip_match.py aggregates with COUNT(*) WHERE policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01'", i.e. the annual window (03b:9-16). 07 in fact asks `in_force_predicate()`, which in the default `IN_FORCE_MODE = "snapshot"` (config.py:58) returns the snapshot predicate (07:641-681). This is already registered as known at docs/decisions_sq1.md:411.
  - VERIFIED: "It answers three questions" (03b:27), then lists A-E, which is five (03b:29-47). The code runs five parts plus a schema table (03b:926-941).

## src/03c_rate_generation_cohorts.py
- **Role:** one-off diagnostic: "READ-ONLY. Writes nothing into data/, produces no analysis sample, states no verdict ... Its numbers belong in the methods appendix" (03c:39-40). It refuses non-primary runs (03c:305).
- **Run order:** after 03. It declares `nfip_sfh_analysis.parquet` (produced_by 03, depends_on `nfip_sfh_primary.parquet`) at 03c:115-124. Its motivation cites 03b's output (03c:6-9), but it does not read it.
- **Reads:** `data/processed/nfip_sfh_analysis.parquet` (03c:313, 186, 223).
- **Writes:** `output/tables/pipeline/rate_generation_cohorts/03c_{rate_generation_cohorts,snapshot_cohort_composition}.csv` (03c:93, 332-337). Manifest `output/tables/provenance/rate_generation_cohorts_manifest.json` (03c:107). Log `output/logs/rate_generation_cohorts.log` (03c:106).
- **Runtime:** not stated. The manifest is not on disk (same `find` as 03b; both CSVs exist).
- **Flags:** `--allow-dirty`, `--force` (03c:372-378). Calls require_clean_working_tree (03c:309) and require_primary_run (03c:305).
- **CONTRADICTIONS:** none found. The docstring's claim that SNAPSHOT_SQL is "identical to 03b's" holds: 03c:140-141 matches 03b:236-237.

## src/04_acs_data_load.py
- **Role:** pipeline stage: the ACS download. "Run this script once. Re-run only if you need to refresh ACS data" (04:24).
- **Run order:** first ACS stage, with no file inputs (`stage_inputs` returns `[]`, 04:69-79). It needs `config.CENSUS_API_KEY` and network access to api.census.gov (04:4, 758).
- **Reads:** the Census API, ACS 5-year, per state (04:600-605). Eight tables: B19013, B19001, B25003, B17001, B25091, B25119, B25032, B25118 (04:196-326). Reuse years such as 2025 are skipped (04:185-192, 704-708).
- **Writes:** `data/raw/acs_{TABLE}_{YEAR}.parquet`. This is the repo root, not RUN_ROOT (04:755, 657-661). Manifest `output/tables/provenance/acs_data_load_manifest.json` (04:61). Log `output/logs/acs_data_load.log` (04:60).
- **Runtime:** not stated in the docstring. The manifest records `"runtime_seconds": 2399.986` (output/tables/provenance/acs_data_load_manifest.json:8).
- **Flags:** `--allow-dirty`, `--force`, `--tables` (comma-separated table ids, default all) at 04:794-805. Calls require_clean_working_tree (04:748).
- **CONTRADICTIONS:**
  - VERIFIED: the `--force` help says "run even though a declared input is older than something it was derived from" (04:798-800). The stage declares no inputs and runs no staleness check (`_stale: list = []`, 04:752-754). `force` is accepted by `main` and never used, so the flag does nothing.
  - VERIFIED: the manifest `outputs` is a glob of every `data/raw/acs_*.parquet` (04:774-775), not the files this run wrote. The committed manifest therefore lists 04b's `acs_B01001_*` and `acs_B03002_*` as 04 outputs (acs_data_load_manifest.json:733-736). With `--tables` it would also list tables that were not re-pulled.
  - VERIFIED (comment): "us.states.STATES includes DC" (04:370), yet the code appends DC (04:371). In the installed `us` package, STATES excludes DC unless `DC_STATEHOOD` is set (us/states.py:1422-1423). The code is right and the comment is wrong. With DC_STATEHOOD set, DC would be pulled twice.

## src/04b_acs_race_load.py
- **Role:** pipeline stage. It is an ADDITIVE side branch for H9: "it writes new files and modifies none" (04b:17). It imports 04's fetch helpers through `core_io.load_sibling` (04b:73). Its consumer is 11_SQ3_equity.py (the only other src reader of `acs_race_`).
- **Run order:** independent of the NFIP chain. `stage_inputs` returns `[]` (04b:90-92). It needs 04's module (not 04's outputs) and the Census API.
- **Reads:** the Census API: B03002 plus B01001_001E (04b:98-121).
- **Writes:**
  - `data/raw/acs_B03002_{YEAR}.parquet` and `data/raw/acs_B01001_{YEAR}.parquet` (04b:162-163, repo root)
  - `{RUN_ROOT}/data/processed/acs_race_{YEAR}.parquet` (04b:292-294)
  - manifest `output/tables/provenance/acs_race_load_manifest.json` (04b:83)
  - log `output/logs/acs_race_load.log` (04b:82)
- **Runtime:** not stated in the docstring. The manifest records `"runtime_seconds": 629.023` (output/tables/provenance/acs_race_load_manifest.json:8).
- **Flags:** `--allow-dirty`, `--force` (04b:335-338). Calls require_clean_working_tree (04b:263). `--force` has no effect, since there are no declared inputs.
- **CONTRADICTIONS:**
  - VERIFIED: "tests/test_h9_crs_equity.py asserts them" (the B03002_005/006 labels, 04b:32-35). That file does not exist, and no test in `tests/` contains `B03002_005`. The guard the docstring promises is gone.
  - VERIFIED: the docstring OUTPUT lists the two raw files as outputs (04b:5-6), but the manifest records only the processed `acs_race_*` files (04b:292-298, 304; acs_race_load_manifest.json outputs = 2 processed files). The raw files are credited to 04's manifest instead (see 04).
  - VERIFIED (minor): the header reads "RATHER THAN A SIXTH TABLE IN 04", but 04 has eight tables (04:196-326).

## src/05_acs_quality_check.py
- **Role:** one-off diagnostic: a quality check that prints only. "OUTPUT: no file output" (05:5), no manifest (05:147-151). Its findings justify 06's filter (05:150-151). Note that it raises AssertionError on several identity failures (e.g. 05:2787, 2808, 2841, 2910), so it is not purely descriptive.
- **Run order:** after 04. It declares every `data/raw/acs_{TABLE}_{YEAR}.parquet` for 8 tables × YEARS (produced_by 04) at 05:169-175. Staleness guard at 05:191.
- **Reads:** `data/raw/acs_{B19013,B19001,B25003,B25119,B25091,B17001,B25032,B25118}_{YEAR}.parquet` (05:221-2966).
- **Writes:** no file. Log `output/logs/acs_quality_check.log` (05:153).
- **Runtime:** not stated.
- **Flags:** `--allow-dirty`, `--force` (05:2986-2991). Calls require_clean_working_tree (05:187).
- **CONTRADICTIONS:**
  - VERIFIED (internal): the comment "The six ACS tables this stage checks" (05:160) sits above a tuple of eight (05:165-166). The docstring's "General checks applied to all four variables" (05:42) describes eight tables.
  - VERIFIED (docstring): the B25119 description ("Median household income for all occupied units, for owner-occupied ...", 05:28-32) sits under the B25118 heading (05:27) and not under B25119 (05:25).
  - Minor: "Each check is run once for the 2023 vintage and once for the 2024 vintage" (05:93). The code loops over the run-context YEARS (05:120), which is 2022/2023 or 2024/2025 on a pass.

## src/06_acs_filters_applied.py
- **Role:** pipeline stage: builds the ACS analysis sample (06:1-8).
- **Run order:** after 04, and after 05 for the justification. It declares `data/raw/acs_{TABLE}_{YEAR}.parquet` for the 8 ACS_TABLES × YEARS (produced_by 04) at 06:114-120. It imports 04's vintage registry through load_sibling (06:89).
- **Reads:** `data/raw/acs_{TABLE}_{YEAR}.parquet` (06:227, 232). For a reuse year (2025), `{RUN_ROOT}/data/processed/acs_analysis_{source}.parquet` (06:310-318).
- **Writes:** `{RUN_ROOT}/data/processed/acs_analysis_{YEAR}.parquet` (06:323, 360-362). Manifest `output/tables/provenance/acs_filters_applied_manifest.json` (06:106). Log `output/logs/acs_filters_applied.log` (06:105).
- **Runtime:** not stated in the docstring. The manifest records `"runtime_seconds": 3.0` (output/tables/provenance/acs_filters_applied_manifest.json:8).
- **Flags:** `--allow-dirty`, `--force` (06:394-400). Calls require_clean_working_tree (06:289).
- **CONTRADICTIONS:**
  - PROBABLE: the reuse branch for a year with no ACS vintage, 2025 (06:305-330, and the 04:128-131 contract "stage 06 writes the frame with acs_vintage_reused = True"), cannot be reached through `main`.
    - `stage_inputs` declares `data/raw/acs_{TABLE}_2025.parquet` as non-optional for every table (06:116-120).
    - 04 never writes those files (04:185-192).
    - So `validate_inputs` (06:291) raises FileNotFoundError before the loop under FIA_PAIR=2024_2025 (core_io.py:161).

    This comes from reading the code only. It was not executed, and no test in `tests/` runs 06 under that pair.

## src/07_acs_nfip_match.py
- **Role:** pipeline stage: the "SHARED upstream input" that 09 reads (07:2-9).
- **Run order:** after 03, 04 and 06. It declares (07:399-450):
  - `nfip_sfh_analysis.parquet` (produced_by 03, depends_on `nfip_sfh_primary.parquet`)
  - `acs_analysis_{YEAR}.parquet` (produced_by 06, depends_on 06's own raw declarations)
  - raw `acs_B19013_{YEAR}` and `acs_B25119_{YEAR}` (produced_by 04)
  - the two Census relationship files (manual downloads)
- **Reads:**
  - `{RUN_ROOT}/data/processed/nfip_sfh_analysis.parquet` (07:1803, 772)
  - `{RUN_ROOT}/data/processed/acs_analysis_{YEAR}.parquet` (07:1868, 1538)
  - `data/raw/acs_{B19013,B25119}_{YEAR}.parquet` (07:1882, 1608)
  - `data/raw/tab20_tract20_tract10_natl.txt` (07:1277, 1616)
  - `data/raw/acs22_cousub22_tract22_st09.txt` (through core_geo)
- **Writes:** per income basis ∈ {B19013, B25119_owner} (07:317-347):
  - `{RUN_ROOT}/data/processed/matched_tract_{BASIS}_{YEAR}.parquet` (07:1953)
  - `{RUN_ROOT}/data/processed/fiar_unmatched_tracts_{BASIS}.csv` (07:1981)
  - `{RUN_ROOT}/data/processed/fiar_sample_counts_{BASIS}.csv` (07:1987)
  - manifest `output/tables/provenance/acs_nfip_match_manifest.json` (07:391)
  - log `output/logs/acs_nfip_match.log` (07:390)
- **Runtime:** not stated in the docstring. The manifest records `"runtime_seconds": 27.123` (output/tables/provenance/acs_nfip_match_manifest.json:8).
- **Flags:** `--allow-dirty`, `--force` (07:2069-2075). Calls require_clean_working_tree (07:1796).
- **CONTRADICTIONS:**
  - VERIFIED: the docstring OUTPUT lists three file families (07:43-72). The manifest `outputs` is only a glob of `matched_tract_*.parquet` (07:2047-2048). The committed manifest lists 4 parquets and no CSV. The glob also picks up stale matched files from earlier runs.
  - VERIFIED (non-primary runs): "all of them are hashed into the manifest and tested for staleness" (07:38-41, 403-405). `stage_inputs` builds the processed-file paths from `base_dir`, the repo root (07:411, 1797). `main` reads them from RUN_ROOT (07:1800, 1803, 1868). Under a pass, the file that is validated, hashed and stale-checked is the primary-tree copy, not the one that is read.
  - PROBABLE: under FIA_PAIR=2024_2025, the 2025 entries are non-optional and never produced: raw `acs_B19013_2025` / `acs_B25119_2025` (07:434-438), plus 06's raw 2025 set pulled in through 07:422-429. So `validate_inputs` raises, and the `fiar_level_valid=False` path (07:1920, 1958) is not reachable through `main`. Same mechanism as 06. Not executed.

## src/08_NRI.py
- **Role:** pipeline stage: "The ONE place the flood index is built" (08:4).
- **Run order:** independent of the NFIP/ACS chain. It declares only the raw NRI CSV (manual download, empty depends_on) at 08:163-175.
- **Reads:** `data/raw/NRI_Table_CensusTracts.csv` (08:127, 199-327).
- **Writes:** `{RUN_ROOT}/data/processed/nri_flood_index_{tract,state}.parquet` (08:123, 410-416). Manifest `output/tables/pipeline/nri/nri_manifest.json` (08:156). Log `output/logs/nri_index.log` (08:155). Note that `os.makedirs(PROC_DIR)` runs at import time (08:124).
- **Runtime:** not stated in the docstring. The manifest records `"runtime_seconds": 13.194` (output/tables/pipeline/nri/nri_manifest.json:8).
- **Flags:** `--allow-dirty`, `--force` (08:458-464). Calls require_clean_working_tree (08:356).
- **CONTRADICTIONS:**
  - VERIFIED: the docstring names `11b_SQ3_robustness.py` as the tsunami-robustness consumer (08:51-53, 85-87). That file does not exist. It was renamed to `14b_casestudies_robustness.py` on 2026-08-14 (14b:4).
  - VERIFIED: the docstring says "11_SQ3_equity.py — uses CFLD+IFLD" (08:88). `11_SQ3_equity.py` contains no NRI, CFLD, IFLD, FLOOD_EALT or 08_NRI reference. Among src files, only `14_casestudies.py` and `14b_casestudies_robustness.py` read `nri_flood_index_*`.

## src/nfip_universes.py
- **Role:** library, imported only. No main or argparse. It is "the one definition of what each universe is" (nfip_universes:2). Consumers: 00 (00:35, 114), 03 (03:99, 341, 371-374) and tests/test_universe_filters.py.
- **Run order / reads / writes:** none. Pure SQL-string builders.
- **Runtime:** not stated.
- **Flags:** none (not runnable).
- **CONTRADICTIONS:**
  - VERIFIED: "D-K K5 requires the rule set to be recorded in the run manifest. `rule_set()` returns it, so what the manifest records is the object the run used" (nfip_universes:19-21). No src module calls `rule_set()`; the only callers are in tests/test_universe_filters.py:166-280. Neither 00's manifest `extra` (00:247-256) nor 03's (03:499-503) records the universe or its rule set.
  - VERIFIED (internal): the heading "THE THREE FILTERS THAT MOVE" (nfip_universes:40) lists four filters that move: 18, 20, 24 and 23 (nfip_universes:42-67). 03:339 correctly says the universes differ in 18, 20, 23 and 24.

## src/core_geo.py
- **Role:** library (CORE layer), imported only. No main. Import contract: no I/O at import (core_geo:88-92). The imports are stdlib/typing plus function-local pandas (core_geo:122-124, 186...), which matches "importing nothing from the project" (core_geo:86). Consumers: 07, 09b, 09c, 10_SQ2_indicators, 10_SQ2_threshold, 13_figures, sq2_core.
- **Run order:** n/a.
- **Reads (when called):** `data/raw/tab20_tract20_tract10_natl.txt` and `data/raw/acs22_cousub22_tract22_st09.txt`. Paths are passed in by the caller (core_geo:174-210, 415-424). Results are cached per path pair.
- **Writes:** nothing.
- **Runtime:** not stated. core_geo:285 calls the cache "a runtime courtesy", which is not a duration.
- **Flags:** none.
- **CONTRADICTIONS:**
  - VERIFIED: "The evidence, including the geometric corroboration, is in output/tables/geography_diagnostics/connecticut/" (core_geo:54-55). The directory does not exist on disk, and no git-tracked path contains `geography_diagnostics`. After the CL-3.6 relayout, `output/tables/` holds only archive, casestudies, pipeline, provenance, sq1, sq2 and sq3. The only tracked Connecticut artefact is `output/tables/archive/equity_2022_extension_audit/28_connecticut_2022_audit.csv`.
