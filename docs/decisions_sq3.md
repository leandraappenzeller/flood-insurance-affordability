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
