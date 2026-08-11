# SQ3 decision record

Companion to `decisions_sq1.md` and `decisions_sq2.md`. Records the author
decisions taken on 2026-07-30 for the SQ3 rebase, and the measurements that
settle them.

---

## D-E1 — the coastal/inland grouping is settled EMPIRICALLY (2026-07-30)

**Decision.** A state is COASTAL iff at least one of its census tracts has
`CFLD_EALT > 0` in the FEMA National Risk Index. Illinois' classification
follows from that rule; it is not asserted in advance. The thesis prose follows
the operative definition. In prose the counterpart of "coastal" is **"inland"**
— the term "fluvial" is retired.

**Measurement M0** (`data/processed/sq3_coastal_inland_grouping.csv`, produced by
`11_SQ3_coastal_inland.py`):

```
state_abbr,group
IL,coastal
```

**Illinois classifies COASTAL** — its Lake Michigan shoreline carries
coastal-flood EAL in the NRI. 31 coastal states, 20 inland, 51 rows.

| group | n | states |
|---|---|---|
| coastal | 31 | AK, AL, CA, CT, DC, DE, FL, GA, HI, IL, IN, LA, MA, MD, ME, MI, MN, MS, NC, NH, NJ, NY, OH, OR, PA, RI, SC, TX, VA, WA, WI |
| inland | 20 | AR, AZ, CO, IA, ID, KS, KY, MO, MT, ND, NE, NM, NV, OK, SD, TN, UT, VT, WV, WY |

**Caveat the prose must carry.** The rule counts Great-Lakes shoreline. A
Great-Lakes state is therefore flagged coastal even though its coastal-flood EAL
is a negligible share of its total flood risk — Illinois' hazard is effectively
all inland (IFLD). This is a property of the operative definition, not a data
error, and it is already stated in the section-1 console note.

### Suggested prose — VERBATIM SUGGESTION ONLY, the author writes the final text

> The coastal/inland split is not taken from an intuition about which states
> face the sea. A state is classified as coastal if at least one of its census
> tracts carries a positive coastal-flood expected annual loss in the FEMA
> National Risk Index, and as inland otherwise. Applied to the 50 states plus
> the District of Columbia, this yields 31 coastal and 20 inland units.
>
> The rule counts Great-Lakes shoreline, so Illinois is classified as coastal.
> Its coastal-flood exposure is nonetheless a negligible share of its total
> flood risk: Illinois' hazard is effectively all inland. The classification is
> reported as the definition produces it rather than adjusted after the fact,
> and this caveat should be read wherever the coastal group is interpreted.

---

## D-E2 — H5 (coastal vs inland) is DESCRIPTIVE (2026-07-30)

**Decision.** No confirmatory verdict machinery is attached to the
coastal/inland cut. Outputs are labelled descriptive.

**Implementation.** `11_SQ3_coastal_inland.py`'s header and its PART 2B / 2C
section titles say "(H5, descriptive)", and both comparison CSVs
(`fiar_coastal_inland_comparison.csv`, `dyn_coastal_inland_national.csv`) carry
a constant `role = "descriptive"` column, so a reader of the artefact alone
cannot mistake it for a confirmatory result. No verdict function was added.
Covered by `tests/test_sq3_coastal_inland.py::test_coastal_inland_comparison_is_stamped_descriptive`.

The p-values that PART 2B and 2C report remain in the output; they are
descriptive contrasts, not decisions against a pre-registered rule.

---

## D-E3 — the per-STATE Hansen threshold arm is STRUCK (2026-07-30)

**Decision.** The per-state Hansen threshold estimates (one fit per FL / AZ / IL)
are deleted entirely — not deferred, not rebased.

**Rationale on record.** Arizona carries ~540 tracts across at most 15 counties.
A county-cluster bootstrap on ≤15 clusters is below any defensible floor, and
`10_SQ2_threshold`'s `WEAK_ID_MIN_REGIME_COUNTIES = 10` guard would near-certainly
bind. A threshold estimate that the code's own weak-identification guard would
reject is not worth reporting.

