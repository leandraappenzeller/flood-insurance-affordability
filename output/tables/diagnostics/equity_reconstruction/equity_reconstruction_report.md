# SQ3 Equity reconstruction — final report

Agent run, 2026-08-19, branch `sq-analysis`, parent commit `29a22d3`.
Interpreter: conda env `python_course`, Python **3.12.13** (verified at run time),
which is the canonical environment.

Companion artefacts in this directory:

| file | contents |
|---|---|
| `01_legacy_section_inventory.csv` | 25 legacy blocks × estimand / sample / model / controls / inference / output / destination / action / reason |
| `02_legacy_output_inventory.csv` | 30 artefact groups, with producer and fate |
| `03_migration_plan.md` | the plan, the overridden decisions, and the Phase-B receipt |
| `04_h6_control_migration.csv` | the one specification change, measured per margin |
| `migration_receipt.csv` | old location → new location → status → reason → numerical validation |
| `retired_legacy_artefacts.csv` | every deleted artefact, named before deletion |
| `candidate/` | the 48 staged tables, written before promotion |

Registries (canonical, under `output/tables/sq3/synthesis/`):
`analysis_registry.csv` · `multiplicity_registry.csv` · `sample_registry.csv` ·
`control_registry.csv`.

---

## 1. What was built

Seven parts, in the frozen conceptual order, across five stages plus two
appendices:

| part | content | where |
|---|---|---|
| I | Equity landscape — descriptive | `11_SQ3_equity.py` → `sq3/landscape/` |
| II | H6a, the four 2024 protection levels | `sq3_levels_core.py` → `sq3/h6a_levels/` |
| III | H6b, the four 2023→2024 changes | `sq3_changes_core.py` → `sq3/h6b_changes/` |
| IV | CRS institutional context — supporting | `11d_SQ3_crs_context.py` → `sq3/crs/` |
| V | racial/ethnic distributional equity | `sq3_race_core.py` → `sq3/race/` |
| VI | H7 affordability measurement — provisional | `sq3_h7_core.py` → `sq3/h7_measurement/` |
| VII | Equity synthesis — reporting only | `11_SQ3_equity.py` → `sq3/synthesis/` |
| appendix | FIAR decomposition (unchanged) | `11c_…` → `sq3/appendix/` |
| appendix | mandatory purchase (new, exploratory) | `11e_…` → `sq3/appendix/mandatory_purchase/` |

---

## 2. Results, as they came out

### PART I — landscape

| quantity | value |
|---|---|
| eligible tracts | **82,386** (3,142 counties, 51 States) |
| no observed NFIP policy | **18,371** (22.30%) |
| any observed NFIP policy | **64,015** (77.70%) |
| positive-ratio median cut | **0.00666** policies per owner-occupied SFH unit |
| lower / higher positive presence | 31,964 / 31,966 |
| ratio undefined (no owner-occupied SFH stock) | 85 |
| ratio > 1, retained and never clipped | **74** |
| national aggregate (Σ policies / Σ stock) | 0.0330 |

Potential protection-gap hotspots (top 20% of national modelled expected annual
flood loss, 16,478 tracts): **1,909** have no observed NFIP policy and **6,081**
sit in the lower positive presence group. The no-observed-NFIP hotspots have the
highest median poverty rate of the three groups (12.4% against 7.2% and 8.4%).

### PART II — H6a, per +10 percentage points of tract poverty

| id | outcome | n | effect | 95% CI | p (Holm) |
|---|---|---|---|---|---|
| H6a-1 | observed NFIP presence | 82,386 | **−3.781 pp** | [−4.350, −3.212] | 1.8e−38 |
| H6a-2 | coverage per policy | 64,015 | **−$19,360** | [−$20,659, −$18,061] | 2.4e−164 |
| H6a-3 | contents coverage share | 64,015 | **−3.954 pp** | [−4.472, −3.437] | 3.6e−50 |
| H6a-4 | building deductible per policy | 63,956 | **+$95.93** | [+$75.40, +$116.45] | 9.3e−20 |

