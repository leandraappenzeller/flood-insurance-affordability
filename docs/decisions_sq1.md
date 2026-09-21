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

## X-025 — root mixing in the pass-capable SQ1 stages 09 and 09b (2026-09-17, found in CL-2)

The X-023 pattern (docs/decisions_sq2.md, entry X-023) in SQ1. Found read-only
in CL-2 step 1; nothing was executed under a pass.

WHAT. core_io.PRIMARY_ONLY_STAGES (src/core_io.py:388-398) lists 09c, 09d and
09e, and each calls core_io.require_primary_run at the top of main()
(09c:1236, 09d:1446, 09e:630), so in those three RUN_ROOT is always the
repository root and nothing can diverge. 09_SQ1_national.py and
09b_SQ1_robustness.py are NOT on that list and are meant to run under a
universe (09:268-270 cites D-K). Both take their DATA from RUN_ROOT and
everything else from `base_dir = dirname(dirname(__file__))`:

- 09: proc_dir from RUN_ROOT (:2597; reads matched_tract_*, the counts and
  unmatched CSVs, the NFIP parquet; writes fiar_tract_* there, :2624-2629); but
  primary_dir / illus_dir / diag_dir = join(base_dir, PATHS.*) (:2596-2600), so
  all thirteen result tables (:2720-2733), the manifest (:2337), the log
  (:2799-2800) and the retired-file guard (:2558-2562, which deletes under
  base_dir's data/processed) address the repository tree. PATHS carries plain
  relative paths with no pass or universe component (src/sq1_core.py:679-701).
- 09b: proc_dir from RUN_ROOT (:2722); rob_dir from base_dir (:2721, :2724);
  load_and_validate_primary(base_dir) (:2732) and
  assert_primary_manifest_basis(base_dir) (:2752) read the PRIMARY tree; all ten
  robustness tables are written to the base_dir tree (:2780-2789). raw_dir from
  base_dir (:2723) is correct: data/raw is repository-level.

SEVERITY (author's wording, 2026-09-17): latent. Harmless in primary runs,
where base_dir == RUN_ROOT; no pass or universe output is tracked, and no
universes/ or pairs/ tree exists on the author's disk (dir check 2026-09-17,
empty). But D-K, K1 (this file) places SQ1 descriptives inside the mobile_home
and rental_sfh universes: a universe run of 09 would read the universe's data
and write its tables, manifest and log over the PRIMARY output/tables/sq1
tree, and 09b would then compare universe data against primary tables. The fix
is therefore MANDATORY before any universe run of 09 or 09b.

WHY NOTHING CAUGHT IT. tests/test_pass_safety.py:109-128
(test_no_base_dir_left_in_a_rerooted_path) matches a module-level BASE_DIR
joined to a re-rooted path and deliberately excludes `base_dir` as a local or a
parameter (:112-115); 09 and 09b build the path from a local base_dir plus a
PATHS attribute. core_io.assert_not_primary_tree (src/core_io.py:342) is called
from one site in src/ (10_SQ2_threshold.py:3060); core_io.write_table
(:962-978) has no such guard.

AUTHOR DECISION (2026-09-17): the fix is PARKED. It is not part of the CL-2
restructure batches; it becomes its own declared batch immediately before any
pass / universe work (mobile homes, the 2022-2025 integration). Until then:

(i)   STANDING RULE: 09_SQ1_national.py and 09b_SQ1_robustness.py must never be
      run with FIA_PAIR or FIA_UNIVERSE set.
(ii)  KNOWN WRONG until the fix batch corrects them: the comment block "this
      stage's data/processed, output/tables and output/logs move under the pass
      or universe tree" in all five SQ1 stages (09:230-233, 09b:205-208,
      09c:111-114, 09d:150-153, 09e:146-149) -- for 09 and 09b, output/tables
      and output/logs do not move. KNOWN DATED:
      docs/REPORT_passes_universes.md:102-103 lists 09 and 09b as
      "IDENTICAL ... RUN_ROOT"; that report is a dated record and stays
      untouched.
(iii) run_sq1.py is not pass-aware either (REPO_ROOT from `__file__` at :76,
      "data/processed" relative to it at :113; no mention of FIA_PAIR,
      FIA_UNIVERSE or run_root), so under a pass its staleness check would look
      at the primary tree. Parked with the same fix batch.

CONSTRAINT ON CL-2: the restructure batches that touch 09's and 09b's main()
(B11, B12 below) preserve this root and path behaviour EXACTLY, base_dir joins
included -- decompose, do not alter. The root-bearing statements move verbatim
into one helper per stage, so that the fix batch later edits that helper and
the three other known sites (write_manifest's manifest_path, the retired-file
guard, the `__main__` log path) and no sequencer part.

## CL-2 B4 — register and docs: the restructure list is built inside CL-2 (2026-09-17)

Text-only batch. Anchor 4602b42 (= CL-2 B3 commit B, the author's capture:
baseline 74 -> 75, `--check` clean, manifest + 1 line with the predicted hash
745dae67...d141; suite 2851 passed). This entry records that hash, which the
B3 entry could not contain because commit A (52adac5) came first.

