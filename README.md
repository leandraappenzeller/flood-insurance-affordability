# Flood insurance burden after Risk Rating 2.0 - analysis code

## 1. What this repository does

This repository holds the analysis code for a thesis on the household burden
of National Flood Insurance Program (NFIP) premiums after Risk Rating 2.0. The
central measure is the FIAR, the Flood Insurance Affordability Ratio: the mean
single-family premium in a census tract divided by the tract's median household
income. Three research questions use it:

- **SQ1** - what the post-Risk Rating 2.0 FIAR distribution across U.S. tracts
  looks like, and how it compares with the pre-reform benchmark (CBO 2017).
- **SQ2** - whether, above some level of burden, the relation between FIAR and
  the erosion of coverage gets steeper (a burden threshold).
- **SQ3** - how observed NFIP protection is distributed and changing across
  socioeconomic and racial-ethnic lines, and what the tract-level measure hides
  about households inside a tract.

The primary window is 2023 and 2024 (`YEARS` in `config.py`).

## 2. Layout

| Folder | What it holds |
|---|---|
| `src/` | The pipeline stages (numbered) and their shared modules. |
| `tests/` | The test suite, frozen baselines (`tests/baseline/`) and miniature data samples (`tests/fixtures/`). |
| `scripts/` | Stand-alone tools outside the pipeline: data pulls with provenance, audits and two SQ2 diagnostics. |
| `docs/` | The decision registers, the preregistrations, the SQ2 method document and `docs/evidence/` (dated measurement records cited by the registers). |
| `data/` | `data/raw/` (downloads) and `data/processed/` (intermediate files) are not tracked. `data/reference/` holds small tracked reference tables. `data/README.md` states what may live where. |
| `output/tables/` | Every citable result table, tracked. Seven folders: `sq1/`, `sq2/`, `sq3/`, `casestudies/`, `pipeline/`, `provenance/`, `archive/`. |
| `output/figures/` | Rendered figures, not tracked. `13_figures.py` writes the groups `data/`, `sq1/` and `sq2/` (the group `casestudies/` is declared and holds no figure); `11_SQ3_equity.py` writes `sq3/`; stage 15 and the SQ2 diagnostics write `diagnostics/`. |
| `output/logs/` | Run logs, not tracked. |
| `hansen/` | Bruce Hansen's R replication code for threshold estimation and the Durlauf-Johnson data set, used to validate the SQ2 estimator. |
| `config_template.py` | Template for the local `config.py` (paths, Census API key, analysis years, in-force definition). `config.py` is not tracked. |

## 3. Pipeline

Run times are the `runtime_seconds` of the last run recorded in each stage's
committed manifest. A blank cell means neither the docstring nor a manifest
states one.

### Data build

| Stage | Reads | Writes | Last run |
|---|---|---|---|
| `00_nfip_data_load.py` | `data/raw/FimaNfipPoliciesV2.parquet` | `data/processed/nfip_sfh_primary.parquet` | 66 s |
| `01_nfip_explore.py` | the raw NFIP extract | nothing (prints the evidence for the filters in 03) | |
| `02_nfip_quality_check.py` | `nfip_sfh_primary.parquet`, the raw extract | nothing (prints quality checks) | |
| `03_nfip_filters_applied.py` | `nfip_sfh_primary.parquet`, the raw extract | `data/processed/nfip_sfh_analysis.parquet` | 176 s |
| `03b_counting_unit_diagnostic.py` | `nfip_sfh_analysis.parquet`, `nfip_sfh_primary.parquet` | `output/tables/pipeline/counting_unit/` | |
| `03c_rate_generation_cohorts.py` | `nfip_sfh_analysis.parquet` | `output/tables/pipeline/rate_generation_cohorts/` | |
| `04_acs_data_load.py` | Census API (ACS 5-year, eight tables) | `data/raw/acs_<table>_<year>.parquet` | 2,400 s |
| `04b_acs_race_load.py` | Census API (B03002, B01001) | `data/raw/acs_B03002_*`, `acs_B01001_*`, `data/processed/acs_race_<year>.parquet` | 629 s |
| `05_acs_quality_check.py` | the raw ACS tables | nothing (prints quality checks) | |
| `06_acs_filters_applied.py` | the raw ACS tables | `data/processed/acs_analysis_<year>.parquet` | 3 s |
| `07_acs_nfip_match.py` | `nfip_sfh_analysis.parquet`, `acs_analysis_<year>`, raw B19013 and B25119, the Census tract relationship files | `data/processed/matched_tract_<basis>_<year>.parquet` and the match counts | 27 s |
| `08_NRI.py` | `data/raw/NRI_Table_CensusTracts.csv` | `data/processed/nri_flood_index_{tract,state}.parquet` | 13 s |