**Consequence.** The burden threshold is reported nationally
(`10_SQ2_threshold.py`) and, at group scope, by `11_SQ3_coastal_inland.py` —
never for a single state. `11_SQ3_statecomparison.py` is now a three-section
report (flood risk, FIAR, coverage-response indicators). `11b_SQ3_robustness.py`
is the NRI/tsunami-robustness reporter only; threshold robustness is reported
nationally by `10b_SQ2_robustness.py`.

Line-by-line removal record: `docs/11_dead_code_report.md`.

---

## D-2D — the GROUP-level Hansen re-run is RETAINED (2026-07-30)

> **⚠ SUPERSEDED 2026-08-11 by [D-E9](#d-e9--the-coastalinland-hansen-threshold-arm-is-retired-2026-08-11).**
> PART 2D is retired. The entry below is kept unedited because it records what was
> decided on 2026-07-30 and why, and because the reason it stopped holding is
> itself part of the record: its central argument — that each group spans enough
> counties for the cluster bootstrap to be defensible — was about an estimator SQ2
> no longer uses. D4 replaced the county-cluster bootstrap with equal-tract OLS and
> HC0 standard errors, which removed the footing this decision was made on. Nothing
> below was wrong when written; it was answering a question that changed.

**Decision.** The coastal-vs-inland group threshold (PART 2D) is kept and
rebased onto the post-2026-07-24 own-threshold H3 pipeline. Unlike the per-state
fits, each group spans enough counties for the cluster bootstrap to be defensible.

**Status: IMPLEMENTED 2026-07-30**, smoke-verified. `run_coastal_inland_threshold()`
loops the two groups, sets `10_SQ2_threshold.ANALYSIS_STATES` to the group's
states, rebuilds the panel through that module's Steps A–C, and calls
`run_h3_analysis` / `build_h3_summary` into
`data/processed/sq3_coastal_inland/<group>/`.

Both conditions the decision attached to it are met:

1. **Isolation is asserted, not assumed.** Isolation is by DIRECTORY — the
   post-refactor pipeline takes an explicit `out_dir` and writes fixed filenames
   inside it. `_assert_group_out_dir_is_isolated()` hard-fails before the first
   write if a group directory resolves to a national one, or if the summary/HBS
   filenames would land on a national path. Verified empirically: the national
   `threshold_h3_summary.csv` SHA-256 was byte-identical before and after the
   smoke run.
2. **The report states the asymmetry.** The coastal group is 31 of 51 states and
   contains every large coastal market, so its fit largely reproduces the
   national result rather than testing it independently. The **INLAND fit is the
   informative half.** This is in the function docstring and printed with every run.

PART 2D is opt-in (`--threshold {smoke,final}`) because it is the heaviest step
in SQ3; the fast sections run without it. `n_boot` follows the reused module's
own default for the mode.

**Smoke results are NOT citable** (100 bootstrap draws, `SMOKE_N_BOOT`). Recorded
only as evidence the wiring runs end to end — the author runs `--threshold final`
(D9). At smoke, five of six group×outcome cells carry a weak-identification flag,
which is expected at 100 draws and is exactly why smoke does not support inference.

| outcome | group | tau_hat (smoke) | weak-id | verdict (smoke) |
|---|---|---|---|---|
| CER | coastal | 0.01003 | WEAK | Joint structural break supported; decomposition inconclusive |
| CER | inland | 0.00719 | WEAK | Threshold existence not supported |
| CDI | coastal | 0.01523 | WEAK | Threshold existence not supported |
| CDI | inland | 0.01343 | ok | Threshold exists as a level shift; no slope change |
| DII | coastal | 0.00566 | WEAK | Threshold existence not supported |
| DII | inland | 0.01314 | WEAK | Threshold existence not supported |

Read the weak-identification flag before the verdict — it takes precedence.

---

## Hypothesis numbering (confirmed)

| Hypothesis | Owner | What it asks |
|---|---|---|
| H2 | SQ2 (`10b_SQ2_robustness.py`) | do the coverage outcomes change 2023 → 2024? |
| H3 | SQ2 (`10_SQ2_threshold.py`) | is there a burden threshold, and is the slope more adverse above it? |
| H4 | SQ3 (`11_SQ3_statecomparison.py`) | do state FIAR ranks differ, and do they track flood risk? |
| H5 | SQ3 (`11_SQ3_coastal_inland.py`) | does the burden differ coastal vs inland? (descriptive — D-E2) |

SQ3's rank/correlation outputs were named `fiar_h2_*` until 2026-07-30, which
collided with SQ2's H2. They are now `fiar_h4_*`; content and schemas are
unchanged.

---

## One flood-risk definition (2026-07-30)

All SQ3 stages read `08_NRI.py`'s prepared artefacts
(`nri_flood_index_tract.parquet`, `nri_flood_index_state.parquet`) instead of
re-deriving flood sums from `data/raw/NRI_Table_CensusTracts.csv`. 08 is the
single canonical source of the NRI Flood Risk Indicator.

**This also fixed a reproducibility defect.** The raw-CSV path summed ~72,000
tract rows in DuckDB, whose parallel aggregation is not associative in floating
point. Measured 2026-07-30: five consecutive calls **within one process**
returned state totals differing in the last unit in the last place, for CA, GA,
NY, PA and TX. `fiar_h4_state_rank_summary.csv` carries the unrounded
`FLOOD_EALT`, so it changed between identical runs. An artefact that is not
bit-reproducible cannot support a reproducibility claim. 08's parquet stores the
sum once, so every consumer now reads the same value.

Equivalence measured before the switch: coastal state set identical (31/31, by
abbreviation and by FIPS); state EAL maximum absolute difference 5.7e-06 on
totals of order 1e9 (~1e-15 relative — the same last-ULP noise); tract counts
exact.

---

## Note on where this file sits

The brief that produced this pass asked for the SQ3 section of an "Übersicht"
document to be updated. **No such document exists in this repository** (searched
2026-07-30). It presumably lives with the thesis manuscript. The decisions and
the VERBATIM-marked prose suggestion above are recorded here instead, following
the existing `decisions_sq1.md` / `decisions_sq2.md` convention, so the author
can paste from a versioned source.

---

The entries below (`D-E4` … `D-E8`) were taken after the rebase pass, in the
author's review of the SQ3 **final** runs on 2026-07-30 (source: author review
chat). They continue the `D-E` numbering; nothing above is amended.

