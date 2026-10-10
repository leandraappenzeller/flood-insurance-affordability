# SQ3 decision record

> **RETIRED — 2026-08-14 (12e46ac), frozen since; not generated.** This document records the **former coastal/inland
> SQ3 analysis**, which was retired in the repository restructure of that date.
> The thesis's SQ3 is now the **EQUITY** analysis (`src/11_SQ3_equity.py`), whose
> decision record is `docs/decisions_sq4.md` — kept under its original name
> because the decisions in it were taken while Equity was numbered SQ4.
>
> The FL/AZ/IL **state comparison** described here was *not* retired: it survives
> as appendix case studies (`src/14_casestudies.py`).
>
> Nothing below is rewritten. Every entry keeps its original date, label and
> wording.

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

> **⚠ SUPERSEDED the same day by the Phase-2 lock below (D-E14 … D-E36).**
> This section recorded the Phase-1 intentions: the topics the author had approved
> in principle, with no estimand, unit or statistic fixed. The Phase-2 substantive
> design audit then measured what the data could support, and the decisions at the
> end of this file settle each topic as a specification. Read those, not this.
>
> It is kept because it is the honest record of what was decided when, and because
> two of its intentions did **not** survive contact with the data — the
> EAL-dominance sensitivity is empirically degenerate (D-E32) and matched-policy
> premium analysis is impossible (D-E28). A directions list that quietly lost two
> entries would hide exactly the kind of change this file exists to track.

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

---

# Phase 2 substantive design — DECISIONS LOCKED (2026-08-11)

These are the author's final decisions following the Phase-2 substantive design
audit. They **supersede the "Approved DIRECTIONS" section above**, which recorded
the same topics as intentions rather than as fixed specifications.

They are locked **before** the corresponding results exist. That is the point of
this section: every specification below fixes an estimand, a unit and a statistic
in advance of seeing the number it produces. Where the Phase-2 diagnostic audit
computed candidate values, those values are recorded in the audit and are **not**
the basis of any choice here — see **D-E34**.

Nothing in this section is implemented. The next task implements it.

## D-E14 — PRIMARY State FIAR summary: the policy-weighted tract median (2026-08-11)

**Decision.** For each State `s`, the primary FIAR summary is the **policy-weighted
median of tract-level FIAR within that State**:

```
FIAR_pw50[s] = weightedMedian( FIAR[i,s] , nPolicies[i,s] )

  i         indexes eligible census tracts within State s
  FIAR[i,s] the tract-level headline FIAR (FIAR_median, the CBO-convention
            median-premium / median-income ratio)
  weights   the eligible tract-level NFIP policy count (n_policies)
```

The weighted median is computed **within the State**. The resulting dataset holds
**one FIAR value per State**.

**Inferential unit: the STATE.** Not the tract, and not the individual policy.
After the State summaries are constructed, each coastal-exposure State contributes
exactly one observation and each no-coastal-exposure State contributes exactly one
observation. **Florida does not receive more inferential weight than Rhode Island**
because it contains more policies.

Policy weighting enters at one point only: constructing the within-State summary.
It does not enter the comparison between States.

**Column name.** `state_fiar_pw_median`, or an equally explicit name. **Not**
`state_fiar` — an unqualified label invites exactly the misreadings D-E15 lists.

## D-E15 — what the primary State FIAR does and does not represent (2026-08-11)

**Decision.** The interpretation is fixed as follows and must be carried wherever
the quantity is reported.

`FIAR_pw50[s]` represents, approximately:

> the tract-level affordability burden associated with the **typical insured-policy
> location** within a State.

It does **NOT** represent any of:

* a household-level FIAR;
* an individual-policy FIAR;
* the true median affordability ratio of all households in the State;
* a State aggregate premium divided by a State aggregate income.

It is a **policy-weighted summary of tract-level FIAR** — an aggregate of ratios,
not a ratio of aggregates. The distinction matters because the two are not equal
and the second is a different quantity that the tract panel cannot produce.

## D-E16 — why policy weighting is PRIMARY (2026-08-11)

**Decision, and the rationale on record.**

The thesis studies NFIP affordability **among the insured policy population**.
Within a State, census tracts differ substantially in how many eligible NFIP
policies they contain. Weighting tract FIAR by that count therefore gives greater
representation to the affordability conditions where insured policies are actually
located.

The two weightings answer different questions:

| Within-State aggregation | Question it answers |
|---|---|
| **Policy-weighted median** (primary) | What tract-level affordability environment characterises the **typical insured-policy location** in this State? |
| **Equal-tract median** (robustness, D-E17) | What tract-level affordability environment characterises the **typical census tract** in this State? |

The author chooses the first as primary because **the insured-policy geography is
the substantive population of interest for an NFIP affordability analysis**.

**This choice rests on the estimand, not on statistical significance.** The
Phase-2 audit evaluated five candidate State summaries and computed a diagnostic
p-value for each. Those values are recorded in the audit and played **no part** in
this decision; see **D-E34**.

## D-E17 — FIAR robustness: the equal-tract State median (2026-08-11)

**Decision.** An approved robustness analysis, run alongside the primary:

