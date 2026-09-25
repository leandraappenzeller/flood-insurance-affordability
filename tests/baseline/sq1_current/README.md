# `tests/baseline/sq1_current/` — the frozen SQ1 change-ledger baseline

These are the artefacts the SQ1 script family produced **before** the
consistency/correctness pass began. They exist so that every later change can be
proved to have moved exactly what it intended to move and nothing else.

`tests/test_sq1_regression.py` compares the working tree against this directory
and fails on any difference that is not declared in its `LEDGER`.

## Not to be confused with `tests/baseline/tables/` and `tests/baseline/data/`

Those are a **different and older** fixture: the pre-correction annual-window
artefacts that `tests/test_regression_counting_unit.py` reproduces under
`config.IN_FORCE_MODE = "window"`. They record a superseded counting unit and
are never regenerated. This directory was placed beside them, rather than into
them, precisely so that a snapshot-mode capture cannot overwrite that evidence.

## How these were produced

The original freeze, at commit `d7c94f7` (2026-07-27), with
`config.IN_FORCE_MODE = "snapshot"`, running

```
python src/07_acs_nfip_match.py
python src/09_SQ1_B19013.py
python src/09b_SQ1_robustness_B19013.py
python src/09_SQ1_B25119.py
python src/09b_SQ1_robustness_B25119.py
python src/09c_FIAR_response_link.py
python src/09d_benchmark_appendix.py
python tests/capture_sq1_baseline.py
```

Note that `src/07_acs_nfip_match.py` exits non-zero on a cp1252 stdout (it prints
a U+2713); the chain above was run with `PYTHONIOENCODING=utf-8`.

That block is a RECORD of the original run, not a recipe that can be re-run
today. The per-basis stage files it names did exist at `d7c94f7` and were later
merged into `src/09_SQ1_national.py --income-basis ...` and
`src/09b_SQ1_robustness.py --income-basis ...`. One line is not even that
commit's spelling: it reads `src/09d_benchmark_appendix.py`, which is today's
name, while the file at `d7c94f7` is `src/09d_benchmarkappendix.py`. `09e` is
absent because it did not yet exist.

`MANIFEST.sha256` carries a SHA-256 for each of the 75 frozen artefacts: 60 CSV,
8 parquet and 7 run manifests. `artefacts/` mirrors their project-relative
paths. That figure read 60 when this file was written and is 75 today; the
growth predates the re-freeze recorded below, which changed 8 digests and added
none.

## What is frozen, and what deliberately is not

| Frozen | |
|---|---|
| `output/tables/sq1/{primary,robustness,appendix,illustrative,diagnostics}/*.csv` | every SQ1 table, both editions |
| `output/tables/sq1{,_B25119}/*.json` | the run manifests |
| `data/processed/fiar_tract_*.parquet` | the shared analytical tract files |
| `data/processed/matched_tract_*.parquet` | 07's matched frames |
| `data/processed/fiar_{sample_counts,unmatched_tracts}_*.csv` | 07's attrition record |
| `data/processed/fiar_response_{gradient,association}.csv` | 09c's outputs |

| Not frozen | Why |
|---|---|
| `output/logs/*.log` | embed wall-clock runtimes; can never be byte-identical |
| manifest `executed_utc`, `runtime_seconds`, `git.*` | run metadata, not behaviour — excluded by `VOLATILE_MANIFEST_KEYS` |

## Determinism

Re-running the whole chain at the same commit reproduces **every non-manifest
artefact byte-for-byte**, and the manifests identically apart from the volatile
keys above. That was verified on the 58 non-manifest artefacts this directory
held when it was accepted; it holds 68 today. Without it, a byte-level ledger
would be meaningless.

## Re-freezing

Do **not** re-freeze to make a failing test pass — that is the one thing this
directory exists to prevent. A baseline is re-frozen only when the author
deliberately adopts a new reference point, with

```
python tests/capture_sq1_baseline.py
```

### Re-freezes on record

| Date | What was re-frozen | Tree state | Why |
|---|---|---|---|
| 2026-09-25 | the 8 `output/tables/sq1_B25119/` artefacts below | `42717bd` | C23 |

C23 corrected 09's sample text, which described every income basis as
reconstructing retired 2010-vintage tracts from an exact partition. That is what
happens under B19013; under `B25119_owner` there is no owner-occupied bracket
table, the one other estimator is withdrawn, and the tracts are excluded
instead. 09 was re-run at `183a36c` and 09b at `bfac24b`; the eight are

```
primary/01_sample_and_rr2_audit.csv
primary/02_fiar_distribution_2024.csv
primary/03_benchmark_comparison_2024.csv
diagnostics/income_weighting_replication.csv
illustrative/top_fiar_tracts_2024.csv
illustrative/top_premium_tracts_2024.csv
sq1_primary_manifest.json
sq1_robustness_manifest.json
```

No number moved in any of them: six tables changed only in their prose column,
the primary manifest in `/sample/definition` and `/sample/vintage_rescue`, and
the robustness manifest in the three primary digests it records. The ledger
entries that licensed exactly those columns were proved live against the old
baseline, then spent by this re-freeze, and are retired verbatim in
`docs/sq1_regression_ledger_retired_2026-09-17.md`. The other 67 artefacts are
byte-identical across this re-freeze.
