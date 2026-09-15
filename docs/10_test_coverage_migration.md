# SQ2/H3 test coverage — migration map for the D4 equal-tract refactor

**Purpose.** Before any legacy test is deleted, account for every behaviour it
covered. Three categories, and **category 3 must be empty** for the migration to
be considered complete.

**Scope.** `tests/test_threshold.py` (43 tests) and `tests/test_threshold_h3.py`
(~140 tests), audited against the post-D4 module. H2 tests are in scope only to
confirm they are untouched.

**Status of this document.** Written *before* deletion. Category 3 is empty as
recorded below; the entries that would otherwise have fallen into it are listed
in § 4 with the new test that now carries them.

---

## 1. Obsolete — behaviour intentionally removed, tests DELETED

Each line names the removed machinery and the decision that removed it.

| test class / test | machinery | removed by |
|---|---|---|
| `TestSupLMClusterCorrection` (1) | cluster-robust sup-LM cross-term correction | Stage 1 — Hansen's per-observation formula is exact at tract level, so the correction has nothing to correct |
| `TestClusterRobustVcovAgreesWithLiteralBootstrap` (1) | CR1 cluster sandwich | Stage 3 — HC0 replaces it; `cluster_robust_vcov` is now dead code |
| `TestClusterRobustVcovVectorised` (1) | vectorised cluster meat | same |
| `TestClusterTauCIFromJointBootstrap` (2) | pairs-cluster percentile CI for tau | Stage 2 quarantine + pairs bootstrap deleted |
| `TestBootstrapThresholdAndSlope` (5) | `bootstrap_threshold_and_slope` | pairs bootstrap deleted |
| `TestLevelJump::test_bootstrap_returns_level_jump_fields` (1) | bootstrap level-jump fields | Stage 4B — discontinuity is descriptive, no bootstrap |
| `TestLevelJumpFamily` (3) | level-jump Holm family | Stage 4B — no Holm family for the discontinuity |
| `TestCenteredBootstrapP` (9) | co-primary null-recentred p | Stage 4A — one analytic HC0 p, no co-primary pair; `_centered_bootstrap_p` deleted 2026-08-08 |
| `TestClassifySlopeShape` (12) | significance-gated shape classifier | Stage 5 — no inferential categoricals |
| `TestNarrativeConsistency` (3) | verdict↔shape-label consistency | same — the shape label no longer exists |
| `TestJointBreakVerdict` (1) | `H3_VERDICT_NO_SLOPE_CHANGE` ("decomposition inconclusive") | Stage 5 — four verdicts |
| `TestAssignVerdict` — 9 of 15 | `CONTRADICTED`, `LEVEL_ONLY`, `WEAK`, the exploratory mirror, 6-branch precedence | Stage 5 |
| `TestSingularPlural::test_single_contradiction_is_singular` (1) | "contradicted" narrative | Stage 5 |
| `TestWeakIdFlags` — 5 of 9 | wide-CI, too-few-counties, bootstrap-failure, multimodality (×3) | Stage 5 / §16 — all depended on the pairs bootstrap or on county counts |
| `TestEtaHatSq::test_close_to_sighat_under_homoskedasticity_wls` (1) | WLS tilde-space eta² | Step 3 — eta² is Hansen's unweighted formula |
| `TestW6RegimeResidualDiagnostics` — 4 of 14 | weighted hat matrix, `weighted_vif` (×3) | Step 3 / §17 — diagnostics are ordinary OLS |
| `TestCollinearityDiagnostic` — 2 of 11 | "weights change the correlation", "states its weighting" | §19 — every specification is equal-tract |
| `TestPlusOneOneSided::test_mirror_is_the_opposite_tail`, `..._two_sided_is_recoverable...` (2) | the exploratory downward mirror | Stage 4A — no downward confirmatory family |

**Total deleted: ~63.** No behaviour in this table survives in the code, so none
of it can be "migrated" — deleting the tests is the only honest option, and the
raw count drops accordingly.

