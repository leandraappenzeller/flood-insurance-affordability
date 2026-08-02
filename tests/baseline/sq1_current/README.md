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

At commit `d7c94f7`, with `config.IN_FORCE_MODE = "snapshot"`, running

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

`MANIFEST.sha256` carries a SHA-256 for each of the 60 frozen artefacts.
`artefacts/` mirrors their project-relative paths.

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

Re-running the whole chain at the same commit reproduces **all 58 non-manifest
artefacts byte-for-byte**, and the manifests identically apart from the volatile
keys above. That was verified before this baseline was accepted; without it, a
byte-level ledger would be meaningless.

## Re-freezing

Do **not** re-freeze to make a failing test pass — that is the one thing this
directory exists to prevent. A baseline is re-frozen only when the author
deliberately adopts a new reference point, with

```
python tests/capture_sq1_baseline.py
```