All four intervals exclude zero after Holm adjustment within the family of four.
Three run in the direction the literature suggested; the fourth was two-sided by
design and came out positive.

Supporting: total observed coverage **−15.88%**, policy count **−0.128** log1p
units, combined deductible (strict valid-code) **+$45.93**.

### PART III — H6b, per +10 percentage points of tract poverty

| id | outcome | n | effect | 95% CI | p (Holm) |
|---|---|---|---|---|---|
| H6b-1 | CER | 24,432 | −0.374 pp | [−0.946, +0.197] | 0.496 |
| H6b-2 | CDI | 23,304 | **−0.454 pp** | [−0.533, −0.374] | 1.1e−27 |
| H6b-3 | CTU | 23,304 | +0.054 pp | [−0.022, +0.130] | 0.496 |
| H6b-4 | DII_building | 23,304 | +0.049 pp | [−0.077, +0.175] | 0.496 |

**NO VERDICT IS ISSUED** — see §4. Three of the four are indistinguishable from
zero. The one that is not, CDI, runs **against** the directional expectation:
higher-poverty tracts show LESS coverage decline, not more. That result is
preserved exactly as it came out.

### PART IV — CRS (supporting, no verdict)

Incidence **−2.821 pp** [−4.123, −1.519], n = 62,727; strength **−0.048** units
[−0.111, +0.015], n = 27,420. Both reproduce the pre-reconstruction values.

### PART V — race (supporting, no verdict)

Joint compositional Wald tests over the four included shares, against the omitted
White non-Hispanic reference: CDI χ²(4) = 61.5 (R1) and 20.1 (R2); CTU 23.0 and
21.8; DII_building 15.0 and 14.9; CER 5.6 and 3.1.

### PART VI — H7 (provisional measurement, no verdict)

B25118 owner-occupied universe, 25,486 tracts:

| b | H | T | U | O | D | MR | net H−T |
|---|---|---|---|---|---|---|---|
| 0.5% | 0.7106 | 0.8649 | 0.0457 | 0.2000 | 0.2457 | 0.064 | **−0.1543** |
| 1% | 0.4127 | 0.4361 | 0.1476 | 0.1711 | 0.3187 | 0.358 | −0.0234 |
| 2% | 0.1915 | 0.0745 | 0.1530 | 0.0360 | 0.1890 | 0.799 | **+0.1170** |
| 3% | 0.1160 | 0.0160 | 0.1084 | 0.0084 | 0.1167 | 0.934 | +0.1000 |
| 4% | 0.0809 | 0.0046 | 0.0788 | 0.0025 | 0.0814 | 0.975 | +0.0763 |
| 5% | 0.0616 | 0.0013 | 0.0610 | 0.0007 | 0.0617 | 0.990 | +0.0603 |

The B19001 sensitivity grid reproduces the measurement audit **exactly** at every
level (0.5%: H 0.7707, T 0.8858, U 0.0412, O 0.1563, net −0.1151, MR 0.053;
2%: 0.2532 / 0.0929 / 0.1957 / 0.0355 / +0.1602 / 0.773; 5%: 0.0908 / 0.0022 /
0.0895 / 0.0010 / +0.0886 / 0.990). **21 of 21 implementation checks pass.**

---

## 3. Numerical validation — what moved, and why

The estimator primitives were RELOCATED, not rewritten. The proof is that each
reconstructed margin, refitted on the **frozen legacy control set**, reproduces
its frozen coefficient exactly:

| margin | frozen | legacy-control refit | matches | new primary | relative move |
|---|---|---|---|---|---|
| H6a-1 presence | −3.783344 | **−3.783344** | ✓ | −3.780651 | 0.07% |
| H6a-2 coverage per policy | −18,790.514848 | **−18,790.514848** | ✓ | −19,360.320 | 3.03% |
| H6a-3 contents coverage share | −3.677893 | **−3.677893** | ✓ | −3.954471 | 7.52% |
| H6a-4 building deductible | 86.966470 | **86.966470** | ✓ | 95.925305 | 10.30% |
| combined deductible (supporting) | 38.816310 | **38.816310** | ✓ | 45.928331 | 18.3% |
| total coverage (supporting) | −17.837487 | **−17.837487** | ✓ | −15.884813 | 10.9% |
| CRS incidence | −2.8210 | — | — | −2.821001 | 0.00% |
| CRS strength | −0.0480 | — | — | −0.048049 | 0.00% |

