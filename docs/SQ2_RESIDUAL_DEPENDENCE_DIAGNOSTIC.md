# SQ2 — RESIDUAL DEPENDENCE DIAGNOSTIC

**DIAGNOSTIC ONLY — DOES NOT ALTER H3 INFERENCE.**

> ## `ASSUMPTION / LIMITATION DIAGNOSTIC — NOT AN ESTIMATOR-SELECTION TEST`
>
> Nothing in this report selects, switches or justifies an estimator. Under
> `docs/decisions_sq2.md` D7 (2026-08-10) the author fixed primary H3 inference to
> Hansen's independent-observation heteroskedastic framework, **because his
> distributed procedures supply no county-cluster version of the
> unidentified-threshold inference** — not because the dependence measured below
> is absent. It is present. What it produces is a **limitation**:
>
> *Residual within-county dependence remains detectable after fitting the
> threshold model. Primary threshold inference nevertheless follows Hansen's
> independent-observation heteroskedastic framework; the reported inferential
> uncertainty may therefore be understated if this dependence is material.*
>
> This report does not claim independence was verified, does not claim Moran's I
> tests independence, does not claim clustering is unnecessary, and does not treat
> CDI's and DII's smaller values as negligible.

| | |
|---|---|
| Question | After fitting the current bivariate two-regime threshold model separately for CER, CDI and DII at each outcome's own τ̂, is there evidence of residual within-county dependence? |
| Date | 2026-08-10 |
| Repository | branch `sq-analysis`, HEAD `a0b5c82`, working tree dirty (29 modified SQ4 outputs, unrelated) |
| Script | [`scripts/sq2_residual_dependence_diagnostic.py`](../scripts/sq2_residual_dependence_diagnostic.py) |
| Table | [`output/tables/diagnostics/sq2_residual_dependence.csv`](../output/tables/diagnostics/sq2_residual_dependence.csv) |
| Diagnostic interpreter | Python 3.14.6 (**not** the 3.12.13 conda environment that produces thesis artefacts) |
| Packages | `libpysal` 4.15.0, `esda` 2.10.0, numpy 2.5.0, scipy 1.18.0 |

**Nothing in the analysis was modified.** `hc0_vcov`, the sup-LM wild bootstrap, the wild-bootstrap
multiplier structure, the threshold grid, the slope test, the Hansen LR confidence set, the Holm
corrections, the H3 verdict, `DEPENDENCE_ASSUMPTION` and every primary and robustness artefact are
untouched. No canonical stage reads this diagnostic.

**Two environment notes, disclosed.** (1) `libpysal` and `esda` were **not installed**; on your
explicit authorisation they were installed into the **Python 3.14.6 diagnostic shell only**. The conda
`python_course` 3.12.13 environment that produces thesis artefacts was not touched, so
`environment.yml` and `requirements.lock.txt` remain accurate for it. (2) The whole diagnostic
therefore ran on 3.14.6, not on the artefact-producing interpreter.

---

## 0. A HARD BLOCKER FOUND WHILE RUNNING THIS DIAGNOSTIC — **SINCE FIXED**

> **RESOLVED 2026-08-10.** `src/10_SQ2_threshold.py` could not run to completion when this diagnostic
> was first written; it raised before any estimation. The cause is recorded below because it explains
> the first run's Connecticut exclusion. It was repaired by
> `sq2_core.aggregate_outcome_year_ct_harmonised`, and **every number in sections A, D and E is now
> from the FULL national sample including Connecticut** (`ct_planning_region_tracts_excluded = 0`).

Reproducing the current model required calling `main()`'s own assembly. It fails:

```
RuntimeError: CER denominator divergence: 282 of 25,505 tracts have n_policies
(from fiar_tract_B19013_2023.parquet, built by 07_acs_nfip_match.py)
!= n_policies_basecheck (fresh aggregate of nfip_sfh_analysis.parquet) for 2023, tolerance 0.
    example: tract 09190010101  fiar_tract=57  fresh aggregate=nan
```

