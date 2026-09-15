# pass_invariance — where the frozen values for `tests/test_pass_invariance.py` are

**No byte copies live here, by decision (C4-R, 2026-09-15, S4 = a).** The 15
artefacts `tests/test_pass_invariance.py` checks — so that a `[2022, 2023]` or
`[2024, 2025]` pass can be shown not to move a single primary-tree number — are
frozen as **pins inside the test file** (`PINS`): shape plus a SHA-256 over
values, measured by the author on the re-freeze artefacts. Two of the fifteen are
the NFIP analysis parquets (~270 MB and ~330 MB), which a byte-copy baseline would
commit at every re-freeze. Required by
`output/tables/diagnostics/equity_2022_extension_audit/53_required_future_regression_tests.md`
(§1 NFIP snapshots, §2 tract aggregates, §3 ACS, §4 indicators, §5 frozen model
blocks); §7 (never assert a file hash) is kept — see the test module's docstring.

This directory stays tracked, with this README only, so the old location explains
itself. Nothing placed here arms anything.

**Who measures the pins:** the author, with the C4-R measurement script
(`d3c_measure_pass_invariance.py`), from the final primary runs. An artefact
without a pin skips with its reason, and `test_the_baseline_directory_is_declared`
prints when nothing is armed.

The 15, with the row key each pin is measured on:

| # | artefact | key |
|---|---|---|
| 1 | `data/processed/nfip_sfh_analysis.parquet` | `id` |
| 2 | `data/processed/nfip_sfh_primary.parquet` | `id` |
| 3 | `data/processed/matched_tract_B19013_2023.parquet` | `fips11` |
| 4 | `data/processed/matched_tract_B19013_2024.parquet` | `fips11` |
| 5 | `data/processed/fiar_tract_B19013_2023.parquet` | `fips11` |
| 6 | `data/processed/fiar_tract_B19013_2024.parquet` | `fips11` |
| 7 | `data/processed/acs_analysis_2023.parquet` | `fips11` |
| 8 | `data/processed/acs_analysis_2024.parquet` | `fips11` |
| 9 | `data/processed/dyn_panel_tract.parquet` | `fips11_2020` |
| 10 | `data/processed/dyn_panel_tract_zone.parquet` | `fips11_2020`, `zone` |
| 11 | `data/processed/dyn_income_group_national.csv` | `indicator`, `group` |
| 12 | `output/tables/sq3/h6a_levels/01_h6a_primary_margins_2024.csv` | `test_id` |
| 13 | `output/tables/sq3/h6b_changes/01_h6b_primary_margins_2023_2024.csv` | `test_id` |
| 14 | `output/tables/sq1/primary/04_h1_summary_2024.csv` | `research_question` |
| 15 | `output/tables/sq2/threshold_h3_summary.csv` | `threshold_variable`, `outcome`, `specification` |

Rows 12 and 13 were listed under `sq3/levels/` and `sq3/changes/` until C4-R; the
stage writes `h6a_levels/` and `h6b_changes/`.
