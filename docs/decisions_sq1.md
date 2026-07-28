# SQ1 decision record

Decisions D1–D9, fixed by the author before the SQ1 consistency, correctness and
reproducibility pass, recorded here **as implemented**.

| | |
|---|---|
| Decisions fixed | 2026-07-27 |
| Implemented | 2026-07-27 → 2026-07-28 |
| Base commit (baseline frozen at) | `d7c94f7` |
| Pass begins at | `a08073f` — `test: freeze SQ1 baseline and add change ledger` |
| Last commit before this record | `5031a0b` — `feat: income MOE diagnostics and CV sensitivity` |

This file records what was decided and what the code now does. It is **not** the
pre-registration: `docs/preregistration_sq1.md` is the author's, and three of its
items are still open (see the end of this file).

---

## D1 — One script per stage, income basis as a CLI argument

> One script per stage, income basis as a CLI argument.
> `--income-basis {B19013,B25119_owner}`. The duplicated `_B19013` / `_B25119`
> editions and their generator are removed.

**Implemented.**

| Removed | Replaced by |
|---|---|
| `src/09_SQ1_B19013.py`, `src/09_SQ1_B25119.py` | `src/09_SQ1_national.py --income-basis …` |
| `src/09b_SQ1_robustness_B19013.py`, `src/09b_SQ1_robustness_B25119.py` | `src/09b_SQ1_robustness.py --income-basis …` |
| `scripts/make_b25119_edition.py` | — (deleted; nothing generates a twin) |

`--income-basis` defaults to `B19013`, so an argument-free invocation reproduces
the analysis every downstream script reads.

The basis **definition** has one home, `07_ACSNFIPMatch.INCOME_DEFINITIONS`, read
through `sq1_core.basis_spec()`. The basis **output tree** has one home,
`sq1_core.basis_paths()`. Neither is restated in 09 or 09b. Adding a basis is one
entry in each.

Verified behaviour-neutral: with the chain re-run for both bases, all 26 tables
and all 8 parquet files were byte-identical to the frozen baseline.

## D2 — Each run writes only its own basis's data file

> Each run writes only its own basis's data file. The multi-basis loop is removed.

**Implemented.** `09` resolves exactly one basis, writes exactly one
`fiar_tract_{basis}_{year}.parquet` per year, and asserts it
(`assert_no_other_basis_written`). Two scripts owning one artefact is how a stale
file survives a re-run of the script meant to replace it.

`09b` refuses to start against a primary tree built on another basis, checked
twice and independently: the `income_basis` column of every tract file
(`core.assert_frame_basis`) and the `income_basis` block the primary manifest now
records (`assert_primary_manifest_basis`).

## D3 — The vintage-rescue asymmetry is retained, and reported around

> The vintage-rescue asymmetry is retained. In addition, the cross-basis
> comparison is reported a second time on the subset of tracts whose income was
> not vintage-rescued.

**Implemented** in the new `src/09e_income_basis_comparison.py`, which is
read-only, writes only to `diagnostics/`, and states no hypothesis verdict.

Each year is reported twice: `all_common_tracts` (confounded by the rescue
estimator) and `both_unrescued` (income read directly from ACS on both sides, so
the difference isolates the denominator). Both bases' medians and their
difference come from one shared county-block resample per row, so the interval on
the difference is paired.

`07` now records `income_vintage_rescued` per tract, carried into
`matched_tract_*` and `fiar_tract_*` rather than reconstructed downstream.

## D4 — Every open defect in the way of an A+ analysis is addressed

**Implemented.** Every item in the brief's verified inventory (A1–A7, B1–B5,
C1–C3, X1–X3) applied and was fixed. Two further defects were found during the
work and fixed under this decision:

* **`07` exits non-zero on a cp1252 stdout.** It prints a U+2713 in its
  vintage-orphan diagnostic, so `python src/07_ACSNFIPMatch.py > log` died at the
  encode, not on the data — after writing all its outputs. `run_sq1.py` gives
  every child a UTF-8 stdout. The print itself is unchanged.
