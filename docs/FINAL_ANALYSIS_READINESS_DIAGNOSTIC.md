# FINAL ANALYSIS READINESS DIAGNOSTIC

**Repository:** NFIP flood-insurance affordability — MSc thesis code (ETH Zürich)
**Branch:** `sq-analysis` · **HEAD:** `a0b5c82` · **Audit date:** 2026-08-10
**Mode:** READ-ONLY. No source, data, configuration, test or documentation file was modified.

This document has two jobs. **Part 0** verifies the researcher's handover notes against the
repository, item by item. **Parts I–XII** are the standing readiness audit. Where the handover and
the code disagree, the disagreement is reported as a disagreement — neither side is assumed correct.

---

## AUDIT SCOPE AND ITS LIMITS

| Evidence class | Coverage |
|---|---|
| `config.py`, `core_io.py`, `core_geo.py`, `core_stats.py` | full |
| Module contracts of all 25 numbered stages + 7 libraries | full |
| `07` (in-force predicate, vintage rescue, CT harmonisation), `10_SQ2_threshold` (all five stages, estimator internals), `12_SQ4_equity` (H6/H7a/H8/H9 blocks), `10_SQ2_indicators` (margin decomposition, indicator definitions), `13_figures` (both registries, waterfall block) | deep |
| All 22 manifests, **every declared input re-hashed against the current file** | full |
| All 278 output artefacts + `data/processed`, by timestamp and content | full |
| All 15 documents in `docs/`, both preregistration decision registers, both change ledgers | full |
| Full `pytest` run (1,690 tests) + targeted re-runs of every failing class | full |

**Not line-read** (audited at contract/input/output/provenance/test level only, and flagged as such):
`05_acs_quality_check.py`, `09_SQ1_national.py`, `09b_SQ1_robustness.py`, the non-audited remainder of
`10_SQ2_indicators.py`, `11_SQ3_statecomparison.py`, `12b_SQ4_robustness.py`, most of `13_figures.py`.

**One unintended side effect, disclosed.** Running `scripts/audit_reproducibility.py` — which declares
itself read-only in its header — caused it to **write** `output/tables/diagnostics/audit_A_stage_features.csv`
and `audit_B_artefact_staleness.csv`. Deletion was refused by the environment's safety layer, so both
remain as untracked files. **They are not thesis artefacts; please delete them.** That the tool writes
despite its own label is logged separately as a finding.

---

# PART 0 — HANDOVER VERIFICATION LEDGER

## 0.1 The headline: one handover section is describing a design the code no longer contains

The handover's SQ2 section states the "current primary threshold design" as: `switching_intercept` /
partial-switching, policy-weighted WLS, common controls, county-level dependence handling, a cluster
bootstrap for existence, tau re-search inside bootstrap draws, and **three** inferential families
(existence, slope, level discontinuity).

**Every one of those seven statements is false of the current code**, and every one of them is true of
the artefacts currently on disk. The handover is an accurate description of the **superseded** design.

