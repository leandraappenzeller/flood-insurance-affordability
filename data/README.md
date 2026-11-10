# `data/` - what lives here

This file states what may live under `data/` and the rule that decides it.
The root README describes the rest of the repository.

## The boundary rule

> Citable result tables live under `output/tables/`, run logs under
> `output/logs/`, and `data/processed/` holds intermediate files only.

An intermediate is a file the pipeline writes so that a later stage can read
it. It is rebuilt by re-running the stage that wrote it, it is often large or
binary, and the thesis does not quote it directly.

A result is a file a reader checks the thesis against. It is small, it is
text, and a number in it appears in the written work.

The distinction does not depend on which stage wrote a file. It depends on
whether the file is an input to something else in the repository or an output
of the project. `data/raw/` and `data/processed/` are not tracked, so a result
stored there would exist on one machine and in no commit; `output/tables/` is
tracked.

## `data/raw/` (not tracked)

Downloads, kept as retrieved:

* the NFIP extract `FimaNfipPoliciesV2.parquet`;
* the ACS tables `acs_<table>_<year>.parquet` that 04 and 04b write;
* the Census relationship files `tab20_tract20_tract10_natl.txt` and
  `acs22_cousub22_tract22_st09.txt`;
* the NRI tract table `NRI_Table_CensusTracts.csv`, read by 08;
* the tract shapefile `geo/us_tracts/cb_<year>_us_tract_500k.shp` and the
  state GeoJSON `us-states.geojson`, read by 11b and 11c;
* 09f's ACS 2016-2020 downloads under `benchmark_<year>/`;
* stage 15's OpenFEMA v2 API cache under `openfema_v2_api/`. The v2 API was
  withdrawn on 2026-10-15 and the cache is not tracked, so it can no longer be
  populated; run stage 15 with `--no-api` (2025 is then NA).

`data/provenance.json` (not tracked) holds the acquisition record of the raw
inputs. `scripts/nfip_v2_provenance_pull.py` writes it, and the provenance block
of a manifest is read from it (`core_io.provenance_block`).

## `data/processed/` (not tracked)

Intermediates, most read by a later stage (the rest are kept for inspection):

* the NFIP samples `nfip_sfh_primary.parquet` (00) and
  `nfip_sfh_analysis.parquet` (03);
* the ACS analysis files `acs_analysis_<year>.parquet` (06) and
  `acs_race_<year>.parquet` (04b);
* 07's matched tract files and match counts, and 07b's
  `tract_units_<pair>.parquet` and `unit_panel_<pair>.parquet`;
* `nri_flood_index_{tract,state}.parquet`, 08's flood index;
* the per-tract FIAR files `fiar_tract_<basis>_<year>.parquet` (09) and
  `sq1_benchmark_fiar_tract_2020.parquet` (09f);
* 10_SQ2_indicators' `dyn_*` files, among them the panels
  `dyn_panel_tract.parquet` and `dyn_panel_unit.parquet`;
* 10_SQ2_threshold's per-cell files: panels, LR profiles, regime VIF tables
  and residual diagnostics. The panels and profiles are read by 10e,
  `sq2_segmented.py`, `src/analysis/sq2_h2a_breadth.py` and 13; the VIF tables and
  residual diagnostics are inspection files that no stage reads.

10_SQ2_threshold writes to both trees (`resolve_out_dirs`): its result tables
go to `output/tables/sq2/primary/` and its per-cell files to
`data/processed/`.

A `.content_digest.json` file beside the intermediates caches their content
digests, keyed by file name and byte digest, so each file version is digested
once.

## `data/reference/` (tracked)

Small reference tables that the stages read: the CPI-U
annual averages (`cpi_u_reference.csv`), the national ACS median household
incomes (`acs_income_reference.csv`, read by 09b), FEMA's published policy
counts and the NFIP reform events (read by 15), the Durlauf-Johnson data set
with its manifest (`dur_john_python.csv`, written by
`sq2_build_durlauf_johnson.py`) and the nodes and edges of the stakeholder
map.

## Logs

Every stage that tees its console writes its transcript to
`output/logs/<name>.log`, at the one path the stage names (`LOG_PATH`;
`OUT_LOG` in 11, 11b and 11c; the basis paths of `sq1_core` in 09 and 09b),
for example `nri_index.log` for 08 and `sq1_national.log` and
`sq1_B25119.log` for 09.
The file is opened in write mode, so a re-run replaces its own log rather
than leaving a second file behind. `output/logs/` is not tracked: a log is a
record of one run, and two runs of identical code differ in it. 13_figures,
sq2_hls, sq2_segmented, sq2_hls_mc, sq2_hls_diagnostics, sq2_validate_hansen
and sq2_build_durlauf_johnson write no console log; sq2_hls writes its Part B
transcript to `output/logs/hls_partB_diag.csv`.

## Smoke runs

In `--mode smoke`, 10_SQ2_threshold and 10b write under
`data/processed/smoke/`, which mirrors both `data/processed/` and the
`output/tables/...` paths. Their smoke runs therefore cannot write to a
citable path. `sq2_validate_hansen.py` has a smoke mode too, but it writes to
the citable `output/tables/sq2/diagnostics/hansen_replication/`, so it is run
with `--mode final`.
