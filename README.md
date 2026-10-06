# Flood insurance burden after Risk Rating 2.0 - analysis code

## 1. What this repository does

This repository holds the analysis code for a thesis on the household burden
of National Flood Insurance Program (NFIP) premiums after Risk Rating 2.0. The
central measure is the FIAR, the Flood Insurance Affordability Ratio: the
median annual premium of the owner-occupied single-family policies in a census
tract divided by the tract's median household income (the CBO 2017 analog;
the mean-premium form of Choi et al. is carried as a second definition). Three
research questions use it:

- **SQ1** - what the post-Risk Rating 2.0 FIAR distribution across U.S. tracts
  looks like, and how it compares with the pre-reform benchmark (CBO 2017).
- **SQ2** - along which margins NFIP protection changed between the two
  snapshots (policies, coverage, deductibles, contents cover), and whether
  the change depends on the tract's burden continuously or jumps above a
  threshold.
- **SQ3** - how observed NFIP protection is distributed and changing across
  socioeconomic and racial-ethnic lines, and what the tract-level measure hides
  about households inside a tract.

The primary window is 2023 -> 2024 (`YEARS` in `config.py`). The change
outcomes are also computed for the 2024 -> 2025 pass (section 4, "Passes").

## 2. Layout

| Folder | What it holds |
|---|---|
| `src/` | The pipeline stages (numbered) and their shared modules. Every file opens with the same header: PURPOSE, INPUTS, OUTPUTS, RUN, CONTENTS, CONTRACT, REGISTER. |
| `tests/` | The test suite, `tests/helpers.py` (shared loaders and fixtures), frozen baselines (`tests/baseline/`) and miniature data samples (`tests/fixtures/`). Each test module's header states what it covers, what it pins and whether it needs `data/processed/`. |
| `scripts/` | Stand-alone tools outside the pipeline: data pulls with provenance, the CPI-U reference fetch, the two cleanup guards (`d2_label_diff.py`, `d3_ast_proof.py`), the pass-invariance pin procedure (`d2_author_steps.py`), audits and two SQ2 diagnostics. Every script is cited in a register entry. |
| `docs/` | The decision registers, the preregistrations, the SQ2 method document and `docs/evidence/` (dated measurement records cited by the registers). |
| `data/` | `data/raw/` (downloads) and `data/processed/` (intermediate files) are not tracked. `data/reference/` holds small tracked reference tables, among them the CPI-U annual averages 2009-2025 (`cpi_u_reference.csv`). `data/README.md` states what may live where. |
| `output/tables/` | Every citable result table, tracked. Seven folders: `sq1/`, `sq2/`, `sq3/`, `casestudies/`, `pipeline/`, `provenance/`, `archive/`. |
| `output/figures/` | Rendered figures, not tracked. `13_figures.py` writes the groups `data/`, `sq1/` and `sq2/` (60 figures at the last run; the group `casestudies/` is registered and holds no figure); `11_SQ3_equity.py`, `11b` and `11c` write `sq3/`; `sq2_segmented.py` writes one figure into `sq2/`; stage 15, the C20 diagnostic and the two SQ2 diagnostics write `diagnostics/`. |
| `output/logs/` | Run logs, not tracked. |
| `pairs/2024_2025/` | The pass tree (section 4): its own `data/processed`, `output/tables`, `output/logs`; not tracked except the pass tables. |
| `hansen/` | Bruce Hansen's R replication code for threshold estimation and the Durlauf-Johnson data set, used to validate the SQ2 estimator. |
| `config_template.py` | Template for the local `config.py` (paths, Census API key, analysis years, in-force definition). `config.py` is not tracked. |

## 3. Pipeline

Run times are the `runtime_seconds` of the last run recorded in each stage's
committed manifest (rounded). A blank cell means the stage writes no manifest.

### Data build