---

## D-E4 — Connecticut's absence is INHERITED, not an SQ3 choice (2026-07-30)

> **⚠ SUPERSEDED 2026-08-11 — the condition it documents no longer exists.**
> Connecticut is back. The **Stage-07 geography repair of 2026-08-09** harmonised
> the 2022 legacy-county → planning-region recoding that broke the NFIP–ACS county
> join, and CT now contributes **285 tracts in each of 2023 and 2024**. All 51
> units are present in the FIAR panel, and SQ3's correlation runs on **51**, not
> 50: `fiar_h4_state_rank_eal_corr.csv` from the 2026-08-09 run reports
> `n_states = 51` in every row.
>
> **No SQ3 number changed as a result of this entry being superseded, and none was
> changed to make it so.** The denominator had already been made a measured
> quantity by fix V1 below — the code reads `corr["n_states"]` out of the data
> instead of carrying "50" as a literal — so the repair simply flowed through. What
> was stale was prose: the module docstring of `11_SQ3_statecomparison.py` still
> asserted "Connecticut contributes no tracts, so the correlation runs on 50". That
> sentence was corrected on 2026-08-11. `tests/test_sq3_phase1_cleanup.py`
> (`TestConnecticutIsNoLongerAssumedAbsent`) pins both halves: no hardcoded 50-unit
> denominator anywhere in the three SQ3 modules, and CT actually present in the
> panel.
>
> The entry is kept in full because the *cause* it identifies — that SQ3 inherited
> a geography problem rather than creating one — remains the correct account of
> what happened between 2026-07-30 and 2026-08-09, and because V1/V1b below record
> reporting fixes that are still live.

