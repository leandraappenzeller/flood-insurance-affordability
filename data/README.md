# `data/` — what belongs here, and what does not

Written 2026-08-02, at the moment the rule below was enforced across the
pipeline. This file documents ONE rule and its consequences; it is not a
description of the repository's layout, which is the root README's job.

---

## The boundary rule (D-RULE)

> Canonical result tables live under `output/tables/`, run logs under
> `output/logs/`, and `data/processed/` is for intermediate artefacts.

An **intermediate** is a file the pipeline writes so that a later stage can read
it. It is rebuildable by re-running the stage that wrote it, it is often large or
binary, and nothing in the thesis quotes it directly.

A **result** is a file a reader checks the thesis against. It is small, it is
text, and a number in it appears in the written work.

The distinction is not about which stage produced a file. It is about whether the
file is an input to something else in the repository, or an output of the project.

## Why the rule exists

Before it was enforced, the two kinds were mixed. `data/processed/` held the
canonical SQ2 burden-threshold tables, SQ1's dose-response results and SQ3's
state-comparison tables alongside the panels and parquet intermediates they were
built from. Three consequences, all of which had already bitten:

1. **`data/` is gitignored.** Every result stored there was invisible to version
   control, so the thesis quoted numbers that existed on one machine and in no
   commit. `output/tables/` is tracked.
2. **A reader could not tell the two apart.** `threshold_h3_summary.csv` (a
   thesis table) and `threshold_h3_panel_CER.parquet` (a figure input) sat in one
   directory with one naming convention and no signal of which was which.
3. **Cleanup was dangerous.** "Delete the intermediates and re-run" is a safe
   sentence only when the intermediates are identifiable.

## What moved on 2026-08-02

Contents were **not** touched. Every move was performed with a SHA-256 taken
before and after; all digests were identical, and the ledger entries in
`tests/test_sq1_regression.py` and `tests/test_sq2_regression.py` record the
moves as `change="moved"` — a path change with identical bytes.

| From | To |
|---|---|
| `data/processed/threshold_h3_summary.csv` | `output/tables/sq2/` |
| `data/processed/threshold_h3_hbs.csv` | `output/tables/sq2/` |
| `data/processed/threshold_h3_robustness.csv` | `output/tables/sq2/` |
| `data/processed/threshold_h3_manifest.json` | `output/tables/sq2/` |
| `data/processed/fiar_response_{gradient,association}.csv` | `output/tables/sq1/response/` |
| `data/processed/fiar_h4_*.csv`, `sq3_*_flood_risk_profile.csv`, `dyn_fl_az_il.csv`, `fiar_response_*_flazil.csv` | `output/tables/sq3/fl_az_il/` |
| `output/sq3/**` (the separate SQ3 reporting tree) | `output/tables/sq3/**`, logs to `output/logs/` |

`output/sq3/` is **dissolved**. SQ3 was the only question family with a private
top-level output tree; it now sits beside SQ1, SQ2 and SQ4 under
`output/tables/`.

## What stayed in `data/processed/`, and why

Everything that is genuinely an input to a later step:

* the harmonised panels — `dyn_panel_tract.parquet`, `dyn_panel_tract_zone.parquet`;
* the per-tract FIAR files and the ACS/NFIP analysis parquets;
* `nri_flood_index_{tract,state}.parquet`, 08's canonical flood index;
* the threshold family's per-outcome **figure inputs** — regime panels, bootstrap
  draws, LR profiles and the W6 residual diagnostics. These are per-observation
  files, rebuilt by any re-run, and read only by `13_figures.py`.

That last row is the rule doing real work: `10_SQ2_threshold.py` writes to **two**
directories now (`resolve_out_dirs`), because it produces both kinds.

## The log convention (P2)

Every stage writes its transcript to `output/logs/<stage>.log`, at one fixed path
per stage, opened in **write** mode so a re-run replaces its own log rather than
leaving a second file behind. Rendered `.txt` summaries are transcripts too and go
to the same place. `output/logs/` is gitignored: a log is a record of one run, it
is regenerated on every run, and two runs of identical code differ in it.

## Smoke runs

A smoke run mirrors the whole layout under `data/processed/smoke/`, including the
`output/tables/...` portion of it. That is deliberate: it means no smoke run can
write to a citable path, whatever the stage's normal output directory is.