| Stage | Reads | Writes | Last run |
|---|---|---|---|
| `00_nfip_data_load.py` | `data/raw/FimaNfipPoliciesV2.parquet` | `data/processed/nfip_sfh_primary.parquet` | 66 s |
| `01_nfip_explore.py` | the raw NFIP extract | nothing (prints the evidence for the filters in 03) | |
| `02_nfip_quality_check.py` | `nfip_sfh_primary.parquet`, the raw extract | nothing (prints quality checks) | |
| `03_nfip_filters_applied.py` | `nfip_sfh_primary.parquet`, the raw extract | `data/processed/nfip_sfh_analysis.parquet` | 176 s |
| `03b_counting_unit_diagnostic.py` | `nfip_sfh_analysis.parquet`, `nfip_sfh_primary.parquet` | `output/tables/pipeline/counting_unit/` | 7 s |
| `03c_rate_generation_cohorts.py` | `nfip_sfh_analysis.parquet` | `output/tables/pipeline/rate_generation_cohorts/` | |
| `04_acs_data_load.py` | Census API (ACS 5-year, eight tables, vintages 2023 and 2024) | `data/raw/acs_<table>_<year>.parquet` | 2,400 s |
| `04b_acs_race_load.py` | Census API (B03002, B01001) | `data/raw/acs_B03002_*`, `acs_B01001_*`, `data/processed/acs_race_<year>.parquet` | 629 s |
| `05_acs_quality_check.py` | the raw ACS tables | nothing (prints quality checks) | |
| `06_acs_filters_applied.py` | the raw ACS tables | `data/processed/acs_analysis_<year>.parquet` | 3 s |
| `07_acs_nfip_match.py` | `nfip_sfh_analysis.parquet`, `acs_analysis_<year>`, raw B19001, B19013 and B25119, the Census tract relationship files | `data/processed/matched_tract_<basis>_<year>.parquet` and the match counts; owns `in_force_predicate`, the one in-force definition | 27 s |
| `07b_tract_units.py` | `nfip_sfh_analysis.parquet`, `acs_analysis_<year>`, 07's (or, in a pass, 09's) tract file, the NRI tract index, the relationship files | `data/processed/tract_units_<pair>.parquet`, `unit_panel_<pair>.parquet` - the merged tract UNITS every change outcome is computed on (C20) | 54 s |
| `08_NRI.py` | `data/raw/NRI_Table_CensusTracts.csv` | `data/processed/nri_flood_index_{tract,state}.parquet` (read by 07b, 11, 11b, 14, 14b) | 13 s |

### SQ1

| Stage | Reads | Writes | Last run |
|---|---|---|---|
| `09_SQ1_national.py` | `matched_tract_<basis>_<year>`, `nfip_sfh_analysis.parquet`, `data/reference/cpi_u_reference.csv` | `data/processed/fiar_tract_<basis>_<year>.parquet`; `output/tables/sq1/primary/` (or `sq1/owner_income_B25119/` for the owner basis) | 45 s / 53 s |
| `09b_SQ1_robustness.py` | 09's tract files and tables, 06, 07 | `output/tables/sq1/robustness/` (per basis) | 71 s / 66 s |
| `09c_FIAR_response_link.py` | 07b's unit files, `fiar_tract_B19013_<baseline year>`, `nfip_sfh_analysis.parquet` | `output/tables/sq1/primary/response/` (FIAR-decile gradients, rank and slope statistics of the change outcomes) | 128 s |
| `09d_benchmark_appendix.py` | 09's tract files and tables, 09b's tables | `output/tables/sq1/appendix/` | 6 s |
| `09e_income_basis_comparison.py` | `fiar_tract_` for both income bases | `output/tables/sq1/diagnostics/` | 33 s |

### SQ2