| Handover claim | Current code | Evidence |
|---|---|---|
| `switching_intercept` / partial switching | **`fully_switching`, the only spec implemented** | `MODEL_SPECIFICATION = "fully_switching"` ([10_SQ2_threshold.py:296](../src/10_SQ2_threshold.py#L296)). `grep -rn "switching_intercept" src/` matches **only stale `.pyc` files of deleted scripts** — no live source |
| policy-weighted WLS | **unweighted OLS, equal tract** | `fit_regime_ols` — *"Fit … by ORDINARY least squares — one census tract, one observation, equal weight"*, `coef = np.linalg.solve(Z.T @ Z, Z.T @ y)`, no weight vector anywhere ([:540](../src/10_SQ2_threshold.py#L540)). `REGRESSION_WEIGHTING = "equal; one tract = one observation"` |
| common controls | **primary is BIVARIATE — no controls** | D2 (2026-08-07). `CONTROL_COLS` survives only for the 10b `with_controls` variant; the primary design matrix is `[1, q]` switched |
| county-level dependence handling | **`DEPENDENCE_ASSUMPTION = "independent tracts"`** | ([:290](../src/10_SQ2_threshold.py#L290)); `county5` is kept for the re-geocoding safeguard and descriptive structure and *"defines no covariance here"* |
| cluster bootstrap for existence | **per-observation Gaussian wild bootstrap** | `y_star = rng.standard_normal(n) * e` inside `existence_test` ([:1088](../src/10_SQ2_threshold.py#L1088)) |
| tau re-search inside bootstrap draws | **no bootstrap in the slope test at all** | Stage 4A is *"ANALYTIC (HC0, one-sided normal)"* ([:2059](../src/10_SQ2_threshold.py#L2059)); `p = stats.norm.sf(z)` off the HC0 covariance ([:943](../src/10_SQ2_threshold.py#L943)) |
| three inferential families | **`# === THE TWO HOLM FAMILIES, AND THERE ARE ONLY TWO ===`** | ([:2899](../src/10_SQ2_threshold.py#L2899)). The level jump carries *no* p-value, *no* SE, *no* CI and *no* family, by explicit decision |

**Which side is right?** The code, on the documentary evidence: `docs/decisions_sq2.md` records D2, D3,
D4 and D5 as author decisions dated 2026-08-07 and D6 as **RESOLVED 2026-08-08**, and
`docs/preregistration_sq2.md` Entry 6 records the bivariate change as *ratified 2026-08-07*. The
handover matches the pre-2026-08-07 state. **But this is your call to confirm, not mine to assume** —
if you intend to revert to the partial-switching WLS design, the code is what is wrong, and five
decision-record entries need withdrawing.

**Why this matters beyond bookkeeping.** In my previous pass I rated the stale SQ2 artefacts P0 on the
grounds that a reader could quote them. The handover changes the risk: it shows the superseded design
is what is currently *believed* to be current. A number quoted from `threshold_h3_summary.csv` today
would be internally consistent with the handover and wrong relative to the ratified design, with
nothing anywhere to catch it.

## 0.2 Full classification ledger

### Geography / vintage

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| G1 | CT legacy counties → planning regions by deterministic identifier harmonisation | **VERIFIED IMPLEMENTED** | `core_geo.build_ct_tract_map()`; bijection on 879 non-water tracts; both forcing conditions **asserted on every build** ([core_geo.py:215](../src/core_geo.py#L215)). Two call sites only (07, 10). 07's 2024 log: 282 of 286 renamed |
| G2 | Vintage rescue only where relationships form exact partitions | **VERIFIED IMPLEMENTED** | `rescue_vintage_tracts` accepts only `one_to_one` / `pure_split`, classified centrally by `core_geo.classify_vintage_topology()` ([07:1147](../src/07_acs_nfip_match.py#L1147)) |
| G3 | 1→1 and pure split may be rescued | **VERIFIED IMPLEMENTED** | as G2. 2024: 633 rescued |
| G4 | Merge / many-to-many must not be artificially allocated | **VERIFIED IMPLEMENTED** | refused with `VINTAGE_REQUIRES_ALLOCATION`; 1,064 tract-years in 2024. Docstring records the measured harm avoided (median inflated ~1.5×, up to 147× on live data) |
| G5 | No area-weighted reconstruction of ratios/medians | **VERIFIED IMPLEMENTED** | `rescue_from_brackets=False` now **raises** rather than selecting the withdrawn estimator ([07:1240](../src/07_acs_nfip_match.py#L1240)). Bracket **counts** are summed; the median is then interpolated, and the two claims are separated explicitly in the docstring |
| G6 | No dominant-successor heuristic | **VERIFIED IMPLEMENTED** | *"no area weighting, no averaging of successor medians, no dominant-successor choice"*; grep finds no such branch |
| G7 | No partial reconstruction / interpolation | **VERIFIED IMPLEMENTED** (with one precision) | The successor set is compared as a **set of GEOIDs**, not a count; any shortfall → `UNRESCUED_MISSING_SUCCESSOR_ACS`. **Precision:** *within-bracket* linear interpolation IS used to recover the median from the summed counts — that is unavoidable for grouped data and is labelled an interpolation, not a measurement |
| G8 | B25119_owner is not vintage-reconstructed | **VERIFIED IMPLEMENTED** | `VINTAGE_RESCUE_BASES = ['B19013']`; 07's log: *"Vintage rescue WITHHELD for income basis B25119_owner: 1,713 retired-2010 tracts left unrescued"* |
| G9 | **Silent downstream loss of corrected tract IDs** | **STILL OPEN — TECHNICAL (small)** | **Three tracts found.** `09001050300`, `09007680100`, `09009194100` are in `fiar_tract_B19013_{2023,2024}.parquet` under **legacy** GEOIDs (all `pure_split`, vintage-rescued) and are absent from `acs_analysis_2024`, `nri_flood_index_tract` **and** `dyn_panel_tract` — verified by set intersection. 3 tracts / 13 policies of 25,486 / 2.3 M. This is the known `CT_RESIDUAL_VINTAGE_TRACTS` routing and is **correct by design** (rescue-then-rename is proven forced by `test_ct_geography.py::TestTheOrderIsForcedByTheIdentifiers`), but **no test asserts the downstream consequence** and no document records it. SQ1's universe is not exactly SQ2/3/4's |
| G10 | Renamed CT tracts survive downstream | **VERIFIED IMPLEMENTED** | CT planning-region tracts: FIAR panel **282**, `dyn_panel_tract` **716**, NRI **879**, SQ4 extreme-case summary **33**. Zero legacy CT keys in the dyn panel |

### SQ1

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| S1-1 | SQ1 close to freeze; remaining task is provenance/consistency verification | **IMPLEMENTED BUT FINAL VERIFICATION STILL REQUIRED** | `sq1_primary_manifest` and `sq1_robustness_manifest` both **re-hash clean**; run 2026-08-09, post-repair. 09c / 09d / 09e and the whole `sq1_B25119/` tree do **not** |
| S1-2 | CBO is the primary historical empirical benchmark | **VERIFIED IMPLEMENTED** | `04_h1_summary_2024.csv` carries one `cbo_verdict`, `overall_h1_verdict = "H1 supported"`, `primary_benchmark = "CBO (2017)"`; no second benchmark column can reach the verdict |
| S1-3 | CBO is NOT a normative affordability threshold | **VERIFIED IMPLEMENTED** | The table separates `benchmark_value` from `benchmark_qualitative_characterisation` (+ `_is_normative` flag and a source citation), and the conclusion string distinguishes the 0.80 % benchmark from CBO's *"generally … less than 1 percent"* characterisation |
| S1-4 | Choi is supplementary / appendix-only | **VERIFIED IMPLEMENTED** | Confined to `09d` → `output/tables/sq1/appendix/`; 09 never reads an appendix output. The three unreconciled differences are stated in the 09d header |
| S1-5 | Policy-weighted national FIAR ≠ equal-tract CBO-analog; never interchangeable | **VERIFIED IMPLEMENTED** | Both appear as separate `weighting` rows with distinct `weighting_interpretation` prose and materially different values — **P50: equal_tract 0.010219 vs policy_count 0.009617**. H1 uses `equal_tract` ("equally-weighted tract median" in the conclusion string); H7 reads `policy_count`/`P50` by column value. No conflation found |
| S1-6 | All final outputs descend from the final Stage-07 geography | **STILL OPEN — TECHNICAL** | True for 09 and 09b (n = 25,486, D-GEO-25486). **False for 09c, 09d, 09e and `sq1_B25119/`** — all four predate the repair (blocker B7). `fiar_tract_B25119_owner_*` (Jul 28) is older than its own input `matched_tract_B25119_owner_*` (Aug 9) |

### SQ2 — threshold

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| S2-1 | `switching_intercept` / partial switching | **OUTDATED — SUPERSEDED BY CURRENT CODE** | §0.1 |
| S2-2 | policy-weighted WLS | **OUTDATED — SUPERSEDED BY CURRENT CODE** | §0.1 |
| S2-3 | common controls where specified | **OUTDATED — SUPERSEDED** (survives as the 10b `with_controls` variant) | §0.1 |
| S2-4 | county-level dependence handling | **OUTDATED — SUPERSEDED** | §0.1. Note this is a *substantive* change: H3 now assumes independent tracts while SQ1/3/4 cluster |
| S2-5 | existence inference via cluster bootstrap | **OUTDATED — SUPERSEDED** (now a per-observation wild bootstrap) | §0.1 |
| S2-6 | tau re-search inside bootstrap draws | **OUTDATED — SUPERSEDED** (no bootstrap in the slope test) | §0.1. `10b`'s own header still asserts this — see D6 below |
| S2-7 | three inferential families | **OUTDATED — SUPERSEDED** (two families; the level jump has none) | §0.1 |
| S2-8 | plus-one p-values | **VERIFIED IMPLEMENTED** | `_plus_one_bootstrap_p`, `(1 + #{stat* ≥ stat})/(1 + B)`, declared in the header as a deviation from Hansen's raw proportion |
| S2-9 | Holm within the intended families | **VERIFIED IMPLEMENTED** | Two families, each over `{CER, CDI, DII}`, membership **fixed and not conditioned on the existence result** ([:2899](../src/10_SQ2_threshold.py#L2899)) |
| S2-10 | Trimmed admissible threshold grid | **VERIFIED IMPLEMENTED** | `TRIM_FRACTION = 0.15` (Hansen Assumption 1.8); candidates are actual observed values under the exact `q ≤ γ` rule, so ties cannot split across regimes |
| S2-11 | Minimum regime support | **VERIFIED IMPLEMENTED** | `MIN_REGIME_FRAC = 0.10` on the candidate set, plus `WEAK_ID_MIN_REGIME_TRACTS` as a hard identification flag |
| S2-12 | Weak-identification diagnostics | **VERIFIED IMPLEMENTED — but redesigned** | Now three flags: `threshold_at_grid_boundary`, `objective_profile_flat`, `insufficient_common_support` ([:2136](../src/10_SQ2_threshold.py#L2136)). The old CI-width flag was **deliberately removed** so no Stage-2b quantity leaks into a diagnostic beside the verdict. The on-disk artefact's reason string *"location is imprecise (wide cluster CI)"* is a value **the current code cannot produce** — independent proof the artefact predates the code |
| S2-13 | "Presentation may contain numbers from an older run" | **VERIFIED — and it is worse than "may"** | See §0.3 |
| S2-14 | Threshold CI remains an AUTHOR DECISION | **STILL OPEN — METHODOLOGICAL, but the decision record says it was CLOSED** | `docs/decisions_sq2.md` **D6 — "Stage-2b threshold uncertainty: Hansen's heteroskedastic LR confidence set (opened 2026-08-07, RESOLVED 2026-08-08)"**. The code implements exactly that. **Code and handover disagree about whether this decision is open.** Reconcile before the re-run |

### 0.3 SQ2 — which file holds what, and what must be regenerated

**The canonical file for CER/CDI/DII threshold results is `output/tables/sq2/threshold_h3_summary.csv`.
Its current contents are from the superseded design and must not be quoted.** Proof, from its own
manifest: `config.weighting = 'policy'`, `config.grid_max_points = 300`, executed 2026-08-07T06:34 at
commit `76172e8`, on input `fiar_tract_B19013_2023.parquet` sha `e019d05…` **modified 2026-07-28** —
the pre-geography-repair file. The current file is from 2026-08-09.

Current on-disk values, **recorded so you can recognise them if they reappear, not for citation:**

| outcome | n_tracts | τ̂ | τ̂ (%) | β below | β above | Δβ | existence p (Holm) | slope p (Holm, **two-sided**) | level jump | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| CER | 26,309 | 0.010037 | 1.004 | +3.5561 | −0.7614 | **−4.3175** | 0.00150 | 0.6377 | +0.009425 | Joint structural break supported; decomposition inconclusive |
| CDI | 23,690 | 0.015245 | 1.524 | −0.5463 | −0.0712 | **+0.4752** | 0.00400 | 0.6377 | −0.001680 | Threshold estimate weakly identified |
| DII | 23,690 | 0.009424 | 0.942 | +0.6684 | −0.0467 | **−0.7151** | 0.15992 | — | −0.001883 | Threshold existence not supported |

Threshold CI on disk: `tau_ci_low_cluster` / `tau_ci_high_cluster` = [0.00552, 0.01333] (CER),
[0.00935, 0.01586] (CDI), [0.00557, 0.01411] (DII) — the **county-block bootstrap** CI, which D6
replaced. All three rows carry `weak_identification_flag = True`, `run_mode = final`,
`valid_for_inference = True`.

**Files that must be regenerated, and what currently reads them:**

| Artefact | Produced by | Read by |
|---|---|---|
| `output/tables/sq2/threshold_h3_summary.csv` | `10_SQ2_threshold` | `10b`, `11_SQ3_statecomparison`, `11b`, `13_figures` (`sq2t_fig2`, `sq2t_fig4`) |
| `output/tables/sq2/threshold_h3_hbs.csv` | `10_SQ2_threshold` | `13_figures` (`sq2t_fig5`, `hbs_equity_decomposition`) |
| `data/processed/threshold_h3_panel_{CER,CDI,DII}.parquet` | `10_SQ2_threshold` | `10b`, `13_figures` (`sq2t_fig2`, `sq2t_fig4`) |
| `data/processed/threshold_h3_lr_profile_{outcome}.parquet` | `10_SQ2_threshold` | `13_figures` (`sq2t_fig1`) |
| `output/tables/sq2/threshold_h3_robustness.csv` | `10b` | `11b`, `13_figures` (`sq2t_fig3`) |
| `output/tables/sq2/threshold_h2_year_change.csv` | `10b` | — (thesis text) |
| `data/processed/sq3_coastal_inland/{coastal,inland}/**` + `threshold_h3_summary_coastal_inland.csv` | `11_SQ3_coastal_inland` | `13_figures` indirectly |

**Can presentation inputs still read older results? Yes, and there is no guard.** `13_figures.py`
reads these paths directly; nothing checks that an artefact's recorded config matches the source that
is supposed to have produced it. Six figures currently draw the superseded estimator:
`sq2t_fig1_hansen_lr_profile`, `sq2t_fig2_cer_regime_level_shift`,
`sq2t_fig3_h3_sign_specification_artifact`, `sq2t_fig4_margin_consistency_at_cer_break`,
`sq2t_fig5_household_burden_share_distribution`, `hbs_equity_decomposition`.

**A new finding on the SQ2 robustness battery.** `10b` ran in `mode = final` with
**`n_boot = 500`** — `ROB_N_BOOT_DEFAULT = 500 # robustness default (< 10_SQ2 --mode final's 2000)`
([10b:101](../src/10b_SQ2_robustness.py#L101)). Deliberate, documented, and defensible for a
nine-variant battery. But the manifest records **eight verdict changes vs primary**, and at B = 500
the plus-one p resolves only to steps of 1/501 ≈ 0.002 with Monte-Carlo error of roughly ±0.01 near
α = 0.05 — so a verdict flip near the boundary can be draw noise rather than specification
sensitivity. `AUTHOR DECISION REQUIRED`: raise the final battery to 2,000, or report the MC error
beside each flip.

**And a sharper one: H2 is confirmatory and is running at 500 draws.** `threshold_h2_year_change.csv`
is a **preregistered confirmatory family** (`preregistration_sq2.md` Entry 5: CER/CDI/DII, Holm across
three two-sided p, α = 0.05) whose rows carry `role = "confirmatory"` — yet it inherits 10b's
robustness draw count because it happens to be computed there. Two of three Holm p-values are exactly
**0.011976**, which is `6/501` doubled by Holm — i.e. the reported precision is a grid artefact of
B = 500. The verdicts (`not supported` / `contradicted` / `supported`) sit far enough from α to be
safe, but a confirmatory test should not take its draw count from the file it lives in.
**Do not "fix" H2's policy weighting during the re-run** — H2 legitimately keeps it
(`10_SQ2_threshold` header: *"H2 keeps its own policy weighting and is out of scope of this design"*).

### SQ2 indicators

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| I1 | `total coverage = policy count × mean coverage per policy` | **VERIFIED IMPLEMENTED** | `margin_decomposition()` ([10_SQ2_indicators.py:1229](../src/10_SQ2_indicators.py#L1229)): `extensive = Σ(P0−P1)·Cbar0`, `intensive = Σ P1·(Cbar0−Cbar1)`, and the docstring states `extensive + intensive = P0·Cbar0 − P1·Cbar1` exactly |
| I2 | Distinguish total contraction / CER extensive / CDI intensive / DII deductible | **VERIFIED IMPLEMENTED** | Sign table at [10_SQ2_indicators.py:94-99](../src/10_SQ2_indicators.py#L94): `CER = (P_Y0−P_Y1)/P_Y0` (+ = policies eroded); `CDI = (C_Y0−C_Y1)/C_Y0` where **C is coverage per policy** (+ = mean coverage fell); `DII_* = (D_Y1−D_Y0)/D_Y0` (+ = deductible rose); `CTU = share_Y0 − share_Y1` |
| I3 | Any text/output/figure misreading coverage-per-policy as total coverage? | **VERIFIED — none found, and the one figure at risk is handled carefully** | The national decomposition is `total = +6.019 bn` (coverage FELL), `extensive = +8.404 bn`, `intensive = **−2.386 bn**` — i.e. **coverage per policy ROSE and partially offset the decline**. `sq2I_fig2` labels the bars "Extensive (fewer policies)" / "Intensive (thinner policies)", colours the offsetting component green, titles the figure a "$6.0 bn national coverage decline", and carries an `_assert_drawn` check that extensive + intensive = total **in the artefact** |
| I4 | Exact CER vs CDI/DII samples | **VERIFIED IMPLEMENTED** | `PANEL_CER = "baseline"` (≥ MIN in Y0, Y1 may be 0, so exits are retained and the extensive margin is complete); `PANEL_CDIDII = "both"` (balanced, ≥ MIN in both years). In the panel: `in_cer_sample` = 24,528, `in_cdidii_sample` = 23,386. Exits set `CER = 1.0` with CDI/DII undefined |
| I5 | Sign conventions | **VERIFIED IMPLEMENTED** | All six oriented so **+ = erosion**; the ridgeline figure splits each density at zero so the red area *is* the eroding share |

**New finding — a presentation hazard in the decomposition shares.** Because the two margins move in
**opposite** directions, `extensive_share = 1.396` and `intensive_share = −0.396` nationally, and
`1.925 / −0.925` in the low-income tercile. These are arithmetically correct but read as impossible
("140 % of the decline") without the offset explained. It also explains why H8a's preregistered
statistic is uninformative: `extensive_share(low) − extensive_share(high) = 0.894` with a bootstrap CI
of **[−6.72, +9.81]** — a ratio-of-differences whose denominator (the net change) can approach zero or
flip sign across draws. `decisions_sq4.md` already records the post-hoc rate-gap companion as the
response; **the thesis should name the instability as the reason, not merely the outcome.**

### SQ3

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| S3-1 | Every robustness output is post-geography-fix | **STILL OPEN — TECHNICAL** | **No.** `11b_SQ3_robustness` last ran **2026-07-30**; its manifest re-check shows four changed inputs (`dyn_panel_tract`, both `fiar_tract_B19013_*`, `nri_flood_index_tract`) and one **missing** (`data/processed/fiar_h4_state_rank_summary.csv`, moved to `output/tables/sq3/fl_az_il/` in the 2026-08-02 D-RULE pass). `06_tsunami_robustness_*.csv` are Jul 30 |
| S3-2 | No obsolete low-bootstrap artefacts remain | **VERIFIED for SQ3** | Every SQ3 table carrying a draw count uses **5,000** (`fiar_h4_state_rank_levels_ci.csv`) or 2,000. The only sub-2,000 finals in the repository are in **SQ2** (500, deliberate — see §0.3) and `hansen_replication.csv` (1,000, a method-validation run) |
| S3-3 | Smoke/final isolation | **STILL OPEN — TECHNICAL (structural)** | `data/processed/sq3_coastal_inland/` holds `coastal/`, `inland/` **and** `smoke/` — and `smoke/` contains its own `coastal/`, `inland/` and `threshold_h3_summary_coastal_inland.csv`. Smoke and final differ by one path component inside the intermediates tree. Same pattern as `data/processed/smoke/` (98 files), already recorded in `provenance_inventory.md` §4.4 |
| S3-4 | Figure provenance | **VERIFIED IMPLEMENTED, partially stale** | `FIGURE_SOURCES` declares a source for all 93 stems and `test_figure_sources.py` passes. But `sq3_fl_az_il_national_distribution` and `sq3_risk_vs_burden_normalisation` are older than their sources, and `sq3_coastal_inland_fiar_comparison` reads a table built on the pre-refresh dyn panel |
| S3-5 | Environment reproducibility | **STILL OPEN — TECHNICAL** | All three SQ3 manifests fail `test_environment_agreement` (3.12.13 artefacts vs a 3.14.6 test run) |
| S3-6 | Old per-state threshold logic surviving anywhere | **VERIFIED REMOVED** | `grep -rn "threshold.*flazil\|threshold_h4"` over `src/`, `output/`, `data/` returns **no artefact**. Three source comments affirm D-E3's removal. The only H4 material is the deliberately archived `archive/2026-07-24_threshold_h4/` |
| S3-7 | State comparison may be appendix-level | **STILL OPEN — AUTHOR/PRESENTATION DECISION** | Not treated as a defect |
| S3-8 | SQ3 ran before its own input | **NEW — STILL OPEN — TECHNICAL** | `11_SQ3_statecomparison` (15:44 UTC) and `11_SQ3_coastal_inland` (15:40 UTC) both ran **before** `10_SQ2_indicators` re-ran at **15:53 UTC** the same day, and both read `dyn_panel_tract.parquet`. Both manifests fail the hash re-check on it |
| S3-9 | Coastal Part 2D | **NEW — STILL OPEN — TECHNICAL** | The last run **skipped** Part 2D (*"PART 2D — coastal/inland burden threshold SKIPPED (not requested)"*) yet the manifest lists `threshold_h3_summary_coastal_inland.csv` as an output. The file on disk is from a **different, older** run (Aug 7 09:59) and carries `weighting = 'policy'` for all six rows |
| S3-10 | Duplicate SQ3 outputs | **NEW — STILL OPEN — TECHNICAL** | Four tables written twice under two names, **SHA-verified byte-identical**: `01_flood_risk_profile.csv` ≡ `sq3_flazil_flood_risk_profile.csv`; `02_fiar_percentile_comparison.csv` ≡ `fiar_h4_fl_az_il_rank_test.csv`; `02_fiar_risk_correlation.csv` ≡ `fiar_h4_state_rank_eal_corr.csv`; `03_indicator_comparison.csv` ≡ `dyn_fl_az_il.csv`. Separately, `fiar_response_{gradient,association}_flazil.csv` exist in **two directories** — `output/tables/sq3/fl_az_il/` (Jul 30, **stale orphan**) and `output/tables/sq1/response/` (Aug 9, current) |

### SQ4 — the general-equity modelling block

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| S4-1 | **All eligible ACS tracts as the intended primary universe** | **STILL OPEN — METHODOLOGICAL. The two primary blocks disagree, and the disagreement is exactly the zero-policy set** | **§1.3** runs on **82,386** tracts (3,142 counties, 51 states) including **18,371 zeros**. **§1.4** runs on **64,015** — and `82,386 − 18,371 = 64,015` **exactly**. The code confirms: *"(n_policies_y1 > 0): the conditional sample used by the adjusted models"* ([12:674](../src/12_SQ4_equity.py#L674)). So §1.4's primary is **NFIP-positive only**, and the zero-inclusive version is the *robustness* check (`r04`) — the reverse of the stated intent |
| S4-2 | NFIP-positive restriction as robustness where applicable | **STILL OPEN — METHODOLOGICAL (inverted)** | as S4-1. **And the choice is not innocuous:** `r04_zero_inclusive` moves the poverty coefficient by 1.8×–7.8× — `total_coverage` −0.0168 → **−0.0607** (3.6×), `building_ded` −0.0045 → **−0.0352** (7.8×), `contents_ded` −0.0225 → −0.0416 (1.8×), `combined_ded` −0.0072 → −0.0383 (5.4×). This is the largest specification sensitivity in SQ4 |
| S4-3 | Zero-policy treatment | **STILL OPEN — METHODOLOGICAL** | Handled correctly *within* §1.3 (`log1p`, zeros retained, unrounded crosswalk-adjusted counts, justification recorded in `LOG1P_JUSTIFICATION`); the open question is §1.4 |
| S4-4 | Five continuous/share outcomes | **VERIFIED IMPLEMENTED** | `PRIMARY_OLS_METRICS = [m for m in METRICS if m[0] != "n_policies"]` → `total_coverage`, `building_ded`, `contents_ded`, `combined_ded`, `contents_takeup`. All five present in `01_primary_poverty_models_2024.csv`, all n = 64,015 |
| S4-5 | Policy-count model separately | **VERIFIED IMPLEMENTED** | Own Section 1.3, one log-linear OLS, headline spec `A_housing`; NB2 is 12b robustness; *"no model-family selection happens anywhere anymore"* |
| S4-6 | County clustering | **VERIFIED IMPLEMENTED** | `se_cluster`/`t_cluster`/`p_cluster`/`dof_cluster` on every primary row (2,926 dof → 2,927 clusters); HC1 retained in parallel columns |
| S4-7 | State fixed effects | **VERIFIED IMPLEMENTED** | *"plus owner_share + mortgage_share + state FE in every specification"* ([12:462](../src/12_SQ4_equity.py#L462)) |
| S4-8 | Functional form | **IMPLEMENTED BUT FINAL VERIFICATION STILL REQUIRED** | `log1p` on four $ outcomes, `pp` on the share outcome. Justification recorded. **Note:** `log1p` on a tract *total* in dollars means a 1-unit shift matters only near zero — defensible, but the elasticity reading changes when zeros are included (S4-1), which is part of why r04 moves so much |
| S4-9 | Interpretation of poverty coefficients | **IMPLEMENTED BUT FINAL VERIFICATION STILL REQUIRED** | `effect_per_10pp` is reported in **percent** for `log1p` outcomes and **pp** for the share outcome, with `effect_unit` naming which — good. Verify the thesis text keeps percent-vs-pp straight |
| S4-10 | Associational, not causal, language | **VERIFIED IMPLEMENTED** | *"The analysis is descriptive/associational; no causal claims are made."* (module docstring); *"associations, not causal effects"* printed in the console block. **Zero** matches for `mediat`, `oaxaca`, `blinder`, `caused by`, `due to`, `drives` across `12_SQ4_equity.py` |
| S4-11 | Model family is an open AUTHOR DECISION | **STILL OPEN — METHODOLOGICAL / AUTHOR DECISION** | Confirmed open. Established alternatives that fit the outcome structure — fractional/beta regression for the share outcome, Poisson/PPML with an exposure offset for the $ totals, a two-part (hurdle) model that separates presence from intensity — are named for comparison only. **None is implemented or recommended for adoption.** The two-part framing is the one that speaks directly to S4-1, since it makes the zero/positive split a modelled object rather than a sample choice |
| S4-12 | **12b's baseline is not 12's primary** | **NEW — STILL OPEN — TECHNICAL** | `r04`'s `baseline` rows use **n = 63,307**; 12's primary uses **64,015** — a 708-tract gap. The r04 comparison is therefore not a clean like-for-like against the current primary. 12b is also stale on five inputs |

### H6

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| H6-1 | `log(FIAR) = log(premium) − log(income)`, so `β_FIAR = β_premium − β_income` | **VERIFIED IMPLEMENTED** | `03_h6_identity_diagnostic_2024.csv`: `max_abs_identity_gap` = 6.1e-14, 2.2e-14, 9.9e-14, 2.4e-14 across the four specs — machine precision |
| H6-2 | Identical samples within each specification | **VERIFIED IMPLEMENTED** | All three outcomes taken from the **same file and same load** ([12:1490](../src/12_SQ4_equity.py#L1490)); n identical within each spec (24,852 / 24,570 / 24,570 / 24,570). The identity diagnostic exists precisely to catch a join drift |
| H6-3 | Coefficient transformation | **VERIFIED IMPLEMENTED** | `poverty_coef_per_pp` and `poverty_coef_per_10pp` both reported; the ×10 relation holds exactly |
| H6-4 | State-FE interpretation | **VERIFIED IMPLEMENTED** | State FE in every spec; `flood_eal` deliberately excluded from the base controls so the poverty gradient can be watched as risk is added |
| H6-5 | Sample changes across specifications | **STILL OPEN — TECHNICAL (interpretive)** | Spec 1 has **n = 24,852**; specs 2, 3 and 2s have **n = 24,570**. The 282-tract drop coincides with the risk controls entering. So the spec-1 → spec-2 attenuation (β_FIAR 0.02224 → 0.02029) **confounds control addition with a sample change**. Specs 2 → 3 (both 24,570) is clean. Also note even spec 1's 24,852 is 634 short of the 25,486 FIAR panel |
| H6-6 | No mediation / Oaxaca language | **VERIFIED IMPLEMENTED** | Zero matches. The identity is described as a *"wiring diagnostic"*, which is exactly right — it is algebra, not a decomposition of a causal effect |
| H6-7 | Control-related attenuation claims comparing different samples | **STILL OPEN — TECHNICAL** | as H6-5 — the one comparison the thesis is most likely to make is the one that is not sample-clean |
| H6-8 | *"Higher poverty → higher FIAR primarily through lower income rather than higher premiums"* | **VERIFIED — but the handover understates it** | Spec 1: β_premium = **−0.002527**, β_income = **−0.024764**, β_FIAR = **+0.022237**. The income channel contributes +0.024764, i.e. **111 %** of the FIAR gradient; the premium channel contributes **−0.002527**, i.e. **−11 %**. Premiums are *lower* in poorer tracts and therefore **partially offset** the gradient. The accurate sentence is not "primarily through income rather than premiums" but "**entirely through income; the premium channel works against it**" |

### H7

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| H7-1 | H7 now uses the national 2024 policy-weighted median FIAR, not SQ2's τ* | **VERIFIED IMPLEMENTED** | `read_h7_reference()` selects the unique row with `year == 2024`, `weighting == "policy_count"`, `statistic == "P50"` from `output/tables/sq1/primary/02_fiar_distribution_2024.csv`, **by column value, never by position**; exactly one match required. `read_tau_star()`, `H7A_TAU_OUTCOME` and the read of `threshold_h3_summary.csv` are **gone** from the H7 path. A test asserts the literal does not appear in the source. Reference value: **0.009617377997823633** |
| H7-2 | Reference is explicitly empirical, not normative | **VERIFIED IMPLEMENTED** | *"an EMPIRICAL RELATIVE reference … and NOT a normative affordability threshold. Nothing here calls a tract 'unaffordable'; the language throughout is above-reference / at or below the reference."* Carried into the artefact as `reference_label` and `reference_treatment` |
| H7-3 | Household FIAR approximated from tract premium + ACS income distribution, not observed | **VERIFIED IMPLEMENTED** | `bracket_mass_below()` over B19001's 16 brackets with **linear within-bracket interpolation**, stated in the code *and* written into the artefact as `interpolation = "linear within the cutoff bracket"`. Top bracket capped at $300k so its midpoint is the documented $250k convention — labelled a choice, not a published figure |
| H7-4 | Result ≈ 50.8 % / 50.9 %, no meaningful national understatement | **VERIFIED — but the handover has the two figures the wrong way round** | Actual: **HBS (household-distribution) = 0.507990**; **tract_classification_share = 0.508916**; **δ = −0.000926**, one-sided p = **0.577211**, Holm p = 0.577211 (family size 1), 95 % CI **[−0.013383, +0.011866]**, n = 25,486, 2,013 counties, 2,000 draws. The handover assigns 50.8 % to the tract/median-based figure and 50.9 % to the household one; it is the **reverse**. This matters because it flips the sign of δ: the household share is *lower* than the tract-classification share, so the point estimate runs **against** the hypothesised direction. Verdict on file: **not supported** |
| H7-5 | H7a/H7b inferential status accurately documented | **VERIFIED IMPLEMENTED** | H7a: `role = "confirmatory"`, `holm_family_size = 1`, one-sided plus-one county-block bootstrap, reference fixed across draws (recorded in `reference_treatment`). Step-E row: `role = "sensitivity (non-confirmatory)"`. H7b: descriptive, and the tercile decomposition carries `H7A_ARITHMETIC_NOTE` — *"an ILLUSTRATION, not a test"* |
| H7-6 | Audit H7 primarily as a measurement / aggregation check | **AGREED — and that framing is now the only defensible one** | With the reference set to the policy-weighted median **of the same panel**, `decisions_sq4.md` notes the policy-weighted classification share is ≈ 0.5 *by construction*. The household-weighted one is not, but lands at 0.5089 anyway. So δ is a difference between two ≈ 50 % quantities, and the test measures whether the **unit of classification** shifts the share at the median — a measurement question, exactly as the handover says. It cannot carry an equity claim |
| H7-7 | Main text vs appendix | **AUTHOR / PRESENTATION DECISION** | Not a defect |
| H7-8 | Preregistered τ*-CI sensitivity rows | **NEW — STILL OPEN — DOCUMENTATION** | `preregistration_sq4.md` §4 declares two sensitivity rows at τ* = 0.62 % and 1.48 % and states *"Both sensitivity rows are reported whatever they show … neither may be moved to an appendix on the ground of its outcome."* They are **deleted** (D-H7-REF, "What was removed"), correctly, since the new reference has no CI. The preregistration is deliberately unedited — so the thesis must explain the removal explicitly |

### H8a

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| H8a-1 | `S0 − S1 = (P0 − P1)·Cbar0 + P1·(Cbar0 − Cbar1)` | **VERIFIED IMPLEMENTED, exactly** | [10_SQ2_indicators.py:1249](../src/10_SQ2_indicators.py#L1249): `extensive = float(np.sum((P0 - P1) * Cbar0))`, `intensive = float(np.sum(P1 * (Cbar0 - Cbar1)))` |
| H8a-2 | Extensive-loss component | **VERIFIED** | +8,404,491,758 nationally (share 1.396) |
| H8a-3 | Intensive coverage-per-policy component | **VERIFIED** | −2,385,710,455 nationally (share −0.396) — coverage per policy **rose** |
| H8a-4 | Baseline-normalised post-hoc rates | **VERIFIED IMPLEMENTED and correctly labelled** | `ext_rate` and `cushion_rate` per tercile; the low−high rows carry `selection = "post hoc, chosen after the preregistered share-gap CI proved uninformative"` and `hypothesis = "H8a companion (descriptive, exploratory)"`. `ext_rate` gap = 0.00480, CI [−0.00325, +0.01392]; `cushion_rate` gap = 0.00799, CI [+0.00607, +0.00981] |
| H8a-5 | Sign conventions | **VERIFIED** | + = coverage fell throughout; the decomposition identity holds by construction |
| H8a-6 | Canonical figure inputs | **VERIFIED, with a caveat** | `sq2I_fig2` reads the `MARGIN_DECOMP` row of `dyn_distribution_tract_national.csv` and asserts the identity in the artefact before drawing. `sq4_h8a_adjustment_by_income_tercile` reads `04_h8a_decomposition_by_tercile_2024.csv`. **Caveat:** the figure is 2026-08-07, its source 2026-08-09 |
| H8a-7 | **Do not say "surviving policies"** | **STILL OPEN — DOCUMENTATION (one instance)** | Drawn labels are correct: *"Extensive (fewer policies)"* / *"Intensive (thinner policies)"*. But the source comment at [13_figures.py:4007](../src/13_figures.py#L4007) reads *"surviving policies GREW, offsetting"* — policy-level survival language the data cannot support (no stable property identifier). **Note the other matches are fine:** `09c` and `10_SQ2_threshold` say *"survivor **tracts**"*, which is tract-level and legitimate |
| H8a-8 | Post-hoc status must remain visible | **VERIFIED IMPLEMENTED** | Visible in the filename (`_post_hoc_`), in the `selection` column, and in the module docstring's "W4 / W5 additions … (POST HOC / EXPLORATORY)" block |

### H8b

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| H8b-1 | Potentially appendix-only or removable; ecological interpretation | **STILL OPEN — AUTHOR DECISION. No statistical defect found** | `04_h8b_free_clear_sfha_2024.csv` carries `inference = "county-clustered SE; DESCRIPTIVE, ecological"` **on every row** — the caveat is already in the artefact, not only in prose. n = 24,181, 1,976 counties. The headline interaction `fc_x_sfha` = +0.0981, p = 0.167 (**null**); `free_clear_share` p = 0.800; `sfha_share` = −0.108, p = 0.051. A null interaction reported with an explicit ecological caveat is defensible either way — the placement decision is yours |

### H8c

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| H8c-1 | Policy erosion outside SFHA | **VERIFIED** | non-SFHA `CER = +0.0476` (positive = eroded) |
| H8c-2 | Policy growth inside SFHA | **VERIFIED** | SFHA `CER = −0.0210` (negative = grew) |
| H8c-3 | Pattern visible across income terciles | **VERIFIED** | SFHA CER: low −0.0126, medium −0.0274, high −0.0217 (all growth). non-SFHA CER: low **+0.0619**, medium +0.0451, high +0.0391 (all erosion) |
| H8c-4 | Strongest contrast potentially in low-income tracts | **IMPLEMENTED BUT FINAL VERIFICATION STILL REQUIRED — the ordering is not established** | Contrast (non-SFHA − SFHA): low **0.0745**, medium **0.0725**, high 0.0607. Low exceeds medium by **0.002**, and **no CI is reported on these contrasts**. The defensible statement is the *level*: non-SFHA erosion is clearly highest in low-income tracts (6.2 % vs 4.5 % vs 3.9 %). "Strongest contrast in low-income tracts" over-reads a low-vs-medium tie |
| H8c-5 | SFHA definition | **VERIFIED IMPLEMENTED** | One project rule, D-zone: `ratedFloodZone LIKE 'A%' OR 'V%'`, reached through the shared SQ2 aggregation so no second derivation exists ([12:1679](../src/12_SQ4_equity.py#L1679), [12:2558](../src/12_SQ4_equity.py#L2558)) |
| H8c-6 | Weighting / sample | **VERIFIED IMPLEMENTED** | Zone × tercile cells with an explicit `min_policies_floor = 10` and a `floor = 1` companion (`04_h8c_zone_floor1_2024.csv`); cell counts carried per row (`n_cells_cer`, `n_cells_cdidii`); canonical tercile cuts recorded as `tercile_cut_lo/hi` |
| H8c-7 | Within-tract companion | **VERIFIED IMPLEMENTED** | `04_h8c_e2_within_tract_2024.csv`, computed from `dyn_panel_tract_zone.parquet` (102,768 rows) — the within-tract contrast that removes cross-tract composition |
| H8c-8 | Compositional differences | **VERIFIED IMPLEMENTED** | `04_h8c_e1_composition_2024.csv` plus `share_policies_y0` / `share_cells` / `composition_note` columns on the zone × tercile table |
| H8c-9 | Mandatory purchase described only as "consistent with" | **VERIFIED IMPLEMENTED** | The choice-set matrix labels the zones *"mandatory purchase CAN bind (SFHA)"* / *"cover voluntary (non-SFHA)"* — modal, not causal |

### H9 / CRS

| # | Handover item | Classification | Evidence |
|---|---|---|---|
| H9-1 | Participation definition | **VERIFIED IMPLEMENTED** | D-M1: `crsClassCode <= 9` is discounted; **NULL and class 10 alike are "no discount"**, implemented as one `CASE WHEN` ([12:2995](../src/12_SQ4_equity.py#L2995)) |
| H9-2 | Class coding / class 10 / missing values | **VERIFIED IMPLEMENTED, with the limitation stated** | *"how exceptions are encoded (class 10 vs NULL) is not documented and is stated as a limitation"* — carried in the artefact, not just the code |
| H9-3 | Participation vs depth | **VERIFIED IMPLEMENTED** | Two distinct measures: `crs_participation_share` (policy-weighted share discounted) and `crs_depth_mean_class` (policy-weighted mean class **among participants only**, per append A2) |
| H9-4 | Class number ↔ discount depth relationship | **VERIFIED IMPLEMENTED** | `H9_DEPTH_SIGN_NOTE` — *"LOWER CLASS = DEEPER DISCOUNT. crsClassCode runs 1 (deepest) to 10 (none)"* — is written into **every row** of both output tables |
| H9-5 | No unsupported class → discount-percentage conversion | **VERIFIED — none exists** | No multiplier, no `discount_pct` column, no `× 5` anywhere in the CRS path. A2 confines percentages to text as nominal upper bounds |
| H9-6 | Do not force monotonicity by income tercile | **VERIFIED — the data are non-monotone and the code does not force it** | Participation: low **0.7187**, medium **0.7913**, high **0.7436**. Depth (mean class, lower = deeper): low **6.923**, medium **6.684**, high **6.769**. Medium is best on both |
| H9-7 | *"Low-income tracts show lower CRS participation and somewhat weaker average CRS classifications than the medium-income group"* | **VERIFIED — the wording is accurate, including its restriction to the medium group** | Low < medium on participation (0.719 vs 0.791) and weaker on depth (6.92 vs 6.68). Low is also below high on participation. The gradient regression agrees: participation −0.00265 per pp poverty (p < 0.001); depth +0.00625 per pp (p = 0.021, higher class = shallower) |
| H9-8 | **Depth is estimated on a selected subsample** | **NEW — STILL OPEN — TECHNICAL (interpretive)** | Participation: n = **62,727**, 2,915 counties. Depth: n = **27,420**, **844 counties**. Depth is conditional on the tract having ≥ 1 participating policy — and participation itself falls with poverty. The depth coefficient is therefore **conditional on selection into participation** and should be described that way |
| H9-9 | **Tract-level and policy-level participation diverge sharply** | **NEW — DOCUMENTATION** | `participation_share_policy_weighted` = 0.72 for low-income tracts, but `n_tracts_without_participants` = **16,615 of 28,135 (59 %)**. Policy-weighted and tract-counted "participation" tell different stories; the thesis must say which it means |

### Possible additional equity analysis

| Item | Classification |
|---|---|
| Rental households, mobile homes, other distributional dimensions | **OPTIONAL EXTENSION.** No missing dimension was found that prevents the thesis questions from being answered. Two things worth knowing when you decide: (i) the NFIP sample is filtered to single-family homes (`OCCUPANCY_TYPE = [1, 11]`), so a mobile-home or rental cut would require reopening the Stage-03 filter, not just adding a table; (ii) the tenure data already in the pipeline (B25003, B25091) support a renter/owner descriptive cut **within the existing universe** at low cost, if you want one. Neither is required for validity |

### Final freeze

| Item | Classification |
|---|---|
| Freeze only after individual review, P0/P1 resolution, and outstanding decisions | **AGREED — and this reframes my earlier P0** | See §0.4 |

## 0.4 `CODE READY — FINAL RERUN REQUIRED` vs `CODE/ANALYSIS ISSUE`

Applying the handover's distinction to everything found:

**CODE READY — FINAL RERUN REQUIRED** (the code is right; only the artefact is behind)
`10_SQ2_threshold` · `10b_SQ2_robustness` · `11_SQ3_coastal_inland` · `11_SQ3_statecomparison` ·
`11b_SQ3_robustness` · `12b_SQ4_robustness` · `09c` · `09e` · the `sq1_B25119` chain ·
31 of 93 figures. **None of these is a code defect.**

**CODE/ANALYSIS ISSUE** (something must change before or independently of the re-run)

| ID | Issue | Type |
|---|---|---|
| C1 | **`output/tables/provenance/` does not exist and has never been committed.** Stages 00, 03, 03b, 03c, 04, 06 and **07** write their manifests there | provenance |
| C2 | **`09d_benchmark_appendix.py` records no inputs at all** — `inputs: []`, `declared_inputs: []` — so staleness is undetectable for the Choi appendix | provenance |
| C3 | **The SQ4 §1.3 / §1.4 universe split** (82,386 vs 64,015 = exactly the zero-policy set), with the zero-inclusive version as *robustness* rather than primary | methodological |
| C4 | **`10b`'s header describes a bootstrap that re-searches tau**, contradicting the analytic HC0 implementation it documents | documentation |
| C5 | **The figure-registry guard is broken** — the dynamic save site at [13_figures.py:4581](../src/13_figures.py#L4581) makes `.+\.png` match every stem, so ~74 of 93 entries "fail" and the duplicate-save-site check protects nothing | test |
| C6 | **Two CT tests fail on an obsolete premise** — `test_the_legacy_keys_join_nothing` asserts legacy CT keys do not match ACS, but the panel now carries planning-region GEOIDs, i.e. the fix worked | test |
| C7 | **`LEDGER = ()` in `test_sq1_regression.py`** with a pre-repair frozen baseline, so 40 regression tests fail and the change-ledger mechanism protects nothing for SQ1/SQ2 | test |
| C8 | **No PENDING ledger blocks for D4, D5, D6** — only D2 (retired) and D3 (pending) exist, so three ratified design changes have no declared transition to verify against | test |
| C9 | **H2, a preregistered confirmatory family, runs at 500 bootstrap draws** because it lives inside the robustness script | methodological |
| C10 | **13 stale references to `08_CER_CDI_DII_Indicators.py`** in `13_figures.py` and 2 to `07_fiar.py` in the SQ3 files — both renamed long ago; these sit in the very comments that tell a reader where a figure's numbers come from | documentation |
| C11 | **25 orphan `.pyc` files** in `src/__pycache__/` from deleted scripts, across two interpreter versions (`09_SQ1_B19013`, `10_threshold_reg`, `14_figures`, `12a_SQ4_income_thresholds`, …). Harmless to execution, but they are why a grep for `switching_intercept` appears to find live code | hygiene |
| C12 | **`scripts/audit_reproducibility.py` writes two CSVs while declaring itself read-only** | documentation |
| C13 | Three stale documentation paths: `core_geo.py` → `output/tables/geography_diagnostics/connecticut/` (absent); `tests/baseline/sq1_current/README.md` → `src/09_SQ1_B19013.py` (renamed); `provenance_inventory.md` §4.4 → `threshold_h3_manifest.json` in `data/processed/` (it is in `output/tables/sq2/`) | documentation |
| C14 | `config.NFIP_PATH` hardcoded to `C:\Users\User\…` — a different user profile (dead, but misleading); `CENSUS_API_KEY` is a live credential in a file that is correctly gitignored but present in every OneDrive sync | config |
| C15 | Three orphan figures with **no producer** anywhere in the repository: `output/figures/diagnostics_stage2/lr_profile_diagnostic_{CER,CDI,DII}.png` | orphan |
| C16 | Four SQ3 tables written twice under two names (SHA-verified identical) + two stale `*_flazil` orphans in the SQ3 tree superseded by copies in `output/tables/sq1/response/` | orphan |
| C17 | `scripts/draw_sq4_presentation.py` is **untracked** yet produced 8 figures on disk | provenance |

---

# PART I — EXECUTIVE STATUS

| Component | Status | Note |
|---|---|---|
| Data pipeline (00 → 07) | **GREEN** | code sound; C1 is a provenance gap, not an analysis gap |
| NRI (08) | **GREEN** | manifest clean |
| SQ1 primary + robustness (09, 09b) | **GREEN** | both manifests re-hash clean, post-repair |
| SQ1 satellites (09c, 09d, 09e) | **AMBER** | stale; C2 |
| SQ2 indicators (10_SQ2_indicators) | **GREEN** | manifest clean; margin identity verified |
| **SQ2 threshold (10, 10b)** | **RED** | code ready, artefacts superseded, **and the handover documents the superseded design** |
| SQ3 (11 state, 11 coastal, 11b) | **AMBER** | all three stale; Part 2D skipped |
| SQ4 primary (12) | **AMBER** | manifest clean, but C3 is an open universe question in a *primary* block |
| SQ4 robustness (12b) | **AMBER** | stale; baseline ≠ primary sample |
| Figures (13) | **AMBER** | 31/93 stale, 6 draw a superseded estimator, guard broken |
| Reproducibility / provenance | **AMBER** | 9/22 manifests stale, 7 missing, environment split |
| Statistical documentation | **AMBER** | excellent in `docs/`; the **handover itself** is the stale artefact |
| Tests | **AMBER** | 66 failures, all traceable, none a new analytical defect |

**SQ4 moved GREEN → AMBER** on this pass because C3 is a live methodological question inside a primary
block, not a polish item.

## The two sentences that matter

> **1.** Every SQ2 threshold number on disk was produced by a superseded estimator on a superseded
> sample, is labelled `run_mode = final` / `valid_for_inference = True`, **and the handover describes
> that superseded design as current**. Reconcile the design question first, then re-run.

> **2.** SQ4's two primary blocks run on different universes, and the difference is exactly the 18,371
> zero-policy tracts (82,386 − 18,371 = 64,015). Which one is primary changes the poverty coefficient
> by a factor of 1.8 to 7.8.

---

# PART II — WHAT IS ALREADY SOLID

Do not reopen without a specific reason. Each is evidenced in Part 0.

1. **Counting unit** (§G / S2 context) — one snapshot definition, one SQL site, enforced by a
   source-level test that sweeps all of `src/`. `counting_unit_label()` writes a self-describing
   string into every artefact.
2. **Connecticut harmonisation** (G1, G10) — a forced bijection with both conditions asserted at build
   time; recovery measured at 282/285/716/879 across the chain.
3. **Vintage rescue** (G2–G8) — exact partitions only; the withdrawn estimator now raises; the
   count-sum and the median interpolation are separated in the docstring.
4. **FIAR denominator** — B19013 primary everywhere; single producer per canonical artefact; 09c
   asserts its basis rather than accepting a flag.
5. **CBO / Choi separation** (S1-2 … S1-5) — one benchmark drives H1; Choi is appendix-only; the two
   weightings are distinct rows with distinct prose and materially different values.
6. **SQ2 indicator definitions and the margin identity** (I1–I5) — the decomposition is exact and the
   figure asserts it in the artefact before drawing.
7. **H6's identity diagnostic** (H6-1) — machine-precision, per specification, and correctly described
   as a wiring check rather than a causal decomposition.
8. **H7's reference plumbing** (H7-1 … H7-3, H7-5) — read by column value from the canonical SQ1 table,
   never hardcoded, with a test forbidding the literal.
9. **H9's coding rules** (H9-1 … H9-5) — NULL and class 10 handled identically, sign note in every row,
   no unsupported percentage conversion.
10. **Inferential labelling discipline** — exactly one confirmatory test in SQ4, post-hoc work marked
    in filename *and* column, ecological caveats carried in the artefact.
11. **Technical-debt hygiene** — four live `TODO(author decision)` markers in ~2.5 MB of code, each
    with a written rationale.

---

# PART III — CRITICAL BLOCKERS

| ID | Pri | Area | Verified problem | Consequence | Required action | Author decision? |
|---|---|---|---|---|---|---|
| **B0** | **P0** | SQ2 design | **Handover and code describe two different primary estimators** (§0.1). Seven design elements disagree | Until resolved, *any* SQ2 re-run may produce the wrong thing | Confirm D2–D6 stand (code correct) or withdraw them (handover correct) | **YES — first decision** |
| **B1** | **P0** | SQ2 threshold | Artefacts from the pre-D3/D4/D5/D6 estimator, `grid_max_points = 300`, `weighting = 'policy'`, marked valid | Every τ̂, β, Δβ, CI and verdict is wrong for the ratified design | Re-run `--mode final` after B0 | after B0 |
| **B2** | **P0** | SQ2 threshold | Same run used a **pre-geography-repair** input (`fiar_tract_B19013_2023` sha `e019d05…`, Jul 28) | Estimation sample predates the repair | same re-run | no |
| **B3** | **P0** | SQ3 coastal | `threshold_h3_summary_coastal_inland.csv` also `weighting = 'policy'`, all six rows | The only SQ3 threshold result is invalid for the current design | Re-run `--mode final` after B1 | no |
| **B4** | **P1** | SQ4 | **§1.3 (82,386) and §1.4 (64,015) use different universes**; the gap is exactly the 18,371 zeros; r04 shows 1.8×–7.8× coefficient movement | The stated primary universe is not what §1.4 estimates, and the choice is the largest sensitivity in SQ4 | Decide the primary universe for §1.4; make the other the robustness | **YES** |
| **B5** | **P1** | Reproducibility | `output/tables/provenance/` absent and never committed (7 stages) | Upstream provenance chain unauditable from the repo | Re-run 07 (at minimum); commit the directory | no |
| **B6** | **P1** | SQ1 | 09d records **no inputs**; 09c, 09e, `sq1_B25119` stale | Choi appendix has no staleness detection; the dose-response premise for SQ2 is 12 days old | Add `stage_inputs()` to 09d; re-run the SQ1 satellites | no |
| **B7** | **P1** | SQ3 | 11 and 11-coastal ran **before** `10_SQ2_indicators` re-ran the same day; 11b is 11 days stale with one missing input; Part 2D skipped but manifested | SQ3 describes a pre-refresh panel | Re-run in dependency order; fix the Part-2D manifest claim | **YES** (2D policy) |
| **B8** | **P1** | SQ4 robustness | 12b stale on 5 inputs; its `baseline` n = 63,307 ≠ 12's primary n = 64,015 | R-blocks compare against numbers that moved, on a sample that is not the primary | Re-run 12b; reconcile the 708-tract gap | no |
| **B9** | **P1** | Figures | 31/93 older than a declared source; 6 draw the superseded estimator | Figures a reader cannot tie to any current table | Re-run 13 last | no |
| **B10** | **P1** | Tests | C7 + C8: `LEDGER = ()` against a pre-repair baseline; no PENDING blocks for D4/D5/D6 | The mechanism that proves a re-run moved only what it should is inoperative | Declare, verify, then re-freeze — in that order | **YES** |
| **B11** | **P1** | Reproducibility | All 18 manifests fail the environment check (3.12.13 artefacts vs 3.14.6 test run) | Cannot attribute artefacts to the testing environment | Run the freeze and the suite in the conda 3.12.13 env | **YES** |
| **B12** | **P2** | SQ2 | C9: H2 confirmatory at 500 draws; 10b's 8 verdict flips at 500 draws near α | Confirmatory precision set by file location; flips may be MC noise | Raise final battery to 2,000, or report MC error | **YES** |
| **B13** | **P2** | H6 | Spec 1 (n = 24,852) vs specs 2/3 (n = 24,570): the headline attenuation confounds controls with a 282-tract sample change | An attenuation claim the thesis is likely to make is not sample-clean | Report the common-support estimate, or state the confound | **YES** |
| **B14** | **P2** | H8c | The low-vs-medium contrast ordering (0.0745 vs 0.0725) has no CI | "Strongest contrast in low-income tracts" over-reads a tie | Report levels, or add a CI to the contrast | **YES** |
| **B15** | **P2** | H9 | Depth estimated on 27,420 tracts / 844 counties, conditional on participation, which itself falls with poverty | Selection-conditional coefficient read as unconditional | State the conditioning | no |
| **B16** | **P2** | Tests | C5 + C6: figure-registry guard vacuous; two CT tests on an obsolete premise | Two guards protect nothing; red tests mask real ones | Fix both | no |
| **B17** | **P2** | Docs | C4, C10, C13: 10b's header contradicts its own implementation; 15 stale script-name references; 3 stale paths | Documentation names files and methods that do not exist | Correct | no |
| **B18** | **P2** | SQ3 | C16: four byte-identical duplicate tables; two stale `*_flazil` orphans | A reader can cite a Jul-30 file | Delete orphans; choose one naming convention | **YES** |
| **B19** | **P2** | Reproducibility | No runner for SQ2/SQ3/SQ4/figures — and the order was in fact violated (B7) | Non-obvious order, no guard | `run_all.py` or a documented ordered list | **YES** |
| **B20** | **P2** | Geography | G9: three legacy-CT tracts in SQ1 only, untested and undocumented downstream | SQ1's universe ≠ SQ2/3/4's by 3 tracts | Document; add the assertion test | **YES** |
| **B21** | **P2** | SQ3 docs | No `preregistration_sq3.md` | H4/H5 have no pre-analysis declaration | Write one, or declare SQ3 descriptive by design | **YES** |
| **B22** | **P3** | Hygiene | C11, C12, C14, C15, C17 + `final_console_12*.txt` + the two audit CSVs I created | Confusing orphans; a live credential on disk | Clean up; rotate the key | partly |

---

# PART IV — SCRIPT-BY-SCRIPT READINESS MATRIX

`Stat / Data / Code / Docs`: ✔ inspected and satisfactory · ○ contract level only · ✖ issue · – n/a

| Script | Role | State | Stat | Data | Code | Docs | Tests | Remaining work | Pri | Ready? |
|---|---|---|---|---|---|---|---|---|---|---|
| `00_nfip_data_load.py` | upstream | manifest missing | – | ✔ | ○ | ✔ | `test_nfip_filters` | C1 | P1 | YES, MINOR POLISH |
| `01_nfip_explore.py` | diagnostic | write-free | – | ○ | ○ | ✔ | — | no stale guard | P3 | YES |
| `02_nfip_quality_check.py` | diagnostic | write-free | – | ○ | ○ | ✔ | `test_nfip_filters` | — | P3 | YES |
| `03_nfip_filters_applied.py` | upstream | current | – | ✔ | ○ | ✔ | `test_nfip_filters` (37) | C1 | P1 | YES, MINOR POLISH |
| `03b_counting_unit_diagnostic.py` | prereg evidence | current | ✔ | ✔ | ○ | ✔ | `test_in_force_single_definition` | C1 | P2 | YES |
| `03c_rate_generation_cohorts.py` | diagnostic | Jul 28 | – | ○ | ○ | ✔ | — | C1 | P2 | YES, MINOR POLISH |
| `04_acs_data_load.py` | upstream | no stale guard | – | ○ | ✖ | ✔ | — | add guard; C1 | P2 | NO — REVIEW REQUIRED |
| `05_acs_quality_check.py` | diagnostic (155 KB) | write-free | – | ○ | ○ | ○ | — | body not read | P3 | NO — REVIEW REQUIRED |
| `06_acs_filters_applied.py` | upstream | current | – | ✔ | ○ | ✔ | `test_vintage_topology` | C1 | P1 | YES, MINOR POLISH |
| **`07_acs_nfip_match.py`** | canonical matcher | current, clean log | ✔ | ✔ | ✔ | ✔ | 101 tests across 3 files | C1; document G9 | P1 | YES, MINOR POLISH |
| `08_NRI.py` | upstream | clean | ✔ | ✔ | ○ | ✔ | `test_nri` (14) | — | – | **YES** |
| **`09_SQ1_national.py`** | SQ1 primary | clean, Aug 9 | ✔ | ✔ | ○ | ✔ | `test_sq1_core` (132), `test_fiar` (35) | no stale guard; body not read | P2 | YES, MINOR POLISH |
| `09b_SQ1_robustness.py` | SQ1 robustness | clean, Aug 9 | ○ | ✔ | ○ | ✔ | `test_09b_upstream_alignment` (44) | body not read | P2 | NO — REVIEW REQUIRED |
| `09c_FIAR_response_link.py` | SQ1 dose-response | **stale** | ○ | ✖ | ○ | ✔ | 44 tests | re-run | P1 | CODE READY — RERUN |
| `09d_benchmark_appendix.py` | SQ1 appendix | **no inputs recorded** | ✔ | ✖ | ✖ | ✔ | `test_sq1_appendix` (50, 5 fail) | C2 + re-run | P1 | NO — ISSUE FOUND |
| `09e_income_basis_comparison.py` | SQ1 diagnostic | **stale** | ○ | ✖ | ○ | ✔ | — | rebuild B25119 chain | P1 | CODE READY — RERUN |
| `10_SQ2_indicators.py` | SQ2 indicators | clean, Aug 9 | ✔ | ✔ | ○ | ✔ | `test_dynamic_indicators` (89) | body not fully read | P2 | NO — REVIEW REQUIRED |
| **`10_SQ2_threshold.py`** | SQ2 primary H3 | **code current, artefacts superseded** | ✔ | ✖ | ✔ | ✔ | 6 files, ~200 tests | **B0 then re-run** | **P0** | CODE READY — RERUN (after B0) |
| `10b_SQ2_robustness.py` | SQ2 robustness + **H2** | stale; header wrong; 500 draws | ○ | ✖ | ○ | ✖ | `test_sq2_imposed_tau` (12) | C4, C9, re-run | **P0** | NO — ISSUE FOUND |
| `11_SQ3_statecomparison.py` | SQ3 state (106 KB) | stale; duplicate outputs | ○ | ✖ | ✖ | ○ | `test_sq3_statecomparison` (12) | re-run; C16 | P1 | NO — ISSUE FOUND |
| `11_SQ3_coastal_inland.py` | SQ3 coastal | stale; 2D skipped; 2D artefact superseded | ○ | ✖ | ○ | ✔ | `test_sq3_coastal_inland` (7) | re-run `--mode final` | **P0** | NO — ISSUE FOUND |
| `11b_SQ3_robustness.py` | SQ3 robustness | stale + missing input | ○ | ✖ | ○ | ✔ | — | re-run | P1 | CODE READY — RERUN |
| **`12_SQ4_equity.py`** | SQ4 primary | manifest clean; **C3 open** | ✔ | ✖ | ○ | ✔ | `test_sq4_equity` (148) | B4, B13, B14, B15 | P1 | AUTHOR DECISION REQUIRED |
| `12b_SQ4_robustness.py` | SQ4 robustness | stale; baseline ≠ primary | ○ | ✖ | ○ | ✔ | `test_sq4_robustness` (24) | re-run; reconcile n | P1 | NO — ISSUE FOUND |
| **`13_figures.py`** | figures (647 KB) | 31/93 stale; guard broken | ○ | ✖ | ✖ | ○ | 12 structural tests | C5, C10, re-run last | P1 | NO — ISSUE FOUND |
| `core_io.py` | provenance layer | sound | – | ✔ | ✔ | ✔ | `test_provenance_rollout` (20) | 1 carried TODO | – | **YES** |
| `core_stats.py` | numeric layer | sound | ✔ | ✔ | ✔ | ✔ | `test_pure_helpers` | 1 carried TODO | P3 | YES, MINOR POLISH |
| `core_geo.py` | geography layer | sound | ✔ | ✔ | ✔ | ✖ | 72 tests (2 stale) | C13 | P3 | YES, MINOR POLISH |
| `sq1_core.py` | SQ1 domain lib | sound | ✔ | ✔ | ○ | ✔ | `test_sq1_core` (132) | body not fully read | P2 | YES, MINOR POLISH |
| `sq2_core.py` | SQ2 domain lib | sound | ✔ | ✔ | ✔ | ✔ | `test_in_force_single_definition` | — | – | **YES** |
| `sq2_build_durlauf_johnson.py` | Hansen input | sound | ✔ | ✔ | ○ | ✔ | `test_hansen_replication` (15) | — | – | **YES** |
| `sq2_validate_hansen.py` | Hansen replication | clean; env mismatch | ✔ | ✔ | ○ | ✔ | `test_hansen_replication` (15) | 1 carried TODO | P3 | YES, MINOR POLISH |
| `run_sq1.py` | SQ1 runner | sound | – | ✔ | ✔ | ✔ | — | — | – | **YES** |
| `scripts/audit_reproducibility.py` | audit tool | **writes despite "read-only"** | – | – | ✖ | ✖ | — | C12 | P3 | NO — ISSUE FOUND |
| `scripts/draw_sq3_presentation.py` | figure driver | sound | – | – | ✔ | ✔ | — | — | – | **YES** |
| `scripts/draw_sq4_presentation.py` | figure driver | **untracked** | – | – | ✔ | ✔ | — | C17 | P3 | YES, MINOR POLISH |

**36 modules · YES 10 · YES, MINOR POLISH 12 · CODE READY — RERUN 4 · NO — REVIEW REQUIRED 4 ·
NO — ISSUE FOUND 5 · AUTHOR DECISION REQUIRED 1.**

---

# PART V — RECOMMENDED MANUAL REVIEW ORDER

**Step 0 comes before everything, because it decides what the re-runs should produce.**

### 0. Reconcile the SQ2 design question (B0)
Read `docs/decisions_sq2.md` D2–D6 and `preregistration_sq2.md` Entry 6 against §0.1 of this
document. Decide: does the ratified bivariate / fully-switching / equal-tract / one-sided /
Hansen-LR design stand? **Nothing below is safe until this is answered.** If it stands, the handover
needs updating; if it does not, five decision-record entries need withdrawing and the code reverting.

### 1. `07_acs_nfip_match.py` — re-run only
Emits the missing upstream manifest (C1). Verify 25,486 tracts / 285 CT for 2024/B19013.

### 2. `10_SQ2_threshold.py --mode final`, then `10b`
Assert on the new summary: `weighting == "equal; one tract = one observation"`; `shape_label`,
`level_jump_supported`, `level_jump_p_*`, `tau_ci_*_cluster` **absent**; `tau_ci_method`,
`tau_ci_n_components`, `tau_ci_disconnected`, `tau_ci_covers_full_support`, `tau_ci_ok` **present**;
`weak_identification_reason` drawn from the three new flag strings, never *"wide cluster CI"*.
Confirm Stage 2b changes no verdict (`test_sq2_stage2_is_quarantined`), and that the level jump still
carries no SE, p, CI or Holm entry. Decide C9 (H2's draw count) before this run, not after.

### 3. `11_SQ3_coastal_inland --mode final` → `11_SQ3_statecomparison` → `11b`
Part 2D must actually execute. Decide the manifest/skip policy (B7) and the duplicate naming (B18);
delete the Jul-30 `*_flazil` orphans.

### 4. `run_sq1.py` for both bases; add `stage_inputs()` to 09d first
Regenerates 09c / 09d / 09e and the `sq1_B25119` tree.

### 5. **`12_SQ4_equity.py` — the methodological review, before re-running 12b**
This is the substantive session. Decide:
* **B4** — is §1.4's primary universe all 82,386 eligible tracts or the 64,015 NFIP-positive? The
  answer changes four of five headline coefficients by 1.8×–7.8×. If you keep 64,015, the thesis must
  say plainly that the five adjusted models are **conditional on NFIP presence** and that §1.3 and
  §1.4 answer questions about different populations.
* **B13** — report H6 on the common 24,570 support, or state that the spec-1 → spec-2 change mixes
  controls with a 282-tract sample shift.
* **H6 wording** — "entirely through income; premiums attenuate", not "primarily through income".
* **B14** — H8c: report the non-SFHA *levels* by tercile, not the untested contrast ordering.
* **B15** — H9: state that the depth gradient is conditional on participation.
* **H7** — decide whether a test comparing 0.5080 against 0.5089 remains "confirmatory".

### 6. `12b_SQ4_robustness.py` — re-run, then reconcile the 708-tract baseline gap and review R1–R17
Confirm `r16_new_primary_se_comparison` and `r17_new_model_battery` carry a non-primary marker in the
CSV, not only in the path.

### 7. `13_figures.py` — re-run in full, then fix the registry guard (C5) and the 15 stale script
references (C10)
Check the six SQ2-threshold figures against the new summary: τ̂ position, regime slopes, LR critical
value 7.3522767, and a **disconnected** accepted set drawn as a set rather than shaded as an interval.

### 8. Bodies not yet line-read, descending risk
`10_SQ2_indicators.py` → `09b_SQ1_robustness.py` → `11_SQ3_statecomparison.py` →
`12b_SQ4_robustness.py` → `13_figures.py` → `05_acs_quality_check.py`. **TYPE C: nothing here is
known to be wrong.**

---

# PART VI — STATISTICAL METHOD REGISTER

| Analysis | Hypothesis | Estimand | Model / test | SE / bootstrap | Multiple testing | Key source | Project adaptation | Status |
|---|---|---|---|---|---|---|---|---|
| SQ1 distribution | — | Weighted quantiles of `FIAR_median`, both weightings | `core_stats.weighted_quantiles` | County-block bootstrap, 2,000, seed 42, percentile CI, one shared resample | none | standard | county = complete 5-digit FIPS | **1** |
| SQ1 benchmark | **H1** | equal-tract median FIAR 2024 vs CBO 0.80 % | point comparison + CI | county-block percentile CI, **no p-value** | none | CBO (2017) p. 2 | directional design | **1** |
| SQ1 appendix | — | mean-premium FIAR vs Choi 1 % | descriptive | as above | none | Choi et al. (2024) | non-comparable on 3 axes; appendix-only | **4** |
| SQ1 dose-response | — | monotone gradient of CER/CDI/DII in FIAR | binned gradient, Spearman ρ, semi-elasticity | county-block | none | standard | SQ2's first-order premise | **4** |
| **H2** | **H2, confirmatory** | policy-weighted mean 2023→2024 change | county-block bootstrap of the weighted mean | **500 draws** (see C9) | **Holm over {CER,CDI,DII}**, two-sided headline | standard | policy weighting **correctly retained** here | **2** — ⚠️ draw count |
| **SQ2 existence** | **H3(a)** | joint null α₁=α₂ ∧ β₁=β₂ | heteroskedasticity-robust **sup-LM**, full grid | **per-tract Gaussian wild bootstrap**, null refit + covariance recomputed per replicate, 2,000 | Holm over {CER,CDI,DII} | Hansen (2000) `thr_het.R` L176-190 | plus-one MC p; Holm; trim/min-regime | **2** — ⚠️ not realised |
| **SQ2 location** | **H3(b)** | τ̂ = argmin SSE(γ) | deterministic search over observed values, **uncapped** | none | n/a | Hansen `qs <- unique(q)` | 15 % trim + 10 % min regime; cap removed after measuring it moved τ̂ for all three | **2** — ⚠️ not realised |
| **SQ2 τ uncertainty** | — | 95 % confidence **set** for τ | **Hansen heteroskedastic LR inversion**, `LR* ≤ 7.3522767`, quadratic η̂² | analytic | **none — quarantined** | Hansen `thr_est.R` `nonpar=1` | kept as a set; disconnection + full-support flagged; assumes independent tracts | **2** — ⚠️ D6 says resolved, handover says open |
| **SQ2 slope** | **H3(c), confirmatory** | Δβ = β_above − β_below | **one-sided** z, H₀: Δβ ≤ 0 | **analytic White HC0, no bootstrap** | Holm over {CER,CDI,DII}, separate family | Hansen `thr_est.R` L107-110 | one-sided per D3; **10b's header misdescribes this** | **2** — ⚠️ not realised |
| SQ2 level jump | — | f_above(τ̂) − f_below(τ̂) | difference of fitted values | **none by design** | **none by design** | — | deliberate refusal | **4** |
| SQ2 margin decomposition | — | `S0−S1 = (P0−P1)Cbar0 + P1(Cbar0−Cbar1)` | exact algebraic identity | county-block on the tercile gaps | none | standard | ⚠️ share denominator unstable (Part 0, I-note) | **4** |
| SQ3 H4 | **H4** | state FIAR levels + national ranks | rank tests; FIAR–EAL correlation | county-block, 5,000 draws | not stated | standard | case selection recorded | **4 / 2** |
| SQ3 H5 | **H5** | coastal vs inland FIAR gap | PW-P50 gap + CI; Mann-Whitney U | county-block | not stated | standard | **descriptive by D-E2**; grouping empirical by D-E1 | **4** |
| SQ3 group threshold | — | τ per group | inherits `10_SQ2_threshold` | inherits | inherits | Hansen (2000) | D-2D retains; per-state arm struck and **verified absent** | **2** — ⚠️ superseded + skipped |
| SQ4 §1.3 | — | flood × income on policy counts | log-linear OLS, `log1p`, zeros included, housing control + state FE | county-clustered | Wald joint interaction test | standard | universe = 82,386 | **2** |
| SQ4 §1.4 | — | poverty gradient, five outcomes | OLS + controls + state FE | county-clustered (2,927) | none across the five | standard | **universe = 64,015, NFIP-positive — open (B4)** | **2** — ⚠️ |
| H6 | descriptive | β_FIAR = β_premium − β_income | OLS on shared sample; identity as wiring check | county-clustered | none | algebraic | ⚠️ spec-1 sample differs (B13) | **4** |
| **H7a** | **H7a, the only confirmatory test in SQ4** | δ = HBS − tract-classification share | household-weighted shares vs `b²⁰²⁴_PW`; B19001 bracket mass below Y*ⱼ, linear within-bracket | county-block, 2,000, seed 42, **one-sided plus-one**; reference fixed | **Holm family size 1** | Davison & Hinkley (1997); grouped-data interpolation | reference respecified **after** SQ2 results were read (D-H7-REF, disclosed) | **3** — documented |
| H7b | descriptive | overlooked share by income-space distance bin | binned shares + regression companion | — | none | — | edges preregistered; reference resolved in append A1 | **4** |
| H8a | descriptive + post-hoc | extensive/intensive shares; baseline-normalised rates | decomposition + county-block CI | 2,000 | none | — | post-hoc rates labelled in filename and column | **4** |
| H8b | descriptive, **ecological** | free-clear × SFHA on CER | OLS + SQ2 controls | county-clustered | none | — | caveat in every artefact row | **4** |
| H8c | descriptive | zone × tercile CER/CDI/DII | cell aggregation + within-tract companion | — | none | — | one D-zone SFHA rule; modal language only | **4** |
| H9 | descriptive | CRS participation and depth | policy-weighted shares/means + poverty gradient | county-clustered | none | FEMA CRS FAQ (Sept 2024) Q3/Q4/Q6 | D-M1 NULL semantics; ⚠️ depth is selection-conditional (B15) | **4** |
| Hansen replication | — | reproduce Hansen (2000) §5 | full estimator on Durlauf–Johnson | 1,000 draws | — | Hansen (2000) §5 | tolerances pre-declared before the run | **1** |

**Zero procedures in category 5 (unsupported).** One in category 3 (H7a), documented. Three flags:
H2's draw count; the SQ2-vs-rest dependence asymmetry (independent tracts in H3, clustering
everywhere else) which must be justified in Methods; and the D6 open/closed disagreement.

---

# PART VII — SAMPLE / DATA REGISTER

| Analysis | Start | Final n | Unit | Clusters | Year | Counting unit | Income basis | Weighting | Major exclusions | CT |
|---|---|---|---|---|---|---|---|---|---|---|
| Stage 07 (B19013) | 68,239 | **25,505** / **25,486** | tract | 2,013 | 23, 24 | snapshot 12-31, cancelled excl. | B19013 | — | Filter C ≥10 (−41,534); Filter D (−1,282) | 285 (282 + **3 legacy**) |
| Stage 07 (B25119_owner) | 68,239 | 24,646 / 24,621 | tract | — | 23, 24 | same | B25119_002E | — | +2,084; **rescue withheld** (1,713) | 280 |
| SQ1 primary / H1 | 25,486 | **25,486** / 2,304,728 pol. | tract | 2,013 | 2024 | snapshot | B19013 | equal-tract **and** policy-count | — | inherited |
| SQ2 dynamic panel | 68,239 | 66,616 rows; CER 24,528; CDI/DII 23,386 | tract | — | 23→24 | snapshot | B19013 terciles | ratio-of-sums | CDI/DII floor in **both** years | **716** |
| **SQ2 threshold (on disk)** | — | CER 26,309 / CDI 23,690 / DII 23,690 | tract | 2,002 / 1,916 (recorded, unused) | 23→24 | snapshot | B19013 | ⚠️ **`policy` — superseded** | 15 % trim, 10 % min regime | — |
| **SQ2 threshold (as designed)** | — | **not yet produced** | tract | n/a (independent) | 23→24 | snapshot | B19013 | **equal-tract** | same | — |
| H2 | — | same as H3 per outcome | tract | county | 23→24 | snapshot | B19013 | **policy (correct)** | — | — |
| SQ3 coastal / inland | 25,505 / 25,486 | 22,244 / 3,261 · 22,229 / 3,257 | tract | county | 23, 24 | snapshot | B19013 | policy-weighted P50 | 31 coastal states, `CFLD_EALT > 0` | coastal |
| SQ3 group threshold | — | coastal 22,994 / inland 3,315 (CER) | tract | — | 23→24 | snapshot | B19013 | ⚠️ **`policy` — superseded** | as SQ2 | — |
| SQ3 state | 25,486 | FL 4,512 · AZ 303 · IL 495 | tract | county | 23, 24 | snapshot | B19013 | — | case states | n/a |
| **SQ4 §1.3** | 82,386 | **82,386** (18,371 zeros, 22.3 %) | tract | **3,142**, 51 states | 2024 | snapshot | B19013 terciles | none (log1p OLS) | **zeros INCLUDED** | incl. |
| **SQ4 §1.4** | 82,386 | **64,015** = 82,386 − 18,371 | tract | **2,927** | 2024 | snapshot | B19013 | none | **zeros EXCLUDED (NFIP-positive)** | incl. |
| SQ4 H6 | 25,486 | **24,852** (spec 1) / **24,570** (specs 2, 3, 2s) | tract | 2,010 / 2,001 | 2024 | snapshot | B19013 | none | risk controls drop 282 | 282 |
| SQ4 H7a | 25,486 | **25,486** | tract → household | 2,013 | 2024 | snapshot | B19013 + B19001 | **B19001 household totals** | — | 282 |
| SQ4 H8b | — | 24,181 | tract | 1,976 | 23→24 | snapshot | B19013 | none | CER baseline panel | incl. |
| SQ4 H8c | — | SFHA 14,009 / non-SFHA 14,267 cells | tract × zone | — | 23→24 | snapshot | B19013 terciles | cell floor 10 (and 1) | — | incl. |
| SQ4 H9 participation | 82,386 | **62,727** | tract | **2,915** | 2024 | snapshot | B19013 terciles | policy-weighted | — | incl. |
| SQ4 H9 depth | 62,727 | **27,420** | tract | **844** | 2024 | snapshot | B19013 | policy-weighted | **≥1 participating policy** | incl. |

### Analyses that claim the same universe but do not share one

1. **SQ4 §1.3 (82,386) vs §1.4 (64,015)** — the headline finding of this pass (B4). Difference is
   exactly the zero-policy set.
2. **SQ1 (25,486) vs SQ4 §1.3 (82,386)** — insured sample vs zero-inclusive universe. Both are called
   "US census tracts" in prose.
3. **SQ2 threshold CER n = 26,309** — from a pre-repair input; will move on re-run. **Do not quote.**
4. **H6 spec 1 (24,852) vs specs 2/3 (24,570)** — the attenuation comparison (B13).
5. **H9 participation (62,727) vs depth (27,420)** — depth is selection-conditional (B15).
6. **12b baseline (63,307) vs 12 primary (64,015)** — 708-tract gap (B8).
7. **The three legacy-CT tracts** — inside SQ1, outside SQ2/3/4 (G9, B20).
8. **SQ2 dynamic panel CT = 716 vs SQ1 CT = 285** — different floors, not an error, but two
   "Connecticut coverage" numbers a reader will meet in different chapters.

---

# PART VIII — PRIMARY VS ROBUSTNESS VS DESCRIPTIVE MAP

| Result | Primary | Confirmatory | Descriptive | Robustness | Exploratory / post-hoc | Appendix |
|---|:--:|:--:|:--:|:--:|:--:|:--:|
| SQ1 FIAR distribution 2024 (both weightings) | ● | | ● | | | |
| **H1 — FIAR vs CBO (2017)** | ● | ● | | | | |
| SQ1 burden bands vs CBO 0.5–1.5 % | | | ● | | | |
| SQ1 ROB1–ROB8 (09b) | | | | ● | | |
| Choi mean-premium comparison (09d) | | | | | | ● |
| Income-basis comparison (09e) | | | ● *(diagnostic)* | | | ● |
| FIAR × coverage-response (09c) | | | ● | | | |
| **H2 — indicator year change** | ● | ● | | | | |
| CER / CDI / DII national levels & rates | ● | | ● | | | |
| Margin decomposition (extensive/intensive) | ● | | ● | | | |
| **H3 — existence (sup-LM)** | ● | ● | | | | |
| **H3 — τ̂ location** | ● | | | | | |
| H3 — τ confidence set (Stage 2b) | | | ● *(quarantined)* | | | |
| **H3 — Δβ one-sided** | ● | ● | | | | |
| H3 — level jump | | | ● *(no inference by design)* | | | |
| 10b nine variants | | | | ● | | |
| HBS translation | | | ● | | | |
| **H4 — state ranks** | ● | | ● | | | |
| **H5 — coastal vs inland** | | | ● *(D-E2)* | | | |
| SQ3 group Hansen re-run (D-2D) | ● | | | | | |
| SQ3 tsunami robustness (11b) | | | | ● | | |
| SQ4 §1.2 income-group comparison | | | ● | | | |
| **SQ4 §1.3 policy-count OLS + flood×income** | ● | | | | | |
| **SQ4 §1.4 poverty-gradient models (5)** | ● | | | | | |
| SQ4 §1.5 high-flood gap | | | ● | | | |
| SQ4 pooled standardised model | | | ● *(supplementary)* | | | |
| SQ4 §2 extreme equity cases | | | ● | | | ● *(candidate)* |
| H6 gradients + identity diagnostic | | | ● | | | |
| **H7a** | ● | ● | | | | |
| H7a Step-E row | | | | ● *(named sensitivity)* | | |
| H7b overlooked share | | | ● | | | |
| H8a decomposition by tercile | | | ● | | | |
| **H8a baseline-normalised rate gaps (W4)** | | | | | ● | |
| H8b free-and-clear × SFHA | | | ● *(ecological)* | | | ● *(candidate)* |
| H8c choice-set matrix / zone floor 1 | | | ● | | | |
| **H8c E1 / E2 / E3 (W5)** | | | | | ● | |
| H9 participation and depth | | | ● | | | |
| 12b R1–R17 | | | | ● | | |
| Equity regression diagnostics | | | | ● | | ● |
| Hansen (2000) §5 replication | | | | ● *(method validation)* | | ● |

**No ambiguity found in the code's labelling.** Two presentational risks: `r16_new_primary_*` /
`r17_new_model_battery` contain "new_primary" inside a robustness directory; and the post-hoc W4/W5
files live under `primary/` while their filenames say `post_hoc`.

---

# PART IX — OUTPUT AND REPRODUCIBILITY AUDIT

**Nine of 22 manifests are stale** (every declared input re-hashed against the current file):
`sq1_income_basis` · `sq1_response_link` · `sq1_B25119/primary` · `sq1_B25119/robustness` ·
`sq2/threshold_h3` · `sq2/sq2_robustness` · `sq3/coastal_inland` · `sq3/statecomparison` ·
`sq3/robustness` (+ one **missing** input) · `sq4/sq4_robustness`.
**Clean:** `nri` · `sq1_primary` · `sq1_robustness` · `sq2_indicators` · `sq4_equity` ·
`hansen_replication`. `sq1_choi_appendix` is clean **only because it declares no inputs** (C2).

**Missing manifests:** all seven of `output/tables/provenance/` (C1).

**Also stale by derivation:** `fiar_tract_B25119_owner_*` (Jul 28) is older than its own input
`matched_tract_B25119_owner_*` (Aug 9), and the 14-file `output/tables/sq1_B25119/` tree descends from
it.

**Orphans:** `output/figures/diagnostics_stage2/lr_profile_diagnostic_{CER,CDI,DII}.png` (no producer)
· `output/final_console_12*.txt` · the two Jul-30 `*_flazil` copies in the SQ3 tree · four
byte-identical SQ3 duplicate tables · 25 `.pyc` files in `src/__pycache__/` from deleted scripts ·
the two `audit_A`/`audit_B` CSVs this audit created.

**Multiple producers:** none for canonical data products (`matched_tract_*` ← 07; `fiar_tract_*` ← 09;
`dyn_*` ← 10; `threshold_h3_*` ← 10). The SQ4 top-level `equity_*.csv` are declared compatibility
copies written by the same run — safe, though the figures read the copy rather than the canonical
table, and 12b's copies are 11 days older than 12's.

**Smoke/final:** `data/processed/smoke/` (98 files) and `data/processed/sq3_coastal_inland/smoke/`
(with its own `coastal/`, `inland/` and summary) sit inside the intermediates tree, one path component
from their final twins.

**Dirty tree:** 29 modified tracked output files (the Aug-10 SQ4 run) + 3 untracked. **No manifest
records `allow_dirty_flag = true` or any `stale_inputs_overridden` entry** — nothing was knowingly
produced against a dirty tree or a stale input.

## Figures

**31 of 93 are older than a declared source:** `sq4_h7a_sensitivity` · `sq4_tercile_gap_waterfall` ·
`sq4_zone_contrast` · `sq4_h7b_misclassification_heatmap` · `equity_coef_forest` ·
`equity_coef_forest_standardised` · `sq2I_fig2_extensive_intensive_waterfall` ·
`sq2I_dyn_income_levels_by_tercile` · `sq2I_fig7_lowincome_cdi_top10_states_map` ·
`sq2I_fig6_spec_curve_CER` · `sq2I_fig8_bldg_contents_concordance_matrix` ·
`income_tercile_map_{national,fl,az,il}` · `dyn_indicators_by_income_group` ·
`dyn_income_levels_matrix` · `poverty_share_by_income_tercile` ·
`sq3_fl_az_il_national_distribution` · `sq3_risk_vs_burden_normalisation` ·
`fiar_upper_tail_concentration` · `attrition_waterfall` · `fiar_benchmark_comparison` ·
`sq2t_fig2_cer_regime_level_shift` · `sq2t_fig4_margin_consistency_at_cer_break` ·
`sq2t_fig5_household_burden_share_distribution` · `hbs_equity_decomposition` ·
`sq2t_fig1_hansen_lr_profile` · `sq2I_national_levels_cer_cdi_dii` ·
`sq2I_fig5_indicators_by_income_tercile` · `sq2I_fig5b_cer_cdi_dii_by_income_tercile`.

**Stale by source-content (not by mtime):** `fiar_response_{CER,CDI,DII}_CBO` (09c's Jul-28 tables) ·
`sq2t_fig3_h3_sign_specification_artifact` (10b's Aug-7 table) · `sq3_coastal_inland_fiar_comparison`
(pre-refresh dyn panel).

**Three lists**

1. **MAIN TEXT READY** (refresh only): all `methods_data`; `sq1` (12); `sq3` NRI/premium/tercile maps;
   the eight SQ4 presentation figures (`sq4_h6_*`, `sq4_h7a_household_vs_tract_classification`,
   `sq4_h8a_*`, `sq4_h8c_*`, `sq4_h9_*`); `poverty_share_{county,tract}_map`;
   `tract_corr_poverty_vs_flood_risk`; `sq3_{coastal_inland,fl_az_il}_fiar_level_comparison`;
   `sq2I_fig{3,4,4b}`; `sq2I_national_rates_cer_cdi_dii`; `h1_fiar_*`;
   `fiar_distribution_shift_2023_2024`; `nfip_coverage_by_income_tercile{,_2023}`;
   `premium_vs_income_growth{,_2016_2024}`.
2. **APPENDIX ONLY:** `appendix/sq1` (6) · `appendix/sq2` (4) · `appendix/sq3` (2) ·
   `appendix/sq4` (1) · `appendix/regression_diagnostics` (9) · `appendix/methods_data` (8).
3. **REMOVE / REBUILD / VERIFY:**
   * **Rebuild after the SQ2 re-run (mandatory, currently draw a superseded estimator):**
     `sq2t_fig1_hansen_lr_profile`, `sq2t_fig2_cer_regime_level_shift`,
     `sq2t_fig3_h3_sign_specification_artifact`, `sq2t_fig4_margin_consistency_at_cer_break`,
     `sq2t_fig5_household_burden_share_distribution`, `hbs_equity_decomposition`.
   * **Rebuild after the other re-runs:** the remaining 25 stale stems.
   * **Verify labelling:** percent vs percentage-point wherever Δβ, CER, CDI, DII or the level jump
     appears (the summary carries both `beta_*` and `beta_*_per_0p1pp_fiar`, `level_jump` and
     `level_jump_pp`); and for `sq2I_fig2`, that `extensive_share = 140 %` is explained as an offset.
   * **Remove:** `output/figures/diagnostics_stage2/lr_profile_diagnostic_{CER,CDI,DII}.png`.

---

# PART X — TEST COVERAGE GAPS

**1,690 tests · 66 failed · 1,601 passed · 9 skipped · 14 xfailed (393 s, Python 3.14.6).
No failure is a newly discovered analytical defect:** 40 = pre-repair baseline with `LEDGER = ()`
(C7); 18 = environment split (B11); 5 = 09d stale (B6); 2 = obsolete CT premise (C6); 1 = broken
registry matcher (C5).

| Critical mechanism | Existing test | Adequate? | Missing test | Pri |
|---|---|---|---|---|
| FIAR formulas | `test_fiar` (35), `test_sq1_core` (132) | **yes** | — | — |
| Weighted quantiles | `test_pure_helpers` + implementation-comparison CSV | **yes** | — | — |
| Counting-unit predicate | `test_in_force_single_definition` (8, source-level) | **yes** | — | — |
| Cancellation exclusion | `test_regression_counting_unit` (34), 03b Part B | **yes** | — | — |
| Tract FIPS normalisation | 22 files | **yes** | — | — |
| CT mapping | `test_ct_geography` (47) | yes, **2 stale** | assert the FIAR panel's only legacy CT keys are the 3 `CT_RESIDUAL_VINTAGE_TRACTS` **and** that they join nothing downstream (G9) | **P2** |
| ACS joins | `test_stage07_repair` (29) | yes | — | — |
| Crosswalk / vintage rescue | `test_vintage_topology` (25) | **yes** | — | — |
| No duplicate artefact ownership | none | **no** | source-level one-writer-per-artefact test | **P2** |
| Income terciles | 6 files | yes | — | — |
| CER/CDI/DII formulas | `test_dynamic_indicators` (89) | **yes** | — | — |
| **Margin decomposition identity** | asserted at draw time in `13_figures` | partly | a unit test that `extensive + intensive == total` in `margin_decomposition()` itself | P2 |
| Bootstrap reproducibility | 19 files | yes | seed-determinism for the H7a county-block bootstrap | P3 |
| Holm adjustment | 8 files | yes | assert the two SQ2 families stay **disjoint** and fixed-membership | **P2** |
| Threshold design matrices | `test_threshold` (52), `test_threshold_h3` (91) | **yes** | — | — |
| Grid / trimming | `test_sq2_threshold_grid` (20) | **yes** | — | — |
| Minimum regime size | in `test_threshold*` | yes | — | — |
| τ re-search per draw | n/a — no bootstrap in Stage 4A | n/a | a test asserting **no** bootstrap enters the Δβ p, so C4 cannot re-appear as behaviour | **P2** |
| Verdict classification | `test_threshold_h3`, `test_sq2_stage2_is_quarantined` (15) | **yes** | — | — |
| Output schemas | 10 files | partly | **a column-set schema test for `threshold_h3_summary.csv` pinning the post-D3/D4/D6 shape** — this alone would have caught B1 | **P1** |
| **Artefact-vs-code currency** | none | **no** | **a guard that fails when a manifest records a config the current source cannot produce** (e.g. `weighting == 'policy'`, `grid_max_points == 300`). The single highest-value missing test in the repository | **P1** |
| **SQ4 universe consistency** | none | **no** | assert §1.3 and §1.4 either share a universe or differ by a declared, tested amount (B4) | **P1** |
| H6 identity | in-artefact `max_abs_identity_gap` | **yes** | also assert n is equal across the three outcomes within a spec | P3 |
| Primary/robustness isolation | `test_sq2_stage2_is_quarantined`, `test_sq2_tract_inputs_frozen` | yes for SQ2 | SQ4 equivalent | P3 |
| Figure numbers | `test_figure_registry` (**broken**), `test_figure_sources` | **no** | fix C5 first; then one numeric assertion per figure family | P2 |
| SQ3 statistics | `test_sq3_statecomparison` (12), `test_sq3_coastal_inland` (7) | **thin** — 19 tests / 153 KB | rank test, FIAR–EAL correlation, coastal classification rule | **P2** |
| 10b battery | no dedicated file | **no** | every variant re-estimates τ; variant list matches the header | P2 |

---

# PART XI — DOCUMENTATION / THESIS WRITE-UP GAPS

**Data and sample.** (1) counting unit — 31 December snapshot, why not CBO's 31 August, the measured
window/snapshot ratio 1.999–2.042; (2) cancellation treatment and "phantom in-force"; (3) `policyCost`
vs `totalInsurancePremium` (one of the three reasons Choi is not comparable); (4) B19013 = all
households, not insured households, and why B25119_owner was examined not adopted; (5) the ≥10 floor
and the cross-year rescue; (6) exact-partition-only crosswalk, 1,064 refusals, and that the median is
an **interpolation** under within-bracket uniformity with a $300k implied top edge; (7) Connecticut —
the forced bijection, four water tracts excluded, **and the three residual legacy-GEOID tracts (G9)**;
(8) territories (88 tracts, 1,834 policies); (9) **the universes**: 25,486 / 64,015 / 82,386 /
62,727 / 27,420 — name each distinctly; (10) the re-geocoding pattern (−74.2 %) as *consistent with*,
not established; (11) no stable property identifier, and therefore **no "surviving policies"
language** (H8a-7).

**Inference.** (12) **two dependence assumptions in one thesis** — H3 assumes independent tracts,
everything else clusters by county; (13) plus-one MC p and why; (14) Holm families — SQ2 has **two**
disjoint families of three, H2 has its own, SQ4 has one of size 1; (15) Hansen's LR set is
"heteroskedastic" in the η̂² sense only, **not** cluster-robust, kept as a set, and reaches no
decision; (16) trim 15 % (Hansen Asm. 1.8) and the project's own 10 % min-regime share; (17) the
uncapped grid, and that the 300-point cap moved τ̂ for all three outcomes; (18) the level jump carries
no inference **by design**; (19) equal-tract weighting in H3 (D4) and where `n_policies` still
legitimately enters; (20) **H2's bootstrap draw count**, whatever you settle on (C9).

**Results and interpretation.** (21) H7a's post-hoc respecification, and that both sides land at
≈ 50 %; (22) the deleted τ*-CI sensitivity rows the preregistration still declares (H7-8);
(23) **H6 stated correctly**: entirely through income, with premiums attenuating (H6-8); (24) the H6
spec-1 sample difference (B13); (25) **the SQ4 §1.4 universe decision and its 1.8×–7.8× consequence**
(B4); (26) "no observed NFIP policy" ≠ uninsured; private flood is unobserved; nothing labelled
"penetration"; (27) H8a's `extensive_share = 140 %` explained as an offset, and the share gap's
instability as the reason for the post-hoc rate companion; (28) H8c reported as *levels* by tercile,
with mandatory purchase only "consistent with" (B14); (29) H9 — participation vs depth, the
selection-conditional depth gradient (B15), the policy-weighted-vs-tract-counted divergence (H9-9),
class-10-vs-NULL as a limitation, and no class→percentage conversion; (30) NRI = CFLD + IFLD, why
hurricane and tsunami are excluded; (31) the empirical coastal rule puts Illinois coastal (D-E1/D-E5);
(32) H5 is descriptive (D-E2); (33) **SQ3 has no preregistration** (B21) — say so or write one.

**Reproducibility appendix.** (34) the environment is Python 3.12.13 conda-forge win-64, and the
manifests — not `environment.yml` — are the evidence; (35) dirty-tree and stale-input refusal, and
that neither override was used for any artefact on the tree; (36) seed 42 and 2,000 draws for every
final inferential quantity (noting the 500-draw exceptions and why).

---

# PART XII — FINAL ROADMAP TO 100 %

### Phase A — before interpreting any number
- [ ] **A0.** **Resolve B0**: confirm D2–D6 stand (code correct) or withdraw them (handover correct).
      Update whichever document is wrong. *Nothing else may start.*
- [ ] **A1.** Confirm the conda `python_course` env (Python 3.12.13) is the thesis environment; run
      everything below in it.
- [ ] **A2.** Delete `output/tables/diagnostics/audit_{A,B}_*.csv` (created by this audit).
- [ ] **A3.** Add PENDING ledger blocks `_D4_EQUAL_TRACT`, `_D5_IMPOSED_TAU`, `_D6_HANSEN_LR_CI` to
      `tests/test_sq2_regression.py`, mirroring `_D3_ONE_SIDED_SLOPE`.
- [ ] **A4.** Decide C9 (H2's draw count) **before** re-running 10b.
- [ ] **A5.** Decide **B4** (SQ4 §1.4 universe) **before** re-running 12/12b.
- [ ] **A6.** Re-run 07; verify the provenance manifest exists; `git add output/tables/provenance/`.
- [ ] **A7.** Re-run `10_SQ2_threshold --mode final`; assert the new column set (Part V step 2).
- [ ] **A8.** Re-run `10b_SQ2_robustness`.
- [ ] **A9.** Move `_D3…_D6` into `LEDGER`; run `pytest tests/test_sq2_regression.py` — **this is the
      check and cannot be done after a re-freeze**; then `capture_sq2_baseline.py`; then `_retire()`.
- [ ] **A10.** Re-run `11_SQ3_coastal_inland --mode final` (Part 2D must execute), then
      `11_SQ3_statecomparison`, then `11b`.
- [ ] **A11.** Add `stage_inputs()` to 09d; `run_sq1.py` for both bases.
- [ ] **A12.** Re-run 12 (if B4 changes it) and 12b; reconcile the 708-tract baseline gap.
- [ ] **A13.** Re-run the manifest hash re-check → **22/22 clean**.

### Phase B — manual statistical review
- [ ] **B-1.** `10_SQ2_indicators` — `aggregate_outcome_year`, CER/CDI/DII definitions, both-years
      floor, crosswalk-harmonised key.
- [ ] **B-2.** `10_SQ2_threshold::hc0_vcov` + Stage 4A — verify
      `Var(Δβ) = v[aa] + v[bb] − 2v[ab]` and `p = norm.sf(z)`, upper tail only. **Add the
      no-bootstrap-in-Δβ test.**
- [ ] **B-3.** Stage 2b — verify the D1 quadratic-η̂² fallback (`g2 ≤ 0`) sets `tau_ci_ok = False`
      **without touching any verdict**.
- [ ] **B-4.** `09b` — one changed assumption per ROB; primary read from file.
- [ ] **B-5.** `11_SQ3_statecomparison` — rank test, FIAR–EAL correlation, per-state arm absent.
- [ ] **B-6.** `12b` — R1–R17 labelling; rename/annotate `r16_new_primary_*`, `r17_new_model_battery`.
- [ ] **B-7.** `12_SQ4_equity` — B4, B13, B14, B15, H6 wording, H7a status.
- [ ] **B-8.** `05_acs_quality_check` — confirm write-free.

### Phase C — re-run and freeze
- [ ] **C1.** Clean tree; no `--allow-dirty`, no `--force`.
- [ ] **C2.** Full chain: `00 → 03 → 03b → 03c → 04 → 06 → 07 → 08 → run_sq1 (both bases) →
      10_SQ2_indicators → 10_SQ2_threshold --mode final → 10b → 11_state → 11_coastal --mode final →
      11b → 12 → 12b → 13`.
- [ ] **C3.** Write that order into a `run_all.py` or the README (B19).
- [ ] **C4.** Re-freeze both baselines in 3.12.13; retire spent ledger entries with dates.
- [ ] **C5.** Commit `output/tables/**` including the new `provenance/`.
- [ ] **C6.** Delete: `final_console_12*.txt`, `output/figures/diagnostics_stage2/`, the Jul-30
      `*_flazil` orphans, the 25 orphan `.pyc` files. Decide the fate of `output/tables/sq1_B25119/`
      and the SQ3 duplicate naming.

### Phase D — figures and tables
- [ ] **D1.** Re-run `13_figures.py` after C2; re-run the figure-vs-source recency check → 0 stale.
- [ ] **D2.** Fix C5; confirm the registry guard passes.
- [ ] **D3.** Eyeball the six SQ2-threshold figures against the new summary.
- [ ] **D4.** Percent vs percentage-point on every Δβ / CER / CDI / DII / level-jump axis.
- [ ] **D5.** Fix the 15 stale script-name references (C10) and the "surviving policies" comment.
- [ ] **D6.** Commit `scripts/draw_sq4_presentation.py`.
- [ ] **D7.** Record the MAIN TEXT / APPENDIX assignment from Part IX.

### Phase E — methods documentation
- [ ] **E1.** All 36 items in Part XI.
- [ ] **E2.** Decide B21 (SQ3 preregistration).
- [ ] **E3.** Fix C4, C12, C13.
- [ ] **E4.** Update `provenance_inventory.md` §4.4.
- [ ] **E5.** **Update the handover notes** so they describe the ratified design (or the reverted one).

### Phase F — final reproducibility verification
- [ ] **F1.** `pytest` in 3.12.13 → 0 failures.
- [ ] **F2.** Manifest hash re-check → 22/22 clean.
- [ ] **F3.** Figure-vs-source check → 0 stale.
- [ ] **F4.** `git status --porcelain` → empty.
- [ ] **F5.** Every manifest: `clean working tree`, `allow_dirty_flag: false`,
      `stale_inputs_overridden: []`.
- [ ] **F6.** Regenerate `environment.yml` / `requirements.lock.txt` by hand in the author's shell.
- [ ] **F7.** Rotate `CENSUS_API_KEY`; move it to an environment variable.

---

# COMPLETION CHECKLIST — counts, not a percentage

| Metric | Count |
|---|---|
| Handover items classified | **83** |
| → `VERIFIED IMPLEMENTED` | **44** |
| → `IMPLEMENTED BUT FINAL VERIFICATION STILL REQUIRED` | **6** |
| → `STILL OPEN — TECHNICAL` | **14** |
| → `STILL OPEN — METHODOLOGICAL / AUTHOR DECISION` | **10** |
| → `OUTDATED — SUPERSEDED BY CURRENT CODE` | **7** (all in the SQ2 threshold section) |
| → `NOT VERIFIABLE FROM CURRENT REPOSITORY` | **0** |
| → `OPTIONAL EXTENSION` | **2** |
| Handover claims **contradicted** by the code | **9** (7 SQ2 design + H7-4 figures swapped + S2-14 D6 status) |
| Handover claims **understated** by the evidence | **2** (H6-8 income channel; H8c-4 contrast ordering) |
| Analysis-relevant modules | **36** |
| Reviewed at contract + input + output + provenance + test level | **36** |
| Reviewed at implementation level | **12** |
| Awaiting the author's line-by-line pass | **24** |
| `CODE READY — FINAL RERUN REQUIRED` | **10** |
| `CODE/ANALYSIS ISSUE` | **17** (C1–C17) |
| **P0** | **4** (B0–B3; one design question + one root cause) |
| **P1** | **8** |
| **P2** | **10** |
| **P3** | **1** |
| Author decisions outstanding | **14** |
| Primary methods **without adequate source support** | **0** |
| Category-3 (project-specific extension) methods | **1** (H7a), documented |
| Critical test gaps | **8** |
| Stale manifests / missing manifests | **9 of 22 / 7** |
| Figures older than a source / drawing a superseded estimator | **31 of 93 / 6** |
| Test suite | 1,690 · **66 failed** · 0 of which are new analytical defects |

### The definition of 100 %, scored today

| # | Criterion | Status |
|---|---|---|
| 1 | Zero unresolved **P0** | ✖ 4 open |
| 2 | Zero unresolved **P1** | ✖ 8 open |
| 3 | Every primary script individually reviewed | ◐ contract-level 36/36; body-level 12/36 |
| 4 | Every primary hypothesis mapped to an explicit procedure | ✔ **yes** (Part VI) |
| 5 | Every primary method adequately sourced | ✔ **yes** — 0 in category 5 |
| 6 | No unexplained sample inconsistency | ◐ **eight** identified and explained here; none was documented before |
| 7 | All robustness results classified | ✔ **yes** (Part VIII) |
| 8 | Final-mode outputs reproducible from a clean state | ✖ 7 manifests missing, 9 stale |
| 9 | Critical tests pass | ✖ 66 failing, all traceable |
| 10 | Every figure traceable to a canonical result | ◐ `FIGURE_SOURCES` makes it traceable; 31 stale, 6 superseded |
| 11 | No stale result can silently enter the thesis | ✖ **the central finding — and the handover shows it already has, in the form of a design description** |
| 12 | P2/P3 explicitly accepted, documented or completed | ◐ documented here; not yet decided |

---

# FOUR TYPES OF "NOT FINISHED"

### TYPE A — TECHNICAL DEFECT
C1–C17 (17 items). None is a statistical error; all are provenance, currency, test-guard or
documentation defects. Plus the 10 `CODE READY — FINAL RERUN REQUIRED` artefacts, which are not
defects at all.

### TYPE B — STATISTICAL / RESEARCHER DECISION (14)
1. **B0 — does the ratified SQ2 design stand?** *(first, blocks everything)*
2. **B4 — SQ4 §1.4's primary universe** (82,386 vs 64,015; 1.8×–7.8× consequence).
3. Does SQ4 retain a confirmatory test, given H7a compares 0.5080 with 0.5089?
4. How to justify county clustering in SQ1/3/4 but independent tracts in H3.
5. **C9 — H2's bootstrap draw count** (confirmatory at 500).
6. 10b's battery: 2,000 draws or report MC error beside the 8 verdict flips.
7. **S2-14 — is the Stage-2b CI decision open (handover) or closed (D6)?**
8. B13 — H6: common-support estimate, or state the sample confound.
9. B14 — H8c: report levels, or add a CI to the contrast.
10. B18 — which SQ3 naming convention survives.
11. B20 — document or exclude the three legacy-CT tracts.
12. B21 — write `preregistration_sq3.md`, or declare SQ3 descriptive by design.
13. B7 — always run Part 2D, or stop the manifest claiming it.
14. Placement: §2 extreme cases; H8b; the post-hoc W4/W5 files under `primary/`; H7 main vs appendix.

### TYPE C — FINAL REVIEW / POLISH (24 modules)
The bodies not yet line-read, in the Part-V order. **No defect is known in any of them.**

### TYPE D — OPTIONAL EXTENSION
A `run_all.py`; numeric figure assertions; moving results out of `data/processed/`; moving
`smoke/` out of the data tree; **renter / mobile-home / other distributional cuts** (see Part 0 —
tenure data are already in the pipeline, so a descriptive renter cut is cheap, but nothing in the
thesis questions requires it); Hansen's `nonpar=2` kernel option (deliberately not implemented).

---

# WHAT LEANDRA SHOULD DO NEXT

| Order | Script / decision | Exact task | Why | Type | Blocking? |
|---|---|---|---|---|---|
| 1 | **SQ2 design (B0)** | Read §0.1 against `decisions_sq2.md` D2–D6 and `preregistration_sq2.md` Entry 6. Decide whether the bivariate / fully-switching / equal-tract / one-sided / Hansen-LR design stands. Update the handover, or withdraw the decisions | Your handover and your code describe **two different estimators**, and the artefacts on disk match the handover. Re-running before deciding produces the wrong thing | **B** | **YES** |
| 2 | **SQ4 universe (B4)** | Decide whether §1.4's primary is 82,386 (all eligible) or 64,015 (NFIP-positive). Verified: `82,386 − 18,371 = 64,015` exactly, and `r04` moves the coefficients 1.8×–7.8× | The largest specification sensitivity in SQ4, sitting inside a **primary** block, and currently inverted relative to your stated intent | **B** | **YES** (before re-running 12/12b) |
| 3 | **H2 draw count (C9)** | Decide whether a preregistered confirmatory family may run at 500 draws because it lives in the robustness script | Two of three Holm p-values are exactly `6/501` doubled — the reported precision is a grid artefact | **B** | yes (before 10b) |
| 4 | Environment | Switch to the conda `python_course` env (Python 3.12.13) | 18 manifests fail the environment check against the 3.14.6 shell | B | **YES** |
| 5 | Housekeeping | Delete `output/tables/diagnostics/audit_{A,B}_*.csv` | Created by this audit | A | no |
| 6 | `test_sq2_regression.py` | Add PENDING blocks for **D4, D5, D6** beside the existing `_D3_ONE_SIDED_SLOPE` | Three ratified changes have no declared transition, so the re-run's diff cannot be verified | A | **YES** (before 8) |
| 7 | `src/07_acs_nfip_match.py` | Re-run; confirm `output/tables/provenance/acs_nfip_match_manifest.json` exists; `git add` it | The canonical matcher has **no provenance record in the repository** | A | **YES** |
| 8 | **`src/10_SQ2_threshold.py`** | `--mode final`. Then assert: `weighting == "equal; one tract = one observation"`; `shape_label` / `level_jump_supported` / `tau_ci_*_cluster` **gone**; `tau_ci_method` / `_n_components` / `_disconnected` / `_covers_full_support` / `_ok` **present**; `weak_identification_reason` never says *"wide cluster CI"* | The P0. Superseded estimator, superseded sample, marked `valid_for_inference = True` | A | **YES** |
| 9 | `src/10b_SQ2_robustness.py` | Re-run; correct the line-13 header — Stage 4A is **analytic HC0**, not a bootstrap that re-searches τ | Stale, and its docstring would put the wrong inference in your Methods chapter | A | **YES** |
| 10 | Ledger | Move `_D3…_D6` into `LEDGER`; `pytest tests/test_sq2_regression.py`; **then** `capture_sq2_baseline.py`; **then** `_retire()` | This order is the whole point — a re-freeze destroys the evidence the test compares against | A | **YES** |
| 11 | `src/11_SQ3_coastal_inland.py` | `--mode final` so **Part 2D executes**; decide the manifest/skip policy | The only SQ3 threshold result is superseded, and the last run skipped producing it | A + B | yes |
| 12 | `11_SQ3_statecomparison.py`, `11b` | Re-run both; delete the Jul-30 `fiar_response_*_flazil.csv` in the SQ3 tree | Both ran 9–13 minutes **before** the `dyn_panel_tract` they read | A | yes |
| 13 | `run_sq1.py` + 09d | Add `stage_inputs()` to 09d; run for `B25119_owner` then `B19013` | 09d records **no inputs at all**; 09c underpins SQ2's premise and is 12 days stale | A | yes |
| 14 | **`src/12_SQ4_equity.py`** | The methodological session: B4, B13 (H6 common support), B14 (H8c levels not contrast), B15 (H9 depth is selection-conditional), and the H6 wording — **"entirely through income; premiums attenuate"**, not "primarily" | These are interpretation decisions the manifest cannot make for you | **B** | no |
| 15 | `src/12b_SQ4_robustness.py` | Re-run; reconcile the 708-tract baseline gap (63,307 vs 64,015); mark `r16_new_primary_*` / `r17_new_model_battery` non-primary in the CSV | Stale on 5 inputs; its baseline is not your primary sample | A | no |
| 16 | `src/13_figures.py` | Re-run in full **after** 7–15; fix the dynamic save site at line 4581; fix the 15 stale `08_CER_CDI_DII_Indicators.py` / `07_fiar.py` references and the "surviving policies" comment | 31 figures older than a source, 6 drawing a superseded estimator, and the duplicate-save-site guard protects nothing | A | no |
| 17 | New tests | (a) a guard that fails when a manifest records a config the current source cannot produce; (b) a column-set schema test for `threshold_h3_summary.csv`; (c) a SQ4 universe-consistency test | (a) and (b) would each have caught the P0 the day it appeared | A | no |
| 18 | `tests/test_ct_geography.py` | Re-point `TestAgainstTheLivePanel` at a pre-rename fixture; assert the post-repair invariant on the live panel; add the G9 assertion | Two red tests that are evidence the fix **worked** mask any future real failure | A | no |
| 19 | Methods chapter | Part XI, starting with items 12 (clustering asymmetry), 25 (the SQ4 universe), 23 (H6 stated correctly), 9 (the five universes) | The questions an examiner asks first | B | no |
| 20 | Cleanup + Phase F | 25 orphan `.pyc`, `final_console_12*.txt`, `diagnostics_stage2/`, commit `draw_sq4_presentation.py`, fix `config.NFIP_PATH`, rotate the API key; then the full clean-tree freeze | The definition of done | A + B | no |

---

**Closing note.** The distance to "100 % thesis-ready" remains mostly execution rather than design:
the methods are sound, sourced and documented well above Master's standard, and 44 of 83 handover
items verified clean on first inspection. Two things changed on this pass. First, the handover itself
turned out to be the most consequential stale artefact in the project — it documents the SQ2 estimator
that was replaced on 2026-08-07, which is why item 1 above outranks the re-runs. Second, SQ4's two
primary blocks were found to run on different universes, with a coefficient consequence of up to 7.8×;
that is a genuine methodological decision, not a currency problem, and it is yours to make before the
freeze.
