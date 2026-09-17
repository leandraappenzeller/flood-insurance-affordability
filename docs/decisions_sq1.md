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

The basis **definition** has one home, `07_acs_nfip_match.INCOME_DEFINITIONS`, read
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
  vintage-orphan diagnostic, so `python src/07_acs_nfip_match.py > log` died at the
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

*(Rows 1, 2 and 5 are closed by package A, below. Rows 3 and 4 remain open.)*

---

## Package A — one in-force definition across the whole pipeline (2026-07-28)

### The six SQL sites

`07_acs_nfip_match.in_force_predicate` is the project's single definition of "in
force in year Y". Four scripts re-typed the **superseded annual window**
(`policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01'`) while
reading tract files that `07` had built under the snapshot definition, so their
analyses mixed two counting units. Each site now calls the shared predicate
through a local `_in_force_sql()` wrapper that asserts the returned condition
against `config.IN_FORCE_MODE` and raises on a divergence.

| Site (before) | Now | What it feeds |
|---|---|---|
| `09c_FIAR_response_link.py:492` | `:530` | the dose-response outcome aggregate |
| `10_SQ2_indicators.py:685` | `:741` | Step A tract aggregation |
| `10_SQ2_indicators.py:1171` | `:1228` | Step F deductible distributions (the state clause is kept and appended, not folded in) |
| `10_SQ2_threshold.py:1778` | `:1835` | outcome aggregation (`assemble_outcomes`) |
| `13_figures.py:507` | `:566` | policies-per-tract threshold-sensitivity figure |
| `13_figures.py:5193` | `:5260` | NFIP coverage by income tercile (per year in `YEARS`) |

Three docstrings that described the window (`09c:471`, `10_SQ2_indicators:655`,
`10_SQ2_threshold:1680`) now describe the snapshot and name
`07.in_force_predicate` as its source.

### Measured effect

Record counts over `data/processed/nfip_sfh_analysis.parquet`, old predicate
versus new, measured read-only on 2026-07-28. The counts are identical at every
site because all six read that one file; the deductible variants at
`10_SQ2_indicators:1228` are listed separately because they carry extra filters.

| Query | Year | Window | Snapshot | Ratio |
|---|---|---|---|---|
| all six sites, base condition | 2023 | 5,191,016 | 2,497,756 | 2.078 |
| all six sites, base condition | 2024 | 5,047,004 | 2,463,139 | 2.049 |
| `:1228` variant building / combined | 2023 | 5,183,646 | 2,494,403 | 2.078 |
| `:1228` variant building / combined | 2024 | 5,040,368 | 2,460,063 | 2.049 |
| `:1228` variant contents | 2023 | 4,383,441 | 2,108,258 | 2.079 |
| `:1228` variant contents | 2024 | 4,225,739 | 2,052,035 | 2.059 |

Tracts with at least one in-force record fall from 74,325 to 71,338 (2023) and
from 72,895 to 68,239 (2024).

These ratios are slightly above the 2.00–2.04 in
`output/tables/diagnostics/03b_counting_unit_A_window_vs_snapshot.csv` because
`03b`'s `SNAPSHOT_SQL` omits the cancellation rule, while
`07.in_force_predicate` applies it (`EXCLUDE_CANCELLED_AT_SNAPSHOT`). At
2024-12-31 that rule removes 41,894 records (2,505,033 → 2,463,139); at
2023-12-31, 44,215 (2,541,971 → 2,497,756).

### CPI-U

`13_figures.py` hardcoded `{2023: 304.702, 2024: 314.175}`. **`314.175` is the
June 2024 monthly index, not the 2024 annual average**, which is `313.689`. The
dict is deleted; the values are read through `core_io.load_cpi_u`, which
validates the series ID and the required years against
`data/reference/cpi_u_reference.csv` — now the single source for the constant.
The 2023 value was already correct.

One figure deflates: `premium_vs_income_growth`. Its real-terms annotation moves
from **+8.093 %** to **+8.260 %** (displayed: "+8.1 %" → "+8.3 %"). No other
figure reads the CPI.

### Stale results

