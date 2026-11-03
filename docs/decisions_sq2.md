# SQ2 decision record

Decisions taken during the SQ2 consistency work, recorded here **as implemented**. Not generated: appended by hand; each entry carries its date and, where it records code, the commit it describes (see below).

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

---

## D1 — the η² kernel fallback must also cover quadratic g2 ≤ 0 (2026-07-30, decision A)

### Finding

`estimate_eta_hat_sq()` implements Hansen's `nonpar=1` quadratic as the primary
estimator, with his `nonpar=2` Epanechnikov-kernel method as a fallback for the
degenerate case where the global quadratic goes non-positive at γ̂. The fallback
condition tested `g1 <= 0` only.

In the **SQ3 inland CER fit** the quadratic returned `g1 > 0` but **`g2 < 0`**, so the
`g1 > 0` branch was taken and η² = g2/g1 came out **negative**. It tripped the sanity
DIAGNOSTIC (`eta_hat_sq/sighat = -35.307`, recorded in
`output/logs/sq3_coastal_inland.log`) and was then silently clamped by the
`max(eta_sq, 1e-6)` floor. A floored η² makes LR\*_n(γ) = ΔSSE/η² explode, so **that
fit's robust LR confidence interval is degenerate** and must not be read.

The asymmetry was an oversight, not a modelling choice: g1 and g2 are quadratic fits of
`r1` and `r2`, and **both** arrays are non-negative by construction (r1 = w·diff², r2 =
w²·diff²·e²). A least-squares parabola through non-negative points can dip below zero at
γ̂ by extrapolation — near the edge of q's support, or when far-away large values bow it
downward — and that is equally possible for either one.

### Decision A (author, 2026-07-30)

Extend the fallback condition to `g1 <= 0 or g2 <= 0`, routing both degeneracies to
Hansen's own `nonpar=2` kernel estimator. The kernel quantities g1_k = Σ k·r1 and
g2_k = Σ k·r2 are kernel-weighted sums of those same non-negative arrays, so **both are
guaranteed ≥ 0** — precisely the property the global quadratic lacks. The repair
therefore stays inside Hansen's own method set rather than retreating to the
homoskedastic `sighat`, which would silently drop the heteroskedasticity correction.
The printed NOTE now names which quantity was degenerate (`g1<=0` / `g2<=0`).

Alternatives considered and rejected: (B) clamp η² at a positive floor — this is what the
old code did accidentally, and it is what produced the degenerate CI; (C) fall back
straight to `sighat` — discards the robustness correction the estimator exists to provide.

Pinned by `TestEtaHatSqG2Fallback` in `tests/test_threshold.py`: a deterministic
(RNG-free) fixture with `g1 > 0`, `g2 < 0` that asserts the kernel branch fires, that the
NOTE names `g2<=0`, and that the returned value equals the independently recomputed
Nadaraya-Watson ratio rather than the 1e-6 floor. The test fails on the pre-fix code.

### Ledger — which numbers move

η² is computed **once per fit at γ̂** (two call sites, neither inside a bootstrap loop)
and feeds **only** `lr_sequence_and_ci()`. So the change can move **only the robust-LR
quantities**, which in the current schema live entirely in the
`threshold_h3_lr_profile_*.parquet` files — `threshold_h3_summary.csv` carries no LR-CI
column at all (its `tau_ci_low/high_cluster` are the cluster-bootstrap interval). By
construction the change cannot touch γ̂ itself, the existence p-values, the cluster-robust
CIs, the slope/level tests, or any H3 verdict.

This was verified empirically, not just argued: re-running the identical smoke
configuration before and after the fix left **every** artefact byte-identical except
`sq3_coastal_inland/smoke/inland/threshold_h3_lr_profile_CER.parquet` — one file, exactly
the fit M1 predicted. τ̂ was unchanged in all six fits (coastal 1.00 / 1.52 / 0.57 %,
inland 0.72 / 1.34 / 1.31 %).

Numbers move only for fits whose quadratic gave g2 ≤ 0, and every such historical fit is
enumerable, because g2 ≤ 0 forces ratio < 0.1 and therefore a printed DIAGNOSTIC line. A
sweep of `output/logs/` for `DIAGNOSTIC: eta_hat_sq` on 2026-07-30 returned **exactly one**
hit — the SQ3 inland CER fit (−35.307). That fit is therefore the entire ledger scope.

The author re-runs `11_SQ3_coastal_inland.py --threshold final` to produce the citable
version of that fit; the numbers in `data/processed/sq3_coastal_inland/` predating that
re-run carry the degenerate LR CI for inland CER.

---

## D2 — the primary model becomes BIVARIATE and fully switching (2026-08-07)

### Decision

Taken by the author. Two changes, made together because each makes the other
free:

1. **The `spec` parameter is gone.** `10_SQ2_threshold.py` implements ONE
   specification, Hansen's own fully-switching model, recorded as
   `MODEL_SPECIFICATION = "fully_switching"`. The `switching_intercept` and
   `common_intercept` branches are deleted from `_design_matrix`, and with them
   `_switching_regressors` (under fully switching the switching subset U is the
   whole null design), `switching_restriction_wald` (there is no restriction
   left to test) and `chi2_sf` (whose only caller was that Wald test).
2. **The primary model carries no controls.** `estimate_outcome_h3` passes an X
   with zero columns. With nothing but the intercept and the FIAR slope in the
   design, "which coefficients switch" has only one answer, which is why (1)
   costs nothing on the primary path.

**X stays in every estimator signature.** `_design_matrix` and everything built
on it still accept a design of any width and switch its coefficients with the
rest. Two callers need that and both are load-bearing: `10b_SQ2_robustness.py`'s
with-controls variants, and `sq2_validate_hansen.py`, which pushes Hansen's three
growth regressors through these same functions to reproduce his published
Section 5 numbers. Removing X would have destroyed the project's only external
validation of the estimator.

**The completeness filter now names only what the model uses.** A tract is
dropped for a missing outcome or a missing FIAR and for nothing else;
`n_before_control_filter` is renamed `n_before_completeness_filter` accordingly.
Each with-controls variant in 10b applies its own filter over the controls it
actually conditions on, so every specification is estimated on exactly the tracts
it can use.

### What this changes in the robustness battery

The variants `fully_switching`, `common_intercept` and `no_controls` all
collapse onto the new primary and are deleted. The ladder inverts: the
conditioning question is now asked by two NEW variants, `with_controls` (all
four) and `risk_controls_only` (SFHA share + pre-FIRM share, i.e. flood exposure
held fixed without holding fixed part of what defines the burden). The tau
comparison columns that were computed for `no_controls` are computed for these
two instead (`_add_control_variant_tau_comparison`).

The collinearity diagnostic (`sq2_collinearity_by_regime.csv`) survives
unchanged in method. Its meaning shifts: it no longer measures a cost the
primary pays, it measures the cost the with-controls variants pay.

### What it costs, recorded rather than argued

The estimated FIAR-outcome relationship is now UNCONDITIONAL. FIAR is premium
over income and the poverty rate is mechanically related to that denominator;
the SFHA share raises premiums and therefore FIAR. A threshold located in FIAR
may be a threshold in something correlated with FIAR. This is stated in the
module docstring's THEORY section, in `CONTROL_VARIANT_CAVEAT`, and here.