* **ROB4 had been producing nothing.** It matched `category == "vintage"` while
  `07` relabels every rescued tract `vintage_rescued`, so the check selected
  nothing, `write_table` skipped the empty frame, and an `r04` file from an older
  run stayed on disk asserting that every audited tract "failed the ACS join and
  is absent from the analysis sample" — which stopped being true when the
  crosswalk rescue was added.

## D5 — CBO source pages

> CBO source pages: pp. 19–21. Do not invent per-fact page numbers.

**Implemented as decided, then SUPERSEDED on 2026-07-28 by the author reading
the source.**

As decided: `CBO_BENCHMARK_SOURCE` and `CBO_BENCHMARK_BAND_SOURCE` both cited
`pp. 19-21`, no per-fact page number was claimed, and the comment said why —
which printed page carried which individual figure had not been verified.

**What changed.** The instruction was never "there are no per-fact pages"; it was
"do not invent them". The author has since read CBO publication 53028 page by
page and recorded the printed page for each fact, so they no longer have to be
invented and the range is no longer the most precise thing that can honestly be
said. `sq1_core.py` now carries one source string per fact:

| Fact | Page |
|---|---|
| median of the tract ratios (0.8 %) | 18 |
| central two-thirds of the ratios (0.5 %–1.5 %) | 18 |
| full range of the ratios (0.1 %–8.4 %) | 21 |
| sample construction, universe, snapshot, denominator definition, floor | 20 (Box 3) |
| median premiums, median coverage, geography | 19 |
| the report's own qualitative summary, and the surcharge | 2 |

The prohibition it replaces still binds: a page may be attached to a fact **only**
where the author recorded one, and `pp. 19-21` may not be reintroduced as a
substitute for a fact whose page is unknown.

Two output statements were false under the old status and are corrected with it:
the CBO reference share was described as a share of *households* when the source
says two thirds of the *ratios*, i.e. of tracts (p. 18); and several strings said
the source was not held in this repository and its universe could not be
verified.

## D6 — Benchmark year 2016, publication year 2017

**Implemented.**

```python
CBO_BENCHMARK_YEAR: int = 2016                  # data year — what is compared
CBO_BENCHMARK_DATA_DATE: str = "2016-08-31"     # policies in effect on this date
CBO_BENCHMARK_PUBLICATION_YEAR: int = 2017      # bibliographic year
```

The citation stays "CBO (2017)"; the comparison is dated 2016.
`benchmark_data_date` and `benchmark_publication_year` sit beside
`benchmark_year` in table 03 so the change is legible rather than mysterious, and
the generated conclusion and thesis-ready sentence name the data date instead of
implying a 2017 comparison.

`CBO_BENCHMARK`, `CBO_BENCHMARK_BAND` and `CBO_BENCHMARK_BAND_SHARE` are
unchanged.

## D7 — B19013 is not permanently the analysis basis

> B19013 is not permanently the analysis basis for downstream scripts, but
> changing that is not part of this task. `09c` and `09d` get an explicit
> assertion plus a single documented extension point.

**Implemented.** Both declare `ANALYSIS_INCOME_BASIS = "B19013"` as the
documented single extension point, derive their input filename template from it,
and **assert** the loaded file's `income_basis` against it. Demonstrated: with the
B25119 tract files copied over the B19013 filenames, both exit 1 naming the basis
found and the basis expected.

Neither is a CLI switch, and the reason is recorded in both files: they write to
fixed paths with no basis in the name, so a second basis would silently overwrite
the first rather than sit beside it.

## D8 — Check what exists; assert nothing unseen

**Checked. Results:**

| | |
|---|---|
| `scripts/make_b25119_edition.py` | existed (136 lines) — **deleted** per D1 |
| `tests/` | existed, 17 test modules |
| `tests/test_regression_counting_unit.py` | existed |
| `environment.yml` | **absent** — created (see D9) |
| `docs/preregistration_sq1.md` | existed (332 lines) — **not modified** |
| `data/provenance.json` | **absent** — not created (see D9) |
| `src/03b_counting_unit_diagnostic.py` | existed — included in the runner |
| `src/03c_rate_generation_cohorts.py` | existed — included in the runner |