**Every result under `data/processed/` and `output/tables/` produced by `09c`,
`10_SQ2_indicators`, `10_SQ2_threshold`, `10b_SQ2_robustness` and `13_figures` is
stale until the author re-runs those stages**, because it was computed under the
mixed counting unit. `10b` contains no in-force condition of its own — it reads
prepared files — so it is stale by dependency, not by defect. No stage was run
here: the change is verified by test and by read-only measurement, and every
artefact these stages will produce must come from the author's environment.

### Still open after package A

| Item | Where |
|---|---|
| `09c` writes its two result CSVs into `data/processed/` rather than `output/tables/`; relocation is blocked by a fixed-path read | `src/09c_FIAR_response_link.py`, blocked by `src/13_figures.py:5590` |
| Overflow in `expm1`: the upper confidence bound becomes `inf` | `src/12_SQ4_equity.py:1049` |
| `03b_counting_unit_diagnostic.py:11` still describes `07` as aggregating under the annual window | `src/03b_counting_unit_diagnostic.py` |
| Nine references to the pre-split monolith `07_fiar.py` in `13_figures.py`, and more in `05`, `10_SQ2_threshold` and `11` | repo-wide |

## Package B — SQ2 consistency (2026-07-29)

Moved to docs/decisions_sq2.md (2026-07-29): Package B — SQ2 consistency (scope; the income-tercile cut change; the CDI/DII sample change and its counts; the "Open after package B" items).

## D-K — Universes mobile_home and rental_sfh (2026-08-25)

Decided by the author, 2026-08-25, before any universe estimate is read. Structural
counts (C:\nfip_repull_2026-08\universe_counts.txt, in force 2024-12-31 under the
canonical predicate, before the 26 filters): owner_sfh 2,967,197 policies / 70,243
tracts / 27,477 with >= 10; mobile_home 55,192 / 9,609 / 1,201; rental_sfh 132,871 /
22,231 / 3,276; tenant policies (all building types) 35,767 / 13,665 / 538.