Two consequences were known before the change, from the smoke-mode
`no_controls` variant (`docs/preregistration_sq2.md`, "Specifically known to the
author"): tau_hat did not move at grid resolution for any outcome, and CDI's
existence p moved 0.881188 -> 0.009901 while DII's moved 0.059406 -> 0.158416.
Those figures were measured on the primary's OLD sample, which kept the control
filter. **They therefore do not carry over to the new primary**, which drops that
filter and runs on more tracts. New numbers are required and the direction of the
existence movements is not assumed.

### Preregistration status

`docs/preregistration_sq2.md` Entry 1 fixes `no_controls` as "a threshold-LOCATION
comparison, never a correctness check", and its §1 states that no sentence in the
project may read that variant as corroborating or refuting the primary. Making
that specification the primary supersedes the entry. §284 of the same file names
`switching_intercept` as the fixed specification. Both are superseded by
**Entry 6**, which the author ratified on 2026-08-07.

Two corrections belong here rather than in a quiet edit. First, the draft of
Entry 6 stated that the replaced specification had been co-fixed with the
author's supervisor; that claim came from a comment in
`src/10b_SQ2_robustness.py` ("the PRE-REGISTERED spec (Leandra + Bresch,
2026-07-06)") which the refactor deleted, the author records that no such joint
decision took place, and the claim is withdrawn. Second, Entry 6 was drafted
before any final-mode estimate existed but ratified after the first one had been
seen; Entry 6 says so itself under "WHAT WAS KNOWN WHEN".

### Verification

`tests/test_hansen_replication.py` is the acceptance condition for the estimator
half of the change and passes unchanged (15/15): the same functions still
reproduce Hansen's published Section 5 numbers, now with the spec argument gone.

---

## D3 — the confirmatory slope test becomes ONE-SIDED (2026-08-07)

**Decision.** The confirmatory slope hypothesis of H3 is now directional:

    H0: delta_beta <= 0   vs   H1: delta_beta > 0        (delta_beta = beta_above - beta_below)

replacing the two-sided `H0: delta_beta = 0`. It is implemented as
`10_SQ2_threshold.SLOPE_HYPOTHESIS` and carried into every artefact in a
`slope_hypothesis` column, so the null is readable off the row rather than
inferred from a column name.

**Why.** H3 is itself directional — it claims the FIAR to outcome response
*steepens* above the burden threshold. A two-sided null tested something the
hypothesis does not say, and then recovered the direction by reading the sign of
delta_beta *after* the rejection. The one-sided null tests the claim as stated and
spends its whole alpha on the side that can support it.

**What follows from it, and is implemented.**

1. **Family 2 is one-sided.** Both co-primary p-values (plus-one percentile and
   null-recentred) take `side="greater"`; both are Holm-corrected over the
   supported-threshold outcomes; "supported" still requires BOTH to reject, and a
   disagreement is still flagged. Columns: `slope_change_p_raw_one_sided`,
   `slope_change_p_holm_one_sided`, `slope_change_p_centered_one_sided`,
   `slope_change_p_centered_holm_one_sided`.

2. **A flattening can no longer be "supported".** A directional test can only
   fail to reject in the other direction. To keep that from silently deleting a
   finding, a **Family 2E** was added: the same two statistics on the mirror null
   `H0: delta_beta >= 0`, over the same membership, Holm-corrected **separately**
   (`slope_decrease_p_*_one_sided`). It is **EXPLORATORY** and labelled as such in
   the CSV, the console and the figure caption. It decides only
   `H3_VERDICT_CONTRADICTED` and can never make H3 supported. Pooling it with
   Family 2 would double-count the same delta_beta and quietly rebuild the
   two-sided test this entry replaces.

3. **`assign_h3_verdict` no longer reads the sign of delta_beta.** Its 5th
   argument was `beta_diff`, whose sign chose between SUPPORTED and CONTRADICTED;
   it is now `slope_contradicted`, the Family-2E boolean. Precedence is unchanged
   except that the single "slope supported" branch became two, confirmatory first.
   The seven verdict categories are unchanged.

4. **`classify_slope_shape` gates each direction on its own adjusted p.** The
   upward labels on Family 2, the downward labels on Family 2E. A rejection in one
   direction can no longer license a label in the other.

5. **The level-jump test (Family 3) stays TWO-SIDED**, and so does the H2
   year-change test in `10b`. H3 makes no directional claim about the level jump,
   only about the slope, and neither test was in scope here.

**Nothing is lost.** The two-sided Delta-beta p is exactly
`min(1, 2*min(p_increase, p_decrease))`, so it stays recoverable from the two
one-sided columns without being reported as if it decided anything. The
as-if-tau-known conditional p-values are retained on the row as before; the
one-sided one now tests the same null as Family 2 and the two-sided one is a
documented reference.

**Calibration is inherited, not re-measured.** `docs/10_bootstrap_p_calibration.md`
measured the TWO-SIDED forms. Its mechanism (the county-block bootstrap's spread
makes both methods conservative) is a property of the resampling and carries over,
but the one-sided rejection rate under the null has **not** been measured and the
recorded table must not be cited for it. That document now says so, and carries the
re-measurement as an open item.

**Not covered by the preregistration.** `docs/preregistration_sq2.md` §5 puts the
Holm families and the H3 verdict logic explicitly out of scope, so this entry adds
a decision rather than amending a preregistered one.

**Artefact impact.** `threshold_h3_summary.csv` and `threshold_h3_robustness.csv`
change schema (slope columns renamed by side, six columns added). Every slope
p-value moves, because a different tail is being read. The frozen smoke values in
`tests/test_threshold_h3.py` were re-frozen in the same commit for this reason and
for no other; tau_hat and the existence p-values are unchanged, which is the
evidence that the estimator and the existence test were not touched.

---

## D4 — H3 becomes a TRACT-LEVEL equal-weight analysis (2026-08-07)

**Decision.** The SQ2/H3 threshold analysis is a tract-level cross-sectional
analysis. Each census tract contributes exactly one observation `(FIAR_i, Y_i)`
with `w_i = 1`. The policy-count weight is removed from the H3 regression
objective, the threshold grid, the regime-support rule, the SSE, the LR scaling,
the covariance and every H3 test.

**What is NOT changed.** The within-tract construction of FIAR, CER, CDI and DII
is untouched: FIAR_median is still that tract's median premium over its median
household income, and the three indicators are still built from that tract's own
policies by `sq2_core.aggregate_outcome_year` before entering the regression.
`n_policies` is still used to BUILD CER, to enforce the minimum-policy sample
rules, for denominator checks, for HBS and descriptive reporting, and by H2. What
it no longer does is weight one tract against another.

The samples are unchanged and this is asserted, not asserted-to:
`tests/test_sq2_tract_inputs_frozen.py` pins a SHA-256 over the sorted
`(fips11, fiar, outcome_value)` triples per outcome (26,309 / 23,690 / 23,690),
measured before the refactor and verified after each step.

**The architecture, in five stages.**

1. EXISTENCE — Hansen's heteroskedasticity-robust sup-LM (`thr_het.R`, quick=2)
   at the tract level, on the full admissible observed-value grid, with a
   per-observation Gaussian wild bootstrap. ONE procedure and ONE p-value; the
   previous three parallel branches (homoskedastic sup-F, cluster sup-LM, iid
   sup-LM) are deleted, and with them the bespoke cluster cross-term extension,
   which Hansen's own formula makes unnecessary once the unit is a single
   observation.
2. LOCATION — `tau_hat = argmin SSE(gamma)` over every admissible observed value
   (no cap). **Threshold-uncertainty methodology is NOT settled**; see D6.
3. REGIME ESTIMATION — the fully-switching bivariate model at tau_hat, with
   White HC0 covariance (Hansen's `thr_est.R` h==1 sandwich).
4A. SLOPE — the only confirmatory test: `H0: delta_beta <= 0` vs `H1: > 0`.
4B. FITTED-VALUE DISCONTINUITY — `J(tau_hat)` reported as a DESCRIPTIVE quantity
   with no standard error, p-value, interval, significance label or Holm family.
5. VERDICT — four categories, decided by existence and slope alone.

**Multiplicity.** Exactly two Holm families, both FIXED over CER/CDI/DII: the
existence p-values and the one-sided slope p-values. Neither is conditioned on a
result. Holm is applied to nothing else — not tau_hat, not the threshold
uncertainty set, not individual coefficients, not the fitted values, not the
discontinuity.

**Grid.** Candidates are Hansen's own: the observed unique values of q, admissible
by his count rule `floor(n*trim) <= cqq <= floor(n*(1-trim))` under the exact
`q <= gamma` split. No interpolated quantile value is ever a candidate. The
300-point cap is retired from point estimation (measured: the full search costs
0.21-0.24 s per outcome) and there is no reduced-grid option anywhere.

**Consequence for SQ3, NOT resolved here.** `11_SQ3_coastal_inland.py` calls
`run_h3_analysis` directly, so its group-level fits change estimator with the
national ones. Decisions D-E3 and D-2D in `docs/decisions_sq3.md` both rest on a
county-cluster-bootstrap feasibility argument that no longer applies, and the
`WEAK_ID_MIN_REGIME_COUNTIES` guard D-E3 cites is deleted. Both need re-deciding.
Nothing in this entry presumes the outcome, and no SQ3 methodology was changed.

**H2 is out of scope and unchanged.** One latent defect was corrected while
migrating: `threshold_h2_year_change.csv` set its `weighting` column from
`tr.WEIGHTING`, which now reads "equal; one tract = one observation" — so H2 would
have described itself as equal-tract while computing a policy-weighted mean. The
label is now H2's own. No H2 number changes.

---

## D5 — `imposed_cer_tau` genuinely imposes the threshold (2026-08-07)

**Decision, and it is a BUG FIX, not a consequence of D4.** The robustness variant
`imposed_cer_tau` evaluates CDI and DII at CER's estimated threshold. It obtained
its intervals from `bootstrap_threshold_and_slope`, which RE-SEARCHES tau inside
every bootstrap draw. The point estimate honoured the imposition; the uncertainty
around it did not, because each draw re-estimated the threshold it was supposed to
be holding fixed.

**Why it is recorded separately.** The defect predates D4, existed under policy
weighting, and would have survived the weighting change untouched. It disappears
because the pairs bootstrap was deleted — a third, distinct decision. **Any
movement in the `imposed_cer_tau` rows of `threshold_h3_robustness.csv` is
attributable to THIS fix and must not be read as an effect of the equal-tract
estimand.**

**Now.** The imposed path fits at the given tau and computes HC0 contrasts there;
it builds no grid, runs no search and runs no existence test (reporting NaN rather
than borrowing a p-value). It is deterministic — seed and draw count cannot move
it. Pinned by `tests/test_sq2_imposed_tau.py`, which asserts this behaviourally
AND structurally (the `fixed_tau` branch may not mention any searching function),
plus a guard that imposing and searching actually differ on the test panel, so the
assertions cannot pass vacuously.

---

## D6 — Stage-2b threshold uncertainty: Hansen's heteroskedastic LR confidence set (opened 2026-08-07, RESOLVED 2026-08-08)

**Decision.** The reported threshold-location uncertainty measure is **Hansen's
heteroskedastic likelihood-ratio confidence set**, with his **quadratic**
nuisance-scale estimator (`thr_est.R`, `nonpar=1`). A candidate gamma is accepted
iff

```
LR*_n(gamma) = [SSE(gamma) - SSE(tau_hat)] / eta_hat^2  <=  c_0.95 = -2 log(1 - sqrt(0.95)) = 7.352277
eta_hat^2 = g2_hat(tau_hat) / g1_hat(tau_hat)
```

with each `g` a quadratic in `[1, q, q^2]` fitted to `r1_i = [x_i'(theta1-theta2)]^2`
and `r2_i = r1_i * e_i^2`, evaluated at `tau_hat`.

**What "heteroskedastic" names, and what it does not.** It names the `eta_hat^2`
scaling that replaces the homoskedastic `sigma_hat^2` in Hansen's `LR_n`, and
nothing else. The set is **not** cluster-robust, **not** a bootstrap interval, and
**not** robust to a misspecified jump or kink. Its critical value assumes this
file's own framework: independent tracts (`DEPENDENCE_ASSUMPTION`).

**Hansen's kernel option (`nonpar=2`) is NOT implemented, and no bandwidth of any
kind appears anywhere in `src/10_SQ2_threshold.py`.** The Silverman-style
`1.06 * sd(q) * n^(-0.2)` fallback that used to sit behind the quadratic is
deleted and replaced by nothing. The reason is measured rather than asserted: on
all three real samples Hansen's own two-stage second bandwidth collapses to
~1e-37, leaving one observation inside the window — an effectively degenerate
local estimator. That is a finding about these samples; it is **not** a claim
about the asymptotic rate of his bandwidth rule, whose pilot quantities are
themselves sample-size dependent. The HLS grid bootstrap is likewise not
implemented; no procedure was invented or combined.

**Failure is clean and local.** If the quadratic scale comes out invalid
(`g1 <= 0`, `g2 <= 0`, or non-finite), Stage 2b **alone** fails for that outcome:
`tau_ci_ok` goes False with a stated reason, and `tau_hat`, Stage 1, Stage 3,
Stage 4A, Stage 4B and the verdict are computed exactly as they otherwise would
be. `estimation_ok` stays True.

**The accepted set is kept as a SET, never a hull.** `accepted_robust` in
`threshold_h3_lr_profile_{outcome}.parquet` is one flag per candidate and is the
authoritative object. The summary row adds Hansen-style **outer bounds**
`tau_ci_low` / `tau_ci_high`, which are required to travel with
`tau_ci_n_components`, `tau_ci_disconnected` and `tau_ci_covers_full_support`.
When the set is disconnected the bounds are **not** an interval — values between
them were rejected. When every candidate is accepted, the criterion did not
localise the threshold, and the full-support flag says exactly that.

**An imposed threshold gets no interval.** In `10b_SQ2_robustness.py` the
`imposed_cer_tau` variant carries
`tau_ci_method = "not applicable - threshold imposed from CER"` and
`tau_ci_ok = False`. It was not estimated there, so it has no sampling
distribution of its own to invert, and reporting CER's interval beside CDI/DII's
imposed tau would attribute CER's uncertainty to a number handed to them.

**Stage 2b still reaches NO decision.** Approving the method changed what is
reported, not what decides. Stage 2b answers "how sharply is tau located?", which
is a different question from Stage 1's "is there a threshold?" and Stage 4A's
"does the slope steepen?". It enters neither Holm family, neither support flag,
nor `outcome_h3_verdict`. `tests/test_sq2_stage2_is_quarantined.py` enforces that
structurally and behaviourally, and
`tests/test_sq2_imposed_tau.py::TestStage2bIsTheSameProcedureInBothFiles` pins
that 10b calls the primary module's functions rather than owning a second copy.

**What this decision did NOT change.** Not the threshold grid, not the trim, not
the bootstrap draw counts, not the dependence assumption, not H2, not SQ3
methodology, and no H3 point estimate or p-value. Stage 2b is additive.

**Closed obligation.** `docs/10_test_coverage_migration.md` § 4.3 recorded "tau's
uncertainty is reported somewhere" as deliberately uncovered while D6 was open.
It is now covered — see requirements A–L in
`tests/test_threshold.py::TestStage2bHansenLrConfidenceSet` and
`tests/test_sq2_imposed_tau.py::TestStage2bIsTheSameProcedureInBothFiles`.

---

## D7 — the Hansen method lock: nonpar=2 primary, no bespoke clustering (2026-08-10)

### The decision

Primary SQ2/H3 inference follows **Hansen's published and distributed
heteroskedastic threshold methodology** for the tract-level bivariate model, as
closely as practicable. Census tracts are treated as **independent observations**
for primary threshold inference. The within-county residual dependence measured
in `docs/SQ2_RESIDUAL_DEPENDENCE_DIAGNOSTIC.md` is documented as a **limitation**
and does **not** trigger a bespoke cluster-robust extension of his tests.

### What is now locked

| Stage | Method |
|---|---|
| model | two-regime threshold regression with **regime-specific intercepts and FIAR slopes**; one equally-weighted observation per tract; no controls, no fixed effects, own τ per outcome |
| 1 existence | heteroskedastic sup-LM, `thr_het.R`; **per-observation N(0,1) multipliers**, never Rademacher, never county-blocked; plus-one MC p (a project convention, not Hansen's raw proportion); Holm over {CER, CDI, DII} |
| 2a location | argmin SSE over the full admissible observed-value grid; trim 0.15, min regime share 0.10; no cap |
| 2b uncertainty | **PRIMARY: Hansen `nonpar=2`**, Epanechnikov kernel with his plug-in bandwidth — the default his `thr_est.R` ships. **`nonpar=1` quadratic retained as a labelled sensitivity.** No fallback in either direction |
| 3/4 | White HC0; one-sided Δβ test; fitted-value discontinuity descriptive, unchanged in this pass |

`switching_intercept` / `common_intercept` no longer appear anywhere in the SQ2
sources. The thesis-facing description is "two-regime threshold regression with
regime-specific intercepts and FIAR slopes".

### The dependence posture, stated exactly

The reason for independent-observation inference is **not** that dependence is
absent. It is present and measured: residual Moran's I = **+0.187994** (CER),
**+0.062689** (CDI), **+0.020745** (DII), permutation p ≤ 0.001 for all three
under the county-block neighbourhood definition, on the full national sample.

The reason is that **Hansen's distributed procedures supply no county-cluster
version of the unidentified-threshold inference**, and constructing one would be
a bespoke extension rather than a published method. Accordingly:

* no county-clustered SE reaches Stage 3 or Stage 4;
* no county multiplier reaches Stage 1;
* no county block bootstrap reaches τ;
* the Moran statistic selects no estimator and is labelled
  **ASSUMPTION / LIMITATION DIAGNOSTIC — NOT AN ESTIMATOR-SELECTION TEST**;
* independence is **not** described as empirically established, Moran's I is
  **not** described as a test of independence, and the dependence issue is **not**
  described as solved.

**Limitation, for the Methods chapter:** *residual within-county dependence
remains detectable after fitting the threshold model. Primary threshold inference
nevertheless follows Hansen's independent-observation heteroskedastic framework;
the reported inferential uncertainty may therefore be understated if this
dependence is material.*

### The methodological precedent, stated without overstatement

Hansen's own growth application (`growth.R`, Hansen 2000 §5) is **cross-sectional**,
uses **heteroskedasticity-consistent** inference, uses the **Hansen (1996)
heteroskedastic LM** threshold-existence test, uses **bootstrap p-values** because
τ is unidentified under H0, estimates the nuisance scale with an **Epanechnikov
kernel and a plug-in bandwidth**, and introduces **no cluster-robust threshold
procedure**.

That is a **published precedent for the independent-observation heteroskedastic
implementation**. It is *not* evidence that clustering is unnecessary in the NFIP
application. The detected within-county dependence remains an additional
limitation of this application, which his data did not face and his method does
not address.

### FINDING — Hansen's distributed nonpar=2 degenerates on this data

Reported, **not repaired**. His second bandwidth line

    hband <- sige/(4*f*((m1[3]+(m1[2]+2*m1[3]*qhat)*df/f)^2))

carries no `n^(-1/5)` and no fifth root, so it is not dimensionless in q. On the
FIAR ratio scale (q ≈ 0.01) it collapses:

| outcome | plug-in bandwidth | observations inside the kernel |
|---|---|---|
| CER | 3.84 × 10⁻³⁷ | **1 of 25,505** |
| CDI | 2.68 × 10⁻³⁹ | **1 of 23,462** |
| DII | 1.73 × 10⁻³⁴ | **1 of 23,462** |

With one observation inside the bandwidth, `eta² = g2/g1` reduces algebraically
to that single observation's squared residual — no local averaging occurs at all.
A degeneracy **check** was added; the **formula was not touched**. No bandwidth
floor, no Silverman rule, no `dpill`, no cross-validation, no fifth root, and no
fallback to `nonpar=1`. Stage 2b's primary status is *failed, reason stated*, and
`nonpar=1` stays labelled a sensitivity.

Confirmed cause: the procedure is **not scale-equivariant**. Re-expressing q from
a ratio to percentage points moves the bandwidth by a factor of **≈ 7.1 × 10³**
away from equivariance, while the *pilot* bandwidth `2.344·sd(q)/n^0.2` rescales
exactly. The non-equivariance enters at the second bandwidth line and nowhere
else. This is why his growth application (q in hundreds) is unaffected and this
one is. Measured in `tests/test_sq2_nonpar2.py::TestScaleDiagnostic`.

**Open for the author:** whether to report Stage 2b as unavailable under the
distributed method, to report the `nonpar=1` set as primary under its own name,
or to adopt a q rescaling — a choice with consequences that has not been made here.

### Robustness battery

`with_controls` and `risk_controls_only` are **removed** (controls change the
estimand rather than checking robustness), together with the by-regime
collinearity diagnostic that existed only to defend them and the control-variant
τ-comparison block. Six variants remain: `primary`, `choi_fiar`, `trim_0.10`,
`trim_0.20`, `imposed_cer_tau`, `building_only`.

### STILL OPEN — not resolved by this pass

**The formal H3 integration of an adverse level shift and/or slope steepening
remains an AUTHOR DECISION.** Stage 3/4 are untouched here: the fitted-value
discontinuity still carries no inference, no OR rule exists, and the verdict
architecture is unchanged. No H3 verdict produced under this code is a final
thesis verdict until that decision is made.

---

## D8 — final SQ2 method lock before the final run (AUTHOR DECISION, 2026-08-10)

**Supersedes D7 on Stage 2b only.** D7 set the primary nuisance scale to Hansen's
distributed default `nonpar=2`; the diagnostic implementation it mandated then
established that that default degenerates here. Everything else in D7 — the
model, Stage 1, Stage 2a, HC0, the dependence posture, the robustness cleanup —
stands unchanged.

### 1. Stage 2b: `nonpar=1` is PRIMARY

> Hansen's distributed `nonpar=2` kernel estimator was reproduced literally but
> yielded a numerically degenerate plug-in bandwidth in all three thesis
> outcomes, leaving effectively one observation with positive kernel weight. The
> `nonpar=1` quadratic-regression option, which is also explicitly provided in
> Hansen's distributed code, is therefore used for the primary nuisance-scale
> estimate and LR confidence set rather than modifying the kernel bandwidth rule.

| | bandwidth | obs with positive kernel weight |
|---|---|---|
| CER | 3.84 × 10⁻³⁷ | 1 of 25,505 |
| CDI | 2.68 × 10⁻³⁹ | 1 of 23,462 |
| DII | 1.73 × 10⁻³⁴ | 1 of 23,462 |

`nonpar=2` remains implemented, literal and unchanged, and is reported as a
diagnostic/reproduction. **This is not a claim that `nonpar=2` is generally
invalid** — it is a finding about this data at this q scale. Nothing was
repaired: no bandwidth floor, no rescaling of q, no fifth root, no fallback.

### 2. H3 architecture — component-wise, no composite rule

| component | status |
|---|---|
| **A. existence** | Hansen heteroskedastic sup-LM. INFERENTIAL, Holm over {CER, CDI, DII} |
| **B. slope** | Δβ = β_above − β_below, one-sided `H0: Δβ ≤ 0`. INFERENTIAL, unchanged implementation |
| **C. level** | J = Ŷ(τ̂⁺) − Ŷ(τ̂⁻): magnitude, sign, outcome units. **DESCRIPTIVE.** No p-value, no SE-based significance claim, no continuity test, no jump test |
| **D. composite** | **NONE.** No "slope OR level" rule, no omnibus p-value, no combined significance rule |

The threshold pattern is *described* by four labels
(`describe_threshold_pattern`), which carry no p-value and reach no verdict:

1. positive level shift + supported slope increase → *adverse level shift accompanied by post-threshold steepening*
2. little/no level shift + supported slope increase → *adverse intensification primarily through slope steepening*
3. positive level shift + no supported slope increase → *fitted relationship changes mainly through an immediate level shift; no formal evidence that the post-threshold gradient steepens*
4. neither → *threshold existence may be detected, but the estimated regime pattern does not show the adverse form anticipated by H3*

`assign_h3_verdict` still reads exactly two inferential inputs (existence, slope)
and cannot see the level shift — asserted by test.

### 3. The LR confidence SET is reported as a set

Per outcome the artefact carries τ̂, candidate count, accepted count, connected
component count, disconnected flag, full-support flag and the exact component
boundaries, plus a fixed-wording `tau_ci_readout`. A disconnected set is called a
**"95% Hansen LR confidence set"**, never a confidence interval, and
`[min, max]` is labelled a convenience envelope whose interior values were
rejected. Where the set spans the whole admissible support the readout says so
and adds that *the threshold location is therefore not localised by this
confidence-set procedure* — a result, not a software failure.

Measured under `nonpar=1` on the full national sample:

| | τ̂ | accepted / candidates | components | readout |
|---|---|---|---|---|
| CER | 0.01002974 | 8,091 / 17,794 | **14, disconnected** | envelope [0.009183, 0.016598] |
| CDI | 0.01008380 | 1,159 / 16,367 | **39, disconnected** | envelope [0.009827, 0.016672] |
| DII | 0.00826592 | 16,367 / 16,367 | 1, **full support** | not localised |

### 4. Dependence posture — unchanged

Observation-level, heteroskedasticity-robust, no county-cluster extension.
Residual within-county dependence remains an explicit limitation diagnostic
(D7 §"dependence posture"). Not revisited here.

### 5. Not yet run

`--mode final` has NOT been run and no canonical H3 artefact has been
overwritten. The code is ready for it on author approval.

---

## D9 — semantic safeguard on the fitted level shift (AUTHOR DECISION, 2026-08-10)

Refines D8 §2 wording only. **No estimator, test, p-value, confidence set,
threshold estimate or bootstrap procedure was changed.**

The fitted level shift `J = Ŷ(τ̂⁺) − Ŷ(τ̂⁻)` is descriptive **because no formal
continuity/jump test is conducted for it**. It must therefore never contribute to
an inferential H3 support or rejection, and no output may let it appear to.

* Formal H3 inference rests on **two** things only: the Hansen heteroskedastic
  sup-LM existence result and the pre-specified one-sided slope-change test.
  `assign_h3_verdict` takes exactly those (plus estimation/identification status)
  and cannot see `J` — already true before this pass, now asserted exhaustively.
* Every `H3_PATTERN_*` string opens with `H3_PATTERN_PREFIX` =
  **"DESCRIPTIVE (not an H3 verdict): "**, and every pattern that mentions a
  level shift carries `LEVEL_SHIFT_DESCRIPTIVE_CLAUSE`.
* New `describe_level_shift()` produces the thesis-facing sentence with the
  magnitude in percentage points and the caveat in the same breath. For CER:

  > No formal evidence of post-threshold slope steepening is detected. The fitted
  > model nevertheless displays a positive level shift of approximately 3.33
  > percentage points at the estimated threshold; this level shift is descriptive
  > because no separate formal continuity test is conducted.

* `h3_threshold_pattern` → **`fitted_pattern_descriptive`**: an `h3_` prefix on a
  column that reads `J` implies `J` is part of the H3 decision.
* New `level_shift_inferential_status` in every row: *"DESCRIPTIVE ONLY — no
  formal continuity/jump test is conducted; the fitted level shift carries no
  p-value, no standard error, no confidence interval and no Holm family, and it
  reaches no H3 verdict."*

---

## D-A — no multiplicity correction anywhere in SQ2 (AUTHOR DECISION, 2026-08-20)

**Implemented in commit 1a.** Stage 1 (existence), Stage 4A (one-sided slope
change) and H2 (year change) are each concluded on their **own raw p at
`H3_ALPHA`**. Three margins, three questions, three conclusions.

*Why.* Holm controls the family-wise error rate of a family — the probability of
at least one false rejection among tests a single claim is read across. SQ2 makes
no such claim: it never asserts "H3 holds if **any** outcome rejects", and no
reported result is a union over CER/CDI/DII. A correction would defend against a
union claim that is not made, at the cost of the per-margin error rate that *is*
the reported quantity.

*What changed in the code.*

* `10_SQ2_threshold.py`: the two Holm family blocks in `run_h3_analysis()`
  replaced by per-outcome raw-p comparisons; columns `existence_p_holm`,
  `existence_family_size`, `slope_p_one_sided_holm`, `slope_family_size` removed
  from `threshold_h3_summary.csv` (not kept as NaN — a column named for a
  correction that is not applied invites a reader to go looking for the number);
  new constant `MULTIPLICITY_CORRECTION` carried into every artefact.
* `10b_SQ2_robustness.py`: `_finalize_variant()` decides both flags on raw p;
  imposed-tau rows inherit CER's **raw** existence p
  (`inherited_existence_p_raw`); `assign_h2_verdict(p_two_raw, …)`; the H2
  resolution floor is now `2/(1+B)` with no `len(family)` multiplier — three
  times smaller, so a draw count that used to be uninformative may no longer be.
* `holm_correction()` is **retained, unit-tested and deliberately uncalled**. It
  is a correct general utility; deleting a tested function to make a decision
  look irreversible would destroy work without making the decision firmer.

*The one verdict this changes.* **CER: `H3 not supported - no threshold evidence`
→ `H3 not supported - no evidence of slope steepening`.** CER's existence p is
`0.041979` raw and was `0.083958` under Holm, so its threshold-existence flag
moves `False → True`; its slope p (`0.298892`) still fails, so H3 remains not
supported for CER, on a different ground. CDI and DII verdicts are unchanged.
**No estimate moves**: τ̂, both regime lines, every standard error and every raw
p are bit-identical to the frozen run, and commit 1a leaves the threshold grid
untouched (the grid change is commit 1b).

---

## Working location and handling rules (AUTHOR DECISION, 2026-08-20)

Claude works **in the main tree**, not in a worktree: `C:/wt_eta` carries no
`data/processed`, no `data/raw` and no `config.py`, so no data-dependent stage can
run there. Three standing rules apply:

1. **`git add` by explicit path only**, and only for files named in the brief.
   Never `git add -A`, `-u`, or a directory.
2. **Never touch** `tests/test_sq1_appendix.py`, `docs/11_*`,
   `output/tables/sq3/`, `output/tables/sq4/`, `scripts/*audit*`, or the stashes.
3. **No `git stash`, `checkout`, `reset`, or `merge`.**

Interpreter for every run: `conda run -n python_course python …` (3.12.13). The
bare absolute path to that interpreter is **not** sufficient — imports succeed but
the first BLAS call exits 127 without a traceback, because the env's DLL
directories are not on `PATH`.

---

## D-B — admissibility is a regime-size floor; the quantile trim is retired (AUTHOR DECISION, 2026-08-20)

**Implemented in commit 1b.** `TRIM_FRACTION` is deleted. `MIN_REGIME_FRAC` goes
**0.10 → 0.05** and becomes the *only* admissibility rule on the threshold grid.

*Why.* A trim asks "is this candidate far enough from the ends of the q
distribution?"; a floor asks "does each regime have enough observations to
estimate a line?". Only the second is a statement about whether the model is
estimable. Under the retired 15 % trim the primary grid ended at q = 0.0167 and
the **global minimum of SSE(γ) lay outside it for all three outcomes**, so τ̂ was
the argmin of a *truncated* objective and every stage conditioning on τ̂
inherited that truncation (measured by `src/sq2_trim_diagnostic.py`,
`output/tables/diagnostics/sq2_trim_local_minima.csv`). The floor is still a real
restriction: at 0.05 it excludes CER's global minimum at γ = 0.033509, which
leaves 329 of 25,505 tracts (1.29 %) above.

*The grid split.* `build_threshold_grid(q, max_points, min_regime_frac)` is the
pipeline rule and takes **no trim argument**, so no stage can drift back onto the
retired rule by defaulting a parameter.
`build_threshold_grid_hansen_trim(q, trim_fraction, max_points, min_regime_frac)`
keeps Hansen's published rule for the three places that legitimately need it: the
Hansen replication (`sq2_validate_hansen.py`, which reproduces his *published*
numbers), the trim ladder (`sq2_trim_diagnostic.py`, whose subject is the trim),
and 10b's `trim_0.15_legacy` row. Reaching the legacy rule requires naming it.

*10b variants.* `trim_0.10` / `trim_0.20` are retired with the rule they varied;
`regime_floor_0.025`, `regime_floor_0.10` and `trim_0.15_legacy` replace them.

*What moved.* The grid, and only the grid — declared as the single numeric change
of 1b. τ̂: CER 0.010030 → **0.010030** (unchanged), CDI 0.010084 → **0.018955**,
DII 0.008266 → **0.018654**. **All three verdicts are unchanged.**

*Two bit-identity anchors, both holding.* (1) 10b's `trim_0.15_legacy` row
reproduces the pre-D-B primary on 18 fields × 3 outcomes at abs diff 0.
(2) `sq2_trim_diagnostic.py`'s two committed CSVs reproduce byte-for-byte — which
required repointing its reference from `threshold_h3_summary.csv` to the
`trim_0.15_legacy` row, because the production summary is no longer the trim-0.15
run and reading it would have put the new τ̂ into a column called
`tau_hat_trim_0.15`.

---

## Running with `--allow-dirty` during the 1a/1b/1c work (AUTHOR DECISION, 2026-08-20)

`core_io.require_clean_working_tree` refuses to run while the author's untracked
`docs/11_*` files and modified `tests/test_sq1_appendix.py` are present, and those
are out of bounds. `--allow-dirty` is therefore permitted **for the duration of
this brief**, under one condition:

> Before every run, assert that the stage sources are unmodified relative to
> `HEAD`:
>
> ```
> git diff --quiet -- src/10_SQ2_threshold.py src/10b_SQ2_robustness.py \
>                     src/sq2_core.py src/core_*.py
> ```

so that a canonical artefact is never produced from uncommitted stage code, and
the manifest keeps recording the dirty-file list. The guard applies to the
**canonical** run that produces committed artefacts; a development run made to
obtain numbers for a report is labelled as such and its outputs are regenerated
from the committed tree before they are trusted.

---

## D-C / D-D / D-E / D-F — Stage 4 as an intersection-union test, a labelled jump test, censoring controls, and a second threshold variable (AUTHOR DECISIONS, 2026-08-20)

| | |
|---|---|
| Decisions fixed | **2026-08-20**, before any estimate under the new rule existed |
| First results observed | **2026-08-20, later the same day** (commit 2's canonical run) |

The four were fixed **together and in advance**, in the same sitting that fixed D-A
and D-B, and none of them was chosen after seeing what it would produce. That
matters most for D-C, which changes a conclusion: the rule was written down while
CDI still read `H3 supported`, and the transition below is what the pre-fixed rule
turned out to imply.

---

### D-C — Stage 4A becomes an intersection-union test

**Decision.** H3 is *"deterioration strengthens above tau"*, which is a
**conjunction**, and is tested as one:

```
H0: beta_above <= 0  OR  delta_beta <= 0
H1: beta_above  > 0  AND delta_beta  > 0
```

two one-sided HC0 tests, **each at alpha, with no adjustment**. An IUT rejects the
composite null only when both components reject, and its size is then at most
alpha without a correction — the conjunction is what makes rejection harder, not a
multiplicity that has to be paid for. **This is a different fact from D-A** (no
Holm across CER/CDI/DII); the two are unrelated and both hold.

*Why the old rule was not enough.* delta_beta > 0 alone is satisfied by a slope
that steepens from strongly adverse-negative to less negative — deterioration
*weakening* more slowly. That is CER's fitted shape, and it was CDI's too. The
four-verdict vocabulary could not say so, so a **fifth verdict** was added:

> `H3 not supported - slope increases above tau but deterioration does not rise
> with FIAR (beta_above <= 0)`

**THE CONSEQUENCE, OBSERVED AFTER THE RULE WAS FIXED.**

| cell | beta_above | beta_above p | delta_beta | delta_beta p | verdict |
|---|---|---|---|---|---|
| CDI / FIAR / bivariate | +0.0968 | **0.199** | +0.816 | 4.0e-10 | -> **C1** (slope up, not adverse) |
| CDI / FIAR / censoring (primary) | -0.0183 | 0.594 | **-1.240** | 1.000 | -> **C2** (no slope steepening) |

CDI moved from **`H3 supported`** (at `b52e8de`) to **C1 on the bivariate cell and
C2 on its thesis-primary controlled cell**. Its support had rested on
delta_beta > 0 alone; the second component never rejected, and under the censoring
control the steepening reverses outright.

**No cell of the twelve reaches verdict A.** CER and DII were already
not-supported and remain so.

---

### D-D — a level-jump test, labelled and quarantined

**Decision.** Report J(tau) = f_above(tau) - f_below(tau) with a one-sided
delta-method test (H1: J > 0) on the HC0 covariance, using
`g = (-1, +1, -tau, +tau)` over (alpha1, alpha2, beta1, beta2). Columns carry a
`_jumpspec` suffix and a constant note:

> delta-method test conditional on the jump specification (Hansen 2000,
> Lemma A.12; tau treated as known); **not a test for the presence of a
> discontinuity**; under a kink the estimate is uninformative (Hidalgo, Lee & Seo
> 2019, Prop. 1, Remark 1).

**It never reaches a verdict.** `assign_h3_verdict` does not take it, and
`tests/test_sq2_iut.py` drives the jump p across [0, 1] on every real row and
asserts every verdict is unchanged. **Bivariate rows only**: with controls in the
design the fitted value at tau depends on where the controls are evaluated, and
this stage fixes no such convention, so controlled rows carry NaN and a note
saying why.

This narrows D9 rather than reversing it. D9's rule was "no inference on the
level shift, full stop"; D-D's is "a test exists, is named for what it is
conditional on, carries its caveat, and decides nothing".

---

### D-E — censoring controls, fully switching

**Decision.** Each outcome is controlled for the bound **its own measure runs
into**, and for nothing else:

| outcome | primary specification | censoring controls |
|---|---|---|
| CER | **bivariate** | — (cap share used as the comparison cell) |
| CDI | **censoring_controls** | `share_at_building_cap_2023` |
| DII | **censoring_controls** | `share_at_min_deductible_2023`, `share_at_max_deductible_2023` |

Both specifications are estimated for every outcome and reported side by side;
`primary_specification` and `is_thesis_primary_cell` record which is which.
`CONTROL_COLS` (homeownership, poverty, SFHA, pre-FIRM) **stays out** of the
estimation, unchanged by this decision.

The shares are built inside `assemble_outcomes()` from the policy-level source
under the **same in-force predicate and the same Connecticut harmonisation** as
the outcome aggregates. **The deductible floor is the empirical mode ($1,250),
NOT a statutory minimum** — the NFIP Flood Insurance Manual is not in this
repository, so the statutory minimum is not quoted and not reconstructed;
`share_below_mode_2023` is carried so the fact that policies sit below the mode
stays visible. $10,000 is the highest deductible that *occurs*, not a statutory
maximum.

*Observed:* the controls matter. DII/FIAR's existence p moves **0.116 -> 0.0005**
once the floor and ceiling shares are in the design — the deductible composition
was masking the threshold entirely.

---

### D-F — poverty_rate as a second threshold candidate

**Decision.** Run the identical pipeline for `poverty_rate` (ACS B17001) beside
FIAR — same model, same grid rule, same alpha, same five stages — so the comparison
is of the **variable** and of nothing else. Hansen (2000) Section 5's rule (smaller
existence p is the better-supported split) is reported **descriptively**; FIAR
remains the preregistered threshold variable and nothing downstream reads the
comparison.

The summary therefore carries **12 rows** = 2 candidates x 3 outcomes x 2
specifications.

*Sampling.* `poverty_rate` is missing for **644** of 25,505 panel tracts, all ACS
join misses, none suppressed. The **candidate-comparison table uses the common
sample** (tracts complete on both); the **primary rows keep each candidate's own
full sample** and report their own n. The two tables answer different questions
and neither corrects the other.

*Observed:* the two variables split the country **differently** even where both
find a threshold — Jaccard overlap of the upper regimes is 0.39 (CER), 0.25 (CDI),
0.12 (DII). Four of the six poverty cells have a confidence set covering the
**full admissible support**, i.e. the poverty candidate does not localise a
threshold at all.

---

### What else the run showed, recorded because it is not obvious from the verdicts

* **No cell sits at a grid boundary** (`threshold_at_grid_boundary` false for all
  12), and **no weak-identification flag fires** in the primary stage. The 5 %
  regime floor of D-B is doing its job.
* **Three FIAR cells have no confidence set at all** — Stage 2b fails with an
  invalid quadratic nuisance scale: CDI/censoring (g1 <= 0), DII/bivariate and
  DII/censoring (g2 <= 0). Reported failures, not silent ones; they change no
  verdict, because Stage 2b decides nothing.
* **CER's existence p moved in 1b, not here.** It is 0.041979 at `262262d` (1a)
  and **0.016992** at `b52e8de` (1b) and is unchanged since. tau_hat did not move
  (0.010030 throughout): the sup-LM takes its supremum over the **grid**, which
  D-B widened, so the statistic changed while the argmin did not.
* **The regime-fit figures depict the BIVARIATE cell**, not the thesis primary.
  In a controlled fit the panel's fitted values also carry the control
  contribution, so the drawn line `alpha_r + beta_r*q` would no longer pass
  through the plotted points. `wrote_intermediates` records which cell owns the
  figure inputs. Open: whether the thesis wants a controlled regime-fit figure
  drawn at control means.
* **Open, carried to the next brief:** a per-coefficient regime table for the
  controlled cells (delta_below vs delta_above per control, with an HC0 test of
  the difference). The fully switching sup-LM also rejects when only a *control*
  coefficient changes across regimes, so existence support in a controlled cell
  is not by itself evidence about the FIAR relationship.
* **HLS Part B, 2026-08-21 (author decisions).** Three points fixed while building the mandatory-point source of the dated A.6 paragraph. (1) Rule (ii) STAYS AS WRITTEN and `mandatory_points_merged` is retained as a documented guard: because the source already collapses strict local minima to one per reference-grid cell, (ii) meets at most one unprotected point per cell and is therefore always 0 on the twelve real cells. It is exercised on synthetic input, not on the artefact. (2) NINE `local_min` rows per cell, not ten: the global SSE argmin IS `gamma_hat` and is also a strict local minimum, so it enters the ten survivors and is then recorded once, as kind `gamma_hat` (A.6). (3) `sq2_trim_diagnostic.local_minimum_indices` is SUPERSEDED FOR GRID PURPOSES ONLY - it merges tie-runs and judges an endpoint against its single neighbour, so an endpoint is a minimum under it, where A.6 requires "lower than at BOTH neighbouring grid points". The trim diagnostic keeps it unchanged; a pinning test asserts the two definitions disagree on endpoints so they cannot silently converge.

* **HLS Part D, 2026-08-21 (author decisions, on the E1-E6 diagnostics).** Five decisions taken before any gated cell was run. (1) STEP 2 generator: V1 - $\hat\alpha$ re-estimated at the null $\gamma_j$, residuals from the STEP 1 fit at $\hat\gamma$. This DEVIATES from what HLS print; under their literal STEP 2 the bootstrap DGP carries the jump fitted at $\hat\gamma$ imposed at $\gamma_j$, $\hat\gamma^*$ pins on $\gamma_j$ in 14-55 % of draws and coverage runs 0.30 below published. (2) Bandwidth: the leave-one-out CV DEVIATION is withdrawn and replaced by $a = 2.344 s_q n^{-1/5}$ ($c = 1$), chosen a priori; when $q_t$ is a regressor the CV response $r_{2t}$ is an exact function of $q_t$, so CV drives $a$ to the grid floor and $n a^3$ to ~0.13, failing K4 in practice. `cv_bandwidth` is retained but superseded and uncalled. (3) Gate: limb (i) global $|d| \le 0.04$; limb (ii) per design, mean signed within $\pm 0.01$; the $\pm 0.02$ band demoted to a per-cell flag, because the difference of two $R = 1{,}000$ estimates has s.e. $\approx 0.018$. Pooling across designs was rejected: opposite-signed biases cancelled to a spurious pass. (4) Estimated design per setting: B and C $(1, q_t)$, A $(1, x_t)$ with $q_t$ NOT a regressor (Hansen 2000 §4.2). A's marginal $R = 300$ result is deliberately not pre-resolved; the gated $R = 1{,}000$ run decides. (5) The production structure - threshold variable as regressor plus a further regressor, $(1, x, q)$ all switching - is added to A.7 as an UNGATED supplement at $n = 2{,}000$/5,000/23,000 and carried into the Methods chapter as a limitation, because it covers below nominal at $n = 250$-500 (mean $-0.034$). (6) One implementation: the V1 generator and the bandwidth rule live in `src/sq2_hls.py` and are imported by both the MC module and Part C.
* **HLS Part D validation outcome, 2026-08-22 (author decision 1).** Setting A stands unchanged at c = 1, V1, N(0,1). Its gate failure is recorded as a DOCUMENTED CONSERVATIVE EXCEPTION, not repaired: one-signed over-coverage, mean +0.018 and max 0.044 over 24 gated comparisons, confined to n = 250 (mean +0.0270; n = 500 is +0.0095 and inside limb (ii)); all three breaches of 0.04 are at phi = 1/4. B and C pass both limbs; 57 of 60 gated comparisons are within 0.04. The bandwidth (E8) and the STEP 2 variant and multiplier law (E9) were tested and cleared as drivers - no common c passes all three designs, and V0/V1 miss in opposite directions by -0.017 and +0.017. The D-run artefact is the validation record; no re-run.
* **HLS bootstrap grid at production scale, 2026-08-22 (author decision 2).** The bootstrap grid must include gamma_hat, and the A.6 production grid is adopted for all production cells and the large-n designs; the HLS 10-point equidistant convention is kept only as the A.7 comparison row. Cause (E7, setting C, n ~ 23,000, R = 200, three grids on the same replications): on the 10-point grid the median 95 % set is 0.0347 wide against a grid spacing of 0.2847 - the whole set fits inside an eighth of one interval - and coverage is 0.620/0.765/0.920. Adding gamma_hat alone lifts zeta = 0.90 by +0.215; the production grid reaches 0.840/0.915/0.975 at a width/spacing ratio of 0.91. The residual -0.060/-0.035/-0.015 goes to A.10 as a limitation.
* **E-series promoted to thesis evidence, 2026-08-22 (author decision 3).** E7 (grid resolution), E8 (bandwidth constant) and E9 (STEP 2 variant and multiplier law) move out of the scratchpad into one diagnostics module under src/, with no pipeline stage number, their CSV artefacts and core_io.stage_manifest manifests, committed with Part D. They are the evidence the A.3, A.5 and A.7 paragraphs cite, so they must be reproducible rather than session-local.
* **HLS Part D closed, 2026-08-22.** The gated Monte Carlo validation is on disk as `output/tables/diagnostics/sq2_hls_mc/sq2_hls_mc_coverage.csv` (102 rows: 90 gated, 12 ungated) with its `core_io.stage_manifest` manifest, and is the validation record cited by A.7 - it is not re-run. B and C pass both gate limbs; A is the documented conservative exception (limb (i) by 0.004, limb (ii) by 0.008, one-signed, confined to n = 250). The E-series moved out of the scratchpad into `src/sq2_hls_diagnostics.py` (author decision 3): no stage number, nothing imports it, and DEFAULT INVOCATION VALIDATES RATHER THAN COMPUTES - it recomputes each committed CSV's sha256 and compares it with the hash its own manifest records, because re-deriving E7/E8/E9 costs about seven hours and must not sit in the suite. `--run e7|e8|e9|all` re-materialises from the recorded seeds; every manifest carries the seeds and the full configuration so the author can re-materialise on Euler before submission. The committed E-series CSVs are transcriptions of the 2026-08-22 runs, recorded as such in each manifest's `values_source`.
* **Destructive git operations, 2026-08-23 (rule reaffirmed).** The agent restored `output/tables/sq2/threshold_h3_manifest.json` to HEAD via `git checkout` to pass the stage guard for the declared re-run, after securing byte references of the untracked set/grid tables; reported post hoc. The rule stands as written and now explicitly includes artefacts that "would be regenerated anyway": destructive git operations (checkout, stash, reset, merge) only after author approval. The failure mode is that a crashed re-run leaves the discarded file only partially reconstructable.
* **Destructive git operations, 2026-08-23 (second instance, approved in advance).** `git checkout -- output/tables/sq2/sq2_robustness_manifest.json`, requested by the agent and approved by the author BEFORE execution, for a stated purpose: the first 10b run left the manifest modified, which dirtied the tree against the amended 10b's own re-run; restoring the committed 3-output manifest let the amended stage run clean and regenerate it with 4 outputs. The alternatives were committing a manifest that omits an artefact it produced, or `--allow-dirty`, which would write a dirty-tree provenance block into the very manifest being fixed. Contrast the first instance the same day, which was performed and reported post hoc; the rule is approval FIRST, artefacts included.

* **Slopes over the accepted set, 2026-08-24 (author decisions D1-D7, brief 2).** Seven decisions taken on the Phase-0 report, before any code. (1) The accepted set is the acceptance on the FULL Stage-2 grid (158,357 gamma over the twelve cells), rebuilt by the 13_figures Part E route and pinned exactly (==) against `threshold_h3_hls_set.csv`'s hull, measure and component count; `threshold_h3_hls_grid.csv` is a 49-point REPORTING VIEW of the bootstrap grid and reproduces none of the three. Every CSV read uses `float_precision="round_trip"`, with a test that reproduces the default-parser failure. (2) The estimation sample is rebuilt through 10's builders for all twelve cells (the 10d route), because the per-cell panel parquets do not carry the censoring controls; each cell is STOP-asserted against its committed panel on fips11, outcome_value and q, and the refit at tau_hat reproduces `threshold_h3_summary.csv` on nine slope columns to < 1e-10 with n_below/n_above exact. (3) Scope B keeps the production 5 % regime floor, of the SUB-sample; a cell is testable iff n_upper >= 2,000 and the floor leaves >= 300 tracts per sub-regime. (4) The tracked-only baseline digest becomes `core_io.tracked_digest`, recipe in its docstring and re-executed by a test. (5) `component_id` is derived via `sq2_hls.mask_components`, gamma-ordered and 1-based, cross-checked so every accepted row of the grid view falls inside a component. (6) Code home is `src/sq2_slopes.py` plus the thin runner `src/10e_SQ2_slopes.py`, modelled on 10d; stage 10 is untouched. (7) Neither scope enters a verdict: Scope A's two shares are DESCRIPTIVE SENSITIVITY over the accepted set, Scope B is a LABELLED EXTENSION on the footing of the Stage-4B level-jump test, and no artefact carries a verdict column.

* **`threshold_h3_slopes_over_set.parquet` is tracked, 2026-08-24 (author decision 1).** The 17 MB per-gamma sweep is force-added (`git add -f`, explicit path) against `.gitignore`'s blanket `*.parquet` rule. The D-RULE excludes parquet as "derived data - bulk, binary, and rebuildable from the stage that wrote it"; the exception is granted because the file is DEMONSTRABLY byte-reproducible, so it is not a binary whose content depends on when it was written. Two independent runs of `10e_SQ2_slopes.py` (2026-08-24, 362.4 s and 433.6 s) produced sha256 `f1f5c52a7484bbd2d18bebc8f70b031b0f6f0dcbdcaf4755fd94689e17b11e08` both times, and the two companion CSVs were byte-identical as well; only `executed_utc`, `runtime_seconds` and the starting commit/digest moved in the manifest. Scope A draws no randomness (asserted by `tests/test_sq2_slopes.py::test_scope_a_draws_no_randomness`), which is why that holds. The precedent is the three already-forced parquets under `output/tables/diagnostics/sq2_cap/` and `.../sq2_dii/`. The alternative - declaring the artefact in the manifest and leaving it untracked, as `threshold_h3_manifest.json` does for its twenty-four processed parquets - was rejected here because this file is the evidence behind a reported envelope rather than an intermediate.
* **`core_io.tracked_digest` is THE tracked-only definition, 2026-08-24 (author decision 2).** The digest of the tracked artefact set is whatever that function returns; its recipe is in its docstring and is re-executed by `tests/test_sq2_slopes.py::test_tracked_digest_reproduces_its_documented_recipe`. The historical hashes `b6944434`, `26999d90` and `337f5bb0` were IN-SESSION LABELS, not reproducible constants: no recipe for them is recorded anywhere in the repository and none of four plausible reconstructions reproduced `337f5bb0`. They are not to be quoted as baselines again. Baselines under the new definition, over `output/tables`: `d10420fa` on 447 files at anchor `714112f`, `8b06796a` on 450 after `c8a11f0`, and the value restated in the commit that force-adds the sweep parquet.
* **Reporting rule, 2026-08-24 (author decision 3).** Every report opens with the interpreter and package versions of the RUNNING process, and exploration happens only in the `python_course` conda environment. Cause: part of the brief-2 Phase-0 exploration ran on the system interpreter (Python 3.14.6, different numpy/pandas), which reported 102 suite failures against a true baseline of 52. THE 102 FIGURE IS VOID. The committed numbers were unaffected - they were produced and verified under Python 3.12.13 / numpy 2.5.0 / pandas 3.0.3 - but a wrong-environment count was reported as if it were a suite state.

* **Hansen (2000) Section 5 validation artefact, 2026-08-24 (author decisions 1-3).** Three decisions taken on the Phase-0 report. (1) A PARAMETRISED EMITTER, not a second script: `sq2_validate_hansen.build_validation_table()` reshapes the SAME estimation into target / ours / diff / verdict form and a thin runner writes `output/tables/diagnostics/hansen_validation/hansen_validation.csv` with a `core_io.stage_manifest`; `main()`’s legacy path and schema are untouched, and the two emitters are selected by `--emit legacy|validation` alone. Neither directory is a prefix of the other, so neither emitter can overwrite the other’s file (pinned by test). (2) The stale legacy artefact is PARKED, not renewed today. (3) PROVENANCE IS PER ROW: exactly one target is verifiable inside this repository — gamma_hat = 863, which `hansen/growth.R` prints in its own banner — and the other four (18/78, [594, 1794], 40 countries inside, existence p = 0.088) are marked “author-confirmed 2026-07-29, to be page-verified against Hansen (2000) Section 5 by the author before thesis citation”. Tolerances were fixed BEFORE the emitter first ran: exact for gamma_hat, the regime split, the LR endpoints and the countries inside; +-0.02 for the split-1 existence p. The split-2 existence band was NOT author-fixed and its rows say so. Which eta-variant counts as the declared divergence is READ OFF THE RUN, never hard-coded: the miss is labelled “divergence (declared)” only when the other variant reproduces the target exactly, so a failure in BOTH variants would still surface as a FINDING.

* **`holm_correction()` retention reconfirmed, 2026-08-24 (author decision).** Retention of `holm_correction` reconfirmed against a cleanup proposal; no new argument existed. The 2026-08-20 rationale governs: it is a correct, tested general utility, and deleting it would discard work without making D-A any firmer. No code, test or cross-reference change was made — the cleanup item that proposed removing it was stale.

* **`tau_ci_*` removal rejected, 2026-08-24 (author decision).** The `tau_ci_*` columns REMAIN as the Hansen comparison layer. Removal was costed and rejected: it cascades across three ledger-guarded artefacts (`threshold_h3_summary.csv` — 17 columns, `threshold_h3_robustness.csv`, and the twelve `threshold_h3_lr_profile_*.parquet` — 4 columns), forces a baseline re-capture and a figure-input-contract re-run, and yields no numerical gain. Partial removal would make the artefact MORE misleading, because `tau_ci_readout` and `tau_ci_is_set_not_interval` are precisely what stop a reader treating the outer bounds as an interval. The 2026-08-22 supersession by the HLS set stays documented in the artefact header and in the script-10 banner. `sq2_slopes.py` / `10e` read none of these columns.

## D-G — Provenance re-pull and the 2024→2025 replication window (2026-08-25)

Decided by the author, 2026-08-25, before any 2025 estimate exists.

1. Re-pull. The local NFIP extract is right-censored at approx. 2025-09 and carries no
   recorded pull date (docs/sq2_snapshot_2025_feasibility.md, C1, Open). A fresh
   OpenFEMA v2 FimaNfipPolicies extract will be pulled before the v2 deprecation date
   2026-10-15, with stage-00 provenance recorded: pull timestamp UTC, publisher
   lastDataSetRefresh, sha256, endpoint and filter (docs/sq2_parked_items.md:27-28).
2. Re-freeze. The new extract replaces the old one for EVERY analysis year. Late-arriving
   cancellations (1.65 % of 2024 cancellations, feasibility C3) will move the 2023 and
   2024 snapshots slightly; all frozen SQ1/SQ2/SQ3 artefacts are re-materialised from
   the new extract in one full run and re-frozen. Two extracts in one design are not
   permitted.
3. 2025 window. A second, separately configured pass with YEARS = [2024, 2025] replicates
   H2 (mean changes) and H3 (threshold test) on the 2024→2025 change outcomes, with
   q = FIAR_median 2024 (ACS 2020–2024) and controls at the 2024 baseline. No 2025 FIAR
   level is produced: no ACS 5-year vintage ending in 2025 exists before Dec 2026.
   The [2023, 2024] pass remains primary; the [2024, 2025] pass is a labelled
   replication in a parallel output tree (audit option A,
   output/tables/diagnostics/equity_2022_extension_audit/2022_extension_audit_report.md, §D).
   A production three-year configuration remains forbidden until the 60 min/max(YEARS)
   sites are refactored (same report, §D).
4. Verdict rule. The 2024→2025 pass issues its own per-indicator H3 verdicts under
   Variant A; it is never pooled with, and never tested against, the 2023→2024 pass.
   A formal test of equality across windows is NOT performed (shared 2024 snapshot,
   overlapping tracts; audit §F, Unresolved).

2026-08-25, after the re-pull (docs/REPORT_repull.md §5.4): the chapter cites the
stock effect of late-arriving cancellations, not a share — the pre-re-pull extract
overstated the 2024-12-31 in-force stock by 999 policies (0.034 %, 38 tracts;
1,164 cancellations unknown to it) and the 2023-12-31 stock by 259 (0.009 %, 34
tracts; 172). The 1.65 % in D-G item 2 is the feasibility check's share of all 2024
cancellations and is not used in the thesis text. Record ids are regenerated between
OpenFEMA releases (0 of 71,194,889 overlap); no design element may assume record
identity across extracts.

## X-019 — HLS set writer undercounts grid coincidences (2026-09-15)

In (poverty, CER, bivariate) the Stage-2 grid is the UNION of 38 reference
points and 11 mandatory points with one coincidence (gamma = 0.138312 is both
a reference point and local_min rank 6), so G = 48. The set writer reports
mandatory_points_merged = 0, which is wrong under the union construction; the
correct identity is G = n_reference + n_survivors - n_coincident. Confidence
set unaffected (evaluated once, full support, 1 component; all other 11 cells
have zero coincidence). Writer fix deferred to the cleanup tranche — changing
artefact-writing code without a rerun would create a declared-but-not-
happened ledger state. Tests learn the union identity in tranche C4-R.

## Protocol note — hls_grid "22 passed" claim (2026-09-15)

The Block-B protocol records test_sq2_hls_grid.py as 22 passed after the
final run. Against the same, unchanged run-B artefacts the suite reproducibly
fails test_mandatory_points_dropped_is_empty_for_all_twelve_cells (G=48 vs
38+11, see X-019). The recorded claim was inaccurate, like the C3 "0 failed,
merged" report of the same session; both are corrected by tranche C4-R and
this entry.

## X-020 — eta_bandwidth column is structurally null (2026-09-15, found in C4-R)

threshold_h3_summary.eta_bandwidth is null in 12/12 cells and always will be:
the primary nuisance-scale path returns no bandwidth (only eta_hat_sq, g1, g2,
ok, failure_reason, nonpar); the T-013 comment at 10_SQ2_threshold.py:4540
claiming otherwise is false. eta_diagnostic_nonpar2_bandwidth is populated in
all 12 cells. Ledger liveness unaffected (an added column counts even when
empty). Column removal changes the writer: deferred to the cleanup tranche.
NOTE for the SfS consultation text: CDI nonpar2 bandwidth is 8.7e-34, just
outside the quoted 1e-34–1e-39 range; adjust the paragraph.

## Correction to the protocol note above (2026-09-15)

The C3 "0 failed, merged" claim was recorded by the handover brief; the
re-freeze agent session disputes authoring it and its transcript ends in an
explicit stop at da24d06. Origin unresolved; the attribution "of the same
session" is withdrawn. The factual content of the note (the claim was wrong)
stands.

## Re-freeze accepted (2026-09-15)

Acceptance suite run at 76c083c in a clean environment: 2832 passed, 0 failed,
16 skipped, 283.9 s. Baseline composition: artefacts 05ce105 + db576c8 (S1
heal, X-021); baselines 811796a + 7bc13ec; tests/code 76c083c (tranche C4-R).
Retired with evidence: 18 ledger entries, window mode (D-CU), smoke guards
(5.1/a). Open for the cleanup tranche: X-019, X-020, X-022 (2s_risk_2023
silent drop), validate_figure_inputs/BASE_DIR, snapshot_run question,
13_figures known-stale.

## CL-1 B1 — dead code removed (decision 6b, 2026-09-16)

Author decision 6b (taken 2026-09-14 in the working session, recorded only in
the handover notes until now) is the LATER decision and supersedes the retention
of `holm_correction()` recorded under D-A (this file, the "retained, unit-tested
and deliberately uncalled" bullet) and its reconfirmation of 2026-08-24 (the
"`holm_correction()` retention reconfirmed" bullet). `cluster_robust_vcov()` is
removed on its own evidence: it was retained only while the SQ3 dependence
decision (D-E3/D-2D) was open (docs/10_test_coverage_migration.md §5), and that
condition expired — D-E3 was struck 2026-07-30, D-2D superseded by D-E9
2026-08-11 (docs/decisions_sq3.md).

Deleted in the same commit, each with zero production references (AST call
graph with transitive closure over tracked non-test .py files, confirmed by
repo-wide `git grep -w`): `TAU_CI_SET_SEMANTICS` and
`WEAK_ID_MIN_REGIME_COUNTIES` (its comment claimed 10b read it; nothing has since
D4) in 10_SQ2_threshold.py; `_SET_MEMBERSHIP_NOT_COMPUTED` and the unused local
`risk_controls` in 10b; `_fit_at` in sq2_hls_mc.py; `SUMMARY_CSV` in
sq2_trim_diagnostic.py; `DETERMINISTIC_SEED` in sq2_validate_hansen.py; a
duplicate `"eta_hat_sq"` key in estimate_outcome_h3's row literal (same value;
the first occurrence keeps its position, so the dict is unchanged); the unused
numpy import in 10e; the shadowed `YEARS` and `ZONE_KEY_SEP` imports in
10_SQ2_indicators.py (both rebound before any read, ZONE_KEY_SEP to the same
"|"). No artefact can move. Call-locks and existence-locks became one AST
absence-lock (tests/test_sq2_cleanup.py::test_deleted_symbol_stays_gone);
TestHolmCorrection is removed with the function.

## T-015..T-017 struck (2026-09-16)

T-015..T-017: referenced in the 2026-09-15 handover without definition;
unresolvable; struck 2026-09-16. A future need gets a new ID.
## CL-1 B1b — three further deletions (2026-09-16)

Same proof form as B1 (zero production references; no artefact can move).

* `TAU_CI_DIAGNOSTIC_NOTE` (10_SQ2_threshold.py) deleted: its comment promised the
  note would be "carried beside it in every artefact", and it was never written
  into one. Its three test bindings are removed (the dedicated
  test_the_kernel_diagnostic_status_is_recorded_separately, and the note
  assertions inside two mixed tests whose TAU_CI_METHOD checks stay). If the note
  is ever wanted inside the artefact, that is a future declared change.
* `scripts/sq2_residual_dependence_diagnostic.py`: script deleted 2026-09-16,
  already unreproducible against the current build_threshold_grid signature;
  CSV remains the record (output/tables/diagnostics/sq2_residual_dependence.csv,
  cited in docs/SQ2_RESIDUAL_DEPENDENCE_DIAGNOSTIC.md and this file).
* `scripts/sq2_sample_delta_by_state.py` deleted: no importer, no artefact
  reader, no test; its tracked output under
  output/tables/diagnostics/sq2_sample_delta/ remains the record.

The name and both script paths are absence-locked in tests/test_sq2_cleanup.py.
Prose that still names the scripts (the two sq4_d1 script docstrings, the dated
status-quo report, the diagnostic doc's run line) is left as dated record.
## CL-1 B2 — sq2t Figure 2 keep-fixed (decision 4b, 2026-09-16)

Author decision 4b (taken 2026-09-14 in the working session, recorded only in the
handover notes until now): `sq2t_fig2_cer_regime_level_shift` is KEPT and FIXED,
not dropped. Code only; the PNG re-renders in the E-series (13_figures is
known-stale and is not run in CL-1). Registry unchanged at 86 figures.

What was wrong: the text box read `slope_p_one_sided_holm`, a column D-A removed
on 2026-08-20, through `.get()`, labelled it "Holm", and so printed "not tested";
the summary read was declared `("(all)",)`, which the column preflight skips, so
nothing failed. The box also predated D-C (H3 is an intersection-union test) and
D-D (the labelled jump test).

What the figure now claims (text box, in order): the D-C rule (intersection-union,
each component one-sided at alpha, no adjustment); `beta_above_p_one_sided` with
`beta_above_supported`; `slope_p_one_sided` with `slope_increase_supported`
(flags read from the summary, never re-derived); delta-beta as a magnitude; the
verdict verbatim; and, set apart with D-D's quarantine label (conditional on the
jump specification; not a test for the presence of a discontinuity; enters no
verdict), `level_jump_p_one_sided_jumpspec`. The fitted-value difference drawn at
tau_hat stays a descriptive estimate (D9 as narrowed by D-D). The box is built by
`13_figures.sq2t_fig2_text_box()`; every summary column the figure reads is
declared in `SQ2T_FIG2_SUMMARY_COLUMNS`; the cell stem is asked of
`10_SQ2_threshold.intermediates_stem()` through one cached loader
(`sq2_threshold_module()`); the stale docstring entry is rewritten. Guarded by
tests/test_figure_input_contracts.py section G.

## CL-1 B3 — documentation and comment rot (2026-09-16)

Docstrings and comments only; proven by an AST comparison with docstrings
stripped (identical before and after in every touched module), so no statement,
f-string or format constant changed and no artefact can move.

Corrected: the stage map in 10_SQ2_threshold's module docstring (Stage 2b names
the HLS set as primary and the Hansen LR set as the comparison layer; Stage 4A
is the D-C intersection-union test; Stage 4B is a descriptive estimate plus, on
bivariate cells, D-D's labelled jump test; Stage 5 has five categories; the
twelve cells); `_design_matrix` (controls enter the censoring-controls cell, the
thesis primary for CDI and DII since C2 — not "only in 10b"); the T-013 comment
on the bandwidth columns (eta_bandwidth is structurally null, X-020; the kernel
bandwidth is 5.1e-37 .. 3.9e-33 in the bivariate cells and 3.7e-12 .. 2.7e-3 in
the controlled cells of run B); `print_h3_summary` (states what it prints and
what it does not); 10b's OUTPUT section (the B = 999 HLS table is listed; the
variant panels and collinearity diagnostic are not written); 13_figures' fig1
docstring entry and in-code header (no band or interval is drawn; the
county-block bar is retired); `validate_figure_inputs` (both roots; the
pass-root note below); archived-method-evidence banners on sq2_hls_mc.py and
sq2_hls_diagnostics.py (the CV bandwidth paragraphs of the MC docstring are
history).