```
FIAR_ew50[s] = median( FIAR[i,s] )      every eligible tract weighted equally
```

**Label:** *Robustness to within-State weighting* (equivalently, *equal-tract
State-FIAR robustness*).

**Purpose:** determine whether the coastal-versus-inland conclusion depends on
weighting State FIAR toward the tracts that contain more NFIP policies.

The robustness changes **only the within-State aggregation**:

* primary — policy-weighted tract median within State;
* robustness — equal-tract median within State.

**The inferential unit remains the STATE in both.** This robustness must **not**
be implemented by reverting to a tract-level Mann-Whitney test: that would change
the unit as well as the weighting and would answer neither question.

## D-E18 — PRIMARY FIAR year: 2024 (2026-08-11)

**Decision.** **2024** is the primary coastal-versus-inland FIAR comparison,
because it is the principal post-/advanced-Risk-Rating-2.0 status year used for the
geographic status comparison. **2023** is reported as a stability and context
comparison.

2023 is **not** a second co-primary test unless separately approved. This keeps
the confirmatory family at one FIAR test rather than creating a two-year family
that nothing in the research question requires.

## D-E19 — the pooled FIAR quantity stays, and stays SEPARATE (2026-08-11)

**Decision.** The pooled policy-weighted coastal/inland FIAR summary is retained as
a **descriptive insured-population quantity**.

**But it and the State-level inference estimate different objects**, and the record
fixes that explicitly:

| | Estimand |
|---|---|
| **Descriptive pooled quantity** | insured-population-weighted burden of the group, every policy counting once |
| **Inferential State quantity** | the distribution of one policy-weighted median FIAR per State, every State counting once |

They must **not** occupy the same result column, and the State-level test must
**not** be described as testing the pooled gap. Both are substantively useful; they
are not the same estimand and can legitimately differ in magnitude.

This supersedes the arrangement PART 2B currently ships, in which a policy-weighted
pooled gap and an unweighted tract-level rank test sit in one row under one label.

## D-E20 — the State-level FIAR comparison and how to describe it (2026-08-11)

**Decision.** The coastal-versus-inland State comparison uses:

* one State FIAR value per State (D-E14 primary, D-E17 robustness);
* **Mann-Whitney U** for the distributional/rank comparison;
* **rank-biserial correlation** as the effect size.

The existing tract-level MWU in PART 2B is superseded at implementation.

**Interpretation, fixed here so the prose cannot drift.** Mann-Whitney U tests
**rank / distributional separation — probabilistic dominance**. It is the
probability that a randomly drawn coastal-exposure State exceeds a randomly drawn
comparison State, against the null of no such tendency. It is **not** a formal test
of equality of medians, and must not be documented as one unless the required
distributional assumptions (in particular equal shapes across groups) are
separately justified.

A **direct difference in State medians with a bootstrap CI** may be reported as a
magnitude estimate. It is conceptually distinct from the MWU: one is a rank test,
the other a location contrast, and they can disagree.

## D-E21 — 2024 income context (2026-08-11)

**Decision, DESCRIPTIVE ONLY.** For each primary geographic group, report the
**equal-tract median of tract-level ACS median household income**:

```
Income_tract50[g] = median( median_hh_income[i] )

  i   eligible 2024 census tracts within geographic group g
      median_hh_income is ACS B19013, the tract median household income
```

**Terminology:** *median tract median household income*, or an equally explicit
formulation.

**Do NOT call this "median household income of Coastal States".** The inputs are
tract-level medians; a median of tract medians cannot recover the pooled
household-level median, and naming it as though it could would assert a quantity
the data do not contain.

A policy-weighted version may be reported additionally if useful, but the headline
contextual number is the **equal-tract** median.

## D-E22 — 2024 market structure (2026-08-11)

**Decision, approved for implementation.** For States with modelled coastal-flood
exposure versus States without, report for 2024:

* number of eligible NFIP policies;
* **share of policies in the final 51-unit analytical NFIP sample**;
* total combined insurance coverage (building + contents, the P3 convention);
* **share of combined coverage in the 51-unit analytical sample**;
* coverage per policy.

**Denominator universe: 50 States + the District of Columbia.**

**Do NOT call these "national NFIP market shares".** The analytical sample is the
filtered owner-occupied single-family, one-year-term, in-force-at-12-31 universe;
condominiums, rentals, tenant policies, non-residential and multi-year policies are
excluded upstream. Preferred wording: *share of policies / coverage in the final
analytical NFIP sample*.

## D-E23 — market totals AND State distributions, always paired (2026-08-11)

**Decision.** For policy counts and coverage, **both** are reported:

* **pooled / group quantities**, which describe market size;
* **State-level summaries**, which describe geographic differences independently of
  the very unequal group sizes.

State summaries include at minimum the **median** and the **IQR**. Means may be
added where useful but must not be the sole State summary for strongly skewed
totals.

**Why the rule exists.** The primary classification produces highly unequal groups,
and pooled market totals are dominated by the coastal-exposure group. A pooled
total alone would present a group-size artefact as a geographic finding.

## D-E24 — direct coastal-minus-inland differences for CER / CDI / DII (2026-08-11)

