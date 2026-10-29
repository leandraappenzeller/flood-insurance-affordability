# `tests/baseline/` — frozen pre-correction SQ1 artefacts

These files are the SQ1 outputs produced by the pipeline **before** the
in-force counting-unit correction, i.e. while "in force in year Y" was still the
annual-window condition

```sql
policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01'
```

hand-written at three separate call sites.

They exist for exactly one purpose: `tests/test_regression_counting_unit.py`
re-runs the pipeline with `config.IN_FORCE_MODE = "window"` and asserts that
every artefact here is reproduced **exactly**. That is the test which proves the
refactor to a single `in_force_predicate()` changed nothing except the
definition. Without it, a behaviour change introduced during the refactor would
be indistinguishable from the intended change of counting unit.

## How they were produced

```
python src/07_acs_nfip_match.py
python src/09_SQ1_B19013.py --report-mode debug
python src/09b_SQ1_robustness_B19013.py
```

at the commit and time recorded in `BASELINE_MANIFEST.json`, which also carries
a SHA-256 and a byte count for every frozen file.

## What is here, and what deliberately is not

| Frozen | |
|---|---|
| `tables/sq1/primary/*.csv` | the seven primary tables |
| `tables/sq1/illustrative/*.csv` | top-N tract tables |
| `tables/sq1/diagnostics/*.csv` | attrition, unstable no-floor ranking |
| `tables/sq1/robustness/*.csv` | ROB1–ROB5 and the robustness summary |
| `data/fiar_tract_{2023,2024}.parquet` | the shared analytical tract files |

These frozen files keep the names they were frozen under. `07`/`09` now write
one artefact set per **income basis** — `matched_tract_{basis}_{year}.parquet`,
`fiar_tract_{basis}_{year}.parquet` — so the produced counterpart of
`fiar_tract_2023.parquet` is `fiar_tract_B19013_2023.parquet`. The mapping lives
in `test_regression_counting_unit.produced_parquet_name()`; B19013 is the
denominator these artefacts were built on, and the only basis the regression
compares. The `B25119_owner` set is not frozen and not compared: it did not
exist before the correction, so there is nothing to reproduce.

| Not frozen | Why |
|---|---|
| `output/tables/sq1/appendix/` | written by `09d_benchmark_appendix.py`, which the freeze does not run |
| `output/tables/sq1/*.json` | run manifests carry a timestamp and a runtime, so they are not reproducible artefacts and cannot be compared byte-for-byte |
| `data/processed/matched_tract_{basis}_{year}.parquet` | an intermediate of `07`; the two `fiar_tract` files are downstream of it, so a difference there necessarily shows up here |
| `data/processed/fiar_tract_B25119_owner_{year}.parquet` | a second income basis added after the freeze — no pre-correction counterpart exists |

## Cross-check

The freeze was validated against the values recorded independently by the
thesis author before the correction began. All of them reproduced exactly:

| Quantity | Expected | Frozen |
|---|---|---|
| 2023 retained tracts / policies | 40,052 / 5,012,607 | 40,052 / 5,012,607 |
| 2024 retained tracts / policies | 40,039 / 4,881,114 | 40,039 / 4,881,114 |
| 2023 `share_policies_rr2` | 0.916354 | 0.916354 |
| 2024 `share_policies_rr2` | 0.999994 | 0.999994 |
| 2024 CBO-analog equal-weighted tract median | 0.0095 (CI 0.0093–0.0098) | 0.009544 (CI 0.009254–0.009845) |
| 2024 difference from benchmark | +0.15 pp, +19.3 % | +0.154425 pp, +19.303158 % |
| 2024 policy-weighted P50 / P90 / P95 | 0.0092 / 0.0184 / 0.0238 | 0.009157 / 0.018401 / 0.023801 |
| 2024 median / mean building coverage | 250,000 / 225,248 | 250,000 / 225,248.017563 |
| 2024 share at the $250,000 limit / with contents | 0.739 / 0.839 | 0.738972 / 0.839228 |
| ROB2 relative difference | +24.9 % | +24.881521 % |
| ROB3 relative difference | +2.4 % | +2.351680 % |

The same table is asserted by
`tests/test_regression_counting_unit.py::TestBaselineCrossCheck`, so a baseline
regenerated from different input data fails the suite instead of silently
becoming the new expectation.

## Refreshing

Do not refresh these files to make a failing test pass. A mismatch means either
the refactor changed behaviour (fix the refactor) or the input data changed
(then the baseline is no longer a baseline for this correction, and that has to
be stated explicitly, not absorbed).

## Ownership of the subdirectories

The trees under `tests/baseline/` have one owner each, and no capture script
writes outside its own. `tables/`, `data/` and `BASELINE_MANIFEST.json` are the
counting-unit fixture documented above; `sq1_current/` is the SQ1 change-ledger
baseline, written by `tests/capture_sq1_baseline.py` and read by
`tests/test_sq1_regression.py`.

**`sq2_current/` — the author-captured SQ2 final baseline.** Written by
`tests/capture_sq2_baseline.py`; read by `tests/test_sq2_regression.py`, whose
change ledger (`LEDGER`, with spent entries in `RETIRED`) sits at the top of that
file. Twelve artefacts: nine byte-copied into `sq2_current/artefacts/`, and the
three large parquet files recorded in `sq2_current/MANIFEST.json` as SHA-256 plus
row and column counts rather than copied, so a re-freeze does not add ~16 MB of
parquet to the repository each time. That economy has a stated cost: a
hash-and-shape artefact cannot be compared column by column, so a ledger entry
covering one can only be a whole-file licence. The manifest also records the
capture timestamp, the commit and the interpreter, because a baseline is a
citable-state record and is produced in the author's environment (Python 3.12.13,
conda-forge win-64 — `docs/decisions_sq1.md`, D9). Until that capture exists the
directory is absent, and every test in `test_sq2_regression.py` SKIPS with the
reason `SQ2 baseline not captured (tests/baseline/sq2_current/MANIFEST.json
missing)` — it never passes vacuously.