**Decision.** Documentation only. Connecticut contributes **zero tracts** to the
analysis panel, and SQ3 records where that happens rather than working around it.

**Cause, upstream of SQ3.** CT tracts drop at the ACS–NFIP match
(`07_acs_nfip_match.py`, **Filter D**, vintage-orphan class `ct_reorg`): the 2022
replacement of CT's eight legacy counties (FIPS 09001–09015) by nine planning
regions (09110–09190) breaks the county join.

**Consequences SQ3 inherits.** Classification-level statements cover **51 units**;
tract-based statistics cover **50** — e.g. section 2.3 `n=50`, and the coastal
group is "31 classified / 30 contributing tracts".

**Deferred, not fixed here.** Label fixes for the affected tables and for the 2.3
key-result sentence (which currently cites the non-significant total-EAL rho and
says "51") go to the repo-cleanup brief as items **V1 / V1b** — documentation
only, no numbers change.

**V1 / V1b — DONE 2026-08-02** (cleanup brief, Tranche F task 3), in
`src/11_SQ3_statecomparison.py`, no number changed:

* **V1.** The section-2.3 heading and its denominator sentence said "51-unit
  correlation" / "the 50 states plus the District of Columbia". The correlation
  is a TRACT-BASED statistic and runs on the **50** units that contribute tracts.
  Both now read the count out of the data (`corr["n_states"]`) instead of
  carrying it as a literal, which is how it came to be wrong, and the sentence
  names Connecticut and points at this entry.
* **V1b.** The key-result sentence quoted ONE correlation, the total-EAL one,
  which is **not significant** (rho +0.04, p = 0.81 in 2024) — while the
  size-normalised per-tract measure **is** (rho +0.46, p = 0.0008). Quoting only
  the first read as "no relationship", which the data do not say. Both measures
  are now reported, per-tract first, each with its own n. Total state EAL is
  largely a function of how many tracts a state has; per-tract EAL is the
  comparable quantity.

---

## Case selection, recorded for the thesis text (2026-08-02)

The sentence the SQ3 chapter uses, kept here so the prose and the code agree:

> A state is classified **coastal** iff at least one of its census tracts carries
> a positive coastal-flood expected annual loss in the FEMA National Risk Index
> (`CFLD_EALT > 0`), and **inland** otherwise. The rule is empirical, not
> intuitive: Great-Lakes shoreline carries coastal-flood EAL, so **Illinois
> classifies as coastal** through Lake Michigan — measured, not assumed. The
> coastal component is ≈$42k/yr against IL's ≈$2.92bn/yr total flood EAL
> (≈0.0014%), so the classification is correct under the operative definition
> while the magnitude is negligible; D-E1 requires the prose to state the
> Great-Lakes mechanism explicitly rather than let the label stand alone.

---

## D-E5 — Illinois' coastal classification, quantified (2026-07-30, D-E1 executed)

**Measurement M0 of 2026-07-30** (`sq3_coastal_inland_grouping.csv`): row
`IL,coastal`; grouping **31 coastal / 20 inland** of 51 units.

**Quantification from `08_NRI`** (author run 2026-07-30):

| quantity | Illinois |
|---|---|
| `FLOOD_EALT` | $2,923,270,981/yr |
| of which `IFLD` | $2,923,228,695/yr |
| coastal-flood component | ≈$42k/yr ≈ **0.0014%** of IL's flood risk |

The residual is the Lake Michigan shoreline. Per **D-E1** the SQ3 prose follows
the operative definition and states the Great-Lakes mechanism explicitly.