K1 mobile_home = occupancyType 14 OR (occupancyType 1 AND
   numberOfFloorsInInsuredBuilding = 5; FEMA code "manufactured (mobile) home or
   travel trailer on foundation"); occupancyType 17 (non-residential) excluded.
   Scope: SQ1 descriptives (FIAR level and distribution beside owner_sfh) and SQ3
   level descriptives by poverty tercile. No threshold regression, no change models.
K2 rental_sfh = occupancyType IN (1, 11), not the legacy mobile-home proxy,
   rentalPropertyIndicator = true. Same scope as K1; change models optional after
   the attrition is seen.
K3 Income basis: B19013 (all households) is the primary denominator in every
   universe, as fixed for owner_sfh in preregistration_sq1.md A8.1. Tenure
   sensitivity per universe: owner_sfh and mobile_home -> B25119_002 (owner
   median); rental_sfh -> B25119_003 (renter median), labelled "burden under full
   pass-through". Any other universe-basis combination is an error.
K4 tenant policies: one national descriptive line (count, contents-only); no
   universe, not comparable to the SFH universes.
K5 Filters: the 26 stage-03 filters apply unchanged except those that define the
   universe; the per-universe filter table is derived from code and recorded in the
   run manifest.
K6 Universes run on the primary pair [2023, 2024] only; no crossing with the time
   passes.

## D-CU — Counting unit is snapshot, permanently (2026-09-15)

IN_FORCE_MODE = "snapshot" (with EXCLUDE_CANCELLED_AT_SNAPSHOT = True) is the
single canonical counting unit for every stage, table and figure. Window mode
is retired and will not be used again: it does not define a stock
(docs/nfip_long_run_policy_count_implementation.md:163), and every frozen
artefact since the 2026-08-25 re-pull was produced under snapshot
(docs/REPORT_repull.md:660; config.py:66). Tests that still encode window-mode
expectations (TestWindowModeReproducesBaseline and the counting-unit
label/manifest checks in tests/test_regression_counting_unit.py) are stale and
are to be rewritten against snapshot in the re-freeze tranche, citing this
entry. The class name's historical window-vs-baseline equivalence claim is
kept only as documented history, not as a live expectation.

## X-021 — R01b offered a non-rescuable basis to the vintage rescue (2026-09-15)

09b's R01b calls 07.rescue_vintage_tracts directly, passing
rescue_from_brackets=BASIS.rescue_from_brackets. Since the 2026-08-09
withdrawal of the area-weighted successor-median estimator (818fafb/f7ccad7),
False is no longer an estimator selector but a refusal, so the call raises
for B25119_owner. The other 09b path goes through match_acs, whose basis
gate handles this correctly (stage 09 B25119 ran clean post-withdrawal).
Fix: R01b offers missing tracts to the reconstruction only when the basis is
rescue-capable; otherwise they are recorded as not offered and the common
support is the direct matches alone. Baseline consequence: the frozen
2026-07-28 B25119 robustness run predates the withdrawal, so its r01b table
was computed WITH the withdrawn estimator; the 2026-09-15 re-run replaces it
(also a chapter/appendix footnote item). The stale BasisSpec docstring in
sq1_core.py is corrected in the same commit.


---

## CL-2 B1 — SQ1 documentation rot (2026-09-17)

Text-only batch on the CL-2 inventory (read-only report of 2026-09-17, anchor
2c93ca4, 2853 passed). No statement of any `.py` file changes: the
docstring- and comment-stripped AST of every touched module is identical before
and after (proof form of CL-1 B3 / B4b-1). Predicted suite delta 0.

Method. All 74 rot-marker hits of the inventory scan over 09, 09b, 09c, 09d, 09e
and sq1_core were read in context, one by one. 09d and 09e: no rot. The hits
that are domain vocabulary ("legacy-key", "retired 2010 GEOID", "stale file")
or history notes that agree with the code were left alone. Corrected:

| # | where | said | fact |
|---|---|---|---|
| D1 | 09_SQ1_national.py, OUTPUT block | fiar_tract is consumed by "12_SQ4_*" | no such stage; the readers are 10_SQ2_*, 11_SQ3_*, 13_figures, 14_casestudies, 09b/09c/09d/09e |
| D2 | 09_SQ1_national.py, B19001_MIDPOINTS comment | bracket ratios "are consumed by SQ4" | SQ4 is SQ3 since 2026-08-14, and no stage under src/ or scripts/ reads a FIAR_<bracket> column today (grep: FIAR_K_COLS, FIAR_hh, FIAR_{ — producers and unit tests only) |
| D3 | sq1_core.py, compute_fiar_ratios docstring | "The bracket ratios are used by SQ4." | as D2 |
| D4 | 09b_SQ1_robustness.py, INPUT block | `data/reference/cpi_u.csv` | the file is `data/reference/cpi_u_reference.csv` (core_io.CPI_U_REFERENCE_PATH) |
| D5 | 09c_FIAR_response_link.py, two places | `08_CER_CDI_DII_Indicators.py` | that file does not exist; county_bootstrap and the CER/CDI/DII indicators live in 10_SQ2_indicators.py. Same comment: FIAR is "computed above" — it is computed by 09, a leftover from when this analysis lived inside 09 |
| D6 | tests/test_fiar_response.py, one comment | `10_threshold_reg.py` | the file is 10_SQ2_threshold.py |
| D7 | 09c_FIAR_response_link.py, OUTPUT block and W6 comment | the residual parquet is a "(figure input)" that "the later 13_figures step reads" | nothing reads it; 13_figures.py defers the W6 diagnostics figures. `.gitignore` carried the opposite overstatement since CL-1.5 ("never read by any ... figure") and is corrected in this batch: planned input, no reader yet |
| D8 | tests/capture_sq1_baseline.py, WHAT IS CAPTURED | chain "07 -> 09 -> 09b -> 09c -> 09d" | 09e's two tables and its manifest are captured too and are in the baseline |
| D9 | sq1_core.py, module docstring | "see the note at the foot of this file" | the note sits below the imports; the foot of the file is rr2_year_description |
| D10 | 09_SQ1_national.build_fiar_tract docstring; tests/test_sq1_core.py TestDownstreamCompatibility docstring | contract "with 10/11/12/13" | there is no stage 12; 14 reads the file: 10/11/13/14 |

No test pins any of the corrected fragments (grep over tests/, 2026-09-17).

Closed on evidence: docs/sq2_parked_items.md:33 ("LEDGER double-assignment
pattern: check test_sq1_regression.py"). LEDGER is assigned twice there
(the live-ledger slot and again after the 2026-09-15 retirement block), both
times `()`, so nothing is silently overridden; no dict literal in any
SQ1-binding test file has a duplicate key (AST scan). The parked-items file is
append-only and is not edited.

Found during the read, NOT touched (not documentation): 09_SQ1_national.py
defines its own B19001_MIDPOINTS / B19001_COLS beside
core_stats.B19001_MIDPOINTS / B19001_COLS. Goes on the CL-2 restructure list
for a per-candidate author decision.

Author decisions recorded with this batch (2026-09-17):
- Case studies (src/14_casestudies.py, src/14b_casestudies_robustness.py) are
  KEPT. The elimination option recorded in docs/decisions_sq2.md, entry
  "CL-1.5", Decision 4, is STRUCK; the case studies get their own tranche,
  CL-3.3, between CL-3 and the figures tranche. Basis stated by the author:
  the thesis text was searched for the legacy-H4 state-rank result and for the
  Conley/spatial-HAC robustness, both searches negative.
- X-021 stays parked on the pre-extension list (its remaining item is the
  chapter/appendix footnote named in the X-021 entry above).

## CL-2 B2 — SQ1 dead code, per item (2026-09-17)

Anchor b768f4c (CL-2 B1 merged, 2853 passed). Basis: the CL-2 inventory's
dead-symbol scan, run two ways over every tracked file (word match and AST
Name/Attribute nodes). The five stages 09, 09b, 09c, 09d, 09e have NO dead and
NO test-only module-level symbol under either screen. Only sq1_core has
candidates, decided per item:

(a) The twenty source-fact constants with no code reference — STAY.
    CBO_BENCHMARK_RANGE_FULL, CBO_BENCHMARK_RANGE_FULL_SOURCE,
    CBO_PREMIUM_NONPRIMARY_SF_NONCONDO, CBO_PREMIUM_ALL_RESIDENTIAL,
    CBO_PREMIUM_SF_NONCONDO, CBO_PREMIUM_CONDOMINIUM,
    CBO_PREMIUM_PRIMARY_NONPRIMARY_GAP, CBO_PREMIUM_GAP_FROM_FEES,
    CBO_SURCHARGE_PRIMARY, CBO_SURCHARGE_NONPRIMARY,
    CBO_COVERAGE_CONDOMINIUM_TOTAL, CBO_UNIVERSE_DESCRIPTION,
    CBO_SAMPLE_CONSTRUCTION, CBO_INCOME_CONCEPT,
    CBO_INCOME_DENOMINATOR_POPULATION, CBO_INCOME_ALL_SF_WEIGHTED,
    CBO_INCOME_NFIP_TO_ALL_RATIO, CBO_NO_HOUSEHOLD_LEVEL_DATA,
    CBO_PREMIUM_PAYMENT_BAND, CHOI_BENCHMARK_YEAR.
    They are not dead code in the CL-1 B1 sense: the block declares itself a
    source-fact register ("Documented here once so that no downstream file
    restates a source fact ... the others are recorded so a reader can see what
    it is distinguished from, and are not compared against anything"), and
    docs/preregistration_sq1.md:426-427 cites CBO_INCOME_CONCEPT and
    CBO_INCOME_DENOMINATOR_POPULATION as the record. No code change.
    For the next reader: the consumer column of
    docs/REPORT_data_methods_statusquo.md:607-622 names "09", "09 diagnostics"
    or "09d" for six of them; no such reference exists in the code. That report
    is dated and is not edited.

(b) `format_p_value` — DELETED, with its four tests (TestPValueFormatting).
    Test-only: its sole callers were tests/test_sq1_core.py (five call lines in
    four tests); no stage, script or figure called it, and no document names
    it. Its docstring said why it existed: "so that any p-value added later is
    formatted honestly, and so the 'never print 0.0000' rule is testable" — a
    helper kept for a future that did not arrive. The rule itself does not go
    with it: the one SQ1 p-value that is reported (09b ROB5, paired rows)
    carries a plus-one correction, (extreme + 1) / (B + 1), so it cannot be
    zero, and tests/test_sq1_appendix.py asserts that 09d's log never contains
    "p = 0.0000". Two text consequences in the same commit: format_pct's
    docstring no longer points at the deleted function, and the contents list
    at the head of tests/test_sq1_core.py drops "p-value formatting".
    Recoverable from git history at b768f4c.

(c) `COMPARABILITY_EXACT` — STAYS. Test-only by reference count
    (tests/test_sq1_core.py, two assertions), but it is the third member of the
    comparability vocabulary whose other two members are assigned in
    production; the tests assert that "exact analog" is never assigned and that
    nothing outside the vocabulary is. Deleting it would delete the guard.

Proof form (CL-1 B1 / B4b-2): the AST of sq1_core.py at this commit equals the
AST at b768f4c with exactly one top-level node removed (the FunctionDef
format_p_value) and one docstring changed (format_pct); the AST of
tests/test_sq1_core.py equals its predecessor with exactly one ClassDef removed
and the module docstring changed; `format_p_value` has zero hits in any tracked
file afterwards. No absence-lock test was added: the inventory's prediction
(-4) did not include one. Predicted suite: 2853 - 4 = 2849 passed.

## CL-2 B3 — pin batch: 09c's slope-diagnostics table enters the SQ1 baseline (2026-09-17)

Anchor 948a64d (CL-2 B2 merged, 2849 passed). Finding (CL-2 inventory, B-3):
output/tables/sq1/response/fiar_response_slope_diagnostics.csv is tracked and
written by 09c on every run, but was in no pattern of
tests/capture_sq1_baseline.py, so it was the one tracked SQ1-chain result table
without a regression pin. Its producing functions are unit-tested
(tests/test_sq1_response_diagnostics.py); the artefact itself was not held.

Declared artefact batch, two commits (CL-1 B5 choreography):

A. This commit (agent, threshold-cleanup): one explicit path appended to
   ARTEFACT_PATTERNS, with its reason, and this entry. Explicit, not
   `response/*.csv`: the two *_flazil.csv in that directory are
   14_casestudies.py's and stay outside the SQ1 baseline. No test reads
   ARTEFACT_PATTERNS or imports the capture module, so A changes no test
   outcome: suite 2849, delta 0. Nothing is red by design between A and B.

B. The author's commit, in C:\thesis\Code after the ff-merge of A:
   1. `python tests\capture_sq1_baseline.py --check` must print exactly one
      difference line,
          ADDED    output/tables/sq1/response/fiar_response_slope_diagnostics.csv
      then "0 missing, 1 added, 0 changed." and exit non-zero. Any MISSING or
      CHANGED line, or a second ADDED line, stops the batch.
   2. `python tests\capture_sq1_baseline.py` re-captures: 74 -> 75 files.
   3. `--check` again: "All 75 artefact(s) byte-identical to the baseline."
   4. Expected git state: tests/baseline/sq1_current/MANIFEST.sha256 modified
      by exactly one added line, and one new file,
      tests/baseline/sq1_current/artefacts/output/tables/sq1/response/fiar_response_slope_diagnostics.csv.
      Any other path in `git status` stops the batch.

Measured before the declaration: tests/test_sq1_regression.py parametrises
test_artefact_present and test_only_declared_changes over the manifest's
entries and has two unparametrised tests; it collects 150 = 2 x 74 + 2 today.
One more entry therefore adds TWO tests, not one: the inventory's provisional
"2854" (2853 + 1, tagged probable, parametrisation unmeasured) is withdrawn.
Predicted suite at B: 2849 + 2 = 2851 passed. The ledger stays empty: an
artefact that is new to the baseline has nothing to differ from.

Evidence gathered in the worktree (no data/processed there, so the twelve
data-side entries are the author's to check in step B.1): a simulation of
check() restricted to the fifteen output-side patterns gives 62 frozen, 63
discovered, MISSING 0, ADDED 1 (the path above), CHANGED 0. The table is 8
rows x 27 columns, 5,725 bytes; sha256 of the working copy
745dae67ebe2f2edeff6636d49bf09db9c05608145a650e43c8609362449d141 (CRLF working
copy under core.autocrlf=true -- the same convention under which the pinned
sibling fiar_response_association.csv reproduces its manifest hash in the
worktree). Stability: 09c ran twice on the current extract (run A 2026-08-25,
run B executed 2026-09-14T17:53Z) and the table's last change in git is run A
(b3502d3), as for its two pinned siblings.

Register note, NOT touched: sq1_response_link_manifest.json lists the gradient
and association tables among 09c's outputs but not the slope-diagnostics table
(nor the ignored residual parquet). Completing that list changes a pinned
manifest and is a declared artefact batch of its own.
