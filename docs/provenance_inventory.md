# Provenance inventory — stages 10, 11 and 12

Read from the source of each file on 2026-07-28, at commit `10f84b0`; sections
4.5–4.7 added on 2026-07-28 after the `core_stats` extraction and the H4 archive.
Where this disagrees with
`output/tables/diagnostics/audit_A_stage_features.csv`, **this file is right**:
that audit is a text scan and produces false negatives (it reported
`records_git_state = no` for `09`, whose manifest machinery had moved into the
shared module). That audit is also a snapshot and still names the archived H4
artefacts.

The brief calls these "seven files" and then lists eight. There are eight.

## 4.1 — what each stage reads, writes and records

| Stage | Reads | Writes | Log | Manifest | argparse | Seed | Imports SQ1 core |
|---|---|---|---|---|---|---|---|
| `10_SQ2_indicators.py` | `nfip_sfh_analysis.parquet` (03); `data/raw/tab20_tract20_tract10_natl.txt` (manual Census download); `fiar_tract_B19013_2023.parquet` (09, for the canonical tercile cuts); `acs_analysis_{year}.parquet` (06) | 10 CSVs + `dyn_panel_tract.parquet`, all to `data/processed/` | **no** | **no** | **no** | `RANDOM_SEED` | no — loads `10_SQ2_threshold.py` by path for `_national_income_tercile_cuts` |
| `10_SQ2_threshold.py` | `fiar_tract_B19013_{year}.parquet` (09); `nfip_sfh_analysis.parquet` (03); `acs_analysis_{year}.parquet` (06); `06_fiar_percentiles_by_year.csv` | `threshold_h3_summary.csv`, `threshold_estimates.csv`, `threshold_h2_outcome_change.csv`, `threshold_hbs.csv`, `threshold_income_tercile_interaction.csv`, `threshold_external_comparison.csv`, per-outcome panel + bootstrap parquets — all to `data/processed/` | **no** | **yes** — `data/processed/threshold_h3_manifest.json` | yes | `RANDOM_SEED` | yes |
| `10b_SQ2_robustness.py` | via `10_SQ2_threshold` (loaded by path); no direct reads | `threshold_h3_robustness.csv`, `data/processed/robustness/threshold_h3_panel_*.parquet` | **no** | **no** | yes | **none declared** (inherits 10's) | no |
| `11_SQ3_coastal_inland.py` | `fiar_tract_B19013_{year}.parquet` (09); `dyn_panel_tract.parquet` (10_SQ2_indicators); `data/raw/NRI_Table_CensusTracts.csv` | 3 CSVs + 5 redirected `*_coastal_inland` threshold artefacts, all to `data/processed/` | **no** | **no** | **no** | `RANDOM_SEED` | no — loads `11_SQ3_statecomparison.py` by path |
| `11_SQ3_statecomparison.py` | `fiar_tract_B19013_{year}.parquet` (09); `dyn_panel_tract.parquet` (10); `NRI_Table_CensusTracts.csv`; the redirected `*_flazil` threshold CSVs it causes to be written | 9 numbered CSVs to `output/sq3/fl_az_il/`; figures to `output/figures/sq3_flazil/`; `*_flazil` threshold artefacts to `data/processed/` | **yes** — `output/sq3/fl_az_il/sq3_fl_az_il_detailed.log` | **no** — `OutputManifest` is a printed list of paths, not a provenance record | **no** | `RANDOM_SEED` | **no** (was yes — see 4.5) |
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

### `data/processed/smoke/` — test output inside the data directory

**Recorded, not changed.** `10_SQ2_threshold.py`'s smoke mode writes its full
artefact set — panels, bootstrap draws, summary, manifest — into
`data/processed/smoke/`. That is a *test* tree living inside the *intermediates*
tree, so a reader walking `data/processed/` cannot tell a smoke artefact from a
thesis one by location, and anything that scans the data directory (the
environment check in `tests/test_environment_agreement.py` scans it for
manifests) sees both.

This is the same class of problem as `09c_FIAR_response_link`'s output location
in the table above: an artefact filed by the stage that happened to write it
rather than by what it is. It belongs to a later task, with that one. Nothing is
moved here, because the smoke set has readers — `10b_SQ2_robustness` and the
smoke workflow itself — that would have to move in the same commit.

## 4.5 — the shared modules and the layering rule

Three modules in `src/` carry no pipeline number, because a number in this
project means a position in the data-dependency order and a library has none.

| Module | What it holds | Who may import it |
|---|---|---|
| `core_io.py` | provenance and I/O: hashes, git state, environment, manifests, the console tee, staleness guards | stages 00–13 |
| `core_stats.py` | numerical helpers: `weighted_quantiles` | stages 00–13 |
| `sq1_core.py` | SQ1 domain: FIAR formulas, the literature benchmarks, verdict logic, the income-basis spec | **only** SQ1 (09, 09b, 09c, 09d, 09e) |

**`core_stats.py` (new, 2026-07-28).** `11_SQ3_statecomparison.py` imported
`sq1_core` for one symbol, `weighted_quantiles`, and carried a
`TODO(author decision)` recording the layering violation. A second quantile
implementation was never an option — two implementations would differ in their
interpolation rule and the difference would be attributed to the state contrast
rather than to the code — so the function moved to a neutral layer instead. Only
`weighted_quantiles` moved: the call graph shows it depends on nothing else in
`sq1_core`, and the county-block bootstrap, the percentile CI and the Holm
adjustment have no consumer outside SQ1. `sq1_core` imports `core_stats` and does
**not** re-export it.

`grep -rn "import sq1_core" src/` now returns only the five SQ1 stages. The
layering rule has no exception.

## 4.6 — data-contract dependencies that are not imports

Coupling a grep for `import` will not find. Listed so a change on one side is
known to have a reader on the other.

| Consumer | Depends on | Enforced by |
|---|---|---|
| `10_SQ2_threshold.py:2280` | the `P{q}` columns of `output/tables/sq1/primary/06_fiar_percentiles_by_year.csv`, whose set is driven by `sq1_core.DISTRIBUTION_PERCENTILES`. SQ2 wants `EXTERNAL_PCTLS = [75, 90, 95]` | nothing — the code compares only the percentiles actually present and prints a warning naming the missing ones. **No import**, so SQ2 does not reach into SQ1 to learn them |

This is the right shape for a stage that must not import `sq1_core`: SQ2 reads a
file SQ1 wrote and degrades legibly if a column it wanted is absent, rather than
raising a `KeyError` after the whole analysis has run. It is recorded because
narrowing `DISTRIBUTION_PERCENTILES` would silently shrink SQ2's external
comparison to a warning line, and nothing would fail when it did.

## 4.7 — archived artefacts

`archive/2026-07-24_threshold_h4/` holds eleven H4 burden-threshold artefacts
moved out of `data/processed/` and `data/processed/smoke/` on 2026-07-28, with
the `smoke/` split preserved. They were written by a version of
`10_SQ2_threshold.py` that no longer exists: the H4 → H3 rename in that script is
complete, so nothing on the current pipeline writes, refreshes or reads any of
them. `data/processed/threshold_h4_manifest.json` recorded Python 3.12.13 and was
the single failure in `tests/test_environment_agreement.py`; because no script
writes it, no re-run could have fixed it.

The H3 set is the successor and is strictly richer — it additionally carries
`threshold_h3_bootstrap_{CER,CDI,DII}.parquet`.

Nothing in `archive/` is reproducible from current code, and nothing in the
pipeline may read it. See `archive/README.md`.