---

## D-E6 — D1 cross-reference: the η² kernel fallback (2026-07-30)

See `docs/decisions_sq2.md`, entry of 2026-07-30 (commit `3582d6f`): the **inland
CER fit** uses Hansen's `nonpar=2` kernel fallback (quadratic `g2<=0` at
`gamma_hat`); all other SQ3/SQ2 fits use `nonpar=1`. Recorded here because the
affected fit is an SQ3 artefact.

---

## D-E7 — reporting decisions from the author's review (2026-07-30)

**1. The inland CDI level shift is the main SQ3 finding — DESCRIPTIVELY.** It is
reported prominently, and explicitly **not** as H3 support: under the
preregistered six-branch verdict rule this is the **level-jump-only** branch.

| quantity | inland CDI (final) |
|---|---|
| `tau_hat` | 1.3433% |
| cluster CI | [0.9941%, 1.4746%] |
| level jump | +1.32 pp, CI [0.79, 2.07] |
| co-primary Holm p (jump) | 0.027 / 0.013 |
| slope-change Holm p | 0.165 |
| existence Holm p | 0.0045 |
| n | 2,833 tracts, 588 county clusters |
| weak-identification | none |

**General rule adopted.** Every significant result is reported; confirmatory
verdict language ("supported" / "contradicted") is reserved for the preregistered
Holm families; everything else is reported descriptively.

**2. H4 chapter text reports DIRECTION and MAGNITUDE, not significance alone.**
IL sits ≈20 percentile points **ABOVE** FL in the national policy-weighted FIAR
distribution (2023: −21.35 [−27.56, −14.32]; 2024: −19.73 [−26.05, −13.30]; both
p<0.0001; equal-tract ≈−7.1 both years), inverting the naive high-risk-coastal
expectation. FL vs AZ shows no detectable gap in any year/weighting.

---

## D-E8 — methods wording ADOPTED (2026-07-30)

**Decision.** The four passages below are adopted VERBATIM for the thesis methods
section.

> **1.** Coastal status is defined operationally as CFLD_EALT > 0 in at least one
> census tract (FEMA NRI). Under this rule Illinois classifies as coastal through
> its Lake Michigan shoreline; its coastal-flood EAL is however a negligible
> share of its total flood risk (≈0.001%), which is effectively all inland
> (IFLD).

> **2.** Connecticut contributes no tracts to the analysis panel: its 2022
> transition from eight legacy counties to nine planning regions breaks the
> NFIP–ACS county join, and CT tracts are excluded at the matching stage (07,
> filter class `ct_reorg`). Classification-level statements therefore cover 51
> units, tract-based statistics 50.

> **3.** All threshold fits use Hansen's nonpar=1 quadratic for the η² nuisance
> estimate, except the inland CER fit, where the quadratic degenerates (g₂ ≤ 0 at
> γ̂) and Hansen's nonpar=2 kernel is used instead.

> **4.** The tsunami margin is excluded from the primary flood-risk indicator
> (ten-state coverage gap); a CFLD+IFLD+TSUN robustness variant leaves the
> compared states' ranks unchanged.

---

# Phase 1 technical cleanup (2026-08-11)

These follow the SQ3 diagnostic audit of 2026-08-11. They are **technical and
provenance decisions only**. No estimator, weighting, test, multiple-testing rule
or hypothesis changed in this pass, deliberately: mixing a path migration with an
inferential redesign produces a diff in which neither can be reviewed. The
statistical questions the audit raised are recorded at the end as approved
DIRECTIONS, not as implemented changes.

## D-E9 — the coastal/inland Hansen threshold arm is RETIRED (2026-08-11)

**Decision.** PART 2D of `11_SQ3_coastal_inland.py` — the SQ2 Hansen (2000)
estimator re-run once per state group — is **retired**. It supersedes **D-2D**.
It is NOT re-run under the locked SQ2 estimator; it is removed.