---

## 2. Surviving behaviour — MIGRATED to a current test

| behaviour | old test | now covered by |
|---|---|---|
| concentrated SSE == brute-force loop | `TestIncrementalConcentration` | same class, signatures updated (`fit_regime_ols`, no `w`) |
| sup-LM agrees with an independent Wald | `TestLMAgreesWithIndependentWald` | same class, updated |
| tau_hat recovers a known break | `TestKnownThresholdRecovery` | same, plus `test_sq2_threshold_grid.py::TestCapBehaviour` |
| existence rejects with / does not reject without a break | `TestKnownThresholdRecovery`, `TestNoThresholdNull` | **`test_sq2_existence.py::test_power_a_real_break_beats_a_flat_null`** + migrated originals |
| Hansen sup-LM algebra | *(previously untested against R)* | **`test_sq2_existence.py::TestSweepMatchesHansensLoop`** (new, incl. `dur_john.dat`) |
| bootstrap construction (refit, recompute, per-observation multiplier) | *(previously untested)* | **`test_sq2_existence.py::TestBootstrapConstruction`** (new) |
| plus-one p estimator, all sides | `TestPlusOneP`, `TestPlusOneOneSided`, `TestPlusOnePSignRegimes` | migrated — `_plus_one_bootstrap_p` is still live for H2 |
| eta² close to sighat, LR equivalence, kernel fallback, regime difference | `TestEtaHatSq`, `TestEtaHatSqG2Fallback` | same classes, `w` dropped |
| discontinuity arithmetic, location invariance | `TestSlopeInference::test_discontinuity_arithmetic_no_noise`, `TestLevelJump::test_delta_location_invariant` | migrated onto `regime_relationship` |
| one-sided slope p behaviour | `TestSlopeInference::test_one_sided_p_small_when_beta2_clearly_above_beta1` | migrated onto `regime_relationship` |
| verdict precedence (4 branches) | `TestAssignVerdict` — 6 of 15 | **`test_sq2_stage2_is_quarantined.py::test_every_verdict_is_reachable_without_any_interval`** + migrated remainder |
| weak-ID: clean case, grid boundary, flat profile, thin regime | `TestWeakIdFlags` — 4 of 9 | same class, reduced signature |
| summary schema | `TestSummarySchema` | migrated to the Stage-5 columns; **plus `test_sq2_stage2_is_quarantined.py::TestNoFinalCiLabelInThesisFacingOutput`** |
| Holm mechanics | `TestHolmCorrection` | unchanged (function untouched) |
| family sizes surface in the CSV | `TestUnsupportedRetentionAndFamilySize` | migrated to the two fixed families |
| descriptive slope pattern | `TestSlopePattern` | migrated; the one test referencing the deleted classifier rewritten |
| grid construction | *(thinly covered)* | **`test_sq2_threshold_grid.py`** (33 tests, new) |
| tract-level input integrity | *(not covered)* | **`test_sq2_tract_inputs_frozen.py`** (14, new) |
| one row per tract, no pooled aggregate | *(not covered)* | **`test_sq2_h3_is_tract_level.py`** (17, new) |
| residual diagnostics, regime VIF | `TestW6RegimeResidualDiagnostics` — 10 of 14 | same class, unweighted definitions |
| collinearity diagnostic | `TestCollinearityDiagnostic` — 9 of 11 | same class, `_vif` / `_regime_slope_se` |
| sample rules, filters, estimand labels, HBS, terciles, re-geocoding, aggregation, thin-sample error, no-plotting guard | `TestOutcomeBaseFilters`, `TestSampleDefinition`, `TestRealisedEstimand`, `TestComputeHBS`, `TestIncomeTercileSingleSource`, `TestRegeocodingFlag`, `TestAggregateOutcomeYear`, `TestThresholdSampleTooThin`, `TestControlExclusionDecomposition`, `TestUnitConversion`, `TestLRCriticalValue`, `TestEmptyControlDesign`, `TestFullySwitchingSpec`, `TestW6NoFiguresInTheThresholdStage` | **unchanged** — none touches weighting, clustering or the retired inference |
| H2 rule, family, schema | `TestH2VerdictRule`, `TestH2Family`, `TestH2OutputSchema` (13) | **unchanged, deliberately** — H2 is out of scope |