| Stage | Reads | Writes | Last run |
|---|---|---|---|
| `10_SQ2_indicators.py` | `nfip_sfh_analysis.parquet`, 07b's unit files, `fiar_tract_B19013_<y>`, `acs_analysis_<y>`, the relationship files | `data/processed/dyn_*` (the change indicators per unit, their distributions, the tract panel, the income split and levels); `output/tables/sq2/primary/sq2_indicators_manifest.json` | 99 s |
| `sq2_hls.py` (run as a script) | 03, 06, 07b and 09 files | `output/tables/sq2/diagnostics/hls_mandatory_points/` (needed by 10's Stage 2b) | 21 s |
| `10_SQ2_threshold.py` | `nfip_sfh_analysis.parquet`, 07b's unit files, `fiar_tract_B19013_<year>`, `acs_analysis_2023` | `output/tables/sq2/primary/threshold_h3_*`; per-cell panels and profiles in `data/processed/` | 3,144 s |
| `10b_SQ2_robustness.py` | the same inputs as 10 | `output/tables/sq2/robustness/` (including the H2 year-change test) | 512 s |
| `10d_SQ2_regime_coefficients.py` | `threshold_h3_summary.csv` and 10's inputs | `output/tables/sq2/primary/threshold_h3_regime_coefficients.csv`, `threshold_h3_control_means.csv` | 2 s |
| `10e_SQ2_slopes.py` | 10's summary, HLS set and grid, per-cell files | `output/tables/sq2/primary/threshold_h3_slopes_*`, `threshold_h3_second_threshold.csv` | 289 s |
| `sq2_segmented.py` | 10's per-cell panels and profiles, `threshold_h3_summary.csv` | `output/tables/sq2/robustness/sq2_segmented_breakpoints.csv`; figure `output/figures/sq2/sq2r_segmented_vs_hansen.png` (sha256 in its manifest) | 93 s |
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
| `11_SQ3_equity.py` | `nfip_sfh_analysis.parquet`, `acs_analysis_2024`, `acs_race_2024`, `dyn_panel_tract` and `dyn_panel_unit`, 07b's unit panel, `fiar_tract_B19013_2024`, the NRI tract index | `output/tables/sq3/primary/` (coefficients, diagnostics, marginal effects, H6 with poverty, H7 misclassification, sample); figures `output/figures/sq3/` and `sq3/diagnostics/` | 58 s |
| `11b_SQ3_coverage_gaps.py` | `nfip_sfh_analysis.parquet`, `acs_analysis_2024`, `acs_race_2024`, the NRI tract and state indices | `output/tables/sq3/primary/sq3_zero_policy_*`, `sq3_state_risk_vs_uptake.csv`; three figures in `sq3/` | 4 s |
| `11c_SQ3_group_means.py` | 11's inputs through 11's builders | `output/tables/sq3/primary/sq3_group_means_*`, `sq3_raw_bins.csv`, `sq3_raw_lowess.csv`; seven figures in `sq3/` (unadjusted group means, no model) | 7 s |
| `13_figures.py` | tables and intermediates of 03, 04, 07, 07b, 09, 09b, 09c, 10_SQ2_indicators, 10_SQ2_threshold and 10b; `data/reference/` | 60 figures in `output/figures/<group>/`; `output/tables/provenance/figures_manifest.json` | 50 s |
| `14_casestudies.py` | `dyn_panel_tract.parquet`, 07b's unit files, `fiar_tract_B19013_<year>`, the NRI flood index | `output/tables/casestudies/fl_az_il/` | 70 s |
| `14b_casestudies_robustness.py` | 14's inputs and its rank summary | `output/tables/casestudies/fl_az_il/06_tsunami_robustness_*` | 1 s |
| `15_nfip_long_run_policy_count.py` | the raw NFIP extract, the OpenFEMA v2 API (cached under `data/raw/openfema_v2_api/`), `data/reference/cpi_u_reference.csv`; 10_SQ2_indicators for the coverage and deductible definitions | `output/tables/pipeline/nfip_long_run/`: policies in force 2009-2025, the owner-SFH median premium and the owner-SFH portfolio (coverage, deductibles, contents share per policy) 2009-2025, nominal and 2024 USD, the local-vs-API checks at 2024-12-31 and 2025-12-31, `provenance.json`; four figures in `output/figures/diagnostics/` | about 30 s (`--offline`); 982 s with `--api-all-years` on a cold API cache, 56 s with the cache filled (chain run, dba0fd7) |

### Shared modules

| Module | Role |
|---|---|
| `core_io.py` | Run context (primary pass, `FIA_PAIR`), the clean-tree, input and producer-staleness guards, sibling loading by path, manifests, logs. |
| `core_stats.py` | Shared numerical helpers (weighted quantiles, Moran's I on residuals, income tercile cuts, CPI deflation). |
| `core_geo.py` | Tract GEOID handling and the Connecticut planning-region mapping. |
| `labels.py` | The single source of every label, footnote and verdict wording (section 7). |
| `sq1_core.py` | SQ1 definitions (the two FIAR forms, the income bases) and the per-basis output paths. |
| `sq2_core.py` | The SQ2 outcome definitions and their tract aggregation. |
| `nfip_universes.py` | The one definition of the owner-occupied SFH sample (the SQL used by 00, 03 and 15). |

## 4. How to run

**Environment.** Create the conda environment from `environment.yml`
(Python 3.12). Copy `config_template.py` to `config.py` in the repository root
and enter a Census API key; `config.py` is never committed. Place
`FimaNfipPoliciesV2.parquet`, the NRI tract table, the Census relationship
files and, for `13_figures.py`, the shapefiles and GeoJSON files it declares
under `data/raw/`. On Windows, open every shell with
`set PYTHONIOENCODING=utf-8` (the stages print UTF-8) and
`set GIT_ASK_YESNO=false` (a fast-forward that empties a directory otherwise
stops at a prompt).

**Order.** Run the stages from the repository root, e.g.
`python src/00_nfip_data_load.py`, in this order:

1. NFIP: 00, then 03 (01 and 02 print evidence only; 03b and 03c are
   diagnostics).
2. ACS: 04, 04b, then 06 (05 prints checks only).
3. 07, 08, then 07b.
4. SQ1: 09 once per income basis (`--income-basis B19013`, then
   `--income-basis B25119_owner`), then 09b per basis, then 09c and 09d
   (B19013 only), then 09e.
5. SQ2: 10_SQ2_indicators, `python src/sq2_hls.py`, 10_SQ2_threshold
   `--mode final`, 10b, 10d, 10e, then sq2_segmented.
6. SQ3: 11, 11b, 11c.
7. 14 and 14b, then 13. 15 reads no file of the other stages (the raw
   extract, the API cache and the CPI reference only) and can run at any
   point; it loads 10_SQ2_indicators for its coverage and deductible
   definitions.

**Shared flags.** Every numbered stage refuses to run on a dirty git working
tree. Untracked files under `output/`, `data/` and `pairs/` do not count as
dirty. `--allow-dirty` overrides the refusal; the manifest records it,
and such a run cannot be cited as reproducible from a commit. Most stages also
take `--force`, which runs although a declared input is older than what it was
derived from; the manifest records which inputs were overridden. In
`13_figures.py`, `--force` instead overwrites existing figures, and the stale-input
override is `--allow-stale`. A stage whose declared input was produced after the
stage's own last run refuses without `--force` (producer-staleness guard); the
cure is to re-run the producer chain, not to force.

**Passes.** By default every stage runs on the primary window. Setting
`FIA_PAIR=2024_2025` moves `data/processed`, `output/tables` and `output/logs`
under `pairs/2024_2025/`; the pass reads the primary tree's level files
(ACS, the baseline FIAR) and recomputes the change outcomes only. Pass chain:
00, 03, 07b, 09c, 10_SQ2_indicators, sq2_hls, 10_SQ2_threshold, 10b, 10d, 10e,
sq2_segmented, 11 (H5 only), 13. Eleven stages refuse to run outside the
primary pass (`core_io.require_primary`); 09 and 09b must never run with
`FIA_PAIR` set. `FIA_UNIVERSE` was removed in CL-4.1; a run that sets it is
refused.

**Tests.** `python -m pytest` from the repository root (`pytest.ini` sets
`tests/`). At commit 3aaaf88 the suite collects 1,989 tests. With
`data/raw/` and `data/processed/` present it gives 1,988 passed and 1 expected
failure (two more than at the hand-in README b5f2d9e: `test_environment_agreement`
checks every committed manifest twice, and 03c's first manifest was committed
in the chain run, 48f631b). In a checkout without those two folders about 40 tests fail or
error (38 failed and 2 errors at the D3.5 anchor); every one needs a file
from those folders, and 20 test modules skip without `data/processed/`.

**Cleanup guards.** `scripts/d2_label_diff.py` proves a text-only change left
every number in the tables unchanged; `scripts/d3_ast_proof.py` proves a
structure-only change left every function and class body identical to the
anchor commit, up to listed deletions and renames. Both are run before a
cleanup batch is merged and quoted in its register entry.

## 5. Where the decisions are

| File | Covers |
|---|---|
| `docs/decisions_sq1.md` | SQ1 decisions, and since CL-2 every new entry: the rebuilt SQ3, the counting-unit correction (C20), the cleanup batches (CL-3, CL-4, D1-D3) and their findings (F-1 onwards). |
| `docs/decisions_sq2.md` | SQ2 threshold decisions. |
| `docs/decisions_sq3.md` | The retired coastal/inland SQ3. |
| `docs/decisions_sq4.md` | The equity analysis, which became today's SQ3 on 2026-08-14. |
| `docs/sq2_parked_items.md` | Items parked for later, one row each. |
| `docs/raw_inputs_provenance.md` | Where every raw input came from, with checksums. |

The registers are append-only: a correction is a new dated entry, never an edit
of an old one. The preregistrations (`docs/preregistration_sq1.md`, `_sq2.md`,
`_sq4.md`) follow the same rule. `docs/evidence/` holds the measurement records
that tracked files cite. `docs/sq2_hls_grid_bootstrap_algorithm.md` governs the
SQ2 method: `sq2_hls.py` and `10_SQ2_threshold.py` cite its sections for every
equation of the confidence set.

## 6. Known open items

Numbered findings (F-nn) are recorded in `docs/decisions_sq1.md` with the
batch that found them; this list names the ones still open at the last edit of
this file.

- SfS consultation pending: Gamma vs raw-dollar OLS and coefficients vs
  average partial effects in SQ3 (F-37/F-38); the functional form of poverty
  in H4 (linear preregistered, AIC-best form shown, the others as
  sensitivity).
- Not built: H4e (CRS premium relief); H5e (presence exit, a tract going from
  >= 1 to 0 policies); a minimum-policy-floor sensitivity for CER.
- F-47 / F-48: 09, 09b and 09d print non-ASCII characters; the batch files set
  `PYTHONIOENCODING=utf-8` instead of the stages avoiding them.
- F-49: `output/tables/** -text` pins bytes, so 66 CSVs written on Windows
  carry CRLF in the index while the SQ2 tables carry LF; a one-time
  normalisation is a decision, not a fix.
- F-50: stage 11's figures are not pinned by sha256 (13, 15 and
  sq2_segmented pin theirs).
- F-126: 09c and 10_SQ2_indicators write INTEGER instead of DECIMAL
  deductible literals since CL-4.12; value-equal in a synthetic check,
  proved byte-identical by the full re-run of 2026-10-05/06.
- F-131: the 2009 building deductible per policy in stage 15's portfolio
  series (971 USD) sits far below 2010; the deductible-code coverage of
  2009 needs a look before 2009 is read as a level.
- D3.6: `docs/` has not had the uniform-header pass that `src/`, `tests/`
  and `scripts/` have (D3.0 to D3.5).
- Post hand-in restructures recorded with D3.0 and D3.4 (F-51 onwards): the
  helper split, a uniform CLI, the private names read across stages.
- Ideas, not pursued: a tract-level household-income series 2009-2024 beside
  stage 15's premium series (needs ACS vintages 2009-2022 and per-year
  policy weights; the 2020 tract-vintage break); a fixed-cohort premium
  series.