**Decision.** PART 2C is retained. The new direct-difference analysis is added, and
its **confirmatory outcomes are fixed prospectively, before implementation**, as:

* **CER**
* **CDI**
* **DII_combined**

For each outcome `m`:

```
Delta[m] = median( m[s] | coastal-exposure States )
         - median( m[s] | no-coastal-exposure States )
```

**The State remains the independent unit.** Reported per outcome:

* coastal State median;
* inland State median;
* the direct coastal-minus-inland median difference;
* a State-level bootstrap confidence interval for that median difference (D-E25);
* Mann-Whitney U;
* rank-biserial effect size.

**The MWU and the median-difference bootstrap describe related but not identical
objects** (D-E20). Do not claim the MWU formally tests the median difference.

**Sign convention.** The six indicators are constructed upstream so that positive
is adverse. A **positive** `Delta[m]` therefore means the adverse movement is
larger in coastal-exposure States, uniformly across CER, CDI and DII.

## D-E25 — bootstrap design for the direct differences (2026-08-11)

**Decision.** Per bootstrap draw:

1. resample coastal-exposure States with replacement;
2. resample no-coastal-exposure States with replacement;
3. **preserve each group's original State sample size**;
4. recompute the State median within each group;
5. take coastal minus inland;
6. repeat.

**B = 5,000**, **percentile 95% confidence interval** — consistent with existing
SQ3 bootstrap precedent, which is percentile at 2.5/97.5 at every site.

**Do NOT bootstrap tracts independently for this State-level comparison.** The
group label varies only across States; resampling tracts would produce an interval
far narrower than the design supports.

## D-E26 — multiplicity: the historical family is NOT rewritten (2026-08-11)

**Decision.** A deliberate temporal distinction.

**The existing PART 2C six-outcome MWU analysis has already been observed.** Its
Holm family spans all six indicators, and that treatment is **retained wherever
that analysis is reproduced**. It is not retroactively narrowed to three merely
because the later thesis structure prioritises three outcomes — narrowing a
correction after seeing the results is precisely the manoeuvre multiplicity control
exists to prevent.

**The NEW direct-difference analysis is a prospectively fixed confirmatory family
of three**: CER, CDI, DII_combined. **Holm** is applied across those three where
p-values are generated.

`DII_building`, `DII_contents` and `CTU` are **secondary / descriptive / appendix**
quantities for the new analysis.

## D-E27 — DII hierarchy (2026-08-11)

**Decision.**

* **Main text / confirmatory:** `DII_combined`
* **Secondary / appendix:** `DII_building`, `DII_contents`

**Reason.** This aligns SQ3 with the already-final SQ2 headline outcome — SQ2 uses
the combined building+contents deductible as its DII — and with the total-coverage
concept CDI already uses. One headline deductible construct across both chapters.

**The building and contents information is not deleted**, only demoted.

## D-E28 — premium development is a REPEATED CROSS-SECTION (2026-08-11)

**Decision.** State premium development is a **repeated cross-sectional** analysis:
the 2023 State premium distribution compared against the 2024 State premium
distribution.

**Matched-policy analysis is impossible with the available data.** No persistent
policy identifier links the two snapshots — the `id` field is regenerated per
record, and the 2023 and 2024 in-force sets share **zero** values. No other
candidate key exists in the analysis file.

**Therefore the analysis must NEVER be described as:**

* a within-policy premium change;
* same-policy repricing;
* an individual policy transition.

A difference between the 2023 and 2024 State medians is a difference between two
independently-drawn cross-sections of whoever held a policy on each 31 December.
Policies enter and leave between those dates, and exit is not random — it is what
CER measures.

## D-E29 — PRIMARY premium metric: true policy-level State median growth (2026-08-11)

**Decision.** For each State × year, compute the **true policy-level median
`policyCost` directly from the eligible policy records**. Then:

```
g_median[s] = ( MedianPremium[s,2024] - MedianPremium[s,2023] )
              / MedianPremium[s,2023]
```

This percentage median-premium growth is the **PRIMARY State premium-development
statistic**.

**The State median must NOT be approximated** by a median of tract medians, a
weighted median of tract medians, or a weighted mean of tract medians. A median of
medians is not a median: the tract medians have already discarded the within-tract
distribution, and re-weighting them yields a quantity with no policy-level
interpretation. The underlying policy records are the source.

`policyCost` is the final policy-level premium variable — total household
out-of-pocket cost, fees included, filtered to strictly positive values upstream.

## D-E30 — premium descriptive robustness: the mean (2026-08-11)

**Decision.** Also compute the true policy-level State **mean** premium and its
percentage change. **SECONDARY / DESCRIPTIVE.**

**Reason.** Premium distributions are right-skewed, so the median is the primary
location statistic; the mean remains informative about the full expenditure
distribution and provides transparency if the two point in different directions.

**The choice between mean and median is not to be made on significance** (D-E34).
It is fixed here, before the tests are run, and if the two diverge in sign that
divergence is reported rather than resolved by selection.

## D-E31 — premium inference (2026-08-11)