**Every difference between a frozen value and its reconstructed primary is the
housing-stock control migration and nothing else.** No sign flipped, no interval
that excluded zero stopped doing so, and no margin exceeded the 15% reporting
tolerance, so all four are recorded `MIGRATED` rather than
`REQUIRES_AUTHOR_DECISION`.

Wiring assertions, on every run:

* 2024 policy counts vs the canonical point-in-time panel — **max |diff| 0.0**;
* `FLOOD_EALT = CFLD_EALT + IFLD_EALT` over 84,093 tracts — **max |diff| 0.0**;
* the strict contract-term pass vs the SQ2 panel, per tract, three counts —
  **max |diff| 0.0** on all three;
* the building-only identity `n_policies − n_contents` — **0 violations**;
* the H7 cancellation identity `H − T = U − O` — **max |error| < 1e−9** at every
  grid point in both universes;
* B25118 join — 24,853 direct + 633 vintage-successor = **25,486, zero
  unjoined**, Connecticut 285/285.

---

## 4. Decisions the reconstruction did NOT take

| id | question | what was done instead |
|---|---|---|
| **H6B_MODEL_FAMILY** | no author-approved poverty-gradient model exists for CER / CDI / CTU / DII_building | fitted as `WORKING SPECIFICATION — REQUIRES_AUTHOR_FREEZE`; the Holm family of four is computed so the structure is in place, and **no verdict is issued**. `verdict_allowed` is False on all four rows of the analysis registry, with the blocking reason recorded |
| **H6B_CONTROL_VINTAGE** | 2023 baseline or 2024 contemporaneous controls | **both** fitted on the same sample; the comparison is `04_h6b_control_vintage_comparison.csv`. Neither is promoted. Signs agree on all four; CDI agrees closely (2.3% apart), CER and DII_building move more (51% and 61%) — which is exactly why the choice is the author's |
| **H7 estimand / inference** | can a measurement-discrepancy quantity be confirmatory; what uncertainty is relevant; does multiplicity apply across a smooth function of one parameter | ten questions carried from the audit; H7 is deterministic, **no bootstrap was invented**, status `PROVISIONAL_MEASUREMENT` |
| **RACE_PROMOTION** | is the racial/ethnic block ever confirmatory | reported `SUPPORTING_ASSOCIATIONAL`; no new multiplicity family declared |
| **DED_CONVENTION_GAP** | SQ3's strict valid-code rule differs from SQ2's `DII_combined` convention | documented on the artefact, quantified, and **not harmonised** — the upstream SQ2 definition is untouched |

---

## 5. Answers to the required questions

**A. Does the reconstructed file implement the new architecture without
retaining contradictory legacy hypotheses?** Yes. The module docstring declares
the seven parts and both Holm families; the retired labels are gone from the
stage (H6c never existed and is not reused; H8 has no hypothesis number and no
verdict; H9a/H9b are retired from the CRS block along with the SUPPORTED /
NOT SUPPORTED machinery). The one label that MOVED — H6b — was reassigned from
the 2024 total-coverage level to the change family, and every artefact carrying
the old meaning was renamed or deleted, including
`r_h6b_cap_exclusion_2024.csv`, whose filename asserted a membership that no
longer exists.

**B. Are zero-NFIP tracts correctly retained for market-presence estimands?**
Yes. 18,371 of 82,386 eligible tracts have no observed policy and all of them are
in the H6a-1 sample. The frame filters nothing on the NFIP side; the outcome
populations are `pop_*` FLAGS on one frame. Pinned by
`test_zero_policy_tracts_are_retained` and by
`test_the_populations_are_the_declared_ones`, which fails if the presence sample
ever stops being the largest.

