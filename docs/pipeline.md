# Pipeline map

The analysis runs in five phases: build, SQ1, SQ2, SQ3, and stability and
figures. Each phase ends in a checkpoint: every stage that writes a result also
writes its own manifest, and the tables and figures of the phase are citable
from it.

![The five phases of the analysis](pipeline.png)

The image is committed at `docs/pipeline.png`, with the vector source in
`docs/pipeline.svg`, so it renders on GitHub and in any Markdown viewer without
a diagram extension. It shows the five phases. The table below lists the stages
of each phase, what they do, their main reads and writes and the stage that must
finish last. The print-only checks `01`, `02` and `05` are noted under Build.
Each stage's header lists every input and output; this page lists the main ones.
`Run after` names the last prerequisite; the full run order is
[README section 5](../README.md#5-how-to-run).

Paths are abbreviated: `raw/` is `data/raw/`, `proc/` is `data/processed/`,
`ref/` is `data/reference/`, `tables/` is `output/tables/` and `figures/` is
`output/figures/`. `<year>`, `<basis>` and `<pair>` are placeholders.

## 1. Build

| Stage | What it does | Reads → writes | Run after |
|---|---|---|---|
| `00_nfip_data_load` | Load the raw NFIP extract and apply the two structural pre-filters | `raw/FimaNfipPoliciesV2.parquet` → `proc/nfip_sfh_primary.parquet` | — |
| `03_nfip_filters_applied` | Apply the quality and exploratory filters to the single-family extract | `proc/nfip_sfh_primary.parquet`, raw NFIP join → `proc/nfip_sfh_analysis.parquet` | `00` |
| `04_acs_data_load` | Download the ACS 5-year tract tables from the Census API | Census API → `raw/acs_<table>_<year>.parquet` | — |
| `04b_acs_race_load` | Download ACS B03002 race and ethnicity, with B01001 as a totals check | Census API → `raw/acs_B03002_<year>.parquet`, `proc/acs_race_<year>.parquet` | — |
| `06_acs_filters_applied` | Merge the ACS tables and apply the median-income quality filter | `raw/acs_<table>_<year>.parquet` → `proc/acs_analysis_<year>.parquet` | `04` |
| `07_acs_nfip_match` | Aggregate policies per tract and divide by ACS income: the tract FIAR | `proc/nfip_sfh_analysis.parquet`, `proc/acs_analysis_<year>.parquet`, crosswalks → `proc/matched_tract_<basis>_<year>.parquet`, `proc/fiar_sample_counts_*.csv` | `03`, `06` |
| `08_NRI` | Build the NRI flood index per tract and per state | `raw/NRI_Table_CensusTracts.csv` → `proc/nri_flood_index_{tract,state}.parquet` | — |
| `07b_tract_units` | Merge retired 2010 tract codes with their 2020 successors into units | `proc/matched_tract_B19013_<year>.parquet`, `proc/nfip_sfh_analysis.parquet`, `proc/nri_flood_index_tract.parquet`, crosswalks → `proc/tract_units_<pair>.parquet`, `proc/unit_panel_<pair>.parquet` | `07`, `08` |

**Print-only checks.** `01_nfip_explore` reads the raw NFIP extract,
`02_nfip_quality_check` runs after `00`, and `05_acs_quality_check` runs after
`04`. They print checks only; they write no data and no manifest. `07b` needs
`07` and `08`; [README section 5](../README.md#5-how-to-run) places it after
SQ1 in the primary run and after `00` and `03` in the pass.

## 2. SQ1

| Stage | What it does | Reads → writes | Run after |
|---|---|---|---|
| `09_SQ1_national` | Estimate the national FIAR distribution and test H1 against CBO (2017) | `proc/matched_tract_<basis>_<year>.parquet`, `proc/nfip_sfh_analysis.parquet`, crosswalks → `proc/fiar_tract_<basis>_<year>.parquet`, `tables/sq1/primary/`, `tables/sq1/diagnostics/` | `07` |
| `09b_SQ1_robustness` | Test whether the SQ1 results stay stable under alternative choices | 09's tract files and ACS tables → `tables/sq1/robustness/` | `09` |
| `09d_benchmark_appendix` | Compare the mean-premium FIAR with Choi et al. (2024) | 09's and 09b's tables → `tables/sq1/appendix/` | `09b` |
| `09e_income_basis_comparison` | Compare the FIAR on the B19013 and B25119_owner income bases | `proc/fiar_tract_B19013_<year>.parquet`, `proc/fiar_tract_B25119_owner_<year>.parquet` → `tables/sq1/diagnostics/09e_*` | `09` |
| `09f_SQ1_benchmark_2020` | Build the pre-reform FIAR benchmark at year-end 2020 | raw NFIP, ACS 2016–2020, `ref/cpi_u_reference.csv`, 09's distribution table → `proc/sq1_benchmark_fiar_tract_2020.parquet`, `tables/sq1/benchmark_2020/` | `09` |

`09` and `09b` each run twice, once per income basis (`--income-basis B19013`
and `--income-basis B25119_owner`).

## 3. SQ2

| Stage | What it does | Reads → writes | Run after |
|---|---|---|---|
| `10_SQ2_indicators` | Compute the change indicators CER, CDI, DII and CTU, and test H2 | `proc/nfip_sfh_analysis.parquet`, `proc/unit_panel_<pair>.parquet`, `proc/fiar_tract_B19013_<year>.parquet`, `proc/acs_analysis_<year>.parquet` → `proc/dyn_*`, `tables/sq2/primary/h2_year_change.csv` | `03`, `07b`, `09` |
| `sq2_hls` | Build the HLS (2019) grid-bootstrap confidence set for the threshold | `proc/nfip_sfh_analysis.parquet`, `proc/unit_panel_<pair>.parquet`, crosswalks → `tables/sq2/diagnostics/hls_mandatory_points/` | `03`, `07b` |
| `10_SQ2_threshold` | Estimate the H3 burden threshold in FIAR for CER, CDI and DII | `proc/unit_panel_<pair>.parquet`, `proc/fiar_tract_B19013_<year>.parquet`, HLS mandatory points → `tables/sq2/primary/threshold_h3_*`, `proc/threshold_h3_*` | `10_SQ2_indicators`, `sq2_hls` |
| `10b_SQ2_robustness` | Run the SQ2 H3 robustness battery | the same inputs as `10_SQ2_threshold` → `tables/sq2/robustness/threshold_h3_robustness.csv` | `10_SQ2_threshold` |
| `10d_SQ2_regime_coefficients` | Decompose the threshold fits coefficient by coefficient | `tables/sq2/primary/threshold_h3_summary.csv` and 10's inputs → `tables/sq2/primary/threshold_h3_regime_coefficients.csv` | `10_SQ2_threshold` |
| `10e_SQ2_slopes` | Refit the regime slopes at every threshold in the HLS confidence set | `tables/sq2/primary/threshold_h3_summary.csv`, the HLS set and grid, per-cell profiles → `tables/sq2/primary/threshold_h3_slopes_*` | `10_SQ2_threshold`, `sq2_hls` |
| `sq2_segmented` | Compare a segmented-regression breakpoint with the Hansen threshold | 10's per-cell panels and profiles → `tables/sq2/robustness/sq2_segmented_breakpoints.csv`, `figures/sq2/` | `10_SQ2_threshold` |
| `sq2_h2a_breadth` | Describe how broadly the H2a policy loss is shared across counties | `proc/threshold_h3_panel_CER_FIAR_bivariate.parquet`, `proc/unit_panel_<pair>.parquet`, `tables/sq2/primary/h2_year_change.csv` → `tables/sq2/diagnostics/h2a_breadth/` | `10_SQ2_indicators`, `10_SQ2_threshold` |

## 4. SQ3

| Stage | What it does | Reads → writes | Run after |
|---|---|---|---|
| `11_SQ3_equity` | Fit the SQ3 equity models H4–H7 and write their tables and figures | `proc/dyn_panel_tract.parquet`, `proc/dyn_panel_unit.parquet`, `proc/acs_race_<year>.parquet`, `proc/nri_flood_index_tract.parquet`, the H2 table → `tables/sq3/primary/`, `figures/sq3/` | `10_SQ2_indicators` |
| `11b_SQ3_coverage_gaps` | Describe tracts without an NFIP policy and state flood risk against uptake | `proc/nfip_sfh_analysis.parquet`, ACS tables, `proc/nri_flood_index_*`, tract shapefile → `tables/sq3/primary/sq3_zero_policy_*`, `sq3_state_risk_vs_uptake.csv`, `figures/sq3/` | `03`, `04b`, `06`, `08` |
| `11c_SQ3_group_means` | Tabulate unadjusted group means by poverty tercile, majority group and bin | `proc/dyn_panel_*`, `proc/fiar_tract_B19013_<year>.parquet`, `proc/acs_race_<year>.parquet`, `proc/nri_flood_index_tract.parquet` → `tables/sq3/primary/sq3_group_means_*`, `figures/sq3/` | `09`, `10_SQ2_indicators` |

## 5. Stability, figures and validation

| Stage | What it does | Reads → writes | Run after |
|---|---|---|---|
| `12_stability` | Re-estimate the main results on county half-samples and leave-one-State-out | the published tables and inputs of 09, 10, 10b and 11 → `tables/stability/stability_summary.csv`, `figures/stability/` | `11` |
| `13_figures` | Draw the thesis figures of Sections 4.1–4.2 and Appendices A, C, D, E and G | tables and intermediates of 00–11 → `figures/`, `tables/provenance/figures_manifest.json` | `12` |
| `stakeholder_map` | Draw the NFIP stakeholder map of the background chapter (Figure 1) | `ref/stakeholder_map_{nodes,edges}.csv` → `figures/diagnostics/`, `tables/provenance/stakeholder_map_manifest.json` | — |
| `15_nfip_long_run_policy_count` | Build the national policies-in-force series, 2009–2025 | raw NFIP, `proc/nfip_sfh_analysis.parquet`, `ref/cpi_u_reference.csv`, the OpenFEMA API cache → `tables/pipeline/nfip_long_run/`, `figures/diagnostics/` | `03` |

**Validation and method evidence.** These are not part of the five-phase run;
they validate the estimator or reproduce Hansen's published example.

| Stage | What it does | Reads → writes | Run after |
|---|---|---|---|
| `sq2_build_durlauf_johnson` | Rebuild the Durlauf–Johnson reference table | `hansen/dur_john.dat` → `ref/dur_john_python.csv` | — |
| `sq2_validate_hansen` | Reproduce Hansen (2000) with the thesis estimator | `ref/dur_john_python.csv`, `hansen/dur_john.dat` → `tables/sq2/diagnostics/hansen_replication/` | — |
| `sq2_hls_mc` | Monte Carlo coverage of the HLS confidence set | `docs/sq2_hls_grid_bootstrap_algorithm.md` → `tables/sq2/diagnostics/hls_mc/` | — |
| `sq2_hls_diagnostics` | Validate the committed HLS Monte Carlo tables; `--run e7`, `e8` or `e9` recomputes the E7–E9 checks | `docs/sq2_hls_grid_bootstrap_algorithm.md` → `tables/sq2/diagnostics/hls_mc/` | — |

The Monte Carlo checks take many hours and are needed only when the estimator
changes; `sq2_validate_hansen --mode final` takes seconds.

## The 2024–2025 pass

The change stages run a second time with `FIA_PAIR=2024_2025`: `00`, `03`,
`07b`, the SQ2 stages and `11`. They read the primary tree's level files and
write under `pairs/2024_2025/`; [README section 5](../README.md#5-how-to-run)
gives the order. The diagram shows the primary run. `13_figures` then runs once
more with the pass set, for the figures that use 2025.
