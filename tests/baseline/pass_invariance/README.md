# pass_invariance — where the frozen values for `tests/test_pass_invariance.py` are

**No byte copies live here, by decision (C4-R, 2026-09-15, S4 = a).** The 13
artefacts `tests/test_pass_invariance.py` checks — so that the
`[2024, 2025]` pass can be shown not to move a single primary-tree number — are
frozen as **pins inside the test file** (`PINS`): shape plus a SHA-256 over
values, measured by the author on the re-freeze artefacts. Two of them are the
NFIP analysis parquets (~270 MB and ~330 MB), which a byte-copy baseline would
commit at every re-freeze. Required by the 2022 extension audit's list of
future regression tests (removed in CL-4.1)
(§1 NFIP snapshots, §2 tract aggregates, §3 ACS, §4 indicators, §5 frozen model
blocks); §7 (never assert a file hash) is kept — see the test module's docstring.

This directory stays tracked, with this README only, so the old location explains
itself. Nothing placed here arms anything.

**Who measures the pins:** the author, from the final primary runs:
`scripts/c20_measure_pins.py` for the pins C20 moved or created (CL-4.7), and
`scripts/d2_author_steps.py repin` for the two summary tables (D2); both scripts
were deleted in CL-5.3 (2026-10-28) and are in the history before that commit. An artefact
without a pin skips with its reason, and `test_the_baseline_directory_is_declared`
prints when nothing is armed.

The 13 pins as `PINS` holds them today, with the row key each is measured on:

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
| 10 | `data/processed/dyn_income_group_national.csv` | `indicator`, `group` |
| 11 | `data/processed/dyn_panel_unit_zone.parquet` | `unit_id`, `zone` |
| 12 | `output/tables/sq1/primary/04_h1_summary_2024.csv` | `research_question` |
| 13 | `output/tables/sq2/primary/threshold_h3_summary.csv` | `threshold_variable`, `outcome`, `specification` |

History. Until CL-4.12 this README listed 15. `dyn_panel_tract_zone.parquet`
(keyed `fips11_2020`, `zone`) was replaced by `dyn_panel_unit_zone.parquet` in
C20 (CL-4.7). The two SQ3 pins
`output/tables/sq3/h6a_levels/01_h6a_primary_margins_2024.csv` and
`output/tables/sq3/h6b_changes/01_h6b_primary_margins_2023_2024.csv` (keyed
`test_id`) were deleted with their tests in D3.5 (B-1): the SQ3 tree that wrote
them was removed on 2026-09-28. `threshold_h3_summary.csv` lives under
`output/tables/sq2/primary/`.