Recorded with it:

* **Existence p stays out of the sq2t Figure 2 H3 box (author decision,
  2026-09-16).** It reports Stage 1, which belongs in text and tables, not in the
  box that states the H3 test.
* **write_pair_eligibility_delta — finding.** Never wired into main(); the
  D-H-deciding table `pair_eligibility_delta.csv` has never been written; only
  tests exercise the function. Kept with a banner; wiring it is the extension
  tranche.
* **A.10 bandwidth sensitivity not executed.** The declared A.10 grid (0.5, 2.0)
  in `sq2_hls.ROT_C_SENSITIVITY` was never executed; E8 ran c in {1.5, 2}. No
  run in CL-1.
* **validate_figure_inputs under a pass.** Every check re-roots at base_dir, so
  under FIA_PAIR / FIA_UNIVERSE it would check the primary tree; unreachable,
  because 13_figures.main() calls require_primary_run first and 13_figures is in
  PRIMARY_ONLY_STAGES. Docstring note only; no fix.

## X-023 — root mixing in pass-capable SQ2 stages (2026-09-16, filed in CL-1)

10_SQ2_threshold, 10e_SQ2_slopes and sq2_hls are not in PRIMARY_ONLY_STAGES, yet
mix roots: 10's main() reads proc_dir from RUN_ROOT but writes results and
intermediates through resolve_out_dirs(mode, base_dir) with base_dir from
`__file__`; 10e reads BASE_DIR; sq2_hls writes the mandatory points under
core_io.run_root() while 10 reads them via `__file__`. Under a pass the read and
write roots can differ. Found read-only in CL-1 Phase 1 and not fully traced;
out of CL-1 scope.

