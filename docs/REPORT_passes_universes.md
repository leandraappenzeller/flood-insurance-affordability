# REPORT — passes [2022, 2023] / [2024, 2025] and universes mobile_home / rental_sfh

Brief: passes-and-universes, 2026-08-25.
Anchor: `47a7d2744679837bfd211a8ecf01f4bfba99a2c1`.
Branch: `passes-and-universes` (worktree `C:\wt_passes`), not pushed.

> **STATUS: INTERIM GATE.** This document currently carries §8 (the invariance
> proof) and the commit list only. It exists at this point so the author can
> fast-forward `sq-analysis` and start the primary run (block A) while the pass
> content is still being written. Sections §0–§7 and §9–§10 follow at the final
> gate. Nothing below is provisional — what is here is measured — but the report
> is not yet complete, and this banner is removed when it is.

The primary run depends on none of the remaining tasks. It depends only on the
proof below.

---

## §8 Invariance proof (interim, covering `d06b6d3` … `167dab6`)

Everything in this section was measured with **both environment variables
unset**, which is the configuration the primary run uses.

### 8.1 `run_root() == repo_root()`

```
repo_root     : C:\wt_passes
run_root      : C:\wt_passes
identical     : True
processed_dir : data/processed
tables_dir    : output/tables
logs_dir      : output/logs
pass_role     : primary   is_primary: True
```

The three re-rooted trees resolve to the pre-split paths exactly. Pinned by
`tests/test_pass_safety.py::TestUnsetIsIdentity::test_context_unset_is_identity`,
which enumerates all three rather than checking the root alone, and by
`test_an_empty_variable_is_the_same_as_unset` — on Windows `set FIA_PAIR=`
leaves an empty string, not an absence, and an empty string must not select a
pass.

### 8.2 `YEARS`

```
config.YEARS      : [2023, 2024]   list
context YEARS     : [2023, 2024]   list
identical (value and type) : True
```

`YEARS` is resolved by the run context in all twenty stages that used to import
it from `config`, and with the variables unset it equals `config.YEARS` — the
same values **and the same `list` type**, which matters because several sites do
`YEARS + [...]`. Under a pass it is that pass's own pair
(`2022_2023 -> [2022, 2023]`, `2024_2025 -> [2024, 2025]`).

This was a genuine gap: commit `7213aeb` re-rooted the PATHS but left `YEARS`
coming from `config`, so a `[2022, 2023]` pass would have written into the right
tree while computing 2023/2024 — wrong numbers in the right place, which is
worse than a crash. Closed by `ebbf9cf`.

### 8.3 No module-level root builds a re-rooted path

```
$ grep -rnE 'os\.path\.join\(\s*BASE_DIR\s*,\s*("data",\s*"processed"|"output",\s*"tables"|"output",\s*"logs"|PROCESSED_DATA_DIR)' src/*.py | grep -v core_io.py
(no output)
```

Empty. Pinned as a test rather than left as a one-off check
(`test_no_base_dir_left_in_a_rerooted_path`): a check run once proves the state
on that day, a test proves it on the day someone adds a stage by copying an old
one. `base_dir` as a FUNCTION PARAMETER is deliberately excluded — those are the
dependency-injection seams the tests use to point a stage at a `tmp_path`, and
the caller decides which root to pass. Breaking them was the first thing the
mechanical refactor did wrong, and five tests caught it.

### 8.4 Per-stage: unchanged under the primary configuration

Each changed stage was imported **twice** — once from the anchor's blobs, once
from `HEAD` — under the primary configuration, and every module-level path
constant and year constant compared. Each side is normalised against its own
root, so the comparison is of content and not of where the copy happens to sit.

```
IDENTICAL 44   DIFFERS 0   NEW FILE 1
```