**Why.** Four reasons, in the order they matter:

1. **The artefacts were a method generation out of date.** They were written
   2026-08-07, before the D3 one-sided slope test, the D4 equal-tract migration,
   the D6 Hansen LR set and the D7/D8 method lock. Measured against the frozen SQ2
   summary: **44 columns present in the PART 2D artefact no longer exist**
   (`beta_difference*`, the eleven `level_jump_*` inference columns,
   `tau_ci_*_cluster`, the nine pairs-bootstrap columns, `shape_label`,
   `weighting`) and **43 current SQ2 columns were absent** (`delta_beta*`,
   `slope_p_one_sided*`, `eta_hat_sq`, the sixteen `tau_ci_*` set columns,
   `alpha_below`/`alpha_above`, the fitted-value columns). Two of its six verdict
   strings — "Joint structural break supported; decomposition inconclusive" and
   "Threshold estimate weakly identified" — cannot be produced by the current code
   at all.
2. **The sample was the pre-repair one.** coastal 22,994 + inland 3,315 = **26,309**
   tracts, against the frozen SQ2 CER sample of **25,505**. The Stage-07 geography
   repair had not been applied.
3. **D-2D's justification had expired.** It rested on each group spanning enough
   counties for a county-cluster bootstrap. D4 removed that bootstrap. The code
   itself said so: the retired lines 666-677 of `11_SQ3_coastal_inland.py` recorded
   that "D-E3 and D-2D still rest on a county-cluster-bootstrap argument that no
   longer applies. Both need re-deciding."
4. **It bought at most one number.** The coastal group is 31 of 51 states and
   reproduced the national sample rather than testing it independently — the
   module's own docstring said the inland fit was "the informative half" — while
   being by far the heaviest step in SQ3.

The burden threshold is reported **nationally** by `10_SQ2_threshold.py`, which is
final and frozen. **Nothing in `10_SQ2_threshold.py` was modified by this
retirement.**

**What was removed** (`11_SQ3_coastal_inland.py`, 256 lines):
`run_coastal_inland_threshold()`, `_assert_group_out_dir_is_isolated()`,
`_print_coastal_inland_threshold_report()`, the `_H3_VERDICT_COL` /
`_H3_WEAK_FLAG_COL` constants, `THRESHOLD_COASTAL_INLAND_FILENAME`,
`COASTAL_INLAND_THRESHOLD_SUBDIR`, the `load_sibling("10_SQ2_threshold.py")` call,
the `import duckdb` that existed only to rebuild the SQ2 panel, the
`df["weight"]` / `df["cluster"]` compatibility columns, the `SMOKE_SUBDIR` mirror
and `resolve_mode_paths()` (both existed only to keep a reduced-bootstrap threshold
run from overwriting a citable one), the `main(threshold_mode=...)` parameter, and
the `--mode` / `--threshold` CLI flags. `premium_col`, flagged as dead by the
audit, was inside the removed block and went with it.

`--mode` and `--threshold` are **rejected explicitly** rather than dropped: a flag
that simply vanishes produces "unrecognized arguments", which reads like a typo and
sends the reader looking for the right spelling of something that no longer exists.
Both now error with a message naming this decision.

**Artefacts removed.** The whole `data/processed/sq3_coastal_inland/` tree — **54
files, 12 MB**: per-group `threshold_h3_{summary,panel,bootstrap,lr_profile,
regime_vif,residual_diagnostics}_*` for coastal and inland, the stacked
`threshold_h3_summary_coastal_inland.csv`, and the parallel `smoke/` mirror of all
of it. Nothing under `data/` is version-controlled (`.gitignore:8`, `data/*`), so
these are regenerable generated artefacts and deletion is the repository's own
convention for obsolete ones. They were removed rather than archived because the
specific risk is citation: a stale group-scope threshold number left in a live
result path contradicts the frozen SQ2 chapter on both estimator and sample, and
an archived copy that anyone can still open does not remove that risk.