---

## 3. Relevant behaviour that would become untested

**EMPTY.**

---

## 4. The four entries that would have landed in § 3, and what saves them

These are the cases where the old test is deleted but the *behaviour* it
protected still exists. Each is explicitly re-covered:

1. **"a threshold search must not be re-run when tau is imposed."** Was implicitly
   covered by the pairs-bootstrap tests. The bootstrap is deleted, and the
   imposed-tau path is a *separate bug fix* → new focused regression test,
   `tests/test_sq2_imposed_tau.py`.
2. **"the existence statistic must not be zero / must be a proper p."** Was carried
   by the three-branch tests → `test_sq2_existence.py::test_plus_one_convention_and_its_floor`.
3. **"tau's uncertainty is reported somewhere."** Was `TestClusterTauCIFromJointBootstrap`.
   **NOW COVERED (2026-08-08), obligation closed.** Decision D6 approved Hansen's
   heteroskedastic LR confidence set with the quadratic nuisance scale, so this is
   a real coverage obligation again and is met by:
   - `tests/test_threshold.py::TestStage2bHansenLrConfidenceSet` — requirements
     A–K: the literal `[1, q, q^2]` fits, `eta = g2/g1`, the LR algebra, the
     critical value, `tau_hat` always accepted, bounds = min/max of the accepted
     candidates, a disconnected set kept disconnected, the full-support flag, a
     clean Stage-2b-only failure, no kernel/bandwidth artefact anywhere in the
     scale, and that no deciding function reads a Stage-2b field.
   - `tests/test_sq2_imposed_tau.py::TestStage2bIsTheSameProcedureInBothFiles` —
     requirement L: 10b's free variant reproduces the primary set bit-for-bit,
     10b owns no second implementation, and an imposed tau gets no interval.
   - `tests/test_sq2_stage2_is_quarantined.py` — unchanged in purpose: the set is
     now reported, and still decides nothing.
4. **`TestSmokeRegression` frozen values (5).** The frozen tau_hat / existence p /
   slope p describe the pre-D4 estimator and cannot survive. They are NOT deleted
   silently: the guard stays and is **re-frozen from the author's canonical run**,
   not from any agent-run smoke value. Until then the class is marked `xfail(strict)`
   with the reason, so it cannot pass vacuously.

---

## 5. Not a coverage question, recorded here to avoid confusion

`cluster_robust_vcov` and `_centered_bootstrap_p` both lost their last caller in
`src/`, and both lost their tests.

- **`_centered_bootstrap_p` is DELETED** (2026-08-08). It was the null-recentred
  half of a co-primary pair with the plus-one percentile p; the confirmatory
  slope test is now the analytic one-sided HC0 test of Stage 4A, which has no
  bootstrap distribution to recentre, so the pair has no second member left.
- **`cluster_robust_vcov` is RETAINED** (2026-08-08), with a banner saying
  outright that nothing in the primary H3 path calls it and that its presence is
  not evidence the analysis clusters anything. It is kept only because the SQ3
  dependence decision (D-E3 / D-2D) is still open and would need exactly this
  estimator if it lands on clustering. Delete it once that decision is recorded.
  **DELETED 2026-09-16 (CL-1 B1, decision 6b)**: the condition had expired - D-E3
  struck 2026-07-30, D-2D superseded by D-E9 2026-08-11.

`_plus_one_bootstrap_p`, `describe_slope_pattern` and `_weighted_corr` remain
live and keep their tests.