**C. Is D2 productionised correctly?** Yes. `B25032` is pulled for 2023 and 2024
with every variable located by its OFFICIAL LABEL, all ten owner structure
categories carried so additivity can be asserted rather than assumed, and the
two SFH components' MOEs carried for the denominator diagnostic. Four identities
hold with **max |diff| 0** in both vintages: categories sum to the owner total;
the owner total equals B25003's `owner_occupied` on every tract; the same for
B25118; and B25118's brackets sum to its owner subtotal. `owner_occ_sfh` =
detached + attached is asserted on the production frame. A tract with
`owner_occ_sfh == 0` is **not** filtered out — the ratio is undefined there and
the tract keeps every other value.

**D. Is the relative NFIP measure used only as a descriptive policy-to-stock
ratio?** Yes. It appears only in PART I, never as a regression outcome or a
covariate. It is never clipped, the 74 tracts above 1 are reported, the zero
group is kept separate from the undefined group, the cut is stored in metadata
and on every tract row, and `RATIO_NOT_A_RATE` travels with the artefacts. The
prohibited-vocabulary guard blocks take-up / penetration / insurance rate /
coverage rate / insured share, and the guard is now genuinely enforcing (see
§7).

**E. Is NRI Flood EAL consistently interpreted as modelled expected annual flood
loss?** Yes. `NRI_LABEL` is used throughout; "flood exposure", "pure hazard" and
"physical exposure" are prohibited and were removed from `13_figures.py`; the
96.4%-building-loss caveat and the unnormalised-dollar-total caveat travel with
every risk table; the stale `_NRI_VINTAGE = "November 2024"` label — which names
no FEMA release — was corrected to **v1.20.0** with the reason recorded beside
it. No NRI Risk or Social-Vulnerability column can enter a design.

**F. Has `log_pop` been removed from primary models where no distinct approved
role remains?** Yes, and it is now impossible to add: `EXCLUDED_FROM_PRIMARY`
lists it and `C.design(..., primary=True)` raises. It is still BUILT, as a
diagnostic variable, so its exclusion can be argued rather than assumed. Pinned
by `test_log_pop_cannot_enter_a_primary_design`.

**G. Do H6a and H6b each contain exactly four primary tests and separate Holm
families?** Yes. `MultiplicityRegistry.finalise()` raises if either family holds
a number other than four, refuses to give an adjusted p-value to anything
outside the two declared families, and the two are corrected independently. A
family of eight cannot form. Pinned by four tests including
`test_a_family_of_the_wrong_size_is_refused`.

**H. Are Building Deductible / DII-building now primary retained-risk
outcomes?** Yes — H6a-4 and H6b-4. Not one coefficient, control, sample rule or
denominator moved with the role change; the only specification change is the
shared control migration.

**I. Are combined and contents deductibles supporting?** Yes, both under
`h6a_levels/supporting/`, outside every Holm family. The strict valid-code
combined-deductible estimand is retained in full, including its per-tract
tie-out against the SQ2 panel, and the contents deductible promotes no
coefficient — the reason (48.5% of tracts at exactly $1,000, an immovable
median, and an availability pattern driven by the quantity H6a-3 measures
directly) travels with the table.

**J. Has CRS been stripped of H9 confirmatory semantics?** Yes. `_support()`
became `_reading()`, which returns a direction and an interval and cannot return
"supported"; the `hypothesis` column became `crs_question` with values
"CRS incidence" and "CRS strength"; every table carries
`verdict = NOT ISSUED`; the internal Holm adjustments are relabelled
`within_block_adjustment` and explicitly decide nothing; the stage was renamed
`11d_SQ3_crs_context.py` and writes to `sq3/crs/`. Estimands, samples,
estimators, the strength convention and the NULL semantics are untouched, which
the reproduced coefficients confirm.

