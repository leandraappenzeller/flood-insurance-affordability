# Provenance inventory — stages 10, 11 and 12

Read from the source of each file on 2026-07-28, at commit `10f84b0`. Where this
disagrees with `output/tables/diagnostics/audit_A_stage_features.csv`, **this
file is right**: that audit is a text scan and produces false negatives (it
reported `records_git_state = no` for `09`, whose manifest machinery had moved
into the shared module).

The brief calls these "seven files" and then lists eight. There are eight.

## 4.1 — what each stage reads, writes and records

| Stage | Reads | Writes | Log | Manifest | argparse | Seed | Imports SQ1 core |
|---|---|---|---|---|---|---|---|
| `10_SQ2_indicators.py` | `nfip_sfh_analysis.parquet` (03); `data/raw/tab20_tract20_tract10_natl.txt` (manual Census download); `fiar_tract_B19013_2023.parquet` (09, for the canonical tercile cuts); `acs_analysis_{year}.parquet` (06) | 10 CSVs + `dyn_panel_tract.parquet`, all to `data/processed/` | **no** | **no** | **no** | `RANDOM_SEED` | no — loads `10_SQ2_threshold.py` by path for `_national_income_tercile_cuts` |
| `10_SQ2_threshold.py` | `fiar_tract_B19013_{year}.parquet` (09); `nfip_sfh_analysis.parquet` (03); `acs_analysis_{year}.parquet` (06); `06_fiar_percentiles_by_year.csv` | `threshold_h3_summary.csv`, `threshold_estimates.csv`, `threshold_h2_outcome_change.csv`, `threshold_hbs.csv`, `threshold_income_tercile_interaction.csv`, `threshold_external_comparison.csv`, per-outcome panel + bootstrap parquets — all to `data/processed/` | **no** | **yes** — `data/processed/threshold_h3_manifest.json` | yes | `RANDOM_SEED` | yes |
| `10b_SQ2_robustness.py` | via `10_SQ2_threshold` (loaded by path); no direct reads | `threshold_h3_robustness.csv`, `data/processed/robustness/threshold_h3_panel_*.parquet` | **no** | **no** | yes | **none declared** (inherits 10's) | no |
| `11_SQ3_coastal_inland.py` | `fiar_tract_B19013_{year}.parquet` (09); `dyn_panel_tract.parquet` (10_SQ2_indicators); `data/raw/NRI_Table_CensusTracts.csv` | 3 CSVs + 5 redirected `*_coastal_inland` threshold artefacts, all to `data/processed/` | **no** | **no** | **no** | `RANDOM_SEED` | no — loads `11_SQ3_statecomparison.py` by path |
| `11_SQ3_statecomparison.py` | `fiar_tract_B19013_{year}.parquet` (09); `dyn_panel_tract.parquet` (10); `NRI_Table_CensusTracts.csv`; the redirected `*_flazil` threshold CSVs it causes to be written | 9 numbered CSVs to `output/sq3/fl_az_il/`; figures to `output/figures/sq3_flazil/`; `*_flazil` threshold artefacts to `data/processed/` | **yes** — `output/sq3/fl_az_il/sq3_fl_az_il_detailed.log` | **no** — `OutputManifest` is a printed list of paths, not a provenance record | **no** | `RANDOM_SEED` | **yes** — `weighted_quantiles` only |
| `11b_SQ3_robustness.py` | `10b`/`11` artefacts by path | `05_threshold_robustness_report.csv`, `06_tsunami_robustness_{ranks,correlation}.csv`, summary `.txt` — to `output/sq3/fl_az_il/` | **yes** — `output/sq3/fl_az_il/sq3_fl_az_il_robustness.log` | **no** — same printed-list `OutputManifest` | **no** | **none declared** | no — loads `11_SQ3_statecomparison.py` by path |
| `12_SQ4_equity.py` | `acs_analysis_{YEAR}.parquet` (06); `dyn_panel_tract.parquet` (10); `dyn_income_group_national.csv` (10); `NRI_Table_CensusTracts.csv` | 22 CSVs to `output/tables/sq4/primary/`; `equity_{combined,individual}_{YEAR}.csv` | **yes** — `output/logs/sq4_equity_{YEAR}.log` | **no** — `print_output_manifest` is a printed list | **no** | **none declared** (no RNG use) | no |
| `12b_SQ4_robustness.py` | `12_SQ4_equity` artefacts (`01_primary_poverty_models_{YEAR}.csv`, `01_policy_count_income_effects_{YEAR}.csv`) via the module, loaded by path | ~20 CSVs + 3 parquets to `output/tables/sq4/robustness/` | **yes** — `output/logs/sq4_equity_robustness_{YEAR}.log` | **no** | **no** | **none declared** | no |

**Correction to the audit heuristic.** It scored `10_SQ2_threshold` 1/5 for
"manifest only" and `11_SQ3_statecomparison` 1/5 for "log only". Both are right.
But its zeros for `11b`, `12` and `12b` on the log feature are **wrong**: all
three write a log. What none of them writes is a *provenance record* — and three
of them print something called a "manifest", which is a list of the files just
written, with no digest, no git state and no environment. That is the finding
the heuristic obscured: the word "manifest" is used in this repository for two
different things.

**`10_SQ2_threshold`'s existing manifest** records `python_version`, `platform`,
`packages`, `git`, per-input SHA-256, `config`, `outputs`, `runtime_seconds` and
`warnings` — but flat, not under an `environment` key as the SQ1 manifests do.

## 4.4 — results written into `data/processed/`

Reported, not moved. `data/processed/` is the intermediate directory, so a reader
cannot tell these results from an input to them.

| Stage | Artefact | Directory | Read by |
|---|---|---|---|
| `10_SQ2_indicators` | `dyn_panel_tract.parquet` | `data/processed/` | `11_SQ3_coastal_inland`, `11_SQ3_statecomparison`, `12_SQ4_equity`, `13_figures` |
| `10_SQ2_indicators` | `dyn_income_group_national.csv` | `data/processed/` | `12_SQ4_equity` |
| `10_SQ2_indicators` | `dyn_indicators_*`, `dyn_distribution_*`, `dyn_deductible_dist_*`, `dyn_robustness_grid_*`, `dyn_spatial_*`, `dyn_income_levels_*`, `dyn_lowinc_cdi_*` (9 CSVs) | `data/processed/` | `13_figures` (out of scope); no in-scope reader |
| `10_SQ2_threshold` | `threshold_h3_summary.csv`, `threshold_estimates.csv`, `threshold_h2_outcome_change.csv`, `threshold_hbs.csv`, `threshold_income_tercile_interaction.csv`, `threshold_external_comparison.csv` | `data/processed/` | `10b_SQ2_robustness`, `11_SQ3_statecomparison`, `11b_SQ3_robustness`, `13_figures` |
| `10_SQ2_threshold` | `threshold_h3_panel_{outcome}.parquet`, `threshold_h3_bootstrap_{outcome}.parquet`, `threshold_regime_panel*.parquet` | `data/processed/` | `10b_SQ2_robustness`, `13_figures` |
| `10_SQ2_threshold` | `threshold_h3_manifest.json` | `data/processed/` | nothing — a provenance record filed with the intermediates |
| `10b_SQ2_robustness` | `threshold_h3_robustness.csv` | `data/processed/` | `11b_SQ3_robustness`, `13_figures` |
| `11_SQ3_coastal_inland` | `sq3_coastal_inland_grouping.csv`, `fiar_coastal_inland_comparison.csv`, `dyn_coastal_inland_national.csv`, and 5 `threshold_*_coastal_inland` artefacts | `data/processed/` | `13_figures`; no in-scope reader |
| `11_SQ3_statecomparison` | `threshold_*_flazil.csv/.parquet`, `fiar_response_{gradient,association}_flazil.csv`, `dyn_flazil.csv`, `fiar_h2_state_rank_*.csv` | `data/processed/` | `11b_SQ3_robustness`, `13_figures` |
| `09c_FIAR_response_link` | `fiar_response_gradient.csv`, `fiar_response_association.csv` | `data/processed/` | **`13_figures.py:5523`** (blocks the move), `run_sq1.py:137-138`, `tests/capture_sq1_baseline.py:82-83` |

Every one of these has at least one reader that is out of scope
(`13_figures.py`), or a chain of in-scope readers that would all have to move in
the same commit. Nothing is moved.

`12_SQ4_equity` and `12b_SQ4_robustness` are the exception: they already write to
`output/tables/sq4/{primary,robustness}/`.