## 7. Conventions

- Every stage that writes results also writes a JSON manifest: its inputs
  with sha256, its outputs, git state, environment and run time.
  01, 02 and 05 print only and write none; `sq2_trim_diagnostic.py` writes none.
- `output/tables/**` and `docs/evidence/**` are `-text` in `.gitattributes`: git
  stores their bytes unchanged, so a sha256 in a manifest matches the committed
  file. The SQ2 tables and their frozen copies are additionally pinned to LF.
- Commit subjects take the form `type(scope): subject`, the scope optional,
  e.g. `fix(sq2): ...` or `docs(output): ...`. Messages are ASCII and committed
  from a file with `--cleanup=verbatim`.
- Figures are not tracked. `13_figures.py` records the sha256 of every figure
  it draws in `output/tables/provenance/figures_manifest.json`; stage 15 and
  `sq2_segmented.py` record theirs in their own manifests.
- `src/labels.py` is the single source of labels: every axis label, legend
  entry, title, footnote, verdict sentence and `*_label` column reads its
  wording from it; a stage never types a label of its own.
- The change indicators are signed so that + is adverse for every one: CER
  (net policy loss), CDI (coverage per policy fell), DII (deductible rose),
  CTU (share with contents cover fell).
- A cleanup batch changes either structure or content, never both; each is
  proved by the matching guard (section 4) and recorded in the register with
  its anchor commit, the proof line and the suite's last line.
