# Bootstrap p-value calibration — slope-change and level-jump tests

**Item 3.** The concern: the county-block bootstrap distribution of Δβ (and of the
level jump δ) is centred on the **observed estimate**, not on the null, so the
primary two-sided plus-one p — `2·min(F≤0, F≥0)` on the raw draws — is a
CI-inversion, not a null-centred test. We therefore compute a **null-recentred**
p alongside it and **measure both under a null**, rather than choosing by which
gives significance.

## The two methods

- **Primary (unchanged): plus-one percentile**, `_plus_one_two_sided_p(draws, 0)`
  = `2·min((1+#{draw≤0}), (1+#{draw≥0})) / (1+n)`.
- **Secondary (added): null-recentred**, `_centered_bootstrap_p(draws, est_hat)`
  = `(1 + #{|draw − est_hat| ≥ |est_hat|}) / (1 + n)`.

Both are written to `threshold_h3_summary.csv`
(`slope_change_p_centered_two_sided`, `level_jump_p_centered_two_sided`); the
primary convention (`*_p_raw_two_sided`, and the Holm-corrected `*_p_holm_*`) is
**unchanged**.

## Null simulation

No-threshold DGP with county-correlated errors:
`y_i = 0 + 0.5·q_i + u_{county(i)} + e_i`, `u ~ N(0, 0.7²)` per county,
`e ~ N(0, 1²)`, `q ~ U(0.001, 0.03)`, N = 800 tracts, 40 counties, n_boot = 150,
150 simulations, seed 20240724 (`scratchpad/calib_null.py`). A well-calibrated
two-sided test rejects ≈ 0.05 under H₀.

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

## Recommendation / open decision

Because the change would alter the **primary** p-value convention, it is **not**
applied automatically. Both p-values are reported; the primary remains the
plus-one percentile p. **Decision pending Leandra's review** — see the question
raised alongside this commit.