The guard is [`_assert_cer_denominator_agrees`](../src/10_SQ2_threshold.py#L1427), raised from
[`assemble_outcomes`](../src/10_SQ2_threshold.py#L1534).

**Verified cause — measured, not inferred.** I re-ran the merge directly:

| quantity | value |
|---|---|
| divergent tracts | **282** |
| of which Connecticut planning-region GEOIDs (`09110`–`09190`) | **282** |
| of which non-Connecticut | **0** |
| for which the fresh NFIP aggregate is `NaN` | **282** |
| CT planning-region rows in `fiar_tract_B19013_2023.parquet` | **282** |

`07_acs_nfip_match.py` applies `core_geo.harmonize_ct_tracts` to the tract key
([07:1562](../src/07_acs_nfip_match.py#L1562)), so `fiar_tract` carries **planning-region** GEOIDs.
`sq2_core.aggregate_outcome_year` re-aggregates raw NFIP, which still carries **legacy** CT GEOIDs,
and never renames. `grep -rn "harmonize_ct_tracts" src/` returns four call sites — `07`, `09b`,
`10_SQ2_indicators` and `core_geo` internally. **`10_SQ2_threshold.py` and `sq2_core.py` are not among
them**, and `core_geo`'s own docstring names only two consumers ("07 … and 10_SQ2_indicators.py"). The
SQ2 *threshold* path is the one NFIP-aggregating path with no CT rename.

**Classification:** `VERIFIED ISSUE` — TYPE A technical defect, and a **P0 blocker on the SQ2 re-run**
that my previous readiness audit ranked as the project's top priority. The guard is doing exactly its
job: it fires rather than silently mis-joining, which is why the counting-unit correction of
2026-07-28 built it.

**Consequence, now historical.** The script attempts the full sample first and falls back only if the
guard fires. Before the repair it fell back, excluding 282 CT tracts; after the repair the first
attempt succeeds. Including the previously missing ~1 % of tracts moved the statistic in the fourth
decimal place at most (CER +0.188102 → +0.187994, CDI +0.063536 → +0.062689, DII +0.020764 →
+0.020745) and changed no conclusion. The fallback branch is retained so a future recurrence is
visible rather than silent.

---

## A. EXECUTIVE CONCLUSION

**CER.** Residual Moran's I = **+0.187994** on 25,505 tracts in 2,014 counties at τ̂ = 0.010030. No
permutation out of 999 produced a statistic as extreme (p ≤ 0.001; permutation z = +88.3). There is
evidence of substantial residual within-county dependence under the project's county-block
neighbourhood definition, and the threshold model removes essentially none of the within-county
structure present in raw CER (I falls from +0.188445 to +0.187994, a 0.2 % reduction).

**CDI.** Residual Moran's I = **+0.062689** on 23,462 tracts in 1,924 counties at τ̂ = 0.010084.
p ≤ 0.001, permutation z = +23.3. There is evidence of residual within-county dependence, smaller in
magnitude than CER's. The model removes a small part of the raw structure (+0.066258 → +0.062689, a 5.4 %
reduction).

**DII.** Residual Moran's I = **+0.020745** on 23,462 tracts in 1,924 counties at τ̂ = 0.008266.
p ≤ 0.001, permutation z = +7.57. There is evidence of residual within-county dependence, smaller
again but still clearly distinguishable from the permutation null. The model removes 2.9 % of the raw
structure (+0.021330 → +0.020745).

**All three outcomes point the same way**, differing in magnitude rather than direction, so this is
**not** Case C.

---

## B. THE EXACT EXISTING IMPLEMENTATION

### B.1 Which function the H3 path actually reaches

`estimate_outcome_h3` calls `core_stats.morans_i_block_residuals(fit["resid"], c)` at
[10_SQ2_threshold.py:2775](../src/10_SQ2_threshold.py#L2775), where `c = sub["cluster"]`
([:2650](../src/10_SQ2_threshold.py#L2650)) and `df["cluster"] = df["county5"]`
([:3352](../src/10_SQ2_threshold.py#L3352)). Its results land in the summary as
`resid_moran_{I,E,z,p}`. The surrounding comment states its status explicitly:

> "Since D4 this is a MEASURED CAVEAT, not a justification: the primary analysis assumes independent
> tracts (`DEPENDENCE_ASSUMPTION`), so a reader sees the residual spatial correlation and weighs it
> rather than the estimator absorbing it."

### B.2 The ten points, verified from the source

Implementation: [`core_stats.py:318-363`](../src/core_stats.py#L318).

| # | Question | Verified answer |
|---|---|---|
| 1 | Exact formula | `I = (n / S0) · (z'Wz / z'z)` with `z = values − mean(values)`, and `z'Wz` computed blockwise in closed form as `Σ_{c: m_c≥2} [(Σ_c z)² − Σ_c z²] / (m_c − 1)` — an O(n) sweep, never an n×n matrix |
| 2 | County-block weight construction | Co-membership: two tracts are neighbours iff they share a `county5`. `w_ij = 1/(m_c − 1)` for `i ≠ j` in block `c` of size `m_c` |
| 3 | Diagonal / self-neighbours | **Excluded.** The `− Σ_c z²` term removes the `i = j` diagonal from `(Σ_c z)²` |
| 4 | Binary or row-standardised | **Row-standardised.** Each non-island row has `m_c − 1` neighbours at `1/(m_c − 1)`, so rows sum to 1, and `S0 = Σ_{c: m_c≥2} m_c` = the count of observations in non-singleton blocks |
| 5 | Singleton counties | **Kept.** They enter `n` and `z'z` but contribute nothing to `z'Wz` or `S0`. The strict convention drops them; this one does not |
| 6 | Analytical or permutation inference | **Analytical only.** Normal approximation, Cliff & Ord (1972): `S1 = 2·Σ m_c/(m_c−1)`, `S2 = 4·S0`, `var = (n²S1 − nS2 + 3S0²)/((n²−1)S0²) − E²`, `z = (I − E)/√var`, `p = 2·sf(|z|)` — **two-sided** |
| 7 | Number of permutations | **None.** The function performs no resampling |
| 8 | Random seed | **None.** The function is fully deterministic |
| 9 | Expected I under the implemented null | `E[I] = −1/(n − 1)` |
| 10 | Missing / non-finite handling | **None.** `np.asarray(values, dtype=float)` then `values.mean()`; a single NaN propagates to `NaN` for I, E, z and p. There is no `dropna`, no mask and no warning — **the caller is responsible**. In the H3 path this is safe because `prepare_outcome_sample` → `drop_incomplete` has already removed non-finite outcome and FIAR rows |

Two degenerate guards exist: `S0 == 0` or `z2_tot == 0` returns `(nan, nan, nan, nan)`, and
`var <= 0` returns `nan` for z and p.

### B.3 The repository contains TWO different Moran implementations — verify which you are citing

This matters for section E and for any thesis sentence comparing the two.

| | `core_stats.morans_i_block_residuals` | `10_SQ2_indicators.morans_i_county_block` |
|---|---|---|
| Location | [core_stats.py:318](../src/core_stats.py#L318) | [10_SQ2_indicators.py:2123](../src/10_SQ2_indicators.py#L2123) |
| Input | a **regression residual** vector | a raw **indicator** (tract-level CER) |
| Callers | `09c`, `10_SQ2_threshold` | `10_SQ2_indicators` only |
| Singletons | **kept** (enter `n`, `z'z`) | **dropped** (`sizes >= 2` filter applied first) |
| Normalisation | `(n/S0)·(z'Wz/z'z)` | `z'Wz/z'z` — equivalent, because dropping singletons makes `n = S0` |
| Inference | analytic normal approximation | **permutation**, global shuffle, two-sided plus-one p |
| Written to | `threshold_h3_summary.csv` (`resid_moran_*`) | `dyn_spatial_tract_national.csv` |

Both are correct Moran's I **for their own sample**. They are not interchangeable, and their
published numbers are not directly comparable without saying which sample each used. The
`morans_i_county_block` docstring is unusually careful about what the statistic means — that it is
invariant to permuting tracts *within* a county, and is therefore a between-county heterogeneity
measure rather than neighbour-level spatial autocorrelation. **That caveat applies with equal force to
the residual statistic in this report**, and is restated in section G.

### B.4 One documentation claim that the data contradict

`core_stats.morans_i_block_residuals`'s docstring states that keeping singletons

> "mildly deflates I toward zero — i.e. this proxy is CONSERVATIVE."

Measured on these residuals, the direction is **not** consistent:

| outcome | I (singletons kept, as published) | I (singletons dropped) | keeping singletons… |
|---|---|---|---|
| CER | +0.188102 | +0.185218 | **inflates** I (+1.6 %) |
| CDI | +0.063536 | +0.066717 | deflates I (−4.8 %) |
| DII | +0.020764 | +0.021318 | deflates I (−2.6 %) |

Algebraically the effect is ambiguous: adding an island adds 1 to `n` (raising `n/S0`) and `z_i²` to
`z'z` (lowering the ratio), and which dominates depends on the island's own residual. The claim is
therefore **asserted rather than derived, and is contradicted for CER**.
`DOCUMENTATION ISSUE`, P3 — the choice itself is fine and clearly stated; only the "conservative"
gloss is wrong. It has no bearing on the conclusions here, which hold under both conventions.

---

## C. PYSAL VALIDATION

### C.1 Behaviour verified on a controlled case before use

Per §12, nothing about PySAL's defaults was assumed. A six-observation example with blocks A(3),
B(2), C(1 = island) was computed three ways — by hand from the formula in B.2, by the project
function, and by `esda.moran.Moran` on a `libpysal.weights.W` built from the same co-membership
neighbour lists with `w.transform = "r"` set **explicitly**:

| quantity | hand | project | PySAL 4.15.0 |
|---|---|---|---|
| `I` | 0.064788732394366 | 0.064788732394366 | 0.064788732394366 |
| `E[I]` | −0.2 | −0.2 | −0.2 |
| `z` | 0.597227 | 0.597227 | 0.597227 |
| `p` (normal) | — | 0.550356 | 0.550356 |
| islands | index 5 | (kept in `n`) | `w.islands = [5]` |
| `S0` after row-standardisation | 5.0 | 5.0 | `w.s0 = 5.0` |

Three facts established **empirically, not from documentation**:

1. `libpysal.weights.W` identifies the singleton as an island and, after `transform = "r"`, gives
   `s0 = 5.0` — i.e. it **excludes islands from S0 while keeping them in n**, which is precisely the
   project's convention. No reconciliation was needed and none was applied.
2. `esda.Moran.p_norm` equals the project's `2·sf(|z|)` exactly, so it is **two-sided** here. (The
   ratio `p_project / p_norm` was 1.0000, not 2.0.)
3. `Moran.EI` equals `−1/(n−1)`, matching the project.

The two implementations are therefore **algebraically the same statistic on the same weights**, which
is what makes the strict tolerance below appropriate.

### C.2 Side-by-side on the real residuals

Tolerance fixed **before** the comparison at `1e-10`, justified in the script as "the project
statistic and a PySAL statistic built on the same weights are algebraically the SAME quantity, so any
gap is float association order".

| outcome | `moran_I_project` | `moran_I_pysal` | `absolute_difference_I` | agree at 1e-10 | islands (PySAL) | singletons (project) |
|---|---|---|---|---|---|---|
| CER | +0.1881020032 | +0.1881020032 | **2.8 × 10⁻¹⁷** | ✔ | 470 | 470 |
| CDI | +0.0635355576 | +0.0635355576 | **0.0** | ✔ | 455 | 455 |
| DII | +0.0207641140 | +0.0207641140 | **1.4 × 10⁻¹⁷** | ✔ | 455 | 455 |

**The two implementations agree to machine epsilon on all three outcomes**, and PySAL's island count
independently reproduces the project's singleton-county count. Weight transformation:
row-standardised (`w.transform = "r"`), self-neighbours excluded, in both.

---

## D. RESIDUAL-DEPENDENCE RESULTS

Model: the current bivariate, fully-switching, **equal-tract** OLS at each outcome's own τ̂, no
controls — re-fitted from source, not read from the superseded artefacts.

| field | CER | CDI | DII |
|---|---|---|---|
| `n_tracts` | 25,505 | 23,462 | 23,462 |
| `n_counties` | 2,014 | 1,924 | 1,924 |
| `n_singleton_counties` | 471 | 455 | 455 |
| `tau_hat` | 0.01002974 | 0.01008380 | 0.00826592 |
| `moran_I_project` | **+0.187994** | **+0.062689** | **+0.020745** |
| `moran_I_pysal` | +0.187994 | +0.062689 | +0.020745 |
| `absolute_difference_I` | 2.8e-17 | 0.0 | 1.4e-17 |
| `expected_I` | −0.00003965 | −0.00004311 | −0.00004311 |
| `z_analytic_normal` | +71.996 | +22.790 | +7.458 |
| `p_analytic_normal` | 0.0 | 5.82e-115 | 8.77e-14 |
| **`permutation_p_value`** | **≤ 0.001** | **≤ 0.001** | **≤ 0.001** |
| `z_permutation` | +88.26 | +23.28 | +7.57 |
| `permutation_mean_I` | −4.03e-05 | −4.98e-05 | −4.51e-05 |
| `weight_transformation` | row-standardised county-block co-membership | ← | ← |
| `permutations` / `seed` | 999 / 42 | ← | ← |
| `ct_planning_region_tracts_excluded` | **0** | **0** | **0** |

**Reading the permutation p correctly.** With 999 permutations and the project's plus-one convention,
the smallest attainable value is `1/1000 = 0.001`. All three outcomes attain it: **no permuted
statistic out of 999 was as extreme as the observed one**. The correct statement is `p ≤ 0.001`, not
`p = 0.001`; 999 draws cannot license a finer claim. The permutation mean sits at ≈ −4e-05, matching
`E[I] = −1/(n−1)`, which is a sanity check that the null was simulated as intended.

The analytic and permutation routes agree in direction and in order of magnitude for every outcome,
so the conclusion does not depend on the normal approximation.

### D.1 τ̂ values — a by-product, NOT a canonical result

The τ̂ above are what the current source produces on the CT-excluded sample. They are reported only so
the fitted model is fully specified. **They are not a substitute for the canonical re-run** and must
not be quoted: they exclude Connecticut, and they were produced without Stage 1, Stage 2b, Stage 4 or
the manifest. For context against the superseded artefacts:

| outcome | τ̂ here (CT-excluded, current code) | τ̂ in `threshold_h3_summary.csv` (2026-08-07, superseded) |
|---|---|---|
| CER | 0.010030 | 0.010037 |
| CDI | 0.010084 | **0.015245** |
| DII | 0.008266 | 0.009424 |

CDI's threshold moves substantially. That difference mixes three changes at once — the design change
(policy-weighted → equal-tract, capped → uncapped grid), the geography repair, and this diagnostic's
CT exclusion — so it attributes to none of them. It is further evidence that the on-disk SQ2 artefacts
must be regenerated, not evidence about where CDI's threshold actually is.

---

## E. RAW OUTCOME VERSUS RESIDUAL

**These are directly comparable.** `I(Y)` and `I(ê)` were computed on the **identical sample**, with
the identical county blocks and the identical statistic — the only difference is the vector passed in.
That avoids the sample mismatch that would arise from comparing against the repository's published
raw-CER figure (see the flag below).

| outcome | `I(Y)` raw | `I(ê)` residual | absolute change | relative reduction |
|---|---|---|---|---|
| CER | +0.188445 | +0.187994 | −0.000451 | **−0.2 %** |
| CDI | +0.066258 | +0.062689 | −0.003569 | **−5.4 %** |
| DII | +0.021330 | +0.020745 | −0.000585 | **−2.7 %** |

Raw-outcome permutation p ≤ 0.001 for all three.

**Interpretation, deliberately narrow.** Fitting the two-regime threshold model on FIAR removes
between 0.2 % and 5.4 % of the county-block association present in the raw outcome. For CER — the
outcome with by far the strongest dependence and the one carrying H3's clearest existence result — the
reduction is essentially nil. This says that the FIAR threshold structure and the county-block
structure are close to orthogonal in these data: the model is not absorbing the dependence, and the
dependence is not an artefact of the model being unfitted.

**It does not say** that the regression has "solved", "addressed" or "failed to address" spatial
dependence, and no such claim is made. A model can reduce a dependence statistic without the remaining
dependence being innocuous, and can fail to reduce it while remaining correctly specified for its own
estimand.

**Sample-difference flag.** The repository already publishes a raw-CER county-block Moran's I in
`data/processed/dyn_spatial_tract_national.csv`: **I = 0.2512, p_perm = 0.001, n = 24,074,
n_counties = 1,532**. That number is **not** directly comparable to the table above and should not be
set beside it, for three reasons: (i) it comes from `morans_i_county_block`, which **drops singleton
counties**, and this one keeps them; (ii) its sample is the SQ2 indicator panel (n = 24,074, 1,532
counties), not the H3 estimation sample (n = 25,223, 2,005 counties); (iii) it includes Connecticut,
which this diagnostic could not. The like-for-like raw comparison is the `I(Y)` column above.

---

## F. IMPLICATION FOR H3

> ### `FURTHER DEPENDENCE-ROBUST INFERENCE REVIEW WARRANTED`

All three outcomes show positive residual within-county association that no permutation out of 999
reproduced, and for CER the association is both large (I = +0.188) and essentially untouched by the
threshold fit. Under the project's county-block neighbourhood definition, there is **evidence of
residual within-county dependence after fitting the current model**. The current primary inference
assumption — `DEPENDENCE_ASSUMPTION = "independent tracts for primary inference"` — therefore requires
further methodological review.

**This is not a decision and nothing has been changed.** In particular:

* county-cluster inference has **not** been implemented, recommended or enabled anywhere;
* `hc0_vcov`, the sup-LM wild bootstrap, the threshold grid, the slope test, the Hansen LR set, the
  Holm families and the H3 verdict are untouched;
* `DEPENDENCE_ASSUMPTION` is unchanged;
* no primary or robustness artefact was written.

What this diagnostic does **not** establish, and what a review would still have to weigh: that the
county block is the right dependence structure; what the consequence is for each of the three
inference objects separately (Stage 1's wild bootstrap, Stage 4A's HC0 z, Stage 2b's LR critical
value), which do not stand or fall together; and whether `cluster_robust_vcov`
([10_SQ2_threshold.py:855](../src/10_SQ2_threshold.py#L855)) — which already exists but has **no
caller in the primary H3 path** — is the appropriate response or merely the available one. Note also
that with 2,005 and 1,916 counties the effective cluster count is comfortable, so a cluster-based
alternative would not be constrained by too few clusters.

One point of internal consistency worth putting in front of the reviewer: SQ1, SQ3 and SQ4 all use
county-block or county-clustered inference, and H3 alone assumes independent tracts. Whatever is
decided, the asymmetry needs a stated justification in the Methods chapter.

---

## G. LIMITATIONS

1. **County membership is a coarse dependence proxy.** The pipeline carries no tract geometry, so
   contiguity, distance-band and k-nearest-neighbour weights are unavailable. County co-membership is
   what the data support, and it was chosen for that reason, not because it is the best model of
   spatial process.
2. **All within-county tracts are treated as neighbours, with equal weight.** Two tracts on opposite
   sides of a large county are as much "neighbours" as two adjacent ones.
3. **The statistic is invariant to permuting tracts within a county.** It depends on each county only
   through its within-county z-sum and z-sum-of-squares. It is therefore a **between-county
   heterogeneity / intraclass-style** measure, **not** neighbour-level spatial autocorrelation. This is
   stated in `morans_i_county_block`'s docstring for the raw indicator and applies identically here.
4. **Cross-county spatial relationships are ignored entirely.** Adjacent tracts either side of a
   county line have weight zero. Real spatial dependence crossing county borders is invisible to this
   diagnostic, so the result is a lower bound on spatial association in that specific sense.
5. **Moran's I assesses one particular form of residual association and cannot establish statistical
   independence.** A near-zero I would not have proved independence, and the observed positive I does
   not identify the mechanism (common county-level shocks, county-level rating or CRS practice,
   correlated ACS measurement error, and genuine spatial process are all consistent with it).
6. **The permutation null is a global shuffle** — "no structure at all". Rejecting it means counties
   differ, not that a particular spatial model holds.
7. **This diagnostic does not validate HC0, and does not validate Hansen's iid asymptotics.** Neither
   Stage 4A's HC0 normal approximation, nor Stage 1's wild bootstrap, nor Stage 2b's LR critical value
   is tested here. They rest on different assumptions from one another and would each need separate
   assessment.
8. **Connecticut is now included** (section 0). The first version of this report excluded it; the
   repair changed the statistic in the fourth decimal at most and changed no conclusion.
9. **The permutation p is floored at 0.001** by 999 draws. `p ≤ 0.001` is the strongest claim
   available; a smaller number would require more permutations.
10. **Run on Python 3.14.6**, not the 3.12.13 conda environment that produces thesis artefacts. Package
    versions match on numpy, pandas, scipy and duckdb, but this is a diagnostic run and its numbers
    carry no manifest and no provenance record.
11. **τ̂ here is a by-product**, computed without Stage 1, Stage 2b or Stage 4 and on the CT-excluded
    sample. It is not a canonical threshold estimate (section D.1).

---

## APPENDIX — REPRODUCTION

```
python scripts/sq2_residual_dependence_diagnostic.py
```

Writes exactly one file, `output/tables/diagnostics/sq2_residual_dependence.csv`, matching the
existing `output/tables/diagnostics/` convention used by `03b` and `03c`. The script attempts the full
national sample first and only falls back to the CT-excluded sample if the CER-denominator guard
fires — so once the Connecticut gap in section 0 is closed upstream, the same command produces the
full-sample version with no edit.
