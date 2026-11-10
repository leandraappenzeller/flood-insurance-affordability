# Flood Insurance Affordability after Risk Rating 2.0 — analysis code

Analysis code of the Master's thesis *Flood Insurance Affordability after Risk
Rating 2.0* by Leandra Appenzeller, ETH Zurich, 2026, supervised by
Prof. David Bresch.

## 1. What this repository does

The thesis asks how affordable National Flood Insurance Program (NFIP) flood
insurance is under risk-based pricing (Risk Rating 2.0), where insurance
protection erodes, and who insurance leaves behind. The burden is measured by
the Flood Insurance Affordability Ratio (FIAR): the median annual premium of
the owner-occupied single-family policies in a census tract divided by the
tract's median household income.

The code thus answers three sub-questions:

- **SQ1** — the FIAR across U.S. census tracts after every policy had been
  rated under Risk Rating 2.0, against the pre-reform benchmark of 0.8 %
  (H1).
- **SQ2** — along which margins protection eroded from 2023 to 2024
  (policies, coverage, deductible), and whether erosion depends on the FIAR
  continuously or with a threshold (H2, H3).
- **SQ3** — how protection is distributed and changing across the poverty and
  the racial and ethnic composition of census tracts, including Community
  Rating System discounts (H4–H7).

Every hypothesis comes with robustness checks, and some with extensions;
section 2 lists them with the script and the table that hold them.

**Where to start.** Eight scripts in `src/analysis/` hold the analysis and its
robustness: `09_SQ1_national.py`, `09b_SQ1_robustness.py`,
`10_SQ2_indicators.py`, `10_SQ2_threshold.py`, `10b_SQ2_robustness.py`,
`sq2_segmented.py`, `11_SQ3_equity.py` and `12_stability.py`. Section 2 shows
which hypothesis each one tests. The pipeline at a glance — the five phases,
every stage and its main inputs and outputs — is in
[docs/pipeline.md](docs/pipeline.md).

Eleven scripts in `src/preprocessing/` load and clean the data, in the order
of their numbers:

- `00_nfip_data_load.py`: loads the NFIP policy extract
- `01_nfip_explore.py`, `02_nfip_quality_check.py`: check the NFIP variables;
  they print and write no data
- `03_nfip_filters_applied.py`: applies the sample filters to the policies
- `04_acs_data_load.py`, `04b_acs_race_load.py`: download the ACS 5-year
  tables from the Census API (04b: race and ethnicity)
- `05_acs_quality_check.py`: checks the ACS variables; prints only
- `06_acs_filters_applied.py`: merges the ACS tables and filters on median
  income
- `07_acs_nfip_match.py`: aggregates the policies per census tract and
  divides by ACS income, the tract FIAR
- `07b_tract_units.py`: merges retired 2010 tract codes with their 2020
  successors, for the change analyses
- `08_NRI.py`: the flood risk of each tract from FEMA's National Risk Index

Supplementary analyses for the appendices:

- `09d_benchmark_appendix.py`: comparison with Choi et al. (2024)
- `09e_income_basis_comparison.py`: the FIAR on owner income (B25119)
- `09f_SQ1_benchmark_2020.py`: the FIAR at the end of 2020, before the reform
- `10d_SQ2_regime_coefficients.py`, `10e_SQ2_slopes.py`: the threshold fits
  coefficient by coefficient, and their slopes across the confidence set
- `sq2_h2a_breadth.py`: how broadly the policy loss is shared across counties
- `11b_SQ3_coverage_gaps.py`: tracts without any policy, and flood risk
  against take-up per State
- `11c_SQ3_group_means.py`: unadjusted means by poverty tercile and majority
  group
- `15_nfip_long_run_policy_count.py`: national policies in force and median
  premium, 2009–2025

Method and its validation: `src/analysis/sq2_hls.py` builds the confidence set
of the threshold (Hidalgo, Lee & Seo 2019) for `10_SQ2_threshold.py`;
`src/validation/` replicates Hansen (2000) with the thesis estimator and
checks the confidence set by Monte Carlo. `src/figures/` draws most figures
(section 6 maps every figure to its script), and `src/lib/` holds the
definitions several stages share.