## CL-1 B3b — fig3/fig4 documentation rot, and three code defects found (2026-09-16)

Same proof form as B3 (docstring-stripped AST identical). The 13_figures module
docstring entries for sq2t_fig3_h3_sign_specification_artifact and
sq2t_fig4_margin_consistency_at_cer_break, and the two figures' in-code header
comments, now describe what the code draws: fig3 a +-1.96 x HC0 interval on
delta_beta (not a county-block bootstrap CI); fig4 a strip of tau_hat POINT
ESTIMATES with no interval (the strip rows carry NaN bounds), and the existence
rule stated as raw p at H3_ALPHA (not "survived Holm"). The two SQ3 county-block
mentions in the same docstring stay: county-block inference is current there
(author decision 2026-09-16).

Found while doing it — CODE defects, deliberately NOT fixed in a comment-only
batch (a fix changes figure code; like B2 it re-renders only in the E-series):

1. fig3's on-figure subtitle says "with county-block bootstrap 95% CIs"; the
   drawn intervals are +-1.96 x HC0.
2. fig3's "significant" tag reads `slope_change_supported`, renamed to
   `slope_increase_supported` in a8f9b9f, so the tag is never drawn. Under D-C a
   one-component "significant" tag would also not be the H3 decision.
3. fig4's strip axis label ("with 95% county-block CI") and title ("Overlapping
   intervals ...") promise intervals the strip does not draw.