**K. Has Mandatory Purchase been removed from the main hypothesis
architecture?** Yes. There is no H8. The surviving arm is
`11e_SQ3_appendix_mandatory_purchase.py`, `APPENDIX_EXPLORATORY`, using only the
fixed 2023 recorded mandatory-purchase share, against the four change outcomes,
with all four required caveats on every row and no causal reading available.

**L. Does race appear as its own ecological Equity dimension?** Yes — PART V,
its own directory, with a descriptive risk-context block, a descriptive
2024-margin block, and the R1 / R2 change extension. R1 is documented as a
distributional question rather than an under-controlled R2; R1→R2 is documented
as not a mediation analysis; no poverty × composition interaction is fitted, and
a test fails if one appears.

**M. Does H7 now report MR / U / O / D rather than relying on net delta?** Yes.
All four are computed at every grid point in both universes; the net delta
survives only as a column labelled
`SUPPORTING DIAGNOSTIC ONLY`, and a test asserts that its sign changes inside
the grid — the measured reason a single-level directional claim is
indefensible.

**N. Does H7 use B25118 primary and B19001 sensitivity?** Yes, and B19001 is not
replaced globally: it remains the FIAR denominator's distribution and the named
sensitivity. Both grids are written, the universe comparison is written, and the
qualitative conclusions are identical under both — which is what makes the
choice a construct-validity decision rather than a numerical one.

**O. Are all unapproved methodological decisions explicitly visible?** Yes —
§4 above, `analysis_registry.csv` (`verdict_allowed` and
`verdict_blocked_reason`), the `REQUIRES_AUTHOR_DECISION` /
`REQUIRES_AUTHOR_FREEZE` status strings on the affected rows, and
`04_h6b_control_vintage_comparison.csv`, which reports both vintages side by
side so the open decision is a measured quantity rather than a silent choice.

---

## 6. What was deleted, and what survives

**114 legacy artefacts removed**, each named in `retired_legacy_artefacts.csv`
before deletion, each with its reason. `output/tables/sq3/{primary,descriptive,
robustness}/` are gone; the reconstructed tree is
`landscape / h6a_levels / h6b_changes / crs / race / h7_measurement / synthesis /
appendix`.