### SQ1

| Stage | Reads | Writes | Last run |
|---|---|---|---|
| `09_SQ1_national.py` | `matched_tract_<basis>_<year>`, `nfip_sfh_analysis.parquet` | `data/processed/fiar_tract_<basis>_<year>.parquet`; `output/tables/sq1/primary/` (or `sq1/owner_income_B25119/` for the owner basis) | 39 s |
| `09b_SQ1_robustness.py` | 09's tract files and tables, 06, 07 | `output/tables/sq1/robustness/` | 52 s |
| `09c_FIAR_response_link.py` | `fiar_tract_B19013_<year>`, `nfip_sfh_analysis.parquet` | `output/tables/sq1/primary/response/` | 156 s |
| `09d_benchmark_appendix.py` | 09's tract files and tables, 09b's tables | `output/tables/sq1/appendix/` | 5 s |
| `09e_income_basis_comparison.py` | `fiar_tract_` for both income bases | `output/tables/sq1/diagnostics/` | 32 s |

### SQ2

| Stage | Reads | Writes | Last run |
|---|---|---|---|
| `10_SQ2_indicators.py` | `nfip_sfh_analysis.parquet`, `acs_analysis_<year>`, `fiar_tract_B19013_2023` | `data/processed/dyn_*` (coverage-change indicators and the tract panel) | 106 s |
| `sq2_hls.py` (run as a script) | 03, 06 and 09 files | `output/tables/sq2/diagnostics/hls_mandatory_points/` (needed by 10's Stage 2b) | 36 s |
| `10_SQ2_threshold.py` | `nfip_sfh_analysis.parquet`, `fiar_tract_B19013_<year>`, `acs_analysis_2023` | `output/tables/sq2/primary/threshold_h3_*`; per-cell panels and profiles in `data/processed/` | 3,508 s |
| `10b_SQ2_robustness.py` | the same inputs as 10 | `output/tables/sq2/robustness/` (including the H2 year-change test) | 417 s |
| `10d_SQ2_regime_coefficients.py` | `threshold_h3_summary.csv` and 10's inputs | `output/tables/sq2/primary/threshold_h3_regime_coefficients.csv`, `threshold_h3_control_means.csv` | 3 s |
| `10e_SQ2_slopes.py` | 10's summary, HLS set and grid, per-cell files | `output/tables/sq2/primary/threshold_h3_slopes_*`, `threshold_h3_second_threshold.csv` | 345 s |
| `sq2_eta_diagnostics.py` | 10's per-cell panels and profiles | `output/tables/sq2/diagnostics/eta_bandwidth/` | 5 s |
| `sq2_trim_diagnostic.py` | 10's panels, 10b's robustness table | `output/tables/sq2/diagnostics/trim/` | |
| `sq2_build_durlauf_johnson.py` | `hansen/dur_john.dat` | `data/reference/dur_john_python.csv` | |
| `sq2_validate_hansen.py` | `data/reference/dur_john_python.csv` | `output/tables/sq2/diagnostics/hansen_replication/` or `hansen_validation/` | 39 s / 3 s |
| `sq2_hls_mc.py` | `docs/sq2_hls_grid_bootstrap_algorithm.md` | `output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_coverage.csv` (archived method evidence) | 9,916 s |
| `sq2_hls_diagnostics.py` | the committed `hls_mc` tables | validates them; `--run` recomputes E7-E9 | "about seven hours" (docstring) |

`sq2_slopes.py` is the library behind `10e_SQ2_slopes.py`.
`10_SQ2_threshold.py` stays one file on purpose - siblings and tests load it by
path and rely on its single namespace; the contract is in its module docstring,
the assessment in `docs/evidence/d3_split_assessment_20261002/`.

### SQ3, figures, case studies, long-run series

| Stage | Reads | Writes | Last run |
|---|---|---|---|
| `11_SQ3_equity.py` | `acs_analysis_2024`, `acs_race_2024`, `dyn_panel_tract.parquet`, `fiar_tract_B19013_2024` | `output/tables/sq3/primary/`; figures in `output/figures/sq3/` | 9 s |
| `13_figures.py` | tables and intermediates of 03, 04, 07, 09, 09b, 09c, 10_SQ2_indicators, 10, 10b and `sq2_hls` | 59 figures in `output/figures/<group>/`; `output/tables/provenance/figures_manifest.json` | 29 s |
| `14_casestudies.py` | `dyn_panel_tract.parquet`, `fiar_tract_B19013_<year>`, the NRI flood index | `output/tables/casestudies/fl_az_il/` | 67 s |
| `14b_casestudies_robustness.py` | 14's inputs and its rank summary | `output/tables/casestudies/fl_az_il/06_tsunami_robustness_*` | 1 s |
| `15_nfip_long_run_policy_count.py` | the raw NFIP extract, the OpenFEMA v2 API | `output/tables/pipeline/nfip_long_run/`, one figure | 982 s |

### Shared modules

| Module | Role |
|---|---|
| `core_io.py` | Run context (primary pass, `FIA_PAIR`), the clean-tree and input guards, manifests, logs. |
| `core_stats.py` | Shared numerical helpers (weighted quantiles, Moran's I on residuals, income tercile cuts). |
| `core_geo.py` | Tract GEOID handling and the Connecticut planning-region mapping. |
| `sq1_core.py` | SQ1 definitions and the per-basis output paths. |
| `sq2_core.py` | The SQ2 outcome definitions and their tract aggregation. |
| `nfip_universes.py` | The one definition of the owner-occupied SFH sample (the SQL used by 00 and 03). |

## 4. How to run

**Environment.** Create the conda environment from `environment.yml`
(Python 3.12). Copy `config_template.py` to `config.py` in the repository root
and enter a Census API key; `config.py` is never committed. Place
`FimaNfipPoliciesV2.parquet`, the NRI tract table, the Census relationship
files and, for `13_figures.py`, the shapefiles and GeoJSON files it declares
under `data/raw/`.

**Order.** Run the stages from the repository root, e.g.
`python src/00_nfip_data_load.py`, in this order:

1. NFIP: 00, then 03 (01 and 02 print evidence only).
2. ACS: 04, 04b, then 06 (05 prints checks only).
3. 07, then 08.
4. SQ1: 09 once per income basis (`--income-basis B19013`, then
   `--income-basis B25119_owner`), then 09b per basis, then 09c and 09d
   (B19013 only), then 09e.
5. SQ2: 10_SQ2_indicators, `python src/sq2_hls.py`, 10_SQ2_threshold, 10b, then
   10d and 10e.
6. SQ3: 11.
7. 13, then 14 and 14b. 15 is independent of the others.

**Shared flags.** Every numbered stage refuses to run on a dirty git working
tree. Untracked files under `output/`, `data/` and `pairs/` do not count as
dirty. `--allow-dirty` overrides the refusal; the manifest records it,
and such a run cannot be cited as reproducible from a commit. Most stages also
take `--force`, which runs although a declared input is older than what it was
derived from; the manifest records which inputs were overridden. In
`13_figures.py`, `--force` instead overwrites existing figures, and the stale-input
override is `--allow-stale`.

**Passes.** By default every stage runs on the primary window. Setting
`FIA_PAIR=2024_2025` moves `data/processed`, `output/tables` and `output/logs`
under `pairs/2024_2025/`. Nine stages refuse to run outside the primary pass.
`FIA_UNIVERSE` was removed in CL-4.1; a run that sets it is refused.

**Tests.** `python -m pytest` from the repository root (`pytest.ini` sets
`tests/`). At commit a4a38c8, in a checkout without `data/raw/` and
`data/processed/`, the suite gives 1,720 passed, 220 skipped, 37 failed and
2 errors; every failure and error needs a file from those two folders.

## 5. Where the decisions are

| File | Covers |
|---|---|
| `docs/decisions_sq1.md` | SQ1 decisions, and since CL-2 every new entry, including the rebuilt SQ3. |
| `docs/decisions_sq2.md` | SQ2 threshold decisions. |
| `docs/decisions_sq3.md` | The retired coastal/inland SQ3. |
| `docs/decisions_sq4.md` | The equity analysis, which became today's SQ3 on 2026-08-14. |
| `docs/sq2_parked_items.md` | Items parked for later, one row each. |

The registers are append-only: a correction is a new dated entry, never an edit
of an old one. The preregistrations (`docs/preregistration_sq1.md`, `_sq2.md`,
`_sq4.md`) follow the same rule. `docs/evidence/` holds the measurement records
that tracked files cite. `docs/sq2_hls_grid_bootstrap_algorithm.md` governs the
SQ2 method: `sq2_hls.py` and `10_SQ2_threshold.py` cite its sections for every
equation of the confidence set.

## 6. Known open items

- 2024->2025 pass (reference year 2024): not started; rulings recorded 30.09.
  (X-005 as recorded, pass-specific eligibility with the delta table, chain
  07b -> 09c -> 10i -> 10 -> 10b -> sq2_hls -> sq2_segmented -> 11 H5 -> 13;
  SQ3 levels stay 2024). Needs F-23 and F-30 fixed first.
- X-025: 09 and 09b are never run with FIA_PAIR set; nothing enforces it.
- F-26 to F-31, F-35, F-36 (register CL-3.9 and CL-3.12): docstring/path
  defects, none changes a result.
- F-32 to F-34: state risk-vs-uptake figure withheld until the EAL definition
  is verified.
- F-37/F-38: Gamma vs raw-dollar OLS and coefficients vs average partial
  effects in SQ3 (SfS question pending).
- Functional form of poverty in H4 (linear preregistered, log shown, quadratic
  sensitivity): SfS question pending.
- H4e (CRS premium relief) not estimated; H5e (presence exit, tract goes from
  >= 1 to 0 policies) not built; minimum-policy floor sensitivity for CER not
  run.
- Symbol rename CER/CDI/DII/CTU in code; label writers outside labels.py (10
  H3_OUTCOME_LABEL, 09/09b/09d benchmark and robustness labels, 09c texts, CSV
  header comments) need a baseline re-capture.
- CL-4 source rebuild (10_SQ2_threshold 5,236 lines), ruff, CL-1 labels,
  sq2_parked_items.md rows 29-53, C5c, C6, C15, C26, C29.
- F-45: baseline CSVs carry CRLF on Windows; comparisons use LF bytes.
- Idea, not pursued: national FIAR series 2009-2025 with a pre-RR2.0 snapshot
  (30.09.2021).

## 7. Conventions

- Every stage that writes results also writes a JSON manifest: its inputs
  with sha256, its outputs, git state, environment and run time.
  01, 02 and 05 print only and write none; `sq2_trim_diagnostic.py` writes none.
- `output/tables/**` and `docs/evidence/**` are `-text` in `.gitattributes`: git
  stores their bytes unchanged, so a sha256 in a manifest matches the committed
  file.
- Commit subjects take the form `type(scope): subject`, the scope optional,
  e.g. `fix(sq2): ...` or `docs(output): ...`.
- Figures are not tracked. `13_figures.py` records the sha256 of every figure
  it draws in `output/tables/provenance/figures_manifest.json`.
- `src/labels.py` is the single source of labels: every axis label, legend
  entry, title, footnote and `*_label` column reads its wording from it.