## D9 — Pinned environment, provenance, one-command runner

**Implemented, with one deviation from the brief's method.**

**Environment. THIS ENTRY WAS WRONG, and is corrected here rather than deleted,
because the artefacts it produced are still on disk.**

It recorded that the project "is not conda-managed" and "runs on a system CPython
3.14.6". That was a measurement of the AGENT SANDBOX that ran the pass, not of
the author's environment, which is **Python 3.12.13 from conda-forge on win-64**.
`scripts/capture_environment.py` wrote that false claim into the header of every
file it generated, so `environment.yml` and `requirements.lock.txt` currently
pin the wrong interpreter and the wrong package set.

The generator was deleted on 2026-07-28. An environment file must be produced
**from the environment that produces the results**, by the author, in her own
shell — see the environment section of `README.md` for the two commands. No
agent and no CI job may generate them. `core_io.environment_info()` records the
runtime environment in every manifest independently, and
`tests/test_environment_agreement.py` now fails when an artefact on disk was
produced by a different environment than the one testing it.

`environment.yml` and `requirements.lock.txt` themselves were left untouched:
overwriting them from the wrong environment is what caused this, and doing it a
second time would not be an improvement.

**Provenance.** Every SQ1 manifest carries a `provenance` block:
per-input path, SHA-256, size and modification time; the environment files and
their digests; and `data/provenance.json` embedded if present. It is absent, so
the block instead **names the acquisition facts that are still unrecorded** — the
OpenFEMA download date and dataset version, the ACS API call date, and the Census
crosswalk file date — rather than being silent about them. Capturing those is a
change to `00` and `04`, outside this pass's scope.

**Counting unit.** Every manifest records `IN_FORCE_MODE`,
`IN_FORCE_SNAPSHOT_MONTH_DAY`, `EXCLUDE_CANCELLED_AT_SNAPSHOT`, the resolved
snapshot date per year and the counting-unit label, read from `07`'s own helpers.
`09d` echoes the block from `09`'s manifest instead, because it may never import
`07`.

**Runner.** `run_sq1.py` covers the SQ1 chain only:
`03b → 03c → 07 → 09 → 09b → 09c → 09d → 09e`, with `--income-basis` passed
through. It skips a stage whose outputs are newer than its inputs unless
`--force`, prints a stage-by-stage summary with runtimes, and stops at the first
non-zero exit. Measured end-to-end, `--force`:

| Basis | Total |
|---|---|
| `B19013` (all eight stages) | **265.6 s** |
| `B25119_owner` (five stages; 09c/09d/09e skipped by design) | **84.0 s** |

---

## Closed by the author after this pass

**The minimum-policy floor (2026-07-28).** `MIN_POLICIES_PER_TRACT = 10` is the
**primary** floor; **25 is robustness only** (ROB3,
`09b_SQ1_robustness.ROB3_MIN_POLICIES = 25`). The benchmark-aligned floor of 25
does not become the primary specification. This confirms what the code already
does — no value changes — and matches section 5 of
`docs/preregistration_sq1.md`. Wherever the floor is reported it must still be
stated that, under the snapshot counting unit, a floor of 10 is a floor on
policies *in force*, i.e. substantively stricter than the same nominal floor was
under the window definition.

## Still outstanding — the author's to decide

These are **not** decided by this pass. They live in
`docs/preregistration_sq1.md`, which was deliberately not edited.

1. **The primary income basis.** `B19013` is the default and the basis every
   downstream script reads; `09e` reports how far the two differ, and expresses no
   preference.
2. **The reporting rule if H1 is not supported.** The verdict logic already
   distinguishes "not supported" from "contradicted"; what gets reported, and how,
   is not fixed.

**ROB7's CV threshold (closed 2026-07-28).** This was opened by the pass as a
third outstanding item and is now **decided: there is no threshold.** ROB7 is
reported as a **grid**, permanently, and **no row on that grid is the result.**