> **RESOLVED by [D-E37](#d-e37--premium-growth-inference-is-the-bootstrap-interval-alone-2026-08-11).**
> This entry left the Mann-Whitney / rank-biserial comparison for premium growth
> conditional on later approval. It is **not retained**. SQ3-D inference is limited
> to the locked State-median growth difference and its State-level bootstrap CI.
> The sentence below reading "MWU and rank-biserial if retained in the
> implementation specification" is answered: they are not.
>
> The entry is preserved unedited. Its other content -- the State as inferential
> unit, and the standing prohibition on describing a State median-premium change as
> a pure Risk Rating 2.0 price effect -- remains **live and unchanged**.

**Decision.** Compare the State-level median-premium growth values between the two
geographic groups. **Inferential unit: the STATE.**

Planned outputs: coastal State growth summary; inland State growth summary;
coastal-minus-inland difference; State bootstrap CI (D-E25 design); MWU and
rank-biserial if retained in the implementation specification.

**A State median-premium change must NOT be described as a pure Risk Rating 2.0
price effect.** Composition change between repeated cross-sections remains possible
and cannot be separated out in this design. **This limitation is preserved in every
reporting of the result.**

## D-E32 — the EAL-dominance sensitivity is RETIRED as a grouping analysis (2026-08-11)

**Decision.** The proposed alternative State classification —
`CFLD_EALT > IFLD_EALT` versus `IFLD_EALT > CFLD_EALT` — is **empirically
unusable**: measured at State level over the NRI tract index, **all 51 units fall
into `IFLD_EALT > CFLD_EALT`**. The coastal-EAL-dominant group is empty, so the
contrast has one group of 51 and one of 0 and cannot be estimated.

There are no ties and no both-zero States, so the tie-handling rule anticipated
during design has nothing to apply to.

> **No coastal-EAL-dominant versus inland-EAL-dominant State robustness comparison
> will be implemented.**

**Do NOT invent an arbitrary top-versus-bottom threshold to rescue the analysis.**
A cut chosen so that a comparison exists is a cut chosen by the analyst, not by the
data. **Do NOT substitute a tract-level contrast** without a new author decision:
that would change the inferential unit and reintroduce the dependence problem the
State-as-unit design removes.

## D-E33 — the EAL-dominance FINDING is retained descriptively (2026-08-11)

**Decision.** The diagnostic fact may be retained as an appendix / methodological
observation, in careful terms:

> According to the NRI EAL components used in this thesis, inland-flood expected
> annual loss exceeds coastal-flood expected annual loss at the State aggregate
> level for every State and DC unit in the current sample.

**Terminology discipline.** This is **not** proof that inland physical flood risk
is objectively greater in every State. The project already records that CFLD and
IFLD EAL are **not constructed on perfectly identical underlying methodologies**,
so their relative magnitudes cannot be read as a pure physical risk-dominance
measure. Any literature interpretation requires separate source verification.

## D-E34 — no specification is selected on its p-value (2026-08-11)

**Methodological safeguard, recorded as a standing rule for this section.**

> Statistical specifications in this section are selected on the basis of the
> target estimand, the unit of analysis and the substantive research question —
> **not** on which candidate specification produced the smallest p-value during
> diagnostic exploration.

This is recorded explicitly because the Phase-2 diagnostic audit **did** evaluate
multiple candidate State-FIAR summaries and did compute a p-value for each. That
makes the safeguard load-bearing rather than decorative. Specifically:

* the **policy-weighted State median is primary** because the insured-policy
  population is the substantive estimand (D-E16);
* the **equal-tract State median is robustness** because it targets the typical
  tract, a different and also meaningful question (D-E17);
* **their diagnostic p-values played no role in the choice.** The candidate values
  live in the Phase-2 audit; they are deliberately not reproduced in this rationale,
  so that no future reader can mistake them for the reason.

The same rule governs D-E29 / D-E30 (median primary, mean descriptive, fixed before
testing) and D-E24 (the three confirmatory outcomes fixed before implementation).

## D-E35 — the final SQ3 block structure (2026-08-11)

**Decision.** SQ3 consists of five blocks. **There is no coastal/inland Hansen
threshold arm** (D-E9).

| Block | Content |
|---|---|
| **SQ3-A** — State heterogeneity | the existing FL / AZ / IL comparison, unchanged |
| **SQ3-B** — 2024 geographic status and market structure | FIAR (D-E14, D-E17, D-E18); 2024 income context (D-E21); policy counts and shares, total coverage and shares, coverage per policy (D-E22, D-E23) |
| **SQ3-C** — 2023→2024 insurance-response development | CER, CDI, DII_combined, and the direct coastal-minus-inland State differences (D-E24, D-E25, D-E26, D-E27) |
| **SQ3-D** — premium development | true policy-level State median premiums, repeated cross-sectional percentage changes, State-level geographic comparison (D-E28 … D-E31) |
| **SQ3-E** — literature interpretation and sensitivity discussion | no EAL-dominance grouping analysis (D-E32); the descriptive NRI dominance result (D-E33); the de Ruig conceptual comparison after external source review (D-E36) |

## D-E36 — the de Ruig linkage is a CONCEPTUAL comparison (2026-08-11)

**Decision.** The later de Ruig comparison is recorded as:

> a literature-motivated **conceptual** comparison — **not** an empirical validation
> benchmark for Risk Rating 2.0.

The closest future empirical quantities are CER and the coastal-minus-inland CER
difference; State premium growth; and the State FIAR difference. **Raw policy
totals and coverage totals are contextual market-structure statistics, not direct
analogues of insurance penetration** — they are levels, not responses.

**Do not equate a no-coastal-exposure State with a fluvial-risk area.** The primary
grouping is a State membership flag derived from whether any tract carries modelled
coastal-flood EAL; it is not a hazard-type classification, and the EAL-dominance
route that might have supplied one is retired (D-E32).

The paper is not held in this repository and nothing recorded here verifies any
claim in it. External source review remains required before the comparison can be
interpreted.

---

# Post-result decisions — the specification closes (2026-08-11)

Two decisions taken after the Phase-2 Results Audit. They are the last
methodological entries for SQ3: with them the specification is closed and the
remaining work is figures and reporting.

Both are **presentation and inference-scope** decisions. Neither changes a computed
value, a sample, a weighting or an estimand. Nothing in D-E14 … D-E36 is reopened.

## D-E37 — premium-growth inference is the bootstrap interval ALONE (2026-08-11)

**Decision.** SQ3-D's inference is the direct difference and its interval. No
Mann-Whitney U, no rank-biserial, no further hypothesis test for premium growth.

The primary estimand is unchanged:

```
Delta_premium = median( g_median[s] | coastal-exposure )
              - median( g_median[s] | no-coastal-exposure )

  g_median[s] = ( MedianPremium[s,2024] - MedianPremium[s,2023] )
                / MedianPremium[s,2023]

  MedianPremium[s,y]  the TRUE policy-level median policyCost for state s in year y
  inferential unit    the STATE
```

**Primary inference.** The direct coastal-minus-inland median difference, with a
State-level bootstrap: states resampled with replacement independently within each
group, each group keeping its own state count, **B = 5,000**, **percentile 95%
interval** — the D-E25 design, unchanged.

**Explicitly NOT used.** Mann-Whitney U; rank-biserial effect size; any further
hypothesis test on premium growth.

**Rationale.** Three reasons, in order.

1. **The estimand is a magnitude, and the interval estimates it directly.** D-E29
   fixed the target as the difference in median State premium-growth rates. A
   confidence interval is the instrument for that question. Nothing further is
   required to answer it.
2. **A Mann-Whitney test answers a different question** — whether the full rank
   distribution of State growth rates separates between the groups. That
   distributional question is not the SQ3-D estimand and was not asked by the
   approved research question. Reporting it would answer something nobody set out
   to test.
3. **It would add a fourth confirmatory test** to an architecture whose confirmatory
   count is otherwise settled, sitting outside the Holm family of three fixed by
   D-E24 and D-E26. That forces either an uncorrected extra test or a re-planning of
   the multiplicity structure — a real cost, for no gain against reason 1.

**The absence is deliberate and must be described as such.** SQ3-D is not an
incomplete analysis and the missing test is not a gap. Text reporting the premium
result should present the group summaries, the direct difference and the interval as
the complete inference, and may state that no rank test was run because the quantity
of interest is the difference in growth rather than rank separation.

**Consequence for the artefact.** `sq3_premium_development.csv` already carries
`group_test_status = "not implemented - author decision pending (D-E31)"` with NaN in
its `mwu_U`, `mwu_p_raw` and `rank_biserial_r` columns. That string is now out of
date in one word only: the decision is no longer pending, it is settled against
adding the test. Whether the wording is refreshed at some future re-run is an
implementation detail, not a methodological change — the columns stay NaN either way.

**This decision was not made on a p-value.** None was ever computed for premium
growth, in the design audit or the results audit. D-E34 applies.

## D-E38 — rank-biserial: computation unchanged, direction always stated (2026-08-11)

**Decision, in two halves.**

**(a) The computation stays exactly as implemented.** For every State-level
comparison where rank-biserial is part of the locked design — FIAR, CER, CDI,
DII_combined — retain the existing statistic and the existing group ordering. Do
**not** reverse the sign, redefine the statistic, publish `1 - r` instead, replace it
with a probability-of-superiority measure, or alter any historical result.

**(b) The direction is stated wherever the number appears.** No bare rank-biserial
value may be published without its direction beside it.

**The convention, written out so it cannot be inferred wrongly.** The implementation
is

```
r = 1 - 2U / (n_x * n_y)     with x = COASTAL-EXPOSURE states
                             U = #{x > y} + 0.5 * #{ties}
```

so that

* **positive r** → coastal-exposure states tend to have **LOWER** values;
* **negative r** → coastal-exposure states tend to have **HIGHER** values.

This is the **opposite** of the common-language convention, under which a positive
effect size normally means the first group is larger. A reader who applies the usual
reading to a bare `r` will invert the conclusion. That is why (b) exists.

**Reading the sign, per outcome** — included to make the convention unambiguous, not
as evidence for the decision:

| Outcome | Sign of r | Reads as |
|---|---|---|
| FIAR | positive | coastal-exposure states tend to have **lower** FIAR |
| CER | positive | coastal-exposure states tend to have **lower** coverage erosion |
| CDI | negative | coastal-exposure states tend to have **higher** CDI |
| DII_combined | positive | coastal-exposure states tend to have **lower** deductible increase |

**Reporting convention.** Acceptable forms include `r = +0.36 (coastal lower)` and
`rank-biserial r = +0.52; coastal-exposure states tend to have lower CER`. The exact
prose may be refined during the reporting phase; the requirement that the direction
accompanies the value may not be dropped. A single methods-section footnote does
**not** satisfy this — the direction belongs with every reported value, because a
table read out of context is exactly where the inversion does its damage.

**Rationale for retaining the computation.**

* The implementation is internally consistent, and every published value reproduces
  exactly from its own U.
* The same convention is already used throughout the existing SQ3 outputs, including
  PART 2B, which has reported it since before Phase 2.
* Reversing the sign now would put the new tables in direct contradiction with the
  historical ones and with archived results, for no gain in correctness.
* **The issue is one of interpretation and reporting, not a computational error.**
  Nothing here is statistically wrong, and this entry should not be read as saying
  otherwise.

> **Retain the computation; improve the presentation.**

**Not a p-value selection.** The observed magnitudes and significance of the
rank-biserial values played no part in this decision, which is about how a statistic
is labelled rather than which statistic is used. D-E34 applies.

---

## Specification status after D-E38

Every methodological question raised by the Phase-2 design audit and the Phase-2
results audit is now settled. Nothing in D-E14 … D-E36 was reopened by these two
entries: the FIAR primary weighting and equal-tract robustness, the State as
inferential unit, 2024 as the primary FIAR year, the historical six-outcome PART 2C
family, the focused CER/CDI/DII_combined Holm family, the DII hierarchy, the premium
median as primary, the repeated cross-sectional premium design, the market-share
denominator, the income-context definition, the retired EAL-dominance sensitivity
and the de Ruig classification all stand exactly as recorded.

**One substantive item remains open, and it is not a statistical implementation
decision:** whether and how the de Ruig coastal–riverine comparison can be used,
pending source and author clarification (D-E36). It does not block the figure and
reporting phase.

---

# Figure-design decisions — Phase 2E (2026-08-11)

Five author decisions taken after the SQ3 Figure Design Audit. They are the
**AD-1 … AD-5** items that audit isolated as genuinely requiring an author call,
recorded here as `D-E39` … `D-E43`.

**These are presentation, encoding and provenance decisions.** Not one of them
changes a computed value, a sample, a weighting, an estimand, a test or a
multiplicity rule. **Nothing in D-E14 … D-E38 is reopened**: the FIAR primary
policy weighting and its equal-tract robustness, the State as inferential unit,
2024 as the primary FIAR year, the Mann-Whitney interpretation as rank /
distributional separation, the rank-biserial computation and its direction
convention, the focused CER/CDI/DII_combined Holm family of three, the historical
six-outcome PART 2C family, the DII hierarchy, the repeated cross-sectional
premium design, premium inference as the bootstrap interval alone, and the
unresolved de Ruig status all stand exactly as recorded.

**D-E34 applies to all five.** None of AD-1 … AD-5 was selected because it makes a
result look stronger, and no p-value entered any of them. They concern
terminology, visual encoding, estimand clarity, provenance and robustness
presentation — categories in which a p-value has nothing to say. This is recorded
explicitly, in the same spirit as D-E34 itself, because the decision at D-E41
*retires a figure whose published interval excludes zero* in favour of one whose
interval does not, and a reader is entitled to see the reasoning that governs
that. The reason is the estimand (D-E19), and it is the only reason.

## D-E39 — thesis-visible group labels for the SQ3 figures (2026-08-11)

**Decision (AD-1), AUTHOR-APPROVED.** The two geographic groups are labelled, on
every thesis-visible surface of the new Phase-2 SQ3 figures:

| Group | Label |
|---|---|
| States with modelled coastal-flood exposure | **`Coastal-exposure states`** |
| States without | **`No coastal exposure`** |

These **replace** the shorter forms — `Coastal`, `Inland`, `Coastal States`,
`Inland States` — on the new figures.

**Scope.** Axis labels, legends, panel labels and figure captions. It does **not**
reach into internal filenames or legacy code identifiers: `coastal_inland` stays
in the figure stems, in the result directory `output/tables/sq3/coastal_inland/`,
in the stage module `11_SQ3_coastal_inland.py`, in the manifest and in the test
module, for repository consistency. Internal naming and thesis-visible labelling
are allowed to differ, and here they do.

**Rationale.** The classification is a **State-level membership flag** — a State
joins the coastal-exposure group if at least one of its tracts carries
`CFLD_EALT > 0` in the FEMA NRI (D-E1). It is **not** a mutually exclusive
coastal-versus-riverine hazard classification, and the route that might have
supplied one is retired (D-E32). A two-word label carries the group into the
reader's head; `Inland` carries a hazard-type claim the design does not make.

**Therefore the second group must NOT be labelled** *riverine*, *fluvial*, or
*inland flood States*, on any figure. The terminology must stay compatible with
**D-E36** and with the pending de Ruig clarification, and these labels are chosen
so that it does: neither of them asserts anything about which hazard dominates.

`inland` survives as prose shorthand in the chapter text, where D-E1 put it. Each
figure caption bridges the two once, so a reader moving between the prose and the
figures is never left to infer that they are different groupings.

## D-E40 — group colour strategy for the SQ3 figures (2026-08-11)

**Decision (AD-2), AUTHOR-APPROVED.** The new SQ3 coastal-exposure comparison
figures use one hue pair, and only one, across all of them:

| Group | Colour |
|---|---|
| `Coastal-exposure states` | **`#5D3A9B`** — violet |
| `No coastal exposure` | **`#0B7A75`** — teal |

**Rationale — the pair had to be chosen out of, not into, existing semantics.**
`13_figures.py` already assigns meaning to three palettes: `YEAR_COLORS`
(`#0072B2` blue = 2023, `#E69F00` orange = 2024), `TERCILE_COLORS` (red / amber /
green = income terciles) and `MARGIN_COLORS` (navy / brick / green = CER / CDI /
DII). The blue-orange pair the *previous* coastal/inland figure used is therefore
already spoken for, and the collision is not hypothetical: **SQ3-3 is a 2023→2024
figure**, so drawing its two geographic groups in the two year colours would put
year-coded hues on group membership in the one figure where a reader is most
likely to read them as years. Violet and teal collide with none of the three.

**Accessibility rule — colour is never the sole group identifier.** Group identity
is carried, independently and redundantly, by:

* **row position** — coastal-exposure first / top in every panel of every figure;
* **direct group labels** on the rows themselves;
* **consistent ordering** across SQ3-1, SQ3-2, SQ3-3 and the appendix figures.

The figures therefore remain readable in greyscale and under protanopia,
deuteranopia and tritanopia. Colour is redundant encoding, not the encoding — the
same standard `TERCILE_COLORS` is held to.

**No outcome-specific colours in the CER/CDI/DII figure.** `MARGIN_COLORS` is
**not** imported into it. Outcome identity there is carried by panel position and
panel title. A figure whose colour means *group* on one axis and *outcome* on
another is a figure with two colour semantics, and two is one too many.

## D-E41 — the pooled FIAR figure is RETIRED once its replacement exists (2026-08-11)

**Decision (AD-3), AUTHOR-APPROVED.** `sq3_coastal_inland_fiar_comparison` is
retired from the final thesis figure set — **conditionally and prospectively**:
the retirement takes effect only once the new primary State-level FIAR figure is
implemented and verified.

**Why.** The old figure visualises the **pooled policy-weighted** geographic FIAR
estimand, which **D-E19** classifies as descriptive. The locked primary Phase-2
comparison is a different object: **one policy-weighted tract-FIAR median per
State, with the State as the inferential unit** (D-E14).

The figure also draws an **uncertainty interval belonging to the pooled
estimand**. Two figures of near-identical construction, one carrying the pooled
interval and one the State-level interval, is a standing invitation to read the
first as evidence for the second. D-E19 already forbids the two estimands sharing
a result column; keeping both as figures would reproduce exactly that conflation
in visual form, where it is harder to catch.

**What is NOT retired.** The pooled FIAR result itself. It remains valid as a
descriptive insured-population quantity under D-E19 and stays in the result
tables, in the chapter text and in archived outputs. **Only its use as a thesis
figure ends.**

**Sequencing, and what this entry does not authorise.** Nothing is deleted by this
decision. The figure file, the `FIGURE_GROUPS` entry, the `FIGURE_SOURCES` entry
and the drawing block all stay exactly as they are until the replacement exists
and has been verified against its own artefacts. Retirement is an implementation
step taken **after** the replacement, not before — an interval in which SQ3 has
neither figure is a worse state than the one this decision is fixing.

## D-E42 — the State-level CER / CDI / DII_combined values are PERSISTED (2026-08-11)

**Decision (AD-4), AUTHOR-APPROVED.** The per-State values underlying the focused
SQ3-C comparison are persisted as a canonical output artefact, for exactly:

* **CER**
* **CDI**
* **DII_combined**

**Why this is not a new analysis.** `focused_indicator_comparison()` already
builds these values — one State observation per outcome — and already uses them to
produce every published number in `sq3_state_indicator_comparison.csv`. It then
writes only the three summary rows and discards the 153 inputs. The Figure Design
Audit established that **no per-State CER / CDI / DII artefact exists anywhere in
the repository**: `dyn_indicators_tract_national.csv` is a single national row,
and `dyn_lowinc_cdi_states_national.csv` is CDI on the low-income subset only. The
figure that shows the State distributions behind the three published differences
therefore has no source to read.

**This decision persists what is already computed. It authorises NONE of:**

* a new statistical model;
* a new sample;
* a new outcome;
* a new hypothesis test;
* a new bootstrap;
* a new weighting rule;
* recomputation inside the figure script.

**Required conceptual structure.** One row per **State × outcome**, carrying at
minimum a State identifier, the geographic group, the outcome name and the State
value. Expected logical size **51 × 3 = 153** rows when all States are present for
all three outcomes. The exact output filename and column spelling are chosen at
implementation time according to repository convention.

**Critical requirement.** `src/13_figures.py` **must consume the persisted analysis
artefact**. It must **not** reconstruct State-level CER / CDI / DII values
independently from `dyn_panel_tract.parquet` or any other tract-level source. A
figure that re-derives an inferential quantity is a second implementation of that
quantity, and two implementations are one drift away from disagreeing — which is
the failure the artefact-plus-assert convention in that file exists to prevent.

**Verification requirement.** When this is implemented, every previously reported
quantity must be **numerically unchanged**: the coastal and inland State medians
and means, the direct median differences, the bootstrap confidence intervals, the
Mann-Whitney U statistics, the rank-biserial values and the Holm-adjusted
p-values. Persisting the State values is an **output and provenance improvement
only**. If any published number moves, the change was not the one this decision
authorised, and it must be diagnosed rather than adopted.

## D-E43 — the FIAR robustness appendix figure has TWO panels (2026-08-11)

**Decision (AD-5), AUTHOR-APPROVED.** The FIAR robustness appendix figure carries
two panels, each a State-by-State comparison against a 45-degree identity line.

**Panel A — robustness to within-State weighting, 2024.** Plot, one point per
State:

```
FIAR_pw50[s, 2024]     against     FIAR_ew50[s, 2024]

  pw50   policy-weighted median of tract FIAR within State (D-E14, primary)
  ew50   equal-tract median of tract FIAR within State     (D-E17, robustness)
```

**Purpose:** show whether the State-level FIAR values materially depend on the
within-State weighting rule.

**Panel B — stability across years.** Plot, one point per State:

```
FIAR_pw50[s, 2023]     against     FIAR_pw50[s, 2024]
```

**Purpose:** show whether the geographic State pattern is broadly stable across
2023 and 2024.

**Interpretation, fixed here so the figure cannot drift into a promotion.** This
is a **robustness and stability visual**. It must **NOT** visually promote:

* the **equal-tract estimator** to co-primary status — it is robustness because it
  targets the typical *tract* rather than the typical *insured-policy location*
  (D-E16, D-E17), and for no other reason;
* **2023** to a second confirmatory analysis — D-E18 fixes the confirmatory family
  at one FIAR test, and a stability comparison is not a second one.

**The primary remains the 2024 policy-weighted State FIAR.** The identity line is
the whole argument of both panels: points on the line mean the choice did not move
the States, which is a statement about robustness, not a ranking of specifications.

---

## Phase-2E main-text figure architecture (2026-08-11)

Recorded as **design architecture**, not as a new statistical decision. Nothing
below fixes an estimand, a unit or a statistic — each of those is already fixed by
D-E14 … D-E38, and each figure displays what those entries specify.

| Figure | Content |
|---|---|
| **SQ3-1** — State-level FIAR by coastal-flood exposure | State distributions; group medians; a **separate** direct median-difference panel with its bootstrap CI |
| **SQ3-2** — CER / CDI / DII_combined | State distributions; group medians; the direct Coastal-minus-No-Coastal median difference with its bootstrap CI, **per outcome** |
| **SQ3-3** — State median premium growth | State distributions; group medians; the direct median-growth difference with its bootstrap CI. **No Mann-Whitney U. No rank-biserial** (D-E37) |

Three properties of this architecture are load-bearing and are recorded as such.

**1. The distribution and the difference are separate panels in all three.** They
are different objects — a location contrast is not a rank test (D-E20), and an
interval is not a p-value — and separating them by panel, axis and unit (levels in
`%`, differences in percentage points) is what stops a reader fusing them. It is
also what makes the FIAR result legible: substantial group overlap in the
distribution panel and an interval that includes zero in the difference panel are
the *same* fact seen twice, not a contradiction, and the figure must let a reader
see that rather than assert it in a caption.

**2. SQ3-3 carries no rank test, and that absence is deliberate.** D-E37 settled
it: the SQ3-D estimand is a magnitude, the interval estimates it, and a
Mann-Whitney test would answer a question nobody set out to ask while adding a
fourth confirmatory test outside the Holm family of three. The figure must not
reintroduce by decoration what the decision removed by design.

**3. Group medians carry no confidence intervals, in any panel of any of the
three.** No SQ3 artefact publishes a per-group median interval — only the
*difference* interval — and `dyn_coastal_inland_national.csv`'s `agg_ci_lo` /
`agg_ci_hi` belong to the **pooled ratio-of-sums** aggregate, a different estimand
that must never be drawn onto a State median. The uncertainty the analysis
computed is drawn where the analysis computed it, and nowhere else.

---

## Specification status after D-E43

The SQ3 **statistical** specification closed at D-E38 and is unchanged. The
**figure-design** specification now closes with it. What remains before figures
can be drawn is one implementation step, already authorised: the State-level
CER / CDI / DII_combined artefact of **D-E42**.

**One substantive item remains open, and it is not a figure decision and not a
statistical implementation decision:** whether and how the de Ruig
coastal–riverine comparison can be used, pending source and author clarification
(**D-E36**). It does not block the figure phase. D-E39's labelling is chosen so
that it cannot be pre-empted either way: no SQ3 figure asserts a hazard-type
classification, so whatever that clarification settles, no figure will have to be
redrawn to accommodate it.
