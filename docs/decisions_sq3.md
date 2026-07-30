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