## 2. Hypotheses and where they are tested

| Hypothesis | Thesis | Script (`src/analysis/`) | Table (`output/tables/`) | Where to look |
|---|---|---|---|---|
| H1: median FIAR above 0.8 % | 4.1, App. D | `09_SQ1_national.py` | `sq1/primary/04_h1_summary_2024.csv` | `overall_h1_verdict` |
| H2a–c: erosion on the three margins | 4.2.1, App. E | `10_SQ2_indicators.py` | `sq2/primary/h2_year_change.csv` | `verdict`; rows CER (H2a), CDI (H2b), DII (H2c) |
| H3: threshold in the relationship of FIAR and erosion | 4.2.2, App. E | `10_SQ2_threshold.py` | `sq2/primary/threshold_h3_summary.csv` | `outcome_h3_verdict` where `is_thesis_primary_cell` is True |
| H3: confidence set of the threshold | 4.2.2, App. E | `10_SQ2_threshold.py`, `sq2_hls.py` | `sq2/primary/threshold_h3_hls_set.csv` | |
| H4a–d | 4.3.1, App. F | `11_SQ3_equity.py` | `sq3/primary/sq3_verdicts.csv` | `verdict` where `role` is primary |
| H5a–d | 4.3.2, App. F | `11_SQ3_equity.py` | same | same |
| H6a–d | 4.3.3, App. F | `11_SQ3_equity.py` | same | rows with `term` JOINT (the joint test) |
| H7a–b | 4.3.4, App. F | `11_SQ3_equity.py` | same | `verdict` where `role` is primary |

Robustness and supporting results:

| What | Thesis | Script | Table (`output/tables/`) |
|---|---|---|---|
| FIAR at the end of 2020, before the reform | 4.1 | `09f_SQ1_benchmark_2020.py` | `sq1/benchmark_2020/` |
| SQ1 robustness | App. D | `09b_SQ1_robustness.py` | `sq1/robustness/r06_robustness_summary.csv` |
| H3 robustness | App. E | `10b_SQ2_robustness.py` | `sq2/robustness/threshold_h3_robustness.csv` |
| H3 segmented regression | App. E | `sq2_segmented.py` | `sq2/robustness/sq2_segmented_breakpoints.csv` |
| H3 regime coefficients and slopes | App. E | `10d_SQ2_regime_coefficients.py`, `10e_SQ2_slopes.py` | `sq2/primary/threshold_h3_regime_coefficients.csv`, `threshold_h3_slopes_summary.csv` |
| SQ3 coefficients, marginal effects, diagnostics | App. F | `11_SQ3_equity.py` | `sq3/primary/sq3_coefficients.csv`, `sq3_marginal_effects.csv`, `sq3_diagnostics.csv`, `sq3_h6_poverty.csv` |
| SQ3 means by poverty tercile and majority group | 4.3 | `11c_SQ3_group_means.py` | `sq3/primary/sq3_group_means_terciles.csv`, `sq3_group_means_majority.csv` |
| Stability of the main results | App. D, E, F | `12_stability.py` | `stability/stability_summary.csv` |
| 2024 to 2025 | App. E, F | the same scripts, run as the pass (section 5) | `pairs/2024_2025/output/tables/` |

Extensions (Appendix G):

| What | Script | Table (`output/tables/`) |
|---|---|---|
| Poverty share as threshold variable | `10_SQ2_threshold.py` | `sq2/primary/threshold_h3_summary.csv`, rows with `threshold_variable_column` poverty_rate |
| Households a tract-level burden misclassifies | `11_SQ3_equity.py` | `sq3/primary/sq3_misclassification.csv` |
| Complete exit of a tract | `11_SQ3_equity.py` | `sq3/primary/sq3_verdicts.csv`, rows EXIT |
| Tracts without any policy; States with high flood exposure but low take-up | `11b_SQ3_coverage_gaps.py` | `sq3/primary/sq3_zero_policy_*.csv`, `sq3_state_risk_vs_uptake.csv` |
| Comparison with Choi et al. (2024) | `09d_benchmark_appendix.py` | `sq1/appendix/` |