## CL-1 B4 — structure: the cell estimator, the H3 report and 10e decomposed (2026-09-16)

A behaviour-preserving batch. Nothing an artefact carries was meant to change:
no statement of any computation was edited or reordered, only moved into a
function of its own.

1. `estimate_outcome_h3` is now a sequencer over ten named parts
   (`_cell_design`, `_cell_row_header`, `_estimate_cell_stages`,
   `_cell_success_keys` and its five key blocks, `_cell_failure_keys`), listed in
   `_CELL_ESTIMATOR_PARTS`. Signature, row-key insertion order, exception scope
   and the order in which the stages run are unchanged.
   The source-string locks that read the estimator (test_sq2_method_lock ×4,
   test_sq2_stage2_is_quarantined, test_sq2_h3_is_tract_level) now read ALL the
   parts. That is a superset, so the `not in` locks cover more code than before and
   the `in` locks still point at the same statements. Two new tests keep the list
   honest: every function defined in the estimator block is on the list, and every
   listed part is reached from the entry point.
2. `print_h3_summary` calls one helper per report section; the text is unchanged.
3. `build_analysis_frame(proc_dir, nfip_path, announce)` is the ONE panel build
   (base panel, outcomes, controls, `weight`, `cluster`). 10's main() and
   10e_SQ2_slopes.py each carried a hand-synchronised copy. 10b, 10d and sq2_hls
   still have their own copies. They are deliberately left alone because the B4
   equivalence runs do not cover those stages.
4. 10e_SQ2_slopes.main is split into `_read_inputs`, `_run_scope_a`,
   `_run_scope_b` and `_write_manifest`. The duplicated summary-row match is now
   `_summary_row_for`. The three input filenames are 10's constants rather than
   copies.
5. `sq2_slopes.intermediates_stem` delegates to 10's `intermediates_stem`.
   Decision D2: no sq2_slopes/10e merge, DRY only.

Comment and docstring rot fixed in the moved code, missed by B3:
- the estimator docstring's stage list (Stage 2b named only the Hansen set;
  Stage 4A named only the delta-beta test; the D-D jump test was not mentioned);
- "The PRIMARY set is Hansen's nonpar=1" (the Hansen set is the comparison
  layer since 2026-08-22);
- "STAGE 2b REPLACEMENT", and the comment that tau_hat's uncertainty measure is
  "deliberately NOT labelled the primary CI until the jump/kink-robust choice is
  resolved" (resolved: the HLS set).

PROOF.
(a) Local, old (5c477bd) against new module: seven synthetic cells (bivariate,
controls, control_cols=[], sample_meta + poverty, a sample too thin to split, a
singular control block, and an HLS failure). Result dicts are identical in key
order, every value and every frame (exact). print_h3_summary stdout is identical
in both modes under four Stage-2b states. Three negative controls (one ulp on
delta_beta, one key moved, one report formatter altered) are each caught.
(b) Author-run: C:\cl1_tools\cl1_compare.py
fingerprints of `10 --mode smoke` and of `10e` (final) before (5c477bd) and after
this commit. B4 is accepted only on EQUIVALENT for both. The BEFORE anchors were
taken under the X-024 condition below (a smoke run had modified the final
tree); the AFTER protocol restores output/tables/sq2 after every smoke run for
that reason.
RESULT (author, 2026-09-16): EQUIVALENT on both targets. smoke10: all 55 files
value-identical and freshly written. final10e against the COMMITTED artefacts:
EQUIVALENT, the slopes parquet bit-identical, only the pre-declared expected
classes (manifest provenance mtimes, tracked_digest, the X-024 input hash; the
two CSV comment headers). Sequence steps 0-6 completed, tree restored to
5c477bd, blob ids verified after apply. B4 ACCEPTED.