| stage | verdict | constants compared | new names |
|---|---|---:|---|
| `00_nfip_data_load.py` | IDENTICAL | 9 | `RUN_ROOT` |
| `01_nfip_explore.py` | IDENTICAL | 6 | `RUN_ROOT` |
| `02_nfip_quality_check.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `03_nfip_filters_applied.py` | IDENTICAL | 8 | `RUN_ROOT` |
| `03b_counting_unit_diagnostic.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `03c_rate_generation_cohorts.py` | IDENTICAL | 6 | `RUN_ROOT` |
| `04_acs_data_load.py` | IDENTICAL | 5 | `RUN_ROOT` |
| `04b_acs_race_load.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `05_acs_quality_check.py` | IDENTICAL | 5 | `RUN_ROOT` |
| `06_acs_filters_applied.py` | IDENTICAL | 6 | `RUN_ROOT` |
| `07_acs_nfip_match.py` | IDENTICAL | 6 | `RUN_ROOT` |
| `08_NRI.py` | IDENTICAL | 9 | `RUN_ROOT` |
| `09_SQ1_national.py` | IDENTICAL | 5 | `RUN_ROOT` |
| `09b_SQ1_robustness.py` | IDENTICAL | 8 | `RUN_ROOT` |
| `09c_FIAR_response_link.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `09d_benchmark_appendix.py` | IDENTICAL | 12 | `RUN_ROOT` |
| `09e_income_basis_comparison.py` | IDENTICAL | 4 | `RUN_ROOT` |
| `10_SQ2_indicators.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `10_SQ2_threshold.py` | IDENTICAL | 11 | `RUN_ROOT` |
| `10b_SQ2_robustness.py` | IDENTICAL | 4 | `RUN_ROOT` |
| `10c_SQ2_status_report.py` | IDENTICAL | 3 | `RUN_ROOT` |
| `10d_SQ2_regime_coefficients.py` | IDENTICAL | 2 | `RUN_ROOT` |
| `10e_SQ2_slopes.py` | IDENTICAL | 2 | `RUN_ROOT` |
| `11_SQ3_equity.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `11b_SQ3_robustness.py` | IDENTICAL | 6 | `RUN_ROOT` |
| `11c_SQ3_appendix_fiar_decomposition.py` | IDENTICAL | 5 | `RUN_ROOT` |
| `11d_SQ3_crs_context.py` | IDENTICAL | 9 | `RUN_ROOT` |
| `11e_SQ3_appendix_mandatory_purchase.py` | IDENTICAL | 5 | `RUN_ROOT` |
| `13_figures.py` | IDENTICAL | 28 | `RUN_ROOT` |
| `13b_SQ3_figures.py` | IDENTICAL | 5 | `RUN_ROOT` |
| `14_casestudies.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `14b_casestudies_robustness.py` | IDENTICAL | 5 | `RUN_ROOT` |
| `15_nfip_long_run_policy_count.py` | IDENTICAL | 10 | `RUN_ROOT` |
| `core_io.py` | IDENTICAL | 3 | — |
| `core_stats.py` | IDENTICAL | 0 | — |
| `sq2_eta_diagnostics.py` | IDENTICAL | 3 | `RUN_ROOT` |
| `sq2_hls.py` | IDENTICAL | 2 | — |
| `sq2_hls_diagnostics.py` | IDENTICAL | 2 | `RUN_ROOT` |
| `sq2_hls_mc.py` | IDENTICAL | 3 | — |
| `sq2_trim_diagnostic.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `sq2_validate_hansen.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `sq3_equity_compat.py` | IDENTICAL | 7 | `RUN_ROOT` |
| `sq3_equity_core.py` | IDENTICAL | 24 | `RUN_ROOT` |
| `sq3_h9_core.py` | IDENTICAL | 6 | `RUN_ROOT` |
| `nfip_universes.py` | **NEW FILE** | — | did not exist at the anchor |

`RUN_ROOT` is the only new module-level name, and it is an ADDITION: under the
primary configuration it equals `BASE_DIR`. `sq3_equity_core.py`'s 24 include
`YEAR = 2024`, `YEAR_BASE = 2023` and `BASELINE_SUFFIX = "_2023"` — the literals
that stood in the file until 2026-08-25, now derived and still equal.

**Reproduce it**: `C:\wt_passes_out\invariance_proof.py`, output at
`invariance_proof.txt`. It writes into neither tree.

One correction worth recording, because the first run of that script reported
44 stages DIFFERING: the anchor's copies live in a temp directory, so their
`BASE_DIR` — derived from `__file__` — differs from `HEAD`'s by prefix, and
every path built on it differed too. The script was measuring the harness, not
the code. Each side is now normalised against its own root.

### 8.5 Suite

Identical failure profile at every commit on this branch, against the Task 0
baseline measured in this worktree before any change:

```
Task 0   : 78 failed, 2014 passed, 465 skipped, 2 errors
167dab6  : 78 failed, 2300 passed, 480 skipped, 2 errors
```

The 78 failures and 2 errors are the same node ids throughout (`diff` of the
sorted lists is empty at every commit). They are a WORKTREE artefact — a fresh
worktree has none of the gitignored artefacts the regression tests compare
against — and are not a regression. Passes rose 2014 → 2300 as tests were added;
the 15 new skips are `test_pass_invariance.py`, which is armed by the re-freeze
(§8.6).

### 8.6 What the invariance tests do NOT yet prove

`tests/test_pass_invariance.py` implements §1–§5 of
`53_required_future_regression_tests.md` — the NFIP snapshots, the tract
aggregates, ACS, the indicators and the frozen model blocks — as value-level
comparisons against a frozen baseline. **That baseline does not exist yet**: the
2026-08-25 re-pull replaced the NFIP extract, so the artefacts have not been
re-materialised, and `tests/baseline/pass_invariance/` is empty.

Every one of those tests therefore **skips with that reason**, which is the only
honest state. A red test would report "the baseline has not been captured",
which is not a defect; a green one would be a lie. `test_the_baseline_directory_is_declared`
never skips and prints a warning when the rest do, so a run cannot be read as
having proved invariance when it proved nothing.

They arm themselves at the author's re-freeze, after block A.

---

## Commits at this gate

```
d06b6d3  docs: log D-J (SQ3 scope of the time passes) and D-K (universes)
7213aeb  core_io: split repo_root() from run_root(); route every re-rooted path through it (A3)
bfa2e1b  core_io: excuse untracked files under pairs/ and universes/; gitignore the pass data trees
ebbf9cf  stages: take YEARS from the run context so a pass runs on its own pair
d6ab727  acs: vintage registry with 2022, explicit 2025 denominator reuse, and a refused level statistic
43785e5  reference: CPI-U 2022 from BLS; SQ2 change window from the run context; pin allow_reuse call sites
9bf0aff  cpi: bulk file as the source of record, a year check that rejects the v1 API reply, and the finding recorded
fb5bcd0  provenance: refuse to write an empty register from the wrong tree; generalise the address guard
6f29b59  universes: one filter-table definition that stages 00 and 03 read; park the undocumented buildingDescriptionCode 0
dd3c440  universes: name the anchor, skip when its history is absent, record the buildingDescriptionCode finding
a02e970  stage 03: per-filter breakdown from the universe's own clause list, with EQ22-004 NULL handling and a reconciliation assertion
2bfe3de  tests: derive the stage-03 raw fields from the generated SQL, which a02e970 moved into nfip_universes
36ae77c  sq3_equity_core: YEAR/YEAR_BASE and BASELINE_SUFFIX from the run context; state the attrition conventions
b0e85da  sq2: national-primary tercile cuts in every pass; pair_eligibility_delta.csv for the open D-H
167dab6  tests: pass-invariance suite skipping until the re-freeze, and the remaining section-6 safety tests
```

`git diff 47a7d27..HEAD --shortstat`: **61 files changed, 3869 insertions(+),
197 deletions(-)**.

`a02e970` was committed before its suite profile was checked and briefly carried
one regression (`test_field_lists_match_the_stages`, whose field derivation
still pointed at stage 03 after the clauses moved to `nfip_universes`). Fixed in
`2bfe3de` as a follow-up rather than an amend, so the history shows it. Cause:
commit before profile check; the rule is restored.

## The primary run is unblocked

Nothing in blocks B–E of the brief's Section 7 is finished, and none of it is
needed for block A. With both variables unset the pipeline is the anchor's
pipeline: same paths, same years, same filters, same predicates — §8.1–§8.4.

Note for the run, unchanged from the re-pull brief: `11_SQ3_equity.py` and its
appendices still expect `--allow-dirty`, because the SQ3 outputs are version
controlled (`docs/decisions_sq4.md:2095-2100`).

## Still open at this gate

* Task 6 — SQ2 under `replication_2024_2025`; SQ3 pass content (11 Parts II/III,
  11b R7/R8, universe scope); `11f_SQ3_persistence.py`.
* D-H — pass-specific vs primary-restricted eligibility. Implemented as
  pass-specific per the brief's default; `pair_eligibility_delta.csv` is written
  so the decision is taken on the numbers.
* The stage-07 income-basis table per universe (D-K K3) and the tenant
  descriptive line (K4).
* §0–§7 and §9–§10 of this report.