Suffixes in the SQ3 tables mark sensitivity variants: `-USD` coverage in
dollars, `-MAX` the share of the program maximum, `-P` with poverty as a
control, `H7b-5` at least five discounted policies per tract; `EXIT` is the
robustness check of H5a. In the threshold tables, `H0` and `H1` in the test
description are the null and the alternative of the statistical test, not the
thesis H1.

## 3. Data

All inputs are public. They are not in the repository: `data/raw/` and
`data/processed/` together hold about 6 GB and are not tracked.
`data/README.md` lists where each file goes.

| Source | File in `data/raw/` | Version | Read by | Thesis |
|---|---|---|---|---|
| NFIP policies: OpenFEMA, *FIMA NFIP Redacted Policies* v2 | `FimaNfipPoliciesV2.parquet` | publisher refresh 2026-06-01, retrieved 2026-08-25 | 00–03, 09f, 11b, 13, 15 | App. A |
| American Community Survey, 5-year estimates, Census API | `acs_<table>_<year>.parquet` | 2023 and 2024 releases, retrieved 2026-08-25 | 04–07, 09b | App. B |
| Census tract relationship files (2010 to 2020; Connecticut 2022) | `tab20_tract20_tract10_natl.txt`, `acs22_cousub22_tract22_st09.txt` | rel2020, rel2022 | 07, 07b, 09, 09b, 09f, 10, 10b, 10d, 11, 11b, 11c, 12, sq2_hls | App. C |
| FEMA National Risk Index, census tracts | `NRI_Table_CensusTracts.csv` | v1.20.0 | 08 | App. F |
| ACS 5-year 2020, for the 2020 benchmark | `benchmark_2020/` | 2020 release | 09f | 4.1 |
| Census cartographic boundary file, census tracts, 1:500,000 ([zip](https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_tract_500k.zip)) | `geo/us_tracts/cb_2020_us_tract_500k.shp` | 2020 | 11b, 11c (maps) | |
| State outlines, `data/geojson/us-states.json` of [PublicaMundi/MappingAPI](https://github.com/PublicaMundi/MappingAPI) | `us-states.geojson` | identical bytes, sha256 `6f23ed91fce2c25d57c01d83225342ba40258e9571c486c3999bd827c80d193b` | 11b, 11c (maps) | |

The ACS tables are B19013 (median household income), B19001 (income
brackets), B17001 (poverty), B25003 (tenure), B25119 (income by tenure) and,
in 04b, B03002 (race and ethnicity) with B01001 as a check of its totals.
B25091, B25032 and B25118 are downloaded and checked but not used. The
`Read by` column names the stages that use the raw file directly; each stage
header lists the exact paths.

`docs/raw_inputs_provenance.md` records the URL, retrieval date and sha256 of
the ACS tables, the relationship files and the NRI table. The NFIP extract
(4.9 GB, 73,601,802 records) has the sha256
`99926636a25c017946aab4d4dec27788cd06139b67ebd06577ef0e12e9ff18f4`. FEMA
withdrew this v2 dataset on 2026-10-15: it is no longer listed in OpenFEMA's
metadata (`/api/open/v1/DataSets`) and `/api/open/v2/FimaNfipPolicies` now
returns 404, so `scripts/nfip_v2_provenance_pull.py` cannot resolve the bulk
URL. The parquet itself is still served at
`https://www.fema.gov/about/reports-and-data/openfema/v2/FimaNfipPoliciesV2.parquet`;
download it directly and check the sha256. Stage 15's OpenFEMA v2 API cache
(`openfema_v2_api/`) is not tracked and can no longer be populated, so run
stage 15 with `--no-api`; its 2025 row is then NA. Small reference tables
(CPI-U, FEMA's published policy counts, the Durlauf-Johnson data) are tracked
in `data/reference/`.

Policies cannot be followed from one year to the next: the NFIP `id` is
regenerated per record, and the 2023 and 2024 policies in force share no
value. Every change is therefore a change of census-tract totals, not of
single policies.

## 4. Setup

1. Create the environment and activate it:

       conda env create -f environment.yml
       conda activate flood-affordability

   It pins Python 3.12.13 and the packages the code imports to the versions
   the committed results were produced with; a fresh environment passes the
   tests on Windows and Linux. `requirements.lock.txt` is the author's exact
   Windows environment (`conda create -n <name> --file requirements.lock.txt`).
2. Copy `config_template.py` to `config.py` in the repository root. Only the
   two download stages, 04 and 04b, need a Census API key
   ([sign-up](https://api.census.gov/data/key_signup.html)); `config.py` is
   not tracked.
3. Place the inputs of section 3 under `data/raw/`.

## 5. How to run

Run each stage from the repository root with the environment active, for
example `python src/analysis/09_SQ1_national.py`. On Windows, first
`set PYTHONIOENCODING=utf-8`. Every stage that writes results also writes a
manifest beside its tables, with the commit, the input files and the
environment; on uncommitted code it warns and records the changed files. The
inputs and outputs of each stage are listed in its header. The stage map,
with the main inputs and outputs, is [docs/pipeline.md](docs/pipeline.md).

**Main window, 2023 to 2024**, in this order (stages in `src/preprocessing/`
and `src/analysis/`):

1. NFIP: `00`, `03`. (`01` and `02` only print checks.)
2. ACS: `04` and `04b` download the tables (Census API, about 50 minutes);
   skip them when `data/raw/` already holds them. Then `06`. (`05` only prints
   checks.)
3. `07`, `08`.
4. SQ1: `09` and `09b`, each twice, with `--income-basis B19013` and
   `--income-basis B25119_owner`.
5. `07b`; then `09d`, `09e`, `09f`.
6. SQ2: `10_SQ2_indicators`, `sq2_hls`, `10_SQ2_threshold --mode final`,
   `10b`, `10d`, `10e`, `sq2_segmented`, `sq2_h2a_breadth`.
7. SQ3 and stability: `11`, `11b`, `11c`, then `12_stability`.
8. Any time after `03`: `15_nfip_long_run_policy_count --no-api`
   (the v2 API was withdrawn on 2026-10-15 and its cache is not tracked, so
   the local-vs-API check cannot run; 2025 is then NA) and
   `src/figures/stakeholder_map.py`.

Without the ACS download this takes about 1.5 hours; `10_SQ2_threshold`
(about 40 minutes) and `12_stability` (about 15) take most of it.

**Replication, 2024 to 2025.** Then set `FIA_PAIR=2024_2025` and run `00`,
`03`, `07b`, step 6 and `11` again; they now read and write under
`pairs/2024_2025/`. Unset `FIA_PAIR` afterwards. Stages that belong to the
main window only refuse to run while it is set.

**Figures.** Last, because some figures read the 2025 data:
`python src/figures/13_figures.py --force`, once without and once with
`FIA_PAIR=2024_2025` (`--force` overwrites existing figures).

**Validation.** `src/validation/sq2_validate_hansen.py --mode final`
reproduces Hansen (2000) with the thesis estimator in seconds. The Monte Carlo
checks of the confidence set (`sq2_hls_mc.py`, `sq2_hls_diagnostics.py`) take
many hours and are needed only when the estimator changes.

**Flags.** `--force` runs a stage although one of its inputs is older than
the file it was derived from; the manifest records it. In `13_figures.py`,
`--force` overwrites figures and `--allow-stale` is that override.
`--allow-dirty` is not needed to run on a dirty tree — the run is never
refused; it marks the run as deliberately dirty in the manifest where the stage
writes one.

## 6. Where each figure comes from

The figures are written to `output/figures/` (not tracked) and listed in the
manifest of the stage that draws them; the tables are listed in section 2.
Figure C2 is drawn by hand.

| Thesis | File (`output/figures/`) | Script |
|---|---|---|
| Fig 1 | `diagnostics/nfip_stakeholder_map.png` | `src/figures/stakeholder_map.py` |
| Fig 2 | `diagnostics/nfip_policies_in_force_1978_2025.png` | `15_nfip_long_run_policy_count.py` |
| Fig 3 | `diagnostics/nfip_sfh_median_premium_2009_2025.png` | `15_nfip_long_run_policy_count.py` |
| Fig 4 | `sq3/sq3_map_presence_universe_2024.png` | `11b_SQ3_coverage_gaps.py` |
| Fig 5 | `sq3/sq3_map_majority_2024.png` | `11c_SQ3_group_means.py` |
| Fig 6 | `sq3/sq3_map_crs_discount_2024.png` | `11c_SQ3_group_means.py` |
| Fig 7 | `sq1/fiar_benchmark_2016_2020_2024.png` | `13_figures.py` |
| Fig 8 | `sq1/h1_fiar_policies_by_band.png` | `13_figures.py` |
| Fig 9 | `sq2/h2_policies_and_coverage_2023_2025.png` | `13_figures.py` |
| Fig 10 | `sq2/h2_per_policy_coverage_deductible_2023_2025.png` | `13_figures.py` |
| Fig 11 | `sq2/sq2_raw_zoom_by_fiar.png` | `13_figures.py` |
| Fig 12 | `sq2/sq2t_regime_fits_primary.png` | `13_figures.py` |
| A1 | `data/nfip_sample_flow.png` | `13_figures.py` |
| C1 | `data/attrition_waterfall.png` | `13_figures.py` |
| D1 | `sq1/fiar_benchmark_2020_vs_2024.png` | `13_figures.py` |
| E1 | `sq2/sq2_raw_by_fiar.png` | `13_figures.py` |
| E2 | `sq2/sq2t_hls_sets_primary.png` | `13_figures.py` |
| E3 | `sq2/sq2t_fig2_cer_regime_level_shift.png` | `13_figures.py` |
| E4 | `sq2/sq2r_segmented_vs_hansen.png` | `sq2_segmented.py` |
| F1 | `sq3/sq3_H4_poverty.png` | `11_SQ3_equity.py` |
| G1 | `sq2/sq2_raw_by_poverty.png` | `13_figures.py` |
| G2 | `sq3/sq3_misclassification.png` | `11_SQ3_equity.py` |

## 7. Repository layout

| Folder or file | Contents |
|---|---|
| `src/preprocessing/` | the data stages 00–08 |
| `src/analysis/` | the stages 09–12 and 15, plus `sq2_hls`, `sq2_segmented` and `sq2_h2a_breadth` |
| `src/figures/` | `13_figures.py` and the stakeholder map |
| `src/validation/` | the Hansen (2000) replication and the Monte Carlo checks |
| `src/lib/` | shared code: files and manifests, statistics, geography, labels, the SQ1 and SQ2 definitions, the NFIP sample definition |
| `tests/` | the tests (section 8), with `tests/baseline/` and `tests/fixtures/` |
| `docs/` | the preregistrations and registers (section 8), `pipeline.md` (the pipeline map and stage table), `sq2_hls_grid_bootstrap_algorithm.md`, `raw_inputs_provenance.md` and `evidence/` |
| `data/` | `raw/` and `processed/`, not tracked; `reference/`, tracked; `data/README.md` |
| `output/tables/` | `sq1/`, `sq2/`, `sq3/`, `stability/`, `pipeline/` (the long-run series of stage 15 and the NRI manifest) and `provenance/` (the manifests of the data stages and the figures) |
| `output/figures/`, `output/logs/` | not tracked |
| `pairs/2024_2025/` | the replication; only its tables are tracked |
| `hansen/` | Hansen's R code and the Durlauf-Johnson data |
| `scripts/nfip_v2_provenance_pull.py` | the NFIP download and its provenance |
| `config_template.py` | the template of `config.py` (section 4) |
| `environment.yml`, `requirements.lock.txt` | the environment (section 4) |
| `pyproject.toml`, `pytest.ini` | the settings of the linters (ruff, numpydoc) and of the tests |

## 8. Notes

**Reading the tables.** The FIAR and the change measures are stored as
fractions (a FIAR of 0.0102 is 1.02 % of income); columns ending in
`_percent`, `_pct` or `_x100` give the value times 100. The erosion measures
are relative changes from one year end to the next, signed so that a positive
value is adverse: CER, the net share of policies lost; CDI, the fall in
coverage per policy; DII, the rise in the building deductible. CTU, the fall
in the share of policies with contents cover, is a difference of two shares,
so times 100 it is in percentage points (the `unit` column of the H2 table
says which). In the H2 table, the sample sizes in the column `caveat` date
from July 2026 and are outdated. The actual sample sizes are in the column
`caveat_realised_sample`.

**Run records.** Next to its result tables, every stage saves a record of the
run (`*_manifest.json`, e.g. `output/tables/sq3/primary/sq3_manifest.json`).
It names the code version (the git commit), every input file with its sha256
checksum, which changes when a single byte of the file changes, the files
written, the Python and package versions, the random seed and the run time.
Each table can thus be traced to the code and the data it came from. 01, 02
and 05 only print and save no record. The records of stages 04 and 04b are
marked as "dirty" because they ran on 14 September 2026 before the run
records of earlier stages had been committed. The code itself was committed.
The two stages were not run again, because that would mean downloading the
ACS data again.

**Tests.** `python -m pytest` in the repository root runs the 1,853 tests in
`tests/` (about four minutes). With the data in `data/raw/` and
`data/processed/`, all of them pass. In a fresh clone without the data, after
`config.py` is in place (section 4), the tests that need those files skip and
say why; on Linux this leaves 1,635 passed and 218 skipped. The tests check
four things:

1. **The methods compute what they should**, on small synthetic data with
   known answers and on Hansen's (2000) published example: the FIAR and the
   weighted quantiles (`test_fiar.py`), the threshold estimator
   (`test_threshold.py`, `test_hansen_replication.py`), the confidence set of
   the threshold (`test_sq2_hls*.py`), and the verdict rules of H3 and SQ3
   (`test_sq2_iut.py`, `test_sq3_verdicts.py`).
2. **No result changes unnoticed.** `test_sq1_regression.py` and
   `test_sq2_regression.py` compare the SQ1 and SQ2 result tables with a
   frozen copy in `tests/baseline/`. A difference fails unless the module's
   `LEDGER` declares it; after a deliberate change, the copy is frozen again
   from the new run.
3. **The 2024–2025 run cannot change the 2023–2024 results**
   (`test_pass_safety.py`, `test_pass_invariance.py`).
4. **Every result can be traced** to its code, inputs and environment
   (`test_stage_declarations.py`, `test_provenance_rollout.py`,
   `test_environment_agreement.py`).

The suite itself writes nothing under `data/` or `output/`. Fourteen tests run
a pipeline stage on the real data (marker `runs_stage`);
`python -m pytest -m "not runs_stage"` leaves them out.

**Preregistrations and registers.** The hypotheses, decision rules and
analysis choices were fixed before the results were read, in
`docs/preregistration_sq1.md`, `_sq2.md` and `_sq4.md` (July 2026). The
registers `docs/decisions_sq1.md`, `_sq2.md` and `_sq4.md` record every later
decision with its date. Both keep the numbering under which they were
written:

| Thesis | Preregistration |
|---|---|
| H1 | `docs/preregistration_sq1.md`, H1 |
| H2, H3 | `docs/preregistration_sq2.md`, H2 and H3 |
| H4a | `docs/preregistration_sq4.md`, H6a (A5) |
| H4b–d, H5, H6 | not preregistered in this form (`docs/preregistration_sq4.md`, A6–A10) |
| H7 | `docs/preregistration_sq4.md`, H9 (section 1, A2) |

Some preregistered analyses were dropped in the course of the work (H6c,
H8a–c); the misclassification of H7a–b is reported descriptively only
(Appendix G, `docs/decisions_sq1.md`, SQ3-DIR).

**AI assistance.** The code and its tests were mainly written with Claude
(Anthropic) as a coding assistant. The author set the research questions, the
hypotheses and every analysis decision recorded in `docs/`, ran every stage in
her own environment, checked the results and made every commit.
