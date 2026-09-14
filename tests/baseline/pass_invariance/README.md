# pass_invariance — frozen baselines for `tests/test_pass_invariance.py`

**Empty on purpose until the re-freeze.** This directory holds the frozen copies
of the 15 artefacts `tests/test_pass_invariance.py` compares value-by-value, so
that a `[2022, 2023]` or `[2024, 2025]` pass can be shown not to move a single
primary-tree number. Required by
`output/tables/diagnostics/equity_2022_extension_audit/53_required_future_regression_tests.md`
(§1 NFIP snapshots, §2 tract aggregates, §3 ACS, §4 indicators, §5 frozen model
blocks). The directory itself is tracked — this README is here only because git
cannot track an empty directory.

**Who populates it:** the author, at the re-freeze, from the final primary runs.
Until then every comparison in that module skips with its own reason and
`test_the_baseline_directory_is_declared` prints that the suite is not armed.

Layout mirrors the repo, so each baseline sits at its artefact's own relative
path (e.g. `data/processed/fiar_tract_B19013_2024.parquet`). The 15:

| # | artefact |
|---|---|
| 1 | `data/processed/nfip_sfh_analysis.parquet` |
| 2 | `data/processed/nfip_sfh_primary.parquet` |
| 3 | `data/processed/matched_tract_B19013_2023.parquet` |
| 4 | `data/processed/matched_tract_B19013_2024.parquet` |
| 5 | `data/processed/fiar_tract_B19013_2023.parquet` |
| 6 | `data/processed/fiar_tract_B19013_2024.parquet` |
| 7 | `data/processed/acs_analysis_2023.parquet` |
| 8 | `data/processed/acs_analysis_2024.parquet` |
| 9 | `data/processed/dyn_panel_tract.parquet` |
| 10 | `data/processed/dyn_panel_tract_zone.parquet` |
| 11 | `data/processed/dyn_income_group_national.csv` |
| 12 | `output/tables/sq3/levels/01_h6a_primary_margins_2024.csv` |
| 13 | `output/tables/sq3/changes/01_h6b_primary_margins_2023_2024.csv` |
| 14 | `output/tables/sq1/primary/04_h1_summary_2024.csv` |
| 15 | `output/tables/sq2/threshold_h3_summary.csv` |
