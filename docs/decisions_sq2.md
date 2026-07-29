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
---

## Hansen (2000) Section 5 replication — design and tolerances, fixed before the run (2026-07-29)

Written BEFORE any comparison was computed. Its purpose is that no tolerance below
can be chosen after seeing what the estimator produced.

**Provenance of the targets.** The paper PDF is deliberately NOT held in this
repository. Every target in the table below is recorded `as reported
(author-confirmed 2026-07-29)` — verified against Hansen (2000), pp. 587–588, by
the reviewer and confirmed by the author. None is repository-verified, and none
may later be described as such. Data-derived quantities (row counts, neighbouring
grid values, unique-value counts) are verified against
`data/reference/dur_john_python.csv` by the work itself and are marked measured.

### Model — Hansen's, exactly

Growth of log(Y/L) 1960–1985 regressed on log(Y/L)1960, log(I/Y), log(n+g+δ) with
g+δ = 0.05, and log(SCHOOL); constant included; **FULLY SWITCHING** (all
coefficients switch between regimes); n = 96. Threshold candidates: GDP1960
(per-capita output 1960) and adult literacy. Second stage: the 78 countries above
the first threshold, with literacy as the threshold variable.

### Estimator settings

`fully_switching`; **unit weights**; iid inference (`p_robust_iid` primary,
`p_homosk` secondary — Hansen follows Durlauf–Johnson in using
heteroskedasticity-consistent procedures); `TRIM_FRACTION = 0` and the
minimum-regime constraint reduced to the rank requirement of the design, **both
passed as PARAMETERS of the validation runner, with production defaults
untouched** (Hansen's estimation grid is untrimmed; trimming appears only in his
test files); the grid cap must not bind (96 unique values < `GRID_MAX_POINTS` =
300 — verified by the runner); n_boot = 1000; seeds {42, 43, 44} for the p-value
blocks and the single seed 42 for everything deterministic.

### Targets and tolerances

| Quantity | Target (paper, as reported) | Tolerance |
|---|---|---|
| Existence p, split 1 | 0.088 (GDP1960), 0.214 (literacy) | same decision at α = 0.10; the MC band ±2·√(p(1−p)/1000) is the ATTRIBUTION boundary, not a pass criterion |
| γ̂, split 1 | 863 | **EXACT** (neighbouring grid values 846, 879) |
| Regime counts | 18 ≤ 863 < 78 | **EXACT** |
| 95% LR interval, split 1 | [594, 1794] | same grid points at the 7.35 crossing |
| Countries inside CI | 40 of 96 | **EXACT** |
| Existence p, split 2 (n = 78) | 0.152 (output), 0.078 (literacy) | as split 1 |
| γ̂, split 2 | 45% literacy; CI [19%, 57%]; 19 of 78 inside | **EXACT** / same grid points / **EXACT** |
| Critical value | 7.35 = −2·ln(1−√0.95) | **EXACT** (already pinned by `TestLRCriticalValue`) |

### Pre-declared legitimate divergences (attribution class b)

1. **η² by quadratic polynomial regression**, not Hansen's Epanechnikov kernel
   with a plug-in bandwidth. Affects the LR-CI width and the
   heteroskedasticity-robust p-values; it does **NOT** affect γ̂.
2. **The +1 bootstrap p estimator** versus Hansen's raw proportion
   (`thr_het.R:227`) — at most 0.001 at n_boot = 1000.
3. **Bootstrap residuals taken from the NULL model**, which matches Hansen's CODE
   (`thr_het.R` L116/L153/L198) against his imprecise Section-5 text.

### Attribution rule

γ̂, the regime counts, the inside-CI counts and the critical value have **NO
legitimate divergence source**: any difference in them is a FINDING and stops the
work. p-values and CI endpoints are explained in this order and no other —
(a) Monte-Carlo noise inside the declared band, (b) one of the three declared
divergences above, (c) unexplained, which is a finding and stops the work. A
class-(c) difference may never be re-described as (a) or (b).

**Nothing in this replication is citable.** It runs under Python 3.14.6 in an
agent environment; the citable table is produced later by the author under
3.12.13, as every other artefact in this project is.

---

## Hansen replication scope — the five literacy targets (2026-07-29, decision A)

The Section-5 replication validated every target reachable under the project's design
convention: γ̂ = 863 exact, regime counts 18/78 exact, the LR interval [594, 1794] with 40
of 96 inside exact (under Hansen's `nonpar=2` η², rebuilt inside the runner), the critical
value, and both GDP1960 existence p-values inside the pre-fixed MC band on all three
seeds. The project's own η² is Hansen's `nonpar=1` (quadratic); on this dataset it is
markedly more conservative (η² 0.1751 vs 0.0751; CI [517, 5119]) — a declared,
demonstrated divergence in the nuisance scale only.

Five literacy targets (existence p 0.214 and 0.078; second-split γ̂ = 45%, CI [19%, 57%],
19 of 78 inside) are BLOCKED and remain marked `blocked` in
`output/tables/validation/hansen_replication.csv`: Hansen thresholds on literacy while
excluding it from the regression design, whereas the project's `_null_design` is
[1, q, X] — the threshold variable is always a regressor. That convention is the one every
analysis in this thesis uses (FIAR is a regressor throughout), so the blocked targets
exercise no code path the thesis executes. Adding a "threshold variable excluded from the
design" option was considered and rejected: it would modify four core estimator functions
AFTER validation, for a configuration the thesis never employs. The permanent test pins
the reachable targets; the blocked five are recorded, not asserted.

Decision A taken by the author 2026-07-29; alternatives (B: retrofit the design option;
C: defer) recorded and rejected.
