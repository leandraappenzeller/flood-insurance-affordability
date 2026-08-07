# Bootstrap p-value calibration — slope-change and level-jump tests

**Item 3.** The concern: the county-block bootstrap distribution of Δβ (and of the
level jump δ) is centred on the **observed estimate**, not on the null, so the
primary plus-one p on the raw draws is a CI-inversion, not a null-centred test.
We therefore compute a **null-recentred** p alongside it and **measure both under
a null**, rather than choosing by which gives significance.

> **Read this document with its date in mind.** The simulation below measured the
> **two-sided** forms of both methods, which is what the slope test was when it
> ran. The confirmatory slope test has since become **one-sided** — see
> [§ After the one-sided switch](#after-the-one-sided-switch) at the end, which
> states exactly what the table below does and does not license. The level-jump
> test is unaffected: it is still two-sided.

## The two methods

- **Primary: plus-one percentile**, `_plus_one_bootstrap_p(draws, 0, side=…)`.
  - `side="two_sided"` = `2·min((1+#{draw≤0}), (1+#{draw≥0})) / (1+n)` — LEVEL JUMP.
  - `side="greater"` = `(1+#{draw≤0}) / (1+n)` — the CONFIRMATORY SLOPE test.
  - `side="less"` = `(1+#{draw≥0}) / (1+n)` — its exploratory downward mirror.
- **Secondary: null-recentred**, `_centered_bootstrap_p(draws, est_hat, side=…)`
  = `(1 + #{|draw − est_hat| ≥ |est_hat|}) / (1 + n)` two-sided, and the
  corresponding single-tail counts for `"greater"` / `"less"`.

Both are written to `threshold_h3_summary.csv`
(`slope_change_p_centered_one_sided`, `level_jump_p_centered_two_sided`); the
primary convention (`*_p_raw_*`, and the Holm-corrected `*_p_holm_*`) is
**unchanged in form** — only the side of the slope columns moved.

## Null simulation

No-threshold DGP with county-correlated errors:
`y_i = 0 + 0.5·q_i + u_{county(i)} + e_i`, `u ~ N(0, 0.7²)` per county,
`e ~ N(0, 1²)`, `q ~ U(0.001, 0.03)`, N = 800 tracts, 40 counties, n_boot = 150,
150 simulations, seed 20240724 (`scratchpad/calib_null.py`). A well-calibrated
two-sided test rejects ≈ 0.05 under H₀.

All four rows below are **two-sided**.

| test / method | reject @ 0.05 | mean p | median p |
|---|---|---|---|
| slope — plus-one (primary) | **0.000** | 0.634 | 0.623 |
| slope — centred (secondary) | **0.000** | 0.556 | 0.563 |
| level — plus-one (primary) | **0.013** | 0.589 | 0.609 |
| level — centred (secondary) | **0.027** | 0.379 | 0.368 |

## Reading

- **Neither method over-rejects.** Both are *conservative* under a null with
  genuine county correlation (reject rates ≤ nominal 0.05, mostly 0). The
  county-block bootstrap propagates the county random effect into the resampling
  spread, which widens the distribution and makes the tests cautious.
- The primary plus-one p is therefore **not** producing spurious significance in
  this setting; if anything it is **under-powered**.
- The centred method is slightly **less** conservative (level: 0.027 vs 0.013;
  lower mean/median p) while still within nominal — so it would add a little power
  without inflating the false-positive rate.

## Decision (Leandra, 2026-07-24): report both, require agreement

Both p-values are **co-primary**. Both are Holm-corrected over their family and
written to the summary CSV (`*_p_raw_*`, `*_p_centered_*`, `*_p_holm_*`,
`*_p_centered_holm_*`). A slope/level shift counts as **supported only when BOTH
methods reject** at `H3_ALPHA`; when they disagree, the outcome is not supported
and the disagreement is flagged (`slope_change_methods_agree`,
`level_jump_methods_agree`) in the CSV and console. Because both are conservative
under the null, requiring agreement is the more cautious rule and cannot
manufacture significance.

The existence test (Test 1) is unaffected: its bootstrap already simulates a
proper null (wild sup-LM), so the recentring problem does not arise there.

## After the one-sided switch

The confirmatory slope test is now **H₀: Δβ ≤ 0 vs H₁: Δβ > 0** and its Holm
family is corrected on the one-sided p-values (`slope_change_p_*_one_sided`). The
"report both, require agreement" rule above carries over unchanged — both methods
simply take the same `side="greater"`.

**What the simulation above still licenses.** The mechanism it measured is the
county-block bootstrap's *spread*: the county random effect widens the resampling
distribution, which is what made both methods conservative. That mechanism is a
property of the resampling, not of which tail is read, so it applies to the
one-sided p-values too, and there is no reason to expect the switch to have
introduced over-rejection.

**What it does not license.** A number. The one-sided rejection rate under the
null was **not re-measured**, and it is not derivable from the table: a one-sided
test at 0.05 reads a 5 % tail where the two-sided test reads two 2.5 % tails, so
the one-sided rate is *not* half of the two-sided rate, and the two-sided slope
row is 0.000 anyway — a floor that pins nothing. **Do not cite the table above
for the one-sided test.**

The regression guard in `tests/test_threshold_h3.py`
(`test_null_calibration_neither_method_over_rejects`) now runs on the one-sided
p-values and asserts only the absence of *gross* over-rejection. Re-running the
full 150-simulation study on `side="greater"` would replace this section with a
measured row; the script that produced the table (`scratchpad/calib_null.py`) is
not in the repository, so that re-run has to rebuild it.

**Open item.** Re-measure the one-sided rejection rate before the one-sided slope
p-values are cited as calibrated rather than merely conservative-by-inheritance.