`tests/test_sq3_phase1_cleanup.py::TestPart2DIsRetired` pins the retirement,
including that the artefact tree does not reappear.

## D-E10 — coastal/inland RESULTS move under `output/tables/` (2026-08-11)

**Decision.** The three PART 2A-2C result tables move from `data/processed/` to
**`output/tables/sq3/coastal_inland/`**.

| artefact | old | new |
|---|---|---|
| `sq3_coastal_inland_grouping.csv` | `data/processed/` | `output/tables/sq3/coastal_inland/` |
| `fiar_coastal_inland_comparison.csv` | `data/processed/` | `output/tables/sq3/coastal_inland/` |
| `dyn_coastal_inland_national.csv` | `data/processed/` | `output/tables/sq3/coastal_inland/` |

**Why.** The D-RULE of 2026-08-02 moved SQ3 results out of `data/processed/`
because they are results, not intermediates. It was applied to
`11_SQ3_statecomparison.py` and not to `11_SQ3_coastal_inland.py`, which left
`output/tables/sq3/coastal_inland/` holding a manifest and **no tables** while the
tables it described sat among the intermediates.

Only results moved. The inputs this stage READS — `fiar_tract_B19013_{year}`,
`dyn_panel_tract`, `nri_flood_index_tract` — are genuine processed-data artefacts
and stay in `data/processed/`. The stage now takes `proc_dir` (read) and `out_dir`
(write) as separate paths so the distinction is structural rather than a
convention someone has to remember.

`13_figures.py` was updated in the same pass — both its `FIGURE_SOURCES` entry and
the `_ci3_csv` reader for `sq3_coastal_inland_fiar_comparison`.

## D-E11 — a manifest may claim only what its own run wrote (2026-08-11)

**Decision.** `11_SQ3_coastal_inland.py` builds its manifest output list by
**recording writes**, never by testing whether a file exists.

**The defect.** The output list was
`[... for f in OUTPUT_FILENAMES if os.path.exists(...)]`. That conflates two
different claims — *this run produced X* and *X is on disk* — and the difference
is not academic. The manifest of **2026-08-09T15:40**, a run of **34.6 seconds**
whose config records no threshold mode and which therefore never executed PART 2D,
listed `data/processed/sq3_coastal_inland/threshold_h3_summary_coastal_inland.csv`
among its own outputs. That file had been written two days earlier by a different
estimator generation. A provenance record that adopts whatever it finds cannot
support the reproducibility claim it exists to support.

**The fix.** A small `WrittenArtefacts` recorder. `save()` is the only way an
artefact enters the list, and it enters only after the write returns; a section
that is skipped, or that raises, contributes nothing. The manifest also now records
`sections` and `threshold_arm: retired (D-E9)` in its config block, so a reader can
see what a given run was.

`tests/test_sq3_phase1_cleanup.py::TestManifestClaimsOnlyWhatWasWritten`
reproduces the original failure directly: a stale file is planted, a section that
does not write it runs, and the manifest must not claim it.

## D-E12 — 11b resolves its input canonically, and fails loudly without it (2026-08-11)

**Decision.** Two changes to `11b_SQ3_robustness.py`:

1. **The path comes from one shared resolver.** New
   `11_SQ3_statecomparison.state_rank_summary_path(base_dir)` is the single
   definition of where the H4 state-rank summary lives, used by the writer and by
   every reader.
2. **A missing state-rank summary raises.** New `MissingUpstreamArtefact`, named so
   a caller can distinguish "the pipeline was run out of order" from an ordinary
   missing file. The message names the missing path, the producing script
   (`11_SQ3_statecomparison.py`), what it is needed for, and the full execution
   order. The `StageInput` declaration is changed from `optional=True` to
   `optional=False` to match.