The question ROB7 asks is whether the estimate depends on the precision of the
income denominator. A grid answers it completely, at every cut-off on a declared
range; a single threshold answers it at one arbitrary point and discards the
rest. And a threshold chosen now, after the grid can be seen, would be a post-hoc
selection: the cut-off decides which tracts leave, those tracts are
systematically the least precisely measured, and choosing with that knowledge is
what pre-registration exists to prevent. The Census Bureau's conventional marker
of CV > 0.30 is on the grid and is not promoted above the other rows.

Implemented in `09b_SQ1_robustness.run_rob7_income_precision`. `ROB7_CV_GRID` was
declared before the check was first executed. ROB7 carries no stability verdict,
appears in `r08_income_denominator_precision.csv` and in the robustness
manifest's `grid_reported_checks`, and is absent from `r06`, whose rows each
carry a verdict. The manifest's `open_decisions` block is now an empty list —
kept rather than removed, so "no open decisions" is stated rather than inferred
from a missing key.

Artefacts frozen as baselines or cited in the thesis are produced by the author,
in the author's environment. Agent runs are provisional and are regenerated before
freezing. Recorded because a final-mode SQ2 run on 2026-07-27 and a smoke run on
2026-07-24 were produced under Python 3.14.6, not the author's 3.12.13.

---

## SQ1 close-out — state on 2026-07-28

Facts as of this date. No result value is restated here.

**The chain was run by the author, in her own environment.** `03b`, `03c`, `07`,
`09`, `09b`, `09c`, `09d` and `09e` were executed for both income bases under
**Python 3.12.13, conda-forge, win-64**. Every manifest under `output/` records
that interpreter; none records 3.14.6.

**The baseline was re-frozen from that run.** `tests/capture_sq1_baseline.py`
wrote `tests/baseline/sq1_current/` from those artefacts: **74 artefacts**, each
listed with its SHA-256 in `MANIFEST.sha256`.

**The change ledger was retired.** Re-freezing the baseline realised every
declared change, so all **95** entries in `tests/test_sq1_regression.py` —
the counting-unit correction and rescued-tract provenance, the `core_io` /
`core_stats` extraction and the reproducibility infrastructure it carries, and
the CBO source corrections — described changes that no longer happen. They were
retired on 2026-07-28, with the reason *realised by the author's full-chain run
and superseded when the baseline was re-frozen from it*. They are moved into
`RETIRED` and remain readable in that file; `LEDGER` is now empty, so nothing is
licensed to differ from the baseline and a future change to any of those columns
is undeclared drift again.

**Suite after retirement.** `python -m pytest tests/ -q` under Python 3.12.13:
**744 passed, 5 skipped, 0 failed.** The seven
`test_environment_agreement.py::test_manifest_records_the_running_interpreter`
cases pass only under that interpreter; run under 3.14.6 they fail by design,
because the artefacts on disk were produced under 3.12.13.

### Known open items, outside SQ1's scope

Recorded so they are not lost. **None of them was changed.**

| Item | Where |
|---|---|
| CPI-U for 2024 is hardcoded as `314.175`, the **June monthly** value; the BLS annual average is `313.689`, as held in `data/reference/cpi_u_reference.csv` | `src/13_figures.py:1361` |
| Roughly eight prose references to the renamed `09_SQ1_B19013.py` / `09b_SQ1_robustness_B19013.py` | `src/13_figures.py` |
| `09c` writes its two result CSVs into `data/processed/` rather than `output/tables/`; relocation is blocked by a fixed-path read | `src/09c_FIAR_response_link.py`, blocked by `src/13_figures.py:5523` |
| Overflow in `expm1`: the upper confidence bound becomes `inf` | `src/12_SQ4_equity.py:1049` |
| The annual-window in-force condition still appears in `09c`, `10_SQ2_indicators`, `10_SQ2_threshold` and `13_figures`, while those files read tract files produced under the snapshot definition | four files |
