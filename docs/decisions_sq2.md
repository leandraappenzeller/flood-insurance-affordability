# SQ2 decision record

Decisions taken during the SQ2 consistency work, recorded here **as implemented**.

| | |
|---|---|
| Created | 2026-07-29 |
| Origin | relocated verbatim from `docs/decisions_sq1.md` as that file stood at `9b1578d` |
| Reason | a file whose name says SQ1 had come to record SQ2 decisions |

This file records what was decided and what the code did at the moment each entry
was written. It is **not** the pre-registration: `docs/preregistration_sq2.md` is
the author's, and it is append-only.

**The body below is the relocated text, reproduced verbatim.** It has not been
rewritten, summarised or brought up to date, so an entry may describe a state that
a later commit has changed; the entry is the record of what was true when it was
written, and `git log` is the record of what happened after. Corrections belong in
a new dated entry, never in an edit to the text below.

---

## Package B — SQ2 consistency (2026-07-29)

Scope: `src/10_SQ2_indicators.py`, `src/10_SQ2_threshold.py`,
`src/10b_SQ2_robustness.py`, their tests, the shared layer where a definition
had to move, and the three SQ2 documents. The statistical core — the estimator,
the existence test, the bootstraps, the verdict precedence, the Holm families,
the seeds and the draw counts — is **unchanged**, and the tests covering it pass
unmodified. No stage was run in final mode; every artefact from this pass is
provisional and must be re-produced in the author's environment (Python
3.12.13, conda-forge).

### One number changed, deliberately

The canonical income-tercile cut moved from
`10_SQ2_threshold._national_income_tercile_cuts` to
`core_stats.national_income_tercile_cuts`, and in the move it stopped calling
`policy_weighted_quantiles` (whose `np.argsort` default is an UNSTABLE sort, so
the cut depended on the tie order numpy happened to produce among tracts sharing
an income value) and started calling `core_stats.weighted_quantiles` — the same
midpoint-interpolation definition with a stable mergesort.

The low cut moves **$75,326.00 → $75,326.36**; the high cut is unchanged at
$106,288.30. ACS median household incomes are whole dollars, so **no tract falls
in the gap and no tract changes tercile** (measured: 0 in `fiar_tract_B19013_
2023.parquet`, 0 in `acs_analysis_2023.parquet`). What changes is the printed and
stored cut value, in `dyn_income_group_national.csv` and anything reading it.

### The CDI/DII sample changed

`10_SQ2_threshold` selected CDI/DII on `n_policies_y1 > 0`; the floor is now
`>= MIN_POLICIES_PER_TRACT`, matching what `10_SQ2_indicators` already applied.
907 tracts (3.69%), carrying 0.45% of the regression weight, leave the sample:
24,577 → 23,670. CER is unchanged at 24,579. The rule lives in one function,
`apply_outcome_base_filters`, which `10b` also uses. The weight definition was
NOT changed.

### Open after package B

| Item | Where |
|---|---|
| The dead-code deletion is blocked: 14 of 18 unreached functions are test-referenced | `docs/10_dead_code_report.md` |
| `B19001_MIDPOINTS` still has a second copy in `09_SQ1_national.py` (out of scope) | `src/09_SQ1_national.py:290` |
| `_load_sibling` still has its own copy in `09b`, `09c`, `09e`, `11`, `12b`, `13` (out of scope) | repo-wide |
| `provenance_inventory.md` still says `10_SQ2_indicators` loads `10_SQ2_threshold.py` by path for the tercile cut; it no longer does | `docs/provenance_inventory.md:18` |
| `12_SQ4_equity` reads the income cuts back from `dyn_income_group_national.csv`; it inherits the canonical cut only after `10_SQ2_indicators` is re-run | `src/12_SQ4_equity.py:450` |
| The CDI/DII floor is on the later year only; `10_SQ2_indicators` floors both years, and 778 of the 23,670 remaining tracts are below the floor in the baseline year | `src/10_SQ2_threshold.py`, `MIN_POLICIES_LATER_YEAR` |
| Nothing gates the imposed-tau variant on CER's own existence result | `src/10b_SQ2_robustness.py`, `run_robustness` |
| `policy_weighted_quantiles` keeps its unstable-sort tie order because the threshold grid is built on it | `src/10_SQ2_threshold.py` |
---

## State after the A1/B1 implementation (2026-07-29, commits 237f49e..9b1578d)

The Package B record above is reproduced as it stood at 9b1578d and is superseded in part:
the CDI/DII floor now applies to BOTH years (preregistration entry 2; sample 23,670 →
22,892, the 778 baseline-leg tracts removed), `build_threshold_grid` uses
`core_stats.weighted_quantiles` and `policy_weighted_quantiles` is retired (entry 3;
measured numerically neutral on this panel in smoke mode), and the smoke regression is
re-frozen with a change ledger in `tests/test_threshold_h3.py` (freeze commit 9b1578d).
Of the eight "Open after package B" rows, closed: the 778 baseline-floor row, the
unstable-sort row, and (partially) the dead-code row. Still open: the imposed-tau gating
question (reading rule fixed by preregistration entry 4; code unchanged by design) and the
remaining dead-code decision. All figures smoke-mode, agent-produced (Python 3.14.6), not
citable. Entry appended by the H2 brief (commit `docs: decisions_sq2 state entry after A1/B1`
— a commit cannot carry its own hash; it is named by its message).