## X-024 — a stage-10 smoke run modified tracked final-tree artefacts (2026-09-15, found in CL-1 B4)

The author's `10_SQ2_threshold.py --mode smoke` run at 5c477bd (taking the B4
BEFORE anchor, 2026-09-15) left four tracked files under output/tables/sq2
reported modified by `git status`: threshold_h3_hls_grid.csv,
threshold_h3_hls_set.csv, threshold_h3_summary.csv and
threshold_h3_manifest.json. Smoke mode is defined to write only under
resolve_out_dirs("smoke"), i.e. data/processed/smoke/..., so something writes
past that mirror. A static reading of main()'s own write sites finds only
results_dir and out_dir (both mirrored) plus the log; the mechanism is UNTRACED.
Two observations for whoever traces it: (i) the candidate comparison, the
poverty-missing profile and the HBS table, written by the same main() into the
same results_dir, were not reported modified; (ii) the session handoff
listed a fifth name, threshold_h3_bootstrap_detail.parquet. It is untracked AND
absent: not in git ls-files at 5c477bd, no history, no file under src/ names it,
and the author's tree holds neither a tracked copy nor a `??` entry (author,
2026-09-16). X-024 concerns exactly the four files above. The compare tool's
X024_RESTORED_TRACKED list still carries the fifth name; harmless, since it never
occurs as a manifest input path.

Consequence observed: 10e's BEFORE anchor (C:\cl1_runs\e10_before) read a
smoke-generation threshold_h3_hls_set.csv as inputs[1] -- its manifest records
sha256 638fb7a5... for that input where the committed manifest records
dd9a5421... -- while every 10e VALUE was identical to the committed artefacts.
Distinct from X-023 (RUN_ROOT vs `__file__` root mixing); this is smoke output
reaching the final tree.

NO FIX IN B4 (author decision 2026-09-16); registered only. Protocol consequence
for every compare run: `git restore output/tables/sq2` + `git status` after
EVERY stage-10 smoke run, before anything reads final-generation files, and as
the last step. Manifest input-hash differences are EXPECTED only for input
entries whose path is one of the four files above; any other input-hash
difference stays a hard failure.

## CL-1 B4b — SQ2 rest-inventory (long-by-declaration record) and B4b-1 docs rot (2026-09-16)

INVENTORY (basis 76f74ce; working record C:/wt_cl1/scratchpad/CL1_B4b_inventory.md,
sha256 35d6e4ff..., scripts and outputs beside it under scratchpad/b4b/). Method
= B1's: definitions from the AST; references counted by word match over every
tracked .py AND by AST Name/Attribute nodes (comments and strings excluded), split
own-module / production / tests; function length from AST end lines; rot markers
by regex, every hit read and its claim checked against the code. Scope: the five
living modules named in the order (10_SQ2_indicators, 10b_SQ2_robustness,
sq2_core, sq2_hls, sq2_slopes); the other eight SQ2 modules (10c, 10d,
sq2_hls_mc, sq2_hls_diagnostics, sq2_eta_diagnostics, sq2_trim_diagnostic,
sq2_validate_hansen, sq2_build_durlauf_johnson) were scanned by the same two
screens so the SQ2-wide statement below rests on evidence.

Dead symbols: NONE in any of the 13 modules (467 module-level symbols; both
screens agree). Test-only symbols: exactly five, all in sq2_hls.py -- KAPPA_2,
KAPPA_4, ROT_C_SENSITIVITY, cv_bandwidth, r2_from_fit. Author decision
2026-09-16: cv_bandwidth and r2_from_fit STAY (the dated 2026-08-24 lock on
cv_bandwidth is evidence written for exactly this pass); KAPPA_2, KAPPA_4 and
ROT_C_SENSITIVITY are deleted in B4b-2, whose register entry carries the A.10
note (the declared c-grid (0.5, 2.0) was never executed; the bandwidth-constant
diagnostic that did run is E8 in sq2_hls_diagnostics.py, c in {1.5, 2}) so the
fact survives the symbol.

Functions longer than 80 lines, LONG BY DECLARATION (author decision 2026-09-16:
the three structure batches proposed in the working record are NOT executed, on
cost/benefit; each would need a new compare target and an author before/after
pair):
- deferred (12): 10_SQ2_indicators `_run_pipeline` 338, `low_income_cdi_focus`
  170, `crosswalk_harmonize` 158, `_write_outputs` 118,
  `decomposition_gap_bootstrap` 115; 10b_SQ2_robustness `_variant_estimate` 179,
  `run_robustness` 176, `main` 117; sq2_hls `hls_confidence_set` 126, `main` 125,
  `cv_bandwidth` 93 (test-only, see above); 10d `_coefficient_rows` 124.
- exempt, under 95 lines (5): 10_SQ2_indicators `aggregate_year` 89;
  10b_SQ2_robustness `h2_year_change` 90; sq2_hls `cell_mandatory_points` 87;
  sq2_slopes `accepted_set_for_cell` 82; 10d `main` 83.
- clean as they are (2): sq2_core `aggregate_outcome_year` 136 and
  `aggregate_outcome_year_ct_harmonised` 104, each one SQL statement with its
  documentation; four identical code lines between them, the harmonised one
  CALLS the other, so there is nothing to share.
- diagnostic-only modules, for the record: sq2_hls_mc `main` 162;
  sq2_eta_diagnostics `sweep_outcome` 111, `make_figure` 88; sq2_validate_hansen
  `build_validation_table` 163, `block_estimation_split1` 84.

Comment/docstring claims checked and found ACCURATE (declared clean): 10b
142-148 (the five weak-id columns equal compute_weak_id_flags' set); 10b 748
(tests/test_sq2_robustness_reporting.py calls _print_robustness); sq2_hls
197-215 (cv_bandwidth: seven direct test calls plus the named mc lock); sq2_hls
76-78 (E8 runs c in {1.5, 2}); sq2_core 807 (income_group_tests exists);
10_SQ2_indicators 734 (policy_weighted_quantiles is absent from 10);
10_SQ2_indicators 86 ("All fifteen files": the writer names 15 paths and the
module docstring lists all 15). Every "retired 2026-08-14" / "used to" /
"RETIRED trim" / "SUPERSEDED rule" line is dated record and stays (B1b
convention). The working record's item 4 (10_SQ2_indicators 904, "see that
function in 07") is WITHDRAWN: the pointer names 07_acs_nfip_match.in_force_predicate,
which exists (07 line 621).

B4b-1 -- the rot fixed (comment and docstring text only; proof below):
- sq2_core.py: the module header, the import-permission list and the users
  list named SQ4 stages ("SQ2 / SQ3 / SQ4", "12, 12b", "SQ4 equity models"); the
  in_force_sql history called the equity stage "an SQ4 stage"; the
  ct-harmonised WHO OPTS IN list named 12_SQ4_equity._h6_risk_controls and said
  "the canonical SQ4 re-run is deferred until the remaining SQ4 universe decision
  is locked". There is no SQ4 stage (12_SQ4_equity.py is deleted; docs/decisions_sq4.md
  is the archive); the opt-in is exercised by sq3_equity_compat._h6_risk_controls
  (sq3_equity_compat.py 187, 208). All six places now say so.
- sq2_hls.py: r2_from_fit's docstring claimed "the CV bandwidth and the
  denominator of eq. 16 ... both read this definition"; xi_hat forms
  (delta_hat' x_t)^2 inline and only the test-only cv_bandwidth reads
  r2_from_fit. Found while doing it, same claim twice more: xi_hat's docstring
  said `a` comes "from cv_bandwidth", and the module index listed cv_bandwidth
  as THE bandwidth with no rot_bandwidth row; the production bandwidth has been
  rot_bandwidth (c = 1) since 2026-08-21 (sq2_hls 1102). All three corrected.
- 10_SQ2_threshold.py (B3 spillover): three places said 10b "produces" /
  "writes" sq2_collinearity_by_regime.csv and named 10b_SQ2_robustness._weighted_vif
  as its producer. 10b stopped writing the CSV on 2026-08-10 and _weighted_vif
  went with the collinearity diagnostic (no definition anywhere in tracked .py);
  the CSV survives as a frozen baseline artefact, still watched by
  tests/capture_sq2_baseline.py. The three places now say so. The "extends"
  string in regime_vif_table is an ARTEFACT value and was not
  touched.

PROOF. Docstring-stripped AST of each edited file identical to 76f74ce
(sq2_core, sq2_hls, 10_SQ2_threshold; the changed docstrings are exactly
<module>/aggregate_outcome_year_ct_harmonised/in_force_sql,
<module>/r2_from_fit/xi_hat, regime_vif_table/vif). ruff F,E4,E7,E9 (E402
ignored): 11 findings before and after, none new. Tests of the three modules
and their locks (13 files): 286 passed; the 1 failure and 2 errors are the
worktree's data-absence set already recorded for B4 (no data/processed in the
worktree). No artefact can move.

## CL-1 B4b-2 — three test-only constants deleted; exemptions entry; reconciliations (2026-09-16)

DELETED from src/sq2_hls.py (author decision 2026-09-16, the holm_correction /
decision-6b class): `KAPPA_2`, `KAPPA_4`, `ROT_C_SENSITIVITY`. Zero production
references by both inventory screens at 76f74ce (word match over every tracked
.py; AST Name/Attribute nodes over src/ and scripts/); their only readers were
four test bindings, removed with them: tests/test_sq2_hls.py lines 62 and 68
(the constant-equality line of the two kernel-moment tests; the numerical
integrations stay), line 79 (test_kappa_2_nonzero_is_what_forbids_a_fourth_order_kernel,
a test whose only assertion was the constant; its property, kappa_2 != 0, is now
a numerical assertion inside test_kappa_2_is_one_fifth), and
tests/test_sq2_hls_mc.py line 41. `cv_bandwidth` and `r2_from_fit` STAY, as
decided. The absence-lock tests/test_sq2_cleanup.py::test_deleted_symbol_stays_gone
carries the three names (scope "repo"). No artefact can move.

THE A.10 NOTE, carried verbatim from the deleted comment block (src/sq2_hls.py
at 93f4063, lines 77-80), so the fact survives the symbol:

    #: NOT EXECUTED (recorded CL-1 B3, 2026-09-16): no production code runs
    #: ROT_C_SENSITIVITY; the declared A.10 grid (0.5, 2.0) was never executed. The
    #: bandwidth-constant diagnostic that did run is E8 in sq2_hls_diagnostics.py,
    #: with c in {1.5, 2}.

EXEMPTIONS ENTRY (long-by-declaration). The record in the CL-1 B4b entry above
is the exemptions entry: basis the SQ2 rest-inventory at 76f74ce; 12 functions
deferred on cost/benefit, 5 exempt under 95 lines, 2 SQL single-statements
clean as they are; the structure batches are not executed.

RECONCILIATION of the counts. The working record's "17 of 155 functions > 80
lines" counts the five living modules named in the order and INCLUDES the two
sq2_core SQL single-statements. The B4b entry's 19 = those 17 plus the two 10d
functions (`_coefficient_rows` 124, deferred; `main` 83, exempt), which the
working record listed under "other SQ2 modules, for the record" and the entry
folded into the declaration. Both counts are correct for what they count.

CITATIONS verified at 93f4063 for the B4b-1 docstring facts:
(a) production bandwidth: `ROT_C: float = 1.0` (src/sq2_hls.py line 82),
    `def rot_bandwidth(q, c: float = ROT_C)` (line 298), `hls_confidence_set(...,
    c: float = ROT_C, ...)` (line 1052), `a = rot_bandwidth(q, c)` (line 1107).
    The B4b-1 entry cited "sq2_hls 1102": that was the line before B4b-1's own
    docstring edits moved it; at 93f4063 it is 1107.