**Why.** 11b resolved the file against `proc_dir`:
`data/processed/fiar_h4_state_rank_summary.csv`. The D-RULE moved it to
`output/tables/sq3/fl_az_il/` on 2026-08-02 and the reader was not updated. The
loader then degraded silently — `rank_summary = None`, a warning suggesting SQ3 had
not been run, and **section 2.2 of the robustness report simply absent**. The file
existed the entire time, in the right place. A canonical robustness run that
produces a partial answer without saying so is worse than one that refuses to run,
because only the second gets noticed. It went unnoticed for nine days.

## D-E13 — Connecticut: D-E4 is superseded (2026-08-11)

Recorded at **D-E4** above rather than restated here. In short: the Stage-07 repair
of 2026-08-09 restored CT's 285 tracts, SQ3 now covers all 51 units, no number
changed because the denominator was already measured rather than hardcoded, and the
stale docstring sentence was corrected.

---

# Approved DIRECTIONS — specified but NOT implemented (2026-08-11)

Approved by the author in principle and deliberately left unbuilt in Phase 1. Each
needs its own specification before code is written. **Nothing in this section is in
the codebase.**

## Coastal grouping — unchanged for now

The state-level rule **stands**: a state joins the coastal-exposure group if at
least one of its tracts has `CFLD_EALT > 0`. Terminology and any statistical
redesign are Phase 2. The audit's caution stands with it — the grouping measures
*presence of modelled coastal-flood exposure somewhere in the state*, applied to
every tract in that state, and 31 of 51 units qualify.

## FIAR inference — state as the independent unit

**Direction.** The coastal-exposure FIAR comparison will treat the **state** as the
independent inferential unit, as PART 2C already does for the indicators. Pooled
and policy-weighted FIAR quantities remain, as **descriptives**.

## PART 2C — retained, with direct differences to be added

**Direction.** PART 2C stays as it is. To be added: **direct coastal-minus-inland
differences for CER / CDI / DII with bootstrap confidence intervals**. The existing
Mann-Whitney contrasts and the Holm correction over the six indicators are
unchanged by this and were not touched in Phase 1.

## Market structure — 2024 levels

**Direction.** To be added: 2024 policy counts, coastal/inland **shares**, total
coverage, national coverage share, and **coverage per policy** — each reported as
both a **pooled value** and a **state-level distribution summary**. The audit's
distinction applies: "coastal tracts hold X% of all policies" and "the median
coastal tract holds X policies" answer different questions, and with an 87/13 tract
split they diverge sharply.

## Premium development 2023 to 2024

**Direction.** To be added.

> **CRITICAL — the state median premium must be computed from the underlying
> policy-level NFIP records.** It must **NOT** be approximated by a weighted median
> of tract-level medians. A median of medians is not a median: the tract medians in
> `fiar_tract_B19013_{year}.parquet` have already discarded the within-tract
> distribution, and re-weighting them recovers a quantity with no policy-level
> interpretation. The policy-level source is `nfip_sfh_analysis.parquet`.

Keep **premium level**, **premium change** and **FIAR change** distinct — they are
not interchangeable, and FIAR change moves with income as well as with price.

## Literature sensitivity — CFLD vs IFLD dominant hazard

**Direction, conditional on methodological review.** A dominant-hazard
classification (coastal-flood versus inland-flood EAL per tract) may be added as a
literature-aligned sensitivity. Not implemented, and not to be implemented without
that review.

> **Methodological caveat, already recorded in `08_NRI.py`.** CFLD and IFLD expected
> annual losses are **not constructed on identical underlying methodologies**. Their
> relative magnitudes therefore **cannot** be read as a pure physical
> coastal-versus-fluvial risk-dominance measure. Any sensitivity built on their
> ratio inherits this and must say so.

Separately: **de Ruig et al. (2022) is not referenced anywhere in this repository** —
not in code, comments, documentation or output names. There is currently no claim
about it to audit and no quantity designated for comparison with it. External
source review is required before any such comparison can be interpreted, and the
coastal/inland grouping above must not be equated with a hazard-type contrast.