### 1. Dated reversal: the restructure candidates are BUILT inside CL-2

The CL-2 inventory (agent report, 2026-09-17, section D) said: "Restructure
candidates go on the register list ONLY -- none are built without the author's
per-candidate decision at tranche start." AUTHOR DECISION 2026-09-17: reversed.
R-1 through R-13 are built now, inside CL-2, as a sequence of declared single
batches -- report first, one verdict per batch, never combined. The author's
tranche program had assigned this work to a later tranche, "CL-4"; that
assignment existed only in the author's chat-level program. The one tracked
mention of the name is docs/decisions_sq2.md:1805 (CL-1 B2b: "the figures
re-render in the E-series after CL-4"), which names a tranche and assigns no
restructure work to it.

### 2. The list and its batches

| # | candidate | batch | predicted suite delta |
|---|---|---|---|
| R-13 | 09_SQ1_national.py defines its own B19001_MIDPOINTS / B19001_COLS beside core_stats' (equal values, same key order -- measured) | B5 | 0 |
| R-12 | FIAR_TRACT_FILENAME_TMPL derived by `.replace(` in both 09c and 09d -> one sq1_core helper | B6 | +2 (declared) |
| R-10 | the retired ledger declarations in tests/test_sq1_regression.py -> a dated record file under docs/; double LEDGER assignment collapsed | B7 | 0 |
| R-11 | the two uncollected `_retired_*` methods and the registries only they read, in tests/test_regression_counting_unit.py | B8 | 0 |
| R-5 | 09 table builders. Part 1: build_band_comparison (187), build_benchmark_comparison (151), build_cbo_premium_and_coverage_comparison (145) | B9 | 0 |
| R-5 | Part 2: build_income_weighting_replication (127), build_h1_summary (116; NOT-IN source lock at tests/test_sq1_core.py:489), build_distribution_table (108) | B10 | +2 (declared) |
| R-2 | 09 main (179) -> sequencer | B11 | 0 |
| R-2 | 09b main (104) -> sequencer; source locks tests/test_09b_upstream_alignment.py:486, :502 | B12 | +2 (declared) |
| R-2 | 09d main (95) -> sequencer | B13 | 0 |
| R-3 | 09b build_summary (311) | B14 | 0 |
| R-4 | 09b run_rob1b_income_vintage_tract_level (244); source locks :424, :434; carries the X-021 fix, so the proof includes the B25119_owner run | B15 | +2 (declared) |
| R-4 | 09b run_rob2_no_contents (231); source locks :680, :704 | B16 | +2 (declared) |
| R-4 | 09b run_rob4_vintage_crosswalk (230), run_rob5_concentration (163), run_rob7_income_precision (119): ONE batch; splitting stays open if it proves messy at build time | B17 | 0 |
| R-6 | 09c run_dose_response (145). 14_casestudies.py:1601-1605 sets 09c's module globals with setattr and then calls it, so every new helper reads those globals at call time. 14 is run as a consumer check only and is not edited | B18 | 0 |
| R-6 | 09d build_robustness_summary (124), report (123), derive_conclusion (107) | B19 | 0 |
| R-1 | DECLARED ARTEFACT BATCH: the four hand-built manifest writers (09: 163 lines, 09b: 149, 09d: 113, 09e) go through core_io.stage_manifest. Six pinned manifests move (tests/test_sq1_regression.py:984-991); the key diff is measured before it is declared; ledger choreography as in CL-1 B5; the author re-runs 09 and 09b for both bases, 09d, 09e, then re-captures | B20 | 0 |
| R-7 | declared exemptions, no code: see 3. | this entry | -- |
| R-8 | the sixteen FIAR_<bracket> columns of the shared fiar_tract parquet | LEAVES CL-2: see 5. | -- |
| R-9 | 14_casestudies.py writes two *_flazil.csv into SQ1's response tree | MOVED to CL-3.3: see 6. | -- |

Expected running total after B19: 2851 + 10 = 2861; B20 delta 0. Every
"declared" delta is a pair of parts-list tests (every function of the block is
on the list; every listed part is reached from the entry point) or, for B6, one
test parametrised over the two bases. Every other delta is re-measured by
collect-only in its batch report before commit.

Rules for all of them: one candidate or declared cut = one batch = one commit;
behaviour-preserving batches move statements into functions and neither edit
nor reorder a computation; proof form CL-1 B4 -- (a) old-module against
new-module equivalence on synthetic inputs with negative controls, (b) the
author's run of the touched stage(s) followed by tests/test_sq1_regression.py
with the LEDGER EMPTY, which compares all 75 pinned artefacts; source-locked
functions get their locks widened to ALL parts before anything moves. One
protocol point is settled in B9, the first batch that needs an author run: a
run of 09 rewrites the untracked data/processed/fiar_tract_*.parquet, so
whether that rewrite is byte-identical and what its new mtime does to
downstream staleness checks is measured there.

### 3. R-7: declared exemptions (no code)

Left as they are, under 95 lines each: 09 build_attrition_table (89),
build_context_table (88), policy_level_premium_and_coverage (83),
build_income_moe_diagnostic (81); 09b run_rob3_policy_floor (93); 09c
build_link_panel (95); 09d build_benchmark_comparison (91), load_tract_year
(82); 09e compare_one (92); run_sq1.py main (84). Lengths are AST end minus
start plus one, blank lines included.

### 4. Two dated reversals of "kept in the file as a record" (author, 2026-09-17)

- B7: tests/test_sq1_regression.py says of its spent ledger entries "They are
  retired rather than deleted. The declarations stay readable in this file"
  (:884-888). Reversed: the retired material moves, complete, into a dated
  record file under docs/; nothing is lost. The mechanism (LedgerEntry,
  `_retire`, LEDGER, the tests) stays.
- B8: D-CU (this file) and the docstring at
  tests/test_regression_counting_unit.py:1062-1080 keep the retired
  window-mode reproduction "as a record". Reversed for the two uncollected
  methods and for the registries ONLY they read; which registries those are is
  re-measured by AST at build, not taken from a line list. SUPERSEDED_TABLES,
  BASELINE_TABLES and BASELINE_PARQUETS have live readers and stay, as do the
  fixture trees tests/baseline/tables and tests/baseline/data.

### 5. R-8 leaves CL-2: folded into the pre-extension re-run (author, 2026-09-17)

Reverses "build now" for this one candidate, on the cost evidence below. R-8 is
parked beside the X-025 fix batch: both belong to the declared pre-extension
work. Recorded basis (agent measurement, 2026-09-17):

- Data side: exactly four pinned baseline entries change, each losing sixteen
  columns -- data/processed/fiar_tract_B19013_2023.parquet,
  fiar_tract_B19013_2024.parquet, fiar_tract_B25119_owner_2023.parquet,
  fiar_tract_B25119_owner_2024.parquet. The other eight data-side entries are
  07's and carry no FIAR_ column.
- Sixteen tracked manifests under output/tables record a fiar_tract input hash
  (SQ1 seven, SQ2 three, the HLS mandatory-points manifest, SQ3 two, case
  studies two, figures one); each becomes a stale record unless its stage is
  re-run. That is in effect a full final re-run plus a re-capture of both
  baselines (sq1_current, sq2_current), all of it the author's.
- Tests: minus seven -- TestFiarKFormula in tests/test_fiar.py (six) and
  test_bracket_ratios_use_the_mean_premium in tests/test_sq1_core.py (one);
  one assertion edited (the sixteen FIAR_hh_ columns in
  TestDownstreamCompatibility).
- Inside the extension run, which rewrites all of that anyway, R-8 costs one
  code batch. Until then the comments corrected in CL-2 B1 (D2, D3) already say
  that no stage reads these columns.

### 6. R-9 moved to CL-3.3 (author, 2026-09-17)

Every file a fix touches belongs to the case-study tranche: src/14_casestudies.py
(the override of 09c's two output names and the results directory), the two
tracked *_flazil.csv under output/tables/sq1/response/, and their copies under
output/tables/casestudies/fl_az_il/. No CL-2 module changes; 09c writes wherever
its globals point. Two notes for CL-3.3, not touched here:
src/14_casestudies.py:79 attributes run_dose_response to 09_SQ1_national (it is
09c's), and :1591 says "*_flaz" where the files are *_flazil.

### 7. Closing statement on X-021's docstring claim

The BasisSpec docstring (src/sq1_core.py, rescue_from_brackets) was verified
correct on disk: FALSE means the basis may not be vintage-rescued at all, and
07's rescue_vintage_tracts raises when called with it (07:1253-1255;
INCOME_DEFINITIONS True for B19013, False for B25119_owner). The X-021 entry's
statement that the docstring was corrected "in the same commit" is
unverifiable: `git log -S` on the term matches only the 2026-07-28 rename. The
text is right either way.

### 8. Docs rot fixed, and two notes for the record

- run_sq1.py module docstring: "08 and 10-13 belong to other research
  questions" -- stages 14, 14b and 15 exist and there is no stage 12. Now
  "08 and 10-15 belong to other research questions or serve all of them".
  The only change to that file; its stripped AST is identical.
- run_sq1.py lists only the gradient and association tables as 09c's outputs,
  not the slope-diagnostics table pinned in B3. The list feeds an mtime
  staleness check and nothing else; no effect, not changed.
- Still standing from B3: 09c's own manifest omits the slope-diagnostics table
  from its outputs list.

## CL-2 — SQ1 cleanup: closing entry (2026-09-21)

CL-2 cleaned up the five SQ1 stages (09, 09b, 09c, 09d, 09e), sq1_core and the
tests and baseline that guard them. It ran from B1 to B22 and is closed by this
entry. Per-batch register lines were deliberately not written (section 4.3), so
this is the tranche's only record besides the commit messages.

Every number below carries its source: [git] a command run against this
repository at 5029056, [log] a named pytest log, [reflog] the remote-tracking
reflog, [reg] a line of this file, [author] a dated decision by Leandra for
which this entry is the record. Nothing is asserted from working notes.

### 1. What CL-2 was, and what it did not touch

The tranche restructured code and text. It changed no estimate, no statistical
method and no sample definition. The one batch that changed published artefacts
was B20, and it changed only manifest structure: the four hand-written SQ1
manifest writers were replaced by core_io.stage_manifest, which adds /script,
/seed and /stale_inputs_overridden, adds /warnings to 09e's, gives 09d a
per-input list, and fixes the key ORDER of every manifest it writes. Those six
manifests were re-run, declared in the regression ledger, re-frozen in the
baseline, and the ledger entries were then retired to the dated record file.

Measured across the whole tranche [git], `git diff --stat b768f4c 5029056 --
output/ data/ tests/baseline/` reports 14 files changed, 532 insertions, 534
deletions: the six published SQ1 manifests, the baseline checksum file and the
six frozen copies of those manifests, all MODIFIED, and ONE ADDED file, the
baseline copy of 09c's slope-diagnostics table, which is what B3 pinned. No
existing result table and no parquet was modified anywhere under output/, data/
or tests/baseline/.

Out of scope by decision and still out: the X-025 root-mixing fix, R-8 and R-9
(section 6).

### 2. The commit chain

Twenty-six commits, B2 through B22, linear, no merge commit [git]. B1 is
b768f4c, the parent of the first row. Each row: hash, batch, patch-id of the
commit diff (git patch-id --stable), and shortstat. Commits marked (author) are
Leandra's own; the rest were built by the agent and carry its trailer [git].

    948a64d  B2              74f4213ac20bcfb471ea063fe129794c21203976   3 files, 61+/40-
    52adac5  B3 commit A     527308f166ebc15e64d485d9fe984f91f1ed317e   2 files, 63+
    4602b42  B3 commit B     7ffabc50746657a353781a483dd66248cceaaf78   2 files, 10+      (author)
    e34e927  B4              c98a43bda435f24bdbb1138ab2aebb4ce9c70dd7   2 files, 214+/2-
    d9e13f1  B5  (R-13)      1dd685f8b389f73c007176c9173ef51b9c34250f   2 files, 14+/31-
    c77cb02  B6  (R-12)      0f1c8a89a6887ab966c5f200894105425182d002   4 files, 28+/4-
    2b91667  B7  (R-10)      41ef74ecc927c7dd3135acf05b32564fb6bb33d3   2 files, 956+/888-
    771409c  B8  (R-11)      1ad3d6dd60b3d2e4074ed6462c0ba26b364f94e5   1 file, 19+/525-
    e99b6e1  B9  (R-5a)      5e82dab6dd14d56e87f7a73587627ea863b96c4a   1 file, 410+/263-
    7c72753  B10 (R-5b)      b1fdc6a6b27c6f8d7e1ce3c7241f9aaed2d6990a   2 files, 281+/153-
    7c70419  B11 (R-2a)      20ed6955c293a081f7458a48037a7af4a2dfc7db   1 file, 116+/22-
    7e29740  B12 (R-2b)      3d4ccf2339ab0e48b28e4a21f3fe6bae2de449cb   2 files, 141+/26-
    2a406f6  B14 (R-3)       c95db948c5812c2f02724cec55a72cc3bed6dc7d   1 file, 144+/109-
    656f7a9  B15 (R-4a)      cb9b2c334bdc3f8a1fd0166bfa55a0ce7c1e3b67   2 files, 206+/95-
    f7f8641  B16 (R-4b)      aecca1b1a4aa97759d82a14de85fdaf6c2780c5b   2 files, 223+/157-
    0d33f9f  B17 (R-4c)      4b20fd48f49d1e3da30daf4f7d0b663004f2e78b   1 file, 338+/233-
    48eb4e2  B13 (R-2c)      add7f5169b8e3fa17087ca6fc15da754db277fff   1 file, 88+/29-
    a7bf84d  B18 (R-6a)      c253f482d38bd031ec20ef0953629eb3eba6d86b   1 file, 68+/28-
    cbc1c28  B19 (R-6b)      b372b5d343facb5ede4f526bd2cc165c457bac3b   1 file, 198+/104-
    0370e9d  B20 code (R-1)  daa8a334aa4fe7aa1e9a5da0aa02cabd4eaa91dc   4 files, 57+/74-
    d3d6faa  B20 artefacts   947b69cb907b4fd1192679a88c6961f6d7afac29   6 files, 258+/264-  (author)
    1d4d5ef  B20 ledger      e53c7e53c7002eed8bf82f0f90a679ae2720d80e   1 file, 86+/1-
    4382820  B20 baseline    18c25815585a62d08248cf1ea2753fe6e074f880   7 files, 264+/270-  (author)
    75e56a3  B20 retirement  6b010acf578432955d1d43aedd4473139bf9bb73   2 files, 114+/86-
    808313b  B21             daa08e278364621280a45a07ced034c70c858d2d   6 files, 33+/371-
    5029056  B22             1f836c11b1ef14a372bf64237fe75807ee070646   9 files, 67+/69-

Two things the order shows [git]. B13 sits after B17: it was built in round 3
with B18 and B19, not in its numeric place. B20 is five commits, alternating
agent and author, because the artefact and baseline commits are the author's.

The insert and delete counts are per commit and MUST NOT be summed. Round 2 is
the four commits 7e29740..0d33f9f and measures it: the four per-commit numstats
sum to +911/-594, while the cumulative diff of the same range is 2 files
changed, 910 insertions, 593 deletions. One insertion and one deletion differ
for an end state that is identical either way, because a moved line can be
attributed differently in a stacked diff than in the sum of its steps. Identity
between a patch and a commit is proven by patch-id and by content, never by
adding numstats.

Every commit was pushed to both origin/sq-analysis and origin/threshold-cleanup;
seventeen push pairs, sq-analysis first by 3 to 39 seconds, every reflog entry
reading "update by push" [reflog]. The B20 artefact and baseline
commits appear in neither reflog as their own update: they travelled inside the
pushes of 1d4d5ef and 75e56a3 [reflog].

### 3. The suite at each green point

Counts from the pytest logs in the analysis tree [log]; the mapping of a log to
the commit it was run at is an inference from file time against the push time
[reflog], because no log records a commit hash [git]. Warnings were 8 in every
run.

    2853  CL-1.5 anchor, before B1
    2849  B2      -4  the test-only format_p_value and its four tests deleted
    2851  B3      +2
    2851  B4, B5
    2853  B6      +2
    2853  B7, B8, B9
    2855  B10     +2
    2857  round 1 (B11, B12)  +2
    2861  round 2 (B14, B15, B16, B17)  +4
    2861  round 3 (B13, B18, B19), B20, B21, B22   delta 0

Per-batch deltas inside round 2: B14 0, B15 +2, B16 +2, B17 0. Inside round 1
the +2 is B12's. Collection at the close is 2877 items, of which 16 skip [log].

Two states inside B20 were red BY DESIGN, and both were declared before they
were produced. The artefact commit d3d6faa left the suite with 6 failures: the
six re-run manifests no longer matched their frozen copies and the ledger that
licenses those changes was not committed yet. The ledger commit 1d4d5ef is the
first green state after it. The baseline commit 4382820 was then red again with
exactly 1 failure, test_ledger_entries_are_live, which is ONE test looping over
the ledger internally rather than six parametrised cases: the re-capture had
made all six declarations spent. The retirement commit returned the suite to
2861 [log].

### 4. Decisions taken during the tranche

#### 4.1 Declared groups instead of per-batch acceptance (2026-09-17) [author]

From B11 onward the remaining batches ran in declared groups: round 1 = B11+B12,
round 2 = B14..B17, round 3 = B13+B18+B19, then B20 alone. Per group there is
one proof run on the whole patch stack, one suite acceptance and one push pair;
reports, static proofs and commits stay per batch. The commit chain and the
reflog above are what that decision looks like in the record [git] [reflog].

#### 4.2 B20 ran in two rounds, Option B (2026-09-18) [author]

The manifest builder batch needed the stages re-run. Option B was chosen: the
code commit, then the author's artefact commit, then the ledger declaration,
then the author's baseline re-capture, then the retirement of the spent ledger
entries. The run order inside the artefact round is not free. 09b, 09c, 09d and 09e all
record the modification times of the fiar_tract files in their manifest
provenance, so all four run BEFORE 09. 09 is the only writer of those files: it
rewrites them byte-identically but with a new modification time. So when 09 runs,
the files are backed up first and restored afterwards with a copy that carries
their timestamps (/COPY:DAT /IS /IT), and that restore is also what keeps 09c's
manifest consistent.

#### 4.3 No per-batch register lines in CL-2 [author]

Hashes, measured deltas and findings collect here instead. The last per-batch
entry in this file is B4; nothing after it added a line.

#### 4.4 run_sq1.py is deleted (2026-09-18, confirmed 2026-09-21) [author]

The SQ1 chain is started by hand, stage by stage. The runner is gone and the
reproduction facts its header carried are in README.md: the dependency order,
that 09c and 09d are B19013 only, that 09e runs last once both bases exist, and
that 03b and 03c are diagnostics outside the order.

Confirmed on 2026-09-21 as Option 1: the deletion stands, and the protection the
runner also provided is not replaced but recorded as finding C14. The runner's
mtime check was the only thing in the repository that compared a stage's outputs
with its declared inputs across the whole SQ1 chain.

Consequence for X-025: its point (iii), the runner's own non-pass-aware root,
is not fixed but REMOVED WITH ITS SUBJECT. That fix batch now has two sites.

#### 4.5 What code text may say (2026-09-18, refined 2026-09-21) [author]

Code text states the CURRENT state. Where history matters it points to the
register entry or to the archive file BY NAME. No dates and no batch labels in
code text; a register-entry name used as a pointer and an archive file name are
the two allowed exceptions. Move history belongs in the commit message, because
a comment describing a move turns misleading at the first later edit.

B22 applied this to the SQ1 surface. At the close, three occurrences of a CL-2
label survive in code text and all three are the allowed pointer form [git]:
tests/test_regression_counting_unit.py:646 at 5029056, and
tests/test_sq1_regression.py:36 and :164 at 5029056, each naming entry "CL-2 B4",
section 4.

#### 4.6 A docstring names constants, not values or line numbers [author]

A docstring or comment that needs another module's configuration names the
CONSTANT. It does not copy the value, and it does not cite a line number, both
of which go stale silently. B22 removed the last SQ1 instances; what remains is
listed in section 5.

### 5. Findings

Sites are quoted as "file:line at 5029056" and were re-measured at that commit
[git]. Status is open, resolved with its commit, or spent.

C1  The prohibited-wording sweeps are dtype-blind. OPEN.
    Under pandas 3 a text column these builders produce has dtype "str", not
    object, so a `dtype != object` guard skips every prose column and the check
    passes everything. Three live sites:
    src/09d_benchmark_appendix.py:1606, tests/test_sq1_appendix.py:548 and
    tests/test_sq1_core.py:1206 at 5029056, all in the quoted form
    `if ...dtype != object: continue`. The per-value guards at the construction
    sites are not dtype-gated and still fire
    (src/09d_benchmark_appendix.py:766, :944 and :1133 at 5029056).
    The corrected model already exists: src/sq3_equity_core.py:435-436 at
    5029056 tests `pd.api.types.is_object_dtype(s) or
    pd.api.types.is_string_dtype(s)` and says why.
    A fourth occurrence of the same form, scripts/nri_eal_equity_audit.py:293 at
    5029056, is a numeric-coercion branch and not a wording guard.
    The fix batch STARTS WITH A SCAN OF THE REAL PUBLISHED TABLES: what the
    sweeps would have caught has to be known before the guard is widened.
    Destination: fix batch.

C2  git.dirty_entries loses the first entry's leading space. OPEN.
    src/core_io.py:572 at 5029056 strips the whole porcelain output; :594-596
    then splits it and :603 stores the result as "dirty_entries", so the first
    line has lost its status padding. Manifest content, therefore a declared
    artefact batch.

C3  09c's dose-response summary calls a significant NEGATIVE gradient "not
    clearly supported". OPEN.
    The verdict at src/09c_FIAR_response_link.py:1155-1157 at 5029056 requires
    a positive rho AND a positive slope bound; for CDI, with rho = -0.114
    and a slope interval excluding zero, the printed line reads "monotone
    positive gradient not clearly supported" (src/09c_FIAR_response_link.py:1162
    at 5029056) although the result is significant in the opposite direction.
    WHERE IT IS WRITTEN: the line goes through `say`, which tees stdout into
    output/logs/sq1_response_link.log, and that log is a DECLARED OUTPUT of the
    stage (src/09c_FIAR_response_link.py:1302 at 5029056 appends it to the
    manifest outputs). It reaches no CSV. A published log, not a table.
    Destination: fix batch; the wording must distinguish "no gradient" from
    "gradient in the other direction".

C4  The "11 full-exit tracts" figure. OPEN CHECK, must be resolved before the
    number is used in the thesis text.
    The facts: 09c reports 292 full exits, the difference between 25,501 and
    25,209, and separately flags 11 tracts for re-geocoding risk; the SQ2
    threshold summary says 11 full-market-exit tracts with CER=1. The open
    question is which quantity the 11 in the threshold summary is.
    Every occurrence in repository text and outputs [git]: only two files carry
    it, each twice, and both are generated, not written by hand -
    output/tables/sq2/threshold_h3_summary.csv (the CER rows, once as "11
    full-market-exit tracts (CER=1) retained" and once as "11 complete
    tract-level exit(s)") and its frozen copy
    tests/baseline/sq2_current/artefacts/output/tables/sq2/threshold_h3_summary.csv.
    The producing sites are src/10_SQ2_threshold.py:2899 and the CER label
    builder at 5029056. No occurrence in docs/ and none in the SQ1 outputs.
    Destination: resolve the meaning, then decide whether the wording changes.

C5  Three items from the documentation pass.
    (a) D7: 09c's manifest does not declare two of its four result files. OPEN.
        src/09c_FIAR_response_link.py:1300-1302 at 5029056 builds the outputs
        list from the gradient and association tables plus the log; the slope
        diagnostics table and the residual parquet, written at
        src/09c_FIAR_response_link.py:1119 and :1120 at 5029056, are not in it.
        The frozen baseline manifest lists three outputs, which confirms it.
        Already noted at the foot of the B4 entry of this file.
        Destination: declared artefact batch, because it changes a manifest.
    (b) D4: the history markers of B10 to B17 in code text. RESOLVED in 5029056.
    (c) src/14_casestudies.py:1601 at 5029056 still calls COMPARED_STATES "the
        two states the case studies contrast" while that list is the case state
        plus every partner, currently three. OPEN. Destination: CL-3.3.

C6  Hypothesis identifiers and prose in code still carry the old set. OPEN.
    After CL-3 they are to be aligned with the SQ3 target set H4a-e, H5a-d,
    H6a-d, H7a-b; H8 and H9 are no longer in it, while file, test and figure
    stems still carry the old identifiers. Destination: CL-3.

C7  The runner's staleness convenience. SPENT with the file in 808313b.

C8  "stable" means two different things. OPEN.
    09b defines it as within the fixed tolerance AND an unchanged benchmark
    reading, and a row whose reading flips is SENSITIVE whatever the relative
    difference (src/09b_SQ1_robustness.py:154-156 and :267-268 at 5029056); the
    no-contents check at about +18.5 per cent is SENSITIVE under that rule.
    09d prints the word from one condition only: the verdict at
    src/09d_benchmark_appendix.py:1331 at 5029056 is "stable" whenever the
    qualitative reading did not change, and :1332-1335 prints it beside the
    relative difference, so a row reads "stable" with a large positive
    difference next to it. One of the two needs another word.
    Destination: fix batch; the text is printed and written.

C9  09e reports a structurally zero quantity as measured. OPEN.
    src/09e_income_basis_comparison.py:384-385 and :482 at 5029056 compute,
    annotate and print a rescue confound in percentage points that is zero by
    construction, because the compared samples are the same set when the second
    basis has no rescue. Destination: fix batch.

C10 09's limitation text is not basis-specific. OPEN.
    src/09_SQ1_national.py:1211-1216 at 5029056 states that the analysis divides
    by the all-household ACS median and that this makes any difference an upper
    bound. Under the owner-occupied basis the denominator is a different ACS
    variable and the sentence is false. The text reaches tables and the
    manifest. Destination: fix batch.

C11 The regression comparison cannot see an empty container. OPEN.
    tests/test_sq1_regression.py:260-271 at 5029056: the dict and list branches
    iterate, so an empty list or dict yields no key path at all and a ledger
    column naming one can never be reported as changed. This is why the B20
    ledger named such keys in its reasons and never in its columns.
    Destination: fix batch.

C12 The runner's check-only mode reported 03b and 03c as "would run" always,
    and 09b after a B20-ordered run. RESOLVED BY DELETION in 808313b. The
    protection it also carried is not replaced; that is C14.

C13 The shared builder fixes the manifest key order. RECORDED, no fix intended.
    src/core_io.py:939-955 at 5029056 writes the fixed keys in one order. All six
    SQ1 manifests were rewritten in d3d6faa with both the new fields and that new
    key order, and it is the two together that made the re-freeze in 4382820
    necessary.

C14 Four SQ1 stages have no stale-input guard. OPEN, and it is the cost of 4.4.
    core_io.assert_inputs_not_stale is called by 07, 09c, 03b and 03c and by no
    other SQ1 stage; only those four declare --force
    (src/07_acs_nfip_match.py:1796, src/09c_FIAR_response_link.py:1290,
    src/03b_counting_unit_diagnostic.py:899 and
    src/03c_rate_generation_cohorts.py:309 at 5029056). 09b calls validate_inputs
    at src/09b_SQ1_robustness.py:434 at 5029056, which raises on a MISSING input,
    not a stale one, and its declaration at :409-434 carries no depends_on and
    names neither the tract file nor 09's manifest. The guard compares
    modification times along the declared depends_on graph
    (src/core_io.py:860-861 and :866-903 at 5029056), which is the same signal
    the deleted runner used, so nothing stronger was lost and nothing at all
    remains for 09, 09b, 09d and 09e. Running them out of order is not caught.
    Destination: fix batch, which must complete 09b's declaration first.

C15 Line numbers travel into every manifest. OPEN.
    scripts/raw_inputs_provenance_fetch.py:105, :111, :119, :505, :515, :541,
    :544 and :576 at 5029056, and scripts/nfip_v2_provenance_pull.py:44, :571
    and :588 at 5029056, write strings such as "src/08_NRI.py:126-129" into
    data/provenance.json, from which every stage manifest embeds them, including
    the seven frozen baseline copies. Editing them changes manifest content, so
    they can never be part of a text batch.
    Destination: declared artefact batch.

Also found while closing, all OPEN [git]:
  - src/07_acs_nfip_match.py:264 at 5029056 is a second, independent
    B19001_COLS literal. Compared statically against the key order of
    core_stats.B19001_MIDPOINTS: sixteen elements, same elements, same order.
    No test compares them. Destination: fix batch or a pinning test.
  - src/07_acs_nfip_match.py:262-263 at 5029056 still says the bracket midpoints
    live with the FIAR calculation in 09_SQ1_national.py; B5 moved them to
    core_stats. Destination: the next text batch.
  - tests/test_fiar.py:334-336 at 5029056 keeps a hand-mirrored third copy of
    the midpoint values with an "update here if they change there" note, and
    nothing compares it with core_stats. Destination: fix batch or a pinning
    test.
  - 09d passes a path-qualified script name to the manifest builder while 09,
    09b and 09e pass the bare file name (src/09d_benchmark_appendix.py:1512
    against src/09_SQ1_national.py:2686, src/09b_SQ1_robustness.py:2949 and
    src/09e_income_basis_comparison.py:602 at 5029056). Normalising it changes a
    published manifest. Destination: declared artefact batch.
  - Dated markers still in code text: tests/capture_sq1_baseline.py:82,
    tests/test_regression_counting_unit.py:627 and the skip string at :652-653,
    and the retirement dates at tests/test_sq1_regression.py:159-164, all at
    5029056. The skip string is read at run time and needs its own decision.
    Destination: the next text batch.
  - Batch labels from the earlier tranche: 70 hits of "CL-1 B" in 23 files and
    one of "CL-1.5" in src/09c_FIAR_response_link.py:53, measured at 5029056.
    Destination: a CL-1 text batch.
  - The ruff count on the two files B5 touched, measured now with no repository
    configuration: 24 findings before d9e13f1 and 25 after it and at 5029056,
    the difference being one E402 (module import not at top of file). The other
    categories are unchanged: 20 F541, 1 E741, 1 F811. Destination: ruff tranche.

Three findings from B20 that are already closed, recorded because they cost
time: the artefact round had to restore file modification times for 09c's
manifest to stay consistent; 09e carried a duplicated "provenance" key, visible
at 0370e9d^ in two places of its manifest dictionary, which the shared builder
removed; and the 09d /script value was left unnormalised on purpose, which is
the open item above.

The two documentation items flagged in B8 are RESOLVED in 5029056: the comment
above SUPERSEDED_TABLES no longer says the tables are removed from a byte
comparison that no longer exists, and 09's comment on the sample definition no
longer says window mode exists only to reproduce the frozen artefacts exactly.
Both now point to D-CU.

### 6. Carried and parked

X-025, root mixing in the pass-capable SQ1 stages. Parked by decision; the entry
is in this file. It now has TWO sites, not three: the roots in 09 and 09b, and
the comment block in the five stages. The third, the runner's own root, went
with the file in 808313b. Both stages still point at the entry by name, in the
docstring of _resolve_run_dirs. Standing until the fix lands: 09 and 09b are
never run with FIA_PAIR or FIA_UNIVERSE set.

R-8, the sixteen bracket columns of the shared tract file: folded into the
pre-extension re-run, recorded in the R-list of the B4 entry.

R-9, the two case-study files written into SQ1's response tree: moved to CL-3.3,
recorded in the same R-list.

Folding the parts-completeness test onto the shared helpers: PARKED by decision
in round 2, for a later text batch.

The ruff tranche: the measured count is in section 5.

Two check slips, both disclosed when they happened, both in checks only, neither
writing anything: in round 2 an equivalence harness's object-array hashing
produced false mismatches, and a padding control was badly chosen;
in B10 a PowerShell pipe re-encoded an em dash and produced a false patch-id
mismatch, and a heredoc hung. One further incident, in B20, wrote two tracked
manifests in the agent's own worktree through a harness that had been pointed at
the real repository root; it was disclosed, the files were restored with git, and
the harness was rebuilt to copy a temporary skeleton.

### 7. Method lessons

Encoding. Reading git output with the process default decodes it as cp1252 on
this machine, which turns every em dash into three characters and produces false
mismatches; git output is decoded as UTF-8 explicitly. The same failure had
already appeared through a PowerShell pipe when comparing patch-ids.

Line endings. After reversing a patch under automatic CRLF conversion a file can
stay modified in the index while its content is unchanged: measured on
2026-09-21 in the analysis tree, where README.md stayed " M" with an empty diff,
`git update-index --refresh` said "needs update", `git hash-object` equalled the
committed blob, and `git checkout --` cleared it. In earlier rounds the refresh
alone had been enough.

Facts about a commit come from the commit. A line count taken from the working
tree was reported as a count at HEAD and was wrong by twenty lines; the count at
HEAD comes from `git show HEAD:<path>`.

Remote references are quoted only after a fetch. Two reports in this tranche
quoted a stale remote reference before that rule was adopted.

Absence is measured with full paths, and a POSIX character class does not
understand a tab escape: a whitespace scan using the basic form reported three
false hits, all of them lines ending in the letter t.

A text batch is not proved by comparing syntax trees alone. Source locks read
raw text, comments included, and two of them assert that a word is ABSENT from a
function's source, so a text batch also needs a lock census and a screen of
every added line against those word lists.

A failure filter is never a verdict on its own: a run is read from its summary
line, not from a search for the word FAILED. Standing since 2026-09-18.

### 8. What this entry does not record

The mapping from a pytest log to the commit it was run at is an inference from
file times, not a record: no log names a commit. One case shows what that costs.
A green log sits between the artefact commit and the ledger commit of B20, and
the artefact commit's own state was red by design, so that log cannot have run
at it; it was most probably the proof run of the ledger patch applied on top of
the artefact commit, which is the state the ledger commit then froze. That is an
inference, and it is the only kind available here.

The definition of C3's defect, which quantity the 11 in the threshold summary
is, and the exact scope of C6 were settled in conversation and are written here
from that conversation, not from a measurement in the repository.

No test reads this file. Every reference to it in the test suite is prose in a
docstring, a comment or a failure message, and no test opens it [git].