**Code deleted:** the legacy R1–R11 robustness battery (its residual-dependence
diagnostic is rebuilt as R8 over the eight reconstructed margins, because
county clustering rests on an empirical claim that ought to be shown rather
than asserted — block Moran's I is positive and significant for all eight); nine figure-drawing
cells (1,754 lines) in `13_figures.py` and the reader they used; fifteen test
modules that tested the retired architecture.

**Code retained deliberately:** `11c_SQ3_appendix_fiar_decomposition.py` is
untouched and its numbers are unchanged; SQ2, SQ1 and every upstream stage
except the additive ACS extension are untouched; the pre-approval diagnostic
scripts under `scripts/sq4_*.py` remain as the historical evidence for decisions
already taken, and are no longer runnable against the reconstructed stage, which
is recorded rather than hidden.

---

## 7. Two defects found and fixed during the reconstruction

1. **The vocabulary guard was a no-op.** `assert_terminology` skipped any column
   whose dtype was not `object`. Under pandas 3 a text column has dtype `str`,
   so the guard skipped **every** string column and passed everything. Found by
   its own unit test, fixed to test the values rather than the dtype, and the
   fixed guard then caught a real caveat sentence — which led to the second fix,
   a negation window so that "these are NOT underinsured or uninsured tracts"
   reads as disowning the term rather than using it.

2. **The stale NRI release label.** `_NRI_VINTAGE = "November 2024"` names no
   FEMA release; the raw file uses the `IFLD` naming introduced by v1.20.0. The
   DATA were correct; only the provenance string was wrong.

---

## 8. Test status

Full suite after the reconstruction: **1,853 passed, 41 failed, 18 skipped,
14 xfailed, 0 errors**. Before it, on the same tree, the suite reported
**555 failed and 69 errors** — every one of them a test of the retired
architecture.

`tests/test_sq3_equity_reconstruction.py` — **93 tests, all passing**: ACS
identities, landscape invariants, the two multiplicity families, the four
change-metric sign conventions, the H7 synthetic cases including the equality
boundary and the open top category, the CRS partition and conditional strength,
the registries, and the vocabulary guard.

Repointed and passing: `test_sq3_crs_context.py` (44),
`test_sq3_appendix_fiar_decomposition.py` (38), `test_sq2_ct_harmonisation.py`,
`test_in_force_single_definition.py`, `test_figure_generation_ledger.py` (12),
`test_figure_input_contracts.py`, `test_sq1_response_diagnostics.py`.

**The 41 remaining failures are pre-existing and are not caused by this work:**

| module | now | at the parent commit, same data | note |
|---|---|---|---|
| `test_sq1_regression.py` | 33 | **35** | a regression LEDGER whose baseline (2026-08-02) predates the SQ1 artefacts (2026-08-09). Neither was touched here |
| `test_sq1_appendix.py` | 5 | **5** | unchanged |
| `test_figure_registry.py` | 1 | **1** | a save-site heuristic that counts a shared loop for several stems |
| `test_ct_geography.py` | 2 | see below | |

The two `test_ct_geography.py` failures are live-panel tests asserting that
`dyn_panel_tract.parquet` carries LEGACY Connecticut GEOIDs needing
harmonisation. That panel — dated 2026-08-09 and never regenerated here —
already carries planning-region GEOIDs, so `harmonize_ct_tracts` maps 0 of its
716 CT rows and the test's premise no longer holds. The module imports only
`core_geo` (unchanged: `git diff` against the parent commit is empty) and reads
only files this work did not modify, so the reconstruction cannot be the cause.
Its third live-panel test — that the harmonised keys join the ACS and NRI
universes — passes.

Two figure sources remain missing for reasons unrelated to Equity:
`sq2t_fig1_hansen_lr_profile` and `sq2t_fig4_margin_consistency_at_cer_break`
need `10_SQ2_threshold.py --threshold final`.

Figure stages after the reconstruction: `13_figures.py` draws **73 of 73**
registered figures (was 92 before nineteen equity stems were retired);
`13b_SQ3_figures.py` draws **9**.

## 9. Reproducibility

    python src/04_acs_data_load.py --allow-dirty --tables B25032,B25118
    python src/05_acs_quality_check.py --allow-dirty --force
    python src/06_acs_filters_applied.py --allow-dirty --force
    python src/11_SQ3_equity.py --allow-dirty --force
    python src/11b_SQ3_robustness.py --allow-dirty --force
    python src/11d_SQ3_crs_context.py --allow-dirty --force
    python src/11e_SQ3_appendix_mandatory_purchase.py --allow-dirty --force
    python src/13_figures.py --allow-dirty --force
    python src/13b_SQ3_figures.py --allow-dirty --force
    python scripts/equity_reconstruction_inventory.py
    python scripts/equity_reconstruction_receipt.py --delete

Every stage writes a provenance manifest recording git state, environment,
per-input SHA-256 and the outputs. No stage draws randomness: `seed` is recorded
as an explicit null rather than omitted, so "deterministic" and "nobody wrote the
seed down" cannot look the same. The primary stage stages all 48 tables to
`candidate/` and promotes them only after the implementation checks pass;
`--no-promote` stops at the candidate tree. `--allow-dirty` was necessary
throughout because the outputs are version-controlled alongside the code.

---

# EQUITY RECONSTRUCTION:
# READY AFTER AUTHOR DECISIONS

Parts I, II, IV, V and VII are ready to freeze. Part III and Part VI are
complete, reproducible and deterministic, and each is blocked from issuing a
verdict by a decision that is the author's to make.

**Author decisions that still block a full freeze — three, and only three:**

1. **The H6b model family.** Approve (or replace) the linear associational
   specification now fitted for CER / CDI / CTU / DII_building. Until then those
   four are `WORKING SPECIFICATION — REQUIRES_AUTHOR_FREEZE` and issue no
   verdict.
2. **The H6b control vintage.** 2023 baseline or 2024 contemporaneous. Both are
   fitted on the same sample and compared; the signs agree throughout, so this
   decides magnitude and interval, not direction.
3. **H7's inferential status.** Whether a measurement-discrepancy quantity can be
   confirmatory at all, what uncertainty is the relevant one, and whether
   multiplicity applies across a smooth function of one parameter. The ten
   questions are carried verbatim from the measurement audit.

Not listed above, because they are coding chores rather than conceptual
decisions: re-running `10_SQ2_threshold.py --threshold final` to restore the two
SQ2 figure sources, and refreshing the SQ1 regression baseline that has drifted
since 2026-08-02.

    PRODUCTION FILES MODIFIED:
      src/04_acs_data_load.py            + B25032, B25118; --tables restriction
      src/05_acs_quality_check.py        + the two identity-check sections
      src/06_acs_filters_applied.py      merges eight ACS tables, additively
      src/11_SQ3_equity.py               REWRITTEN — Parts I, II, III, V, VI, VII
      src/11b_SQ3_robustness.py          REWRITTEN — R1-R8 over surviving primaries
      src/11c_SQ3_appendix_fiar_decomposition.py   one import line; no number moved
      src/13_figures.py                  9 figure cells deleted, 19 stems retired,
                                         NRI label corrected, terminology fixed
      src/sq3_h9_core.py                 import repointed; race-merge collision fixed
      tests/test_sq2_ct_harmonisation.py, tests/test_in_force_single_definition.py,
      tests/test_sq3_appendix_fiar_decomposition.py, tests/test_sq3_crs_context.py

    NEW FILES:
      src/sq3_equity_core.py             frame, populations, estimators, registries
      src/sq3_levels_core.py             PART II
      src/sq3_changes_core.py            PART III
      src/sq3_race_core.py               PART V
      src/sq3_h7_core.py                 PART VI
      src/sq3_equity_compat.py           the layer the unchanged companions read
      src/11e_SQ3_appendix_mandatory_purchase.py
      src/13b_SQ3_figures.py             9 reconstructed figures
      tests/test_sq3_equity_reconstruction.py    93 tests
      scripts/equity_reconstruction_inventory.py
      scripts/equity_reconstruction_receipt.py
      data/raw/acs_B25032_{2023,2024}.parquet, acs_B25118_{2023,2024}.parquet

    FILES RETIRED/RENAMED:
      src/11d_SQ3_h9_crs_equity.py    -> src/11d_SQ3_crs_context.py
      tests/test_h9_crs_policy_rating_equity.py -> tests/test_sq3_crs_context.py
      15 test modules deleted (they tested the retired architecture)
      114 legacy output artefacts deleted, each named in the receipt first
      3 orphaned data/processed/equity_*diagnostics parquets deleted

    PRIMARY NUMERICAL RESULTS CHANGED:
      YES
    WHY:
      ONE specification change, applied to every margin: the housing-stock
      control moves from log1p(B25003_002E), all owner-occupied units, to
      log1p(B25032_003E + B25032_004E), owner-occupied SINGLE-FAMILY units —
      the ACS construct aligned with the NFIP single-family numerator. Every
      margin refitted on the frozen legacy control reproduces its frozen
      coefficient EXACTLY, so the estimator relocation moved nothing and the
      control migration is the whole of the difference: presence −3.783 →
      −3.781 (0.07%), coverage per policy −$18,791 → −$19,360 (3.0%), contents
      coverage share −3.678 → −3.954 pp (7.5%), building deductible +$86.97 →
      +$95.93 (10.3%). No sign flipped and no interval changed its relationship
      to zero.

      Beyond that, the numbers that "changed" did so because the QUESTION
      changed, not the arithmetic: H7 reports U / O / MR / D over a grid instead
      of a net delta at one reference, and H6b is new. The CRS and appendix
      results did not move at all.