(b) two events, not one: the DECISION is the register bullet "HLS Part D,
    2026-08-21 (author decisions ...)", item (2): the leave-one-out CV DEVIATION
    withdrawn, a = 2.344 s_q n^(-1/5) with c = 1 chosen a priori, `cv_bandwidth`
    "retained but superseded and uncalled" -- code in f2122b6 (2026-08-21), which
    introduced rot_bandwidth and test_cv_bandwidth_is_retained_but_not_called_by_the_mc.
    The RETENTION LOCK is c982bc5 (2026-08-24, "Tranche B: name the consumers of
    the two retained-but-non-primary objects"), which wrote the "ITS CONSUMER,
    NAMED so a later cleanup pass cannot mistake it for dead" paragraph into
    cv_bandwidth's docstring. The 21.08 decision made it superseded; the 24.08
    lock made its retention deliberate and test-pinned. B4b-2 honours the lock.

SUPPLEMENT to B4b-1 (delivered with this batch, author condition): (1) negative
control of the B3-form proof, b4b1_proof.py: on a pristine checkout of 93f4063
the unmodified pair passes; one statement-level change in the scratch copy of
src/sq2_hls.py (`a = rot_bandwidth(q, c)` -> `... + 0.0`) makes the proof FAIL
(DIFFERS on that file only); reverted, it passes again. (2) Paired 13-file lock
suite, 76f74ce vs 93f4063, identical selection: 1 failed / 286 passed / 34
skipped / 2 errors on both, the failed and error IDs identical
(test_sq2_slopes::test_refit_at_tau_hat_reproduces_the_summary_bivariate;
test_sq2_hls_grid::TestArtefact::{test_every_gamma_is_a_point_of_that_cells_production_grid,
test_mandatory_points_dropped_is_empty_for_all_twelve_cells}; all three are the
worktree's data-absence set).

PROOF for B4b-2. Same 13-file lock suite on this tree: 1 failed / 288 passed /
34 skipped / 2 errors, the same three IDs; 325 IDs collected against 323 at
93f4063. ruff F,E4,E7,E9 (E402 ignored) over the four edited files: 1 before, 1
after. No mention of the three names remains in src/ or tests/ outside the
absence-lock tuple; docs/REPORT_data_methods_statusquo.md names them as dated
record and stays. PREDICTED full-suite delta: removed 1 test ID, added 3
(the parametrised lock), net +2.

## CL-1 B5 — ONE declaration package, step 1 built: X-019, X-020, B5a (2026-09-16)

Author decisions 2026-09-16: B5 is one package (X-019 + X-020 + B5a), report
first, commit after verdict; the final run that realises it is 10 -> 10b -> 10e
in that order (option a: both set tables and the 10e manifest stay consistent).
Step 1 (this entry) changes CODE and stages the ledger; no artefact on disk
changes until the author's run. Step 2 follows that run.

X-019 — the coincidence counter. build_hls_grid forms the bootstrap grid as the
UNIQUE union of the reference grid and the survivors, so a survivor that sits
exactly on a reference point (or on another survivor) adds no grid point; the
old `mandatory_points_merged` counted only within-cell merges, and the identity
G = n_reference + n_survivors - n_coincident could be asserted exactly only when
nothing merged. Now: sq2_hls.build_hls_grid returns `mandatory_points_coincident`
= n_survivors - |unique(survivors) \ reference|, so G = n_reference + n_survivors
- mandatory_points_coincident holds EXACTLY by construction; hls_confidence_set
and the empty-set fallback carry it; 10's build_hls_set_table writes it as a
column DIRECTLY AFTER mandatory_points_merged, with a definition line in the
set-table header comment; the mandatory-points stage's temp diagnostic carries
it too. 10b's threshold_h3_hls_set_b999.csv uses the same builder and header, so
it gains the column on the 10b run. Tests: the identity test in
tests/test_sq2_hls_grid.py asserts the exact identity in every cell from the
function's return value (the lower-bound branch is gone) and, where nothing
merged, that the artefact-derived count (gamma values against the rebuilt
reference grid, never the new column) agrees; one new unit test places a local
minimum on a reference point (coincident 1, G = 38 + 3 - 1); the set-table
column list in tests/test_sq2_hls_set.py names the column and pins its position.

X-020 — eta_bandwidth out. The column was null in 12 of 12 cells (the primary
nonpar=1 quadratic nuisance-scale path returns no bandwidth; the key the summary
read never existed). The line and its T-013 sentence leave build_h3_summary:
103 -> 102 columns. The estimator's row key is untouched (not artefact-visible;
B4's source locks read that block). eta_diagnostic_nonpar2_bandwidth stays.
Tests: REQUIRED_H3_SUMMARY_COLUMNS in tests/test_threshold_h3.py drops the name;
a new test asserts the column is absent, its companion present, and 102 columns.

B5a — the primary Stage-2b set enters the baseline. threshold_h3_hls_set.csv is
declared as a new_file ledger entry; it is added to ARTEFACTS in
tests/capture_sq2_baseline.py only in step 2, because the coverage test requires
the frozen and listed sets to be equal. threshold_h3_hls_set_b999.csv is under
no capture and no diff: its only textual hits in tests/ are the Part C ledger
reason string (tests/test_sq2_regression.py, "threshold_h3_hls_set_b999.csv
(B=999 sensitivity, HLS set) is now declared ..."), the frozen 10b manifest's
outputs path list, and a dirty-entry line in the capture MANIFEST's git record --
all inert prose; no third ledger entry.

LEDGER. `_B5_2026_09` (tests/test_sq2_regression.py) is STAGED, NOT IN LEDGER:
(1) threshold_h3_summary.csv, columns ("eta_bandwidth",), change "removed";
(2) threshold_h3_hls_set.csv, ("*",), "new_file". diff_csv reports a dropped
column by name, so (1) is licensable and will read LIVE once the run has
happened. Choreography, step 2: add the block to LEDGER; run
test_ledger_entries_are_live (both LIVE); add the set table to ARTEFACTS;
re-capture; retire both entries dated; re-measure and paste the summary pin in
tests/test_pass_invariance.py (n_columns 103 -> 102; the d3c measurement script
is the author's, untracked); full suite; verdict; commit.

RUN SHEET (author, C:/thesis/Code, python_course, PYTHONPATH/FIA_PAIR/FIA_UNIVERSE
unset, no pytest in flight). require_clean_working_tree counts an untracked file
OUTSIDE output/, data/, pairs/, universes/ as dirty (core_io.git_state excludes
only "??" lines under those trees), so the disposable root .txt files must go
before stage 10 runs without --allow-dirty; 10b and 10e then need --allow-dirty
because 10 has modified tracked files. Do not pass --force.
  python src/10_SQ2_threshold.py --mode final              (~49 min; 55 outputs)
  python src/10b_SQ2_robustness.py --mode final --allow-dirty   (~10 min; 4)
  python src/10e_SQ2_slopes.py --allow-dirty               (~7 min; 3 + manifest)
`git status --short` after each stage must show only that stage's declared
outputs; anything else is a stop. Expected artefact diffs: summary loses one
null column; both set tables gain one column (values 1 for poverty/CER/bivariate,
0 elsewhere, PROBABLE) and one header line; every existing column value-identical
(PROBABLE: seeded bootstraps, no computation changed); manifests move only in
volatile keys, provenance mtimes and input hashes of the changed tables.

PROOF, step 1. The seven touched test files (hls_grid, hls_set, threshold_h3,
sq2_regression, hls, slopes, stage2_is_quarantined) at fcf43e7 vs this tree:
9 failed / 203 passed / 18 skipped / 2 errors -> 9 / 205 / 18 / 2, the 11
failure and error IDs identical (the worktree's data-absence set); 232 -> 234
IDs collected; the two new tests pass by name. ruff F,E4,E7,E9 (E402 ignored)
over the six edited files: identical counts before and after. Predicted suite
after the step-1 merge: +2, 2846 passed, 0 failed; step 2 adds the two
parametrised IDs for the new baseline artefact.

## CL-1 B5 step 2, part 1 — ledger live, baseline list extended, summary pin re-measured (2026-09-16)

Author's final run per the run sheet (10 -> 10b -> 10e, option a): artefact
commit 725a930 on sq-analysis, six files (summary, HLS set, HLS set b999, the
three manifests); the 10e tables and the slopes parquet byte-identical. Read
from the fetched objects before this commit: summary 103 -> 102 columns, the
symmetric column difference against the frozen baseline is exactly
{eta_bandwidth} and no other column moved; HLS set 28 -> 29 with
mandatory_points_coincident directly after mandatory_points_merged, values
1 in (poverty, CER, bivariate) and 0 elsewhere, G unchanged (49 x 11, 48), no
other column moved; b999 28 -> 29 likewise; the baseline-frozen 10b manifest
differs in no non-volatile key.

Two-commit choreography (C4-R form, author decision 2026-09-16): commit A
(this one, threshold-cleanup) = _B5_2026_09 LIVE in LEDGER, ARTEFACTS extended
with threshold_h3_hls_set.csv, the summary pin pasted VERBATIM; commit B
(author, C:/thesis/Code) = the re-capture plus the retirement patch handed over
with this commit. NOTHING is pushed at A: the author merges A locally, captures,
applies the patch, commits B, runs the full suite (expected 2848 passed, 0
failed) and only then pushes both refs, so the red-by-design coverage window
never reaches origin.

ARTEFACTS at 725a930, name by name (15; the earlier "4 sq2 CSVs" in the b999
check was a miscount, there are five): threshold_h2_year_change.csv,
sq2_indicators_manifest.json, sq2_robustness_manifest.json,
diagnostics/sq2_collinearity_by_regime.csv, threshold_h3_summary.csv,
threshold_h3_hbs.csv, threshold_h3_robustness.csv (7 under output/tables/sq2);
dyn_income_group_national.csv, dyn_income_levels_national.csv,
dyn_decomposition_tercile_national.csv, dyn_zone_contrast_national.csv (4 COPY
under data/processed); dyn_panel_tract.parquet, dyn_panel_tract_zone.parquet,
fiar_tract_B19013_2023.parquet, fiar_tract_B19013_2024.parquet (4 HASH_SHAPE).
After this commit: 16 listed, 15 frozen, until the capture.

LIVENESS, measured in the worktree at 725a930 with this commit's ledger, before
any re-capture (pytest -o addopts="" -p no:cacheprovider -v, selection shown):

    tests/test_sq2_regression.py::test_ledger_entries_are_live PASSED
    tests/test_sq2_regression.py::test_ledger_is_well_formed PASSED
    tests/test_sq2_regression.py::test_baseline_covers_every_listed_artefact FAILED
    E             frozen but not listed: []
    E             listed but not frozen: ['output/tables/sq2/threshold_h3_hls_set.csv']
    tests/test_sq2_regression.py::test_only_declared_changes[output/tables/sq2/threshold_h3_summary.csv] PASSED
    tests/test_sq2_regression.py::test_only_declared_changes[output/tables/sq2/threshold_h3_hls_set.csv] SKIPPED
        (whole-file licence; the other six frozen sq2 artefacts PASSED, the four dyn CSVs SKIPPED: absent in the worktree)
    tests/test_pass_invariance.py::TestFrozenModelBlocks::test_the_sq2_threshold_summary_is_unchanged PASSED
    1 failed, 12 passed, 5 skipped

Entry by entry, with the test's own branch logic (scratchpad/b4b/b5_liveness_detail.py):

    LEDGER holds 4 live entries; baseline holds 15 artefacts
      [new_file] output/tables/sq2/threshold_h3_candidate_comparison.csv  -> not in baseline: LIVE (new file)
      [new_file] output/tables/sq2/threshold_h3_poverty_missing_profile.csv -> not in baseline: LIVE (new file)
      [removed ] output/tables/sq2/threshold_h3_summary.csv  columns=('eta_bandwidth',)
          -> changed columns vs baseline = ['eta_bandwidth']; declared-but-unchanged = []; changed-but-undeclared = []: LIVE
      [new_file] output/tables/sq2/threshold_h3_hls_set.csv  columns=('*',)
          -> not in baseline; change is 'new_file': LIVE (new file, nothing to diff yet)

The one failure is the declared red-by-design window (listed but not frozen);
the summary pin test PASSING is the check that the pasted measurement
reproduces the 725a930 file value for value.

PIN. threshold_h3_summary.csv re-measured by the author 2026-09-16 10:48:32:
d3c_measure_pass_invariance_v2.py fresh run from C:/thesis/Code at HEAD 725a930,
tool sha256 7092679f009a3748b4cd861e998a870cfd68ed4d20c882823acff433244075f8,
output C:/cl1_runs/d3c_b5_remeasure.txt, spot-check acs_analysis_2024 reproduced
verbatim; n_columns 102, columns_sha256 670ac215..., values_sha256 e32cd726...,
file_sha256_at_capture 2660cc79..., pasted verbatim into PINS with the provenance
header. Every other pin unchanged.

PART 2 (author, commit B): `python tests/capture_sq2_baseline.py` from
C:/thesis/Code at commit A (then `--check`); expected under
tests/baseline/sq2_current: MANIFEST.json rewritten (16 records) plus the 12
byte copies, the new one being artefacts/output/tables/sq2/threshold_h3_hls_set.csv;
then `git apply C:/wt_cl1/scratchpad/b5_retire.patch`, which moves _B5_2026_09
from LEDGER into RETIRED dated 2026-09-16 and appends the closing line below
this entry; commit; full suite; push both refs. Suite prediction: removed 0,
added 2 (the parametrised present / only-declared IDs of the new artefact),
net +2, 2848 passed.

## CL-1 B5 step 2, part 2 — baseline re-captured, entries retired (2026-09-16)

Author-run in C:/thesis/Code at commit A: `python tests/capture_sq2_baseline.py`
then `--check`; tests/baseline/sq2_current re-frozen from the 725a930 artefacts
(16 records, 12 byte copies, threshold_h3_hls_set.csv new). _B5_2026_09 moved
from LEDGER into RETIRED dated 2026-09-16 (patch b5_retire_v2.patch, applied
here). LEDGER is back to the two C2 new_file entries.
HARNESS DEFECT found by the first commented artefact: the author's B-state suite
with patch v1 gave 1 failed / 2847 passed -- test_only_declared_changes on
threshold_h3_hls_set.csv raised ParserError ("Expected 3 fields in line 8, saw
29"), because diff_csv read both sides with plain pd.read_csv and the set table
is the first baselined CSV with a leading '#' comment header; v1 had been
verified on the two tests it touched, not on the parametrised family it armed.
FIX (v2): diff_csv reads both sides with comment='#'. Safe for the other nine
baselined CSVs, none of which contains a '#' anywhere, and for the set table's
data rows, which contain none; the option strips exactly the seven header lines.
Full suite before push: see the author's acceptance note. B5 is closed: X-019
and X-020 realised, B5a frozen.

## CL-1 B2b — fig3/fig4 code defects fixed; fig4's summary read declared (2026-09-16)

The three CODE defects registered in CL-1 B3b, fixed in 13_figures.py; B2 proof
form (the figures re-render in the E-series after CL-4; 13_figures is not run in
CL-1; registry unchanged at 86). Base 6092321 (B5 closed).

1. fig3 subtitle claimed "county-block bootstrap 95% CIs"; the drawn intervals
   are +-1.96 x HC0 on delta_beta. The claim is now the constant
   SQ2T_FIG3_SUBTITLE, which names the HC0 normal-theory interval on the same
   contrast the one-sided test uses.
2. fig3's "significant" tag read `slope_change_supported` through .get(...,
   False) -- renamed to `slope_increase_supported` in a8f9b9f (2026-08-07), so
   the tag was never drawn and never failed. AUTHOR DECISION 2026-09-16: DROP
   the tag. No inferential tag belongs on a figure whose cells all read
   not-supported; the confirmatory decision lives in the table, and the
   2022/2025 extension gets its own figure decisions. The annotate block is
   gone (a comment records why), the fig3 contract is unchanged, and the
   two-flag helper proposed in the report was not adopted.
3. fig4's strip promised "95% county-block CI" and "Overlapping intervals" over
   rows that carried NaN bounds by construction (the xerr branch was dead). The
   rows are now (outcome, tau_hat, supported), the strip draws points, and the
   label and title are SQ2T_FIG4_STRIP_XLABEL / _TITLE: point estimates read
   against CER's tau_hat, descriptive, no interval drawn or promised.

fig4's summary declaration "(all)" is replaced by SQ2T_FIG4_SUMMARY_COLUMNS, the
CLOSED list of every summary column the figure reads: the drawing block
(tau_hat, outcome_h3_verdict, pattern_label, threshold_supported,
beta_below_per_0p1pp_fiar, beta_above_per_0p1pp_fiar), the row selector
_sq2t_summary_row (outcome, intermediates_stem, tau_hat) and
h3_estimate_is_drawable, which the selector calls (outcome_h3_verdict; its
second verdict column, "verdict", is the robustness table's and is absent from
the summary by design). The Stage-2 hook the block calls reads nothing. Eight
columns; the docstring entries for both figures describe the code as it is.

Tests, section H of tests/test_figure_input_contracts.py (section-G form,
blocks read from source between the "# sq2t FIGURE n:" markers): fig3 subtitle
and block name HC0 and promise no bootstrap; fig3 draws no tag (no annotate
of "significant", no tag helper on the module) and reads only
declared robustness columns, they exist in the committed table, and
`slope_change_supported` is used nowhere as CODE in 13_figures.py (AST absence
lock in the B1 form: string constant, Name or Attribute; the helper's docstring
names it as history; negative control: a planted .get() is caught); fig4's
label and title promise no interval and the block has no errorbar/xerr; fig4
declares its summary columns explicitly, they exist, and the block plus selector
read only those. 5 test functions, 5 IDs.

PROOF (B2 form). tests/test_figure_input_contracts.py,
test_figure_generation_ledger.py and test_figure_provenance.py at 6092321 vs
this tree, in the worktree: identical failure sets (the data-absence set), the
5 new IDs pass; ruff F,E4,E7,E9 (E402 ignored) counts identical. Suite
prediction from the 2848 anchor: removed 0, added 5, net +5, 2853.

## CL-1 B6 — hygiene: root transcripts ignored, sq2 CSV line endings pinned; CL-1 closed (2026-09-16)

Code-free batch (author decision): two new rule files and this entry. Suite
delta 0; no test reads either file. Base d9f2f4b (B2b merged, 2853 passed).

.gitignore, three root-anchored patterns, each enumerated against the tree:
- `/pytest_*.txt` -- ignores pytest_acceptance, pytest_after_merge, pytest_b1,
  pytest_b1b, pytest_b2, pytest_b3, pytest_b3b, pytest_b5s2, pytest_b5s2_v2,
  pytest_b2b (untracked session transcripts in the author's root, as recorded
  in her messages and the manifests' dirty-entry lists);
- `/d3*_out.txt` -- ignores d3_out, d3b_out, d3b_v2_out, d3c_out, d3c_v2_out
  (the d3 measurement dumps);
- `/b4_before.txt` -- the one B4 anchor transcript.
Nothing tracked becomes ignored: `git ls-files` matched by the three patterns
returns no path (the only tracked root .txt is requirements.lock.txt), and
`git ls-files -i -c --exclude-standard` is empty after the change. The three
files the author still keeps in her root (pytest_b5s2.txt, pytest_b5s2_v2.txt,
pytest_b2b.txt) are hers to move; nothing here touches them.

.gitattributes (author decision 2026-09-16: accepted as proposed):
`output/tables/sq2/**/*.csv text eol=lf` and
`tests/baseline/sq2_current/**/*.csv text eol=lf`. Effect on tracked content:
none -- all 15 sq2 CSVs and the 10 baseline copies were already LF in the index
(core.autocrlf=true from the machine config had normalised them), so there is
no renormalisation commit and no content diff. Effect on the working tree: a
one-time `git checkout -- output/tables/sq2 tests/baseline/sq2_current` turns
the CRLF working copies into LF; thereafter the four LF-writing stages (10's
threshold_h3_hls_set.csv, 10b's threshold_h3_hls_set_b999.csv, 10e's
threshold_h3_slopes_summary.csv and threshold_h3_second_threshold.csv, all
written with lineterminator="\n") no longer raise "LF will be replaced by
CRLF", and the plain to_csv writers (CRLF on Windows) keep normalising to LF
on add as before. `-text` was rejected: it would store CRLF for the plain
writers' outputs and turn tracked LF content into diffs on the next final run.

PARKED FINDINGS (register only; not fixed in CL-1):
- sq2_hls.py line 861 writes hls_partB_diag.csv, the per-cell grid diagnostic of
  the mandatory-points stage, into the TEMP directory as an undeclared side
  file. PARKED to the extension tranche (author decision 2026-09-16).
- 10_SQ2_threshold._overall_h3_conclusion classifies the four verdicts
  H3_VERDICT_SUPPORTED, _NO_THRESHOLD, _NO_SLOPE_INCREASE and _INSUFFICIENT and
  never the fifth, H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE, so an outcome with that
  verdict falls out of every count in the OVERALL sentence of the H3 report.
  PARKED, PRIORITY: FIX BEFORE THE 2022/2025 ESTIMATION RUNS -- it is a numbers
  path and gets its own declared batch then, not a hygiene rider (author
  decision 2026-09-16).

CL-1 CLOSED. Batches B1, B1b (dead code), B2, B2b (fig2 keep-fixed; fig3/fig4
code defects), B3, B3b (documentation rot), B4, B4b-1, B4b-2 (structure; SQ2
rest-inventory; test-only symbols), B5 (X-019, X-020, B5a as one declaration
package with the full ledger choreography, commits 43b2e03 / 725a930 / b960e7a /
6092321) and B6 (this entry). SQ2 was declared clean on evidence after B4b-2.
Open beyond CL-1: X-022, X-023, the snapshot_run question, the two parked
findings above, and the ruff configuration.


---

## CL-1.5 — SQ4-residue triage: four author decisions (2026-09-17)

Anchor 0be917d (CL-1 closed, 2853 passed). Two commits:
1. the author's tracking commit **62bd62d** on sq-analysis, made in
   C:\thesis\Code: 288 files added, nothing modified (moves, promotions and
   deletions of never-tracked files). Suite at 62bd62d: 2853 passed, 0 failed
   (author's run).
2. this batch on threshold-cleanup, fast-forwarded onto 62bd62d: 15 script
   deletions, three .gitignore rules, this entry. Code-free for every stage:
   no file under src/ or tests/ changes. Predicted suite delta 0 (static
   evidence below); the acceptance run is the author's, after the ff-merge.

Before: 16 untracked artefact entries under output/
(`untracked_artefacts_ignored: 16` in the 2026-09-16 stage manifests -- the
twelve directories of docs/REPORT_repull.md:38-49 plus four parquets).
After: 0. The next stage runs will record 0 instead of 16.

### Decision 1 -- the SQ4-era evidence is TRACKED under a name without "sq4"

    output/tables/sq4/diagnostics/<x>
 -> output/tables/diagnostics/equity_archive_pre_reconstruction/<x>

The inner `diagnostics/` level is dropped (output/tables/sq4/ held nothing
else). 196 files (195 csv, 1 md; 568,787 bytes), never tracked before, moved
byte for byte. Content: the decision evidence of the equity analysis from
BEFORE the 2026-08-19 reconstruction -- the D1 two-part specification, contract
terms, deductibles, contents take-up, coverage per policy, and the Conley/SHAC
spatial-inference robustness tables. It is NOT case-study material, and no
current stage, figure or test reads it.

HISTORICAL DOCUMENTS KEEP THEIR WORDING. Every mention of
`output/tables/sq4/diagnostics/` in docs/decisions_sq4.md,
docs/preregistration_sq4.md, docs/sq3_results_manifest.md:67,
docs/provenance_inventory.md:67, docs/REPORT_repull.md:49 and
docs/REPORT_data_methods_statusquo.md resolves through the mapping above.
docs/sq2_parked_items.md:36 ("`output/tables/sq4/` folder name is stale") is
closed by this decision; the parked-items file is append-only and is not edited.

Also in the archive, under `h8_mandatory_purchase/` (13 files): the H8 data-gate
record h8_mandatory_purchase_data_gate.md (28,590 bytes, sha256 190be417...5855),
the eleven numbered tables it cites by name (01_flag_lineage.csv ...
11_old_proxy_relationships.csv) and provenance.json -- rescued from
output/tables/diagnostics/h8_mandatory_purchase/ before that folder was deleted
(Decision 3), so that the record does not point at evidence that no longer
exists. The thirteen `_part*` working files of that folder (11.4 MB) were not
rescued. 196 + 13 = 209 files in the archive.

Residue: the EMPTY directory output/tables/sq4/ survived `rmdir` in the author's
tree on 2026-09-17 (an editor held a handle on it). Git does not see empty
directories; it goes with the next machine restart and carries no content.

### Decision 2 -- fifteen scripts DELETED

scripts/sq4_*.py (14 files) and scripts/draw_sq4_presentation.py, 15,164 lines
(15,015 + 149, as counted by git).
None was runnable at 0be917d: all fourteen call `prepare_analysis_universe` on
11_SQ3_equity.py, which has not defined it since the reconstruction (it lives in
sq3_equity_compat.py and 11c only), and eleven of them call symbols that are
absent from all of src/ (build_d1_samples, _d1_design, D1_PRIMARY,
build_ccs_sample, breusch_pagan, reset_test among them); the presentation driver
replays the `_SQ4_TAB` / `_sq4_read` cells that src/13_figures.py:9401-9404
records as gone. Static evidence; none was executed. No test bound them -- their
tests went with 173fcf2 (2026-08-14). Their OUTPUTS, the spatial-inference
tables included, are preserved by Decision 1; the CODE is recoverable from git
history at 0be917d.

THIS ENTRY SUPERSEDES docs/decisions_sq4.md:2148-2150 ("`scripts/sq4_*.py` and
`output/tables/sq4/diagnostics/` likewise: they are the record of decisions
taken while the analysis was SQ4, and frozen provenance strings name them").
The scripts are gone; the outputs live at the Decision-1 path. That sentence
stays as written, as a dated record.

Every remaining textual hit on the fifteen names (repo-wide, all extensions),
all inert and none edited: docs/decisions_sq4.md:615, 667, 1150, 2148;
docs/preregistration_sq4.md:962; docs/figure_pipeline_freeze_2026-08-17.md:139;
docs/FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md:343, 481, 884, 1014;
docs/REPORT_data_methods_statusquo.md:73, 1484, 2880, 2917, 2931, 3238, 3239,
3276, 3278-3291 (its file inventory lists the scripts as of its own date);
output/tables/diagnostics/equity_reconstruction/equity_reconstruction_report.md:312
(a frozen receipt). Zero hits in src/, tests/, the other scripts and the config
files. tests/test_sq2_cleanup.py:195-196 globs scripts/**/*.py for its
absence-lock scan; deleting scripts only shrinks its target list.

scripts/equity_2022_audit/ is NOT SQ4 residue -- it carries the 2022-extension
audit adopted on 2026-08-25 -- and is untouched.

### Decision 3 -- the remaining untracked entries

DELETED (never tracked, NOT recoverable from git; no tracked code or test read
any of them): output/tables/diagnostics/ crs_2024_vintage, crs_mapping,
h8_mandatory_purchase (after the Decision-1 rescue), h9c_snapshot_alignment,
mlp_hotspots, nfip_community_status_2024; output/tables/sq3/diagnostics; the
three bulk files of nfip_sfh_denominator_audit (05_denominator_uncertainty.csv,
input/input_b25032_{2023,2024}.parquet); and
output/tables/sq1/response/fiar_response_slope_residuals.parquet. The audit
documents docs/11_crs_*, docs/11_h9c_april_vs_december_*,
docs/11_multiple_loss_* and docs/11_nfip_community_* keep their wording; the
tables they describe no longer exist.

TRACKED (in 62bd62d): output/tables/diagnostics/ h9_politics (2 files),
h9c_utah (21), nri_eal_equity_audit (23), nfip_sfh_denominator_audit (30 of 33),
and sq2_trim_sse_profile_{CER,CDI,DII}.parquet -- the last three close
docs/REPORT_data_methods_statusquo.md:2872 ("IMPLEMENTED, NOT MATERIALISED").
209 + 2 + 21 + 23 + 30 + 3 = 288.

IGNORED from now on (.gitignore, this batch; the rules sit below the
`!output/tables/**/*.parquet` rescue because a later rule wins):
- output/tables/sq1/response/fiar_response_slope_residuals.parquet -- 09c
  rewrites it on every run and nothing reads it; the citable form is the tracked
  fiar_response_slope_diagnostics.csv beside it. One inert mention remains:
  tests/baseline/sq2_current/MANIFEST.json:23 lists the path as a `??` dirty
  entry of its capture date.
- the three bulk denominator-audit files above -- a re-run of
  scripts/nfip_sfh_denominator_audit.py or scripts/sfh_denominator_fetch_b25032.py
  writes them again, and they stay out.

### Decision 4 -- case studies KEPT unchanged; the elimination option is recorded

src/14_casestudies.py and src/14b_casestudies_robustness.py stay. Recorded for
the FIGURE SERIES: elimination is a figure batch, not a deletion. Its scope is
2 stages (2,148 + 478 = 2,626 lines), 2 test files (24 tests), 20 tracked artefacts (18 under
output/tables/casestudies/fl_az_il/ plus the two *_flazil.csv that 14 writes
into output/tables/sq1/response/), the primary-pass stage list at
src/core_io.py:395-396 with tests/test_pass_safety.py:272-273, and the three
dependent figures sq3_fl_az_il_national_distribution,
sq3_risk_vs_burden_normalisation and sq3_fl_az_il_fiar_level_comparison
(registry, declared sources, drawing blocks, figures manifest, and the five
cases at tests/test_figure_input_contracts.py:509-521, which assert the files
exist). It would remove the legacy-H4 51-state FIAR-rank vs flood-EAL
correlation and the state-level tsunami robustness from the thesis. Everything
involved is tracked, so git history suffices for recovery -- unlike the
Decision-3 deletions.

### Markers (not fixed here; fixed by whichever tranche next touches the file)

- M-1 tests/capture_sq2_baseline.py:241 -- the rationale "This repository lives
  inside a OneDrive..." is outdated since the 2026-09-17 move of the author's
  tree to C:\thesis\Code; the "OneDrive sync" hint in the error text at :288 is
  the same family.
- M-2 scripts/equity_2022_audit/a00_issue_log.py:29 -- records the observed
  `C:\Users\User\OneDrive - ...\FimaNfipPoliciesV2.parquet` NFIP_PATH; a dated
  observation of a path that no longer exists in any form.
- NOT markers: the OneDrive-relative paths in
  output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/*.json
  are historical provenance and stay as recorded.

Lesson recorded for future command manifests: a negative-check pattern must be a
full path, not a fragment -- the `_part` fragment in the 2026-09-17 staging check
matched 47 legitimate archive files (the D1 two-part tables) and had to be
cleared by inspection.

## H2A-BREADTH — descriptive breadth of the H2a policy loss (2026-10-19)

Added AFTER the H2 results were known, and descriptive only. The preregistered
H2a verdict (Entry 5, D-A) is not re-decided: 2023→2024 stays "not supported".

Why: the H2a mean (1.31 %) sits in an interval spanning zero although the
insured stock fell. `scripts/sq2_h2a_breadth.py` first reproduces 10b's CER
mean and interval (tolerance 1e-9), then reports the share of units and counties
that lost or gained policies, the gross losses and gains, and the county whose
exclusion moves the policy-weighted mean most, with the mean and its county
block interval without that county (10b's bootstrap function, draws and seed).
The county is found by the data, not named in the code.

Use in the thesis: context for the H2a result and an appendix table; never a
second verdict. A cause for the influential county (e.g. a flood-map revision)
may be named as coinciding in time, not as tested.

## D7 FINDING refined — the nonpar=2 bandwidth degenerates for two different reasons (2026-10-26)

Refines, does not edit, the D7 entry "FINDING — Hansen's distributed nonpar=2
degenerates on this data". Its "Confirmed cause: the procedure is not
scale-equivariant" was measured on the specifications without controls, the only
ones at the time (D2), and is the cause only in the specifications with
censoring controls (D-E). No code, test or artefact changed with this entry.

1. Without controls (the six `bivariate` cells). x_t = (1, q_t), so the regime
   difference delta_hat'x_t is linear in q_t and r1 = (delta_hat'x_t)^2
   (thr_est.R naming) is an exact quadratic in q_t. The quadratic fit inside the
   plug-in step leaves residuals at rounding level (sige 2.5e-36 to 2.1e-31), so
   the second bandwidth is numerically zero (FIAR: 8.96e-37 CER, 6.89e-34 CDI,
   3.92e-36 DII) at any scale. Rescaling q by 100, the check Hansen suggested by
   email (2026-08), leaves one unit in the band at both scales; the measured
   ratios (4.6e4, 1.2e8, 4.6e6) are ratios of rounding noise, not the 1e10 the
   formula implies. Source:
   output/tables/sq2/diagnostics/eta_bandwidth/sq2_eta_bandwidth_{CER,CDI,DII}.csv,
   columns hansen_plugin_bandwidth[_qx100], hansen_plugin_n_in_band,
   plugin_sige[_qx100], hansen_plugin_bandwidth_ratio[_exact]. The same exact
   quadratic is what withdrew the CV bandwidth on 2026-08-21 (HLS Part D, item 2).

2. With censoring controls (the six `censoring_controls` cells; primary for CDI
   and DII). delta_hat'x_t contains the controls, r1 is not quadratic in q_t and
   sige is genuine. Here the D7 diagnosis applies:
   hband = sige / (4 f (m2 + (m1 + 2 m2 q_hat) f'/f)^2) scales with the fifth
   power of the unit of q, so q -> 100 q multiplies hband by 100^5 = 1e10 exactly
   (sige is invariant; f, f', m1 and m2 rescale). FIAR cells, q as a proportion:
   1.92e-10 (CER), 1.92e-11 (CDI), 5.00e-10 (DII)
   (threshold_h3_summary.eta_diagnostic_nonpar2_bandwidth). Each band holds
   exactly one unit, the unit at tau_hat (counted 2026-10-26 from
   data/processed/threshold_h3_panel_{CER,CDI,DII}_FIAR_censoring_controls.parquet;
   not a pipeline artefact). In percentage points the same formula would give
   1.92, 0.19 and 5.00 pp, the last wider than the admissible range (about
   0.37-2.38 %). These pp values follow from the scaling law and were NOT run:
   sq2_eta_diagnostics.py reads the bivariate cells only.

Consequence. Scale invariance, which Hansen's reply named as the intention,
holds for the pilot bandwidth, for the NW ratio at a fixed bandwidth and for the
quadratic estimator (the last two asserted in tests/test_sq2_eta_diagnostics.py),
but not for the second-stage plug-in bandwidth. The rescaling check rules out
units as the cause only in the bivariate cells. Thesis text: Appendix E.2
("First, the scale factor") and E.4 ("The scale factor in Hansen's set", "The
bandwidth in the grid bootstrap") state both causes; the earlier draft sentence
that re-estimating on a rescaled variable ruled out the units held for the
bivariate cells only and is withdrawn.

Open (author decision): extend sq2_eta_diagnostics.py to the censoring_controls
cells, so that the pp values above become a run artefact rather than a derivation.

## CER-FLOOR — the net policy loss rate keeps the ten-policy floor in the baseline year (2026-11-03)

Author decision 2026-11-03, after the code review. Preregistration §2 says
"CER is exempt and stays on the baseline year", but 10_SQ2_threshold built
the CER sample on 07b's in_fiar_panel, which admits a unit that reaches ten
policies in EITHER year. A unit below ten in the baseline year then entered
only if it grew to ten or more in the later year, so each such unit had a
negative CER by construction: the rule selected on the outcome (491 units in
2023→2024, 483 in 2024→2025).

- Primary: units with at least ten policies in the baseline year and a
  finite FIAR (CER_BASELINE_FLOOR); full exits stay in, as preregistered.
- Sensitivity (10b): no floor, every unit with at least one baseline policy
  and a finite FIAR (row CER_no_baseline_floor of the H2 table, variant
  cer_no_baseline_floor of the H3 battery).
- Code adfcf8f and 175b1e3, re-run a64f572; old-versus-new comparison in
  docs/evidence/cer_floor_20261103/.

Effect: only CER rows moved, plus 10b's imposed_cer_tau rows, which use the
CER threshold. H2a 2023→2024: 1.37 % (−1.43 to 3.06), not supported, as
before (the H2A-BREADTH entry quotes the earlier 1.31 %). H3 for CER
2023→2024: threshold 0.99 %, not supported, as before. H3 for CER
2024→2025: supported before, now not supported (threshold 2.21 %). New in
2023→2024: H3 holds for CER under the mean-premium FIAR (10b choi_fiar) and
with poverty as threshold variable (both specifications); neither holds in
2024→2025.
