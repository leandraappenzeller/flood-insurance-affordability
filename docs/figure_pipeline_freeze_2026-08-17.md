# Figure Pipeline Freeze — 2026-08-17

## Scope

A **technical reproducibility baseline** for figure generation and its provenance
record. It fixes the state of the machinery: the figure stage, its input
contracts, the generation ledger and the manifest that certifies a run.

It freezes nothing scientific.

* **SQ3 scientific content is NOT frozen.**
* **CRS / H9 is intentionally still open for redesign.**

Nothing here constrains what the figures may later say, which figures exist, or
how any estimand is specified. If a later scientific decision changes a figure,
that is expected; what this record preserves is the evidence that, on this date,
every registered figure was reproducible from committed code.

## Git anchors

| role | commit |
| --- | --- |
| canonical executable figure code | `36b0225` — *Count written figures from the ledger, not the filesystem* |
| canonical generated figure manifest | `6a6dad6` — *Record canonical figure-generation provenance* |

The preceding contract work is in `c506e84` (equity vocabularies, fail-loudly
generation, the save ledger), `dcccb3b`, `71ea4a5`, `f923259` (case-study paths,
SQ2T variants) and `f0793f6` (equal-tract repair, estimation validity,
preflight).

## Canonical run

* **92 / 92** registered figures written in a single clean committed run
* **11 / 11** equity figures written in that same run
* no skipped figure family, no swallowed exception
* current-run save ledger **==** the registered output set, exactly
* every registered output has an mtime at or after the run start — no file
  survived from an earlier run and was counted

Command: `python src/13_figures.py --force`, without `--allow-dirty`, on
Python 3.12.13 (conda env `python_course`).

## Manifest

`output/tables/figures/figures_manifest.json`

| field | value |
| --- | --- |
| script | `13_figures.py` |
| recorded generation commit | `36b0225` |
| branch | `sq-analysis` |
| `working_tree_dirty` | `false` |
| `n_figures_registered` | 92 |
| `n_figures_written` | 92 (from the run ledger) |
| outputs == registry | yes, 0 duplicates |
| declared inputs | 70, with digests |

The manifest records the five case-study tables under
`output/tables/casestudies/fl_az_il/` and **no** path under the retired
`output/tables/sq3/fl_az_il/`.

## Test baseline

```
42 failed, 2712 passed, 33 skipped, 14 xfailed
```

**0 new failures.** The 42 are four pre-existing families, all out of scope for
the figure work:

* **33 — SQ1 regression** (`test_only_declared_changes`). Upstream SQ1 outputs
  drifted from their recorded baseline before this work began; the pins have not
  been re-declared.
* **6 — SQ1 appendix.** Same upstream drift, reaching the appendix comparisons.
* **2 — CT geography.** Connecticut's planning-region reorganisation against a
  live panel; a known stale expectation.
* **1 — figure-registry scanner.** `test_figure_registry`'s save-site scan treats
  a pure-hole f-string (`fig_path(f'{v["name"]}.png')`) as the pattern `.+`, so
  it matches every stem. A scanner defect, not a figure defect.

## Structural invariants

Verified from committed code at this HEAD:

| | invariant |
| --- | --- |
| A | all 92 registered figures resolve to unique output paths |
| B | figure generation records a **current-run save ledger** (`_record_figure_writes` / `assert_every_figure_written`) |
| C | a stale pre-existing PNG cannot count as written — `_write_figure_manifest` reports the ledger, not the filesystem |
| D | a registered family that fails propagates; no `try/except` wraps `_render_equity_figures()` |
| E | `validate_figure_inputs()` executes before any figure is drawn |
| F | declared input columns are checked — 689 assertions across 60 tabular files |
| G | case-study reads derive from the declared source via `figure_source_path()` |
| H | the SQ2T variant vocabulary equals what `10b_SQ2_robustness` currently emits |
| I | retired SQ2T variants are absent: `with_controls`, `risk_controls_only`, `unweighted` |
| J | equity vocabularies are distinct — individual 5, pooled 4 |
| K | `contents_takeup` is not manufactured into the pooled legacy synthesis |

## Key repaired issues

* **unmatched-tract taxonomy** — the vintage-rescue category split reached the
  figures in three places out of four; one figure raised `KeyError` and another
  rendered a silently wrong number.
* **attrition arithmetic** — net vintage loss was reported as zero; corrected to
  **2023 = 1,090**, **2024 = 1,080**.
* **SQ2 income-tercile config** — the two-variant loop had been committed without
  the configuration it reads, so `fig5` (six indicators) and `fig5b`
  (CER/CDI/DII) were not reproducible from committed code.
* **SQ2 threshold equal-tract repair** — two helpers read a policy `weight`
  column the H3 panels stopped carrying under D4. Now unweighted, matching the
  estimand. The regime-line anchor is provably unmoved: the primary model is
  bivariate, so the averaged control contribution is identically zero.
* **estimation-validity contract** — two guards tested `estimation_ok`, a
  producer-internal name never published in any artefact. Replaced by the
  published verdict plus finiteness of the plotted quantity; an unsupported
  hypothesis and a Stage-2b CI failure are **not** treated as estimation
  failures.
* **case-study paths** — three consumer sites still named the retired
  `output/tables/sq3/fl_az_il/`; all now read through the declaration.
* **SQ2T retired variants** — three variants retired from the producer still drew
  as empty labelled rows.
* **equity individual/pooled vocabulary** — one five-metric list served two
  tables of different length, raising `KeyError` on the whole family.
* **fail-loudly equity generation** — a blanket `except Exception` let an
  82-of-92 run exit 0.
* **ledger-based manifest accounting** — "written" had meant "present
  afterwards", which certified ten ten-day-old PNGs.

## Deferred technical debt

Explicitly **not** part of this freeze, and untouched by it:

* figure-registry scanner false positive
* equal-count income-tercile figure issue
* `contents_takeup` terminology rename
* SQ3 / SQ4 figure namespace
* `13_figures.py` monolith split
* diagnostics vs thesis figure separation
* presentation helper cleanup (`draw_sq3_presentation.py`, `draw_sq4_presentation.py`)
* SQ1 reconciliation (the 39 regression/appendix failures above)
* 2022 extension

## Scientific work intentionally still open

* **SQ3 CRS / H9** — open for redesign; this freeze makes no claim about it
* broader SQ3 narrative hierarchy
* 2022 dynamic equity extension
* any later author-approved scientific figure changes

## What is not pinned, and why

No PNG byte hashes. Rendering varies across matplotlib and platform versions,
the PNG tree is deliberately gitignored, and pinning bytes would make a harmless
toolchain upgrade look like a provenance break. The reproducibility anchors are
the **generation commit**, the **save ledger** and the **manifest** — together
they establish which code produced which outputs from which inputs, which is the
claim that matters.
