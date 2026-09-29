# SQ2 parked items — append-only

**This file is the brief-5 list.** It is the register of work that has been
identified, deliberately deferred, and must not be lost between sessions.

## Protocol

- **Append only.** A row is never edited or deleted once written. An item that is
  done, superseded or abandoned gets a **new row** recording that, referencing the
  original by its date and opening words. The original row stays where it is.
- **Four fields, always:** date | item | origin | target brief.
- **`date`** is the date the item was parked, not the date it was discovered.
- **`origin`** says where the item came from, so a future reader can recover the
  evidence. Where the session that raised an item was not recorded, `origin` says
  so rather than guessing.
- **`target brief`** is where the item is expected to be picked up. It is a
  routing label, not a commitment.
- Parking an item is not a decision about it. Nothing here has been accepted,
  scheduled or costed.

---

## Items

| date | item | origin | target brief |
|---|---|---|---|
| 2026-08-21 | Stage-00 provenance mandatory for every raw extract: pull timestamp UTC, publisher `lastDataSetRefresh`, sha256, endpoint, filter. | snapshot-2025 feasibility (`879e393`) — the local NFIP extract has no recorded pull date anywhere, which made the reporting-lag check unanswerable | stage-00 re-pull brief |
| 2026-08-21 | v2 re-pull of all years 2021-01-01..2026-06-01 into a new raw file before the 2026-10-15 deprecation; raw file archived on ETH storage with sha256; pipeline switch + one declared re-freeze after briefs 3 and 2. | snapshot-2025 feasibility (`879e393`) — OpenFEMA v2 `depDate` is 2026-10-15 and v2 still holds 2025 in full | stage-00 re-pull brief |
| 2026-08-21 | Manifest baseline: decide uniformly whether `*_manifest.json` files belong in the regression baseline (`threshold_h3_manifest.json` out, `sq2_robustness_manifest.json` in). | 2026-08-20/21 sessions | brief 5 |
| 2026-08-21 | `sq2_dii_diagnostic_manifest.json` is not a `core_io.stage_manifest` — no `executed_utc`, no git block, no output hashes. | 2026-08-20/21 sessions | brief 5 |
| 2026-08-21 | DII diagnostic D1–D8: fit-dependent items move to the thesis-primary cell, fit-free items stay cell-independent; classification pending from agent. | 2026-08-20/21 sessions | brief 5 |
| 2026-08-21 | Re-freeze of the SQ1 regression baseline and the SQ2 smoke guards as ONE dated declaration. Cause: `818fafb` / `f7ccad7` (2026-08-09, exact-partition vintage rescue); CER 26,309→25,505, CDI/DII 23,690→23,462; the +555 component after S3 is unexplained. Check whether `decisions_sq1.md` carries a 2026-08-09 entry with expected tract counts. | `818fafb` / `f7ccad7`, both 2026-08-09 | brief 5 |
| 2026-08-21 | LEDGER double-assignment pattern: check `test_sq1_regression.py` for the same silent override found in `test_sq2_regression.py`. | the `test_sq2_regression.py` finding | brief 5 |
| 2026-08-21 | Grep for DuckDB results written to disk without a deterministic sort (same defect class as the cap/DII parquets) across stages 07, 08 and 09. | the cap/DII parquet defect | brief 5 |
| 2026-08-21 | 10b for the poverty candidate: decide after the 12-row table; currently FIAR only. | 2026-08-20/21 sessions | brief 5 |
| 2026-08-21 | `output/tables/sq4/` folder name is stale — no SQ4 exists. | 2026-08-20/21 sessions | repository cleanup |
| 2026-08-21 | 41 pre-existing suite failures; inventory exists in the 10d Phase-0 report. 33 are `test_sq1_regression` ledger, 5 `test_sq1_appendix` (author's uncommitted edit), 2 `ct_geography`, 1 figure registry. | the 10d Phase-0 report | brief 5 / SQ1 re-freeze |
| 2026-08-21 | Durchlese-Refactoring after briefs 3 and 2: "why" stays in code with a decisions reference, "when/who" moves to `decisions_*.md`, dead definitions removed with tests, AST proof per commit, comment/code ratio reported per file. | 2026-08-20/21 sessions | roadmap 3 |
| 2026-08-21 | HLS sensitivities, optional, full reruns of one cell each: scale pairing b (`xi_hat` per candidate) and Rademacher multipliers. | 2026-08-20/21 sessions | after brief 3, only if runtime allows |
| 2026-08-21 | Third transition 2024→2025 with q = FIAR 2024, conditional on the re-pull; same specification as 2023→2024, fixed before estimates. | 2026-08-20/21 sessions | brief 4 |
| 2026-08-21 | Brief-4 additions from Card, Mas & Rothstein (2008): fixed base-year cohort over two horizons (22→23 and 22→24 on q_22); share of tracts crossing the accepted set between FIAR 2022 and 2023; numerator/denominator decomposition of ΔFIAR (premium vs ACS income, noting the 5-year overlap); set overlap 2022 vs 2023 per outcome. | Card, Mas & Rothstein (2008) | brief 4 |
| 2026-08-21 | Figure: set-tercile CDFs of ΔCER / ΔCDI / ΔDII (below set / in set / above set), censoring declared in the note. | 2026-08-20/21 sessions | brief 3E |
| 2026-08-21 | Figure: controlled regime-fit lines at control means; inputs in `threshold_h3_control_means.csv`. | 2026-08-20/21 sessions | figures brief |
| 2026-08-21 | Regime coefficient table for the thesis primaries exists (10d); cite only after the HLS sets are in. | 10d | results chapter |
| 2026-08-21 | scripts/snapshot_2025_feasibility_build.py hard-codes its anchor commit and formerly its script field as literals (same class as the CPI constant in 13_figures.py:1361); replace the anchor by anchor_commit read from the first-run manifest, or drop the field. Not touched today beyond tracking the file and correcting the script path. | snapshot-2025 manifest fix (`6af4cab` follow-up) | brief 5 |
| 2026-08-22 | Reference file uses working-paper pagination and equation numbering throughout; conversion to the JoE 210(2) edition (pages and eq. 1-16) to be done by the author with the published PDF; eq. 17-18 already verified. | HLS Part D doc amendment, 2026-08-22 | author, with the published PDF |
| 2026-08-23 | E7/E8/E9 CSVs carry values transcribed from the 2026-08-22 console log (declared in manifests); before any thesis citation the author re-materialises them via `--run all` in her own environment (Euler if needed) and replaces the CSVs; `sq2_hls_mc_coverage.csv` is run-written and exempt. | HLS Part D commit, 2026-08-23 | author, before submission |
| 2026-08-23 | Stages 10 and 10b cannot run back-to-back under the clean-tree guard because 10's manifest rewrite dirties the tree; refactoring item (declared manifest-rewrite exception in the guard or split manifest), not to be solved ad hoc. | Part C run, 2026-08-23 | refactoring brief |
| 2026-08-23 | Stage-manifest `outputs` is a positional list, so insertions churn diffs; whether to sort or append-only is a refactoring decision (with its own regression check), not an ad hoc edit. | Part C manifest amendment, 2026-08-23 | refactoring brief |
| 2026-08-23 | `threshold_h3_hls_set_b999.csv`'s header comment names `threshold_h3_hls_set.csv` (10b reuses `HLS_SET_HEADER_COMMENT` verbatim); definitions correct, filename cosmetic. Fix = parametrise the header constant with the filename, at the next 10b-touching change (ledger entry required, since the manifest artefact changes); not as a standalone edit. | Part E, 2026-08-23 | next 10b-touching change |
| 2026-08-24 | Per-cell panel parquets do not carry the design: the censoring controls are computed in flight by `assemble_outcomes` and never persisted per tract, so any consumer that needs a controlled design must rebuild the panel through 10's builders (10d and 10e both do). Whether the panels should include their design columns is a REFACTORING decision with artefact and ledger consequences (the twelve parquets are declared outputs of `threshold_h3_manifest.json`), not an ad hoc edit. | Brief 2 Phase 0, 2026-08-24 | refactoring brief |
| 2026-08-24 | `output/tables/validation/hansen_replication.csv` is STALE relative to `src`: it carries `p_robust_iid` / `p_homosk (secondary)` rows from the homoskedastic branch removed at D4, so the committed table does not correspond to the current script. Renewal, or supersession by the new `output/tables/diagnostics/hansen_validation/hansen_validation.csv`, is a refactoring decision with a ledger check. Untouched today. | Hansen validation brief Phase 0, 2026-08-24 | refactoring brief |
| 2026-08-24 | `hansen_validation.csv` presentation, TO BE APPLIED AT THE NEXT TOUCH OF THAT FILE (no standalone commit): (a) extend the header with a one-line verdict taxonomy — pass / divergence (declared) / outside band / blocked — so the category boundary is stated in the artefact and not only in the brief thread; (b) write the `tolerance` field EMPTY on the five blocked rows instead of the literal `n/a`, which pandas coerces to NaN on read. Both are presentation only: no number, tolerance, verdict or row count changes, so the change rides along with whatever next regenerates the file. | Hansen validation brief, author 2026-08-24 | next touch of hansen_validation.csv |
| 2026-08-24 | GFIP / deductible-code-H check on CER: OPEN SUBSTANCE, NO CODE SITE. The only mention in the tree is `src/10c_SQ2_status_report.py` OPEN_ITEMS, under CER ("GFIP (deductible code H) check pending"); `grep -rn GFIP src/` returns that one hit and nothing in `10_SQ2_threshold.py`, so any note describing a "GFIP one-liner in 10" points at nothing. Whether to implement the check or record it as a limitation is a future decision. | Roadmap 3 tranche B3, 2026-08-24 | future decision |

---

## Seed verification, 2026-08-21

The seed rows were checked for dead references only — not for substance, which
stays parked. All named commits and paths resolve at commit `879e393`:

- `818fafb` "Fix CT harmonization and restrict vintage rescue to exact partitions"
  and `f7ccad7` "Finalize exact-partition vintage reconstruction", both 2026-08-09.
- `output/tables/sq4/`, `docs/decisions_sq1.md`, `tests/test_sq1_regression.py`,
  `tests/test_sq2_regression.py`, `output/tables/sq2/threshold_h3_control_means.csv`,
  `output/tables/diagnostics/sq2_dii/sq2_dii_diagnostic_manifest.json` — all present.

One correction to a seed reference: **`threshold_h3_manifest.json` is at
`output/tables/sq2/`**, not `data/processed/` (copies also exist under
`data/processed/smoke/`). The manifest-baseline item's premise otherwise holds and
is slightly wider than stated — `tests/baseline/` contains
`sq2_robustness_manifest.json` and `sq2_indicators_manifest.json` plus five SQ1
manifests, and no `threshold_h3_manifest.json`.

---

## Closures, 2026-08-25

Per the protocol above, a done item gets a **new row** referencing the original by
its date and opening words; the original rows (lines 27 and 28) stay exactly as
written and are not edited.

| date | item | origin | target brief |
|---|---|---|---|
| 2026-08-25 | CLOSED — 2026-08-21 "Stage-00 provenance mandatory for every raw extract" is closed by D-G, 2026-08-25, executed in the stage-00 re-pull brief. All five fields (pull timestamp UTC, publisher `lastDataSetRefresh`, sha256, endpoint, filter) are now recorded by `scripts/nfip_v2_provenance_pull.py` into `data/provenance.json` and a per-file `.provenance.json` sidecar; the other raw inputs are dated in `docs/raw_inputs_provenance.md`. | `docs/decisions_sq2.md`, D-G item 1 | closed |
| 2026-08-25 | CLOSED — 2026-08-21 "v2 re-pull of all years 2021-01-01..2026-06-01 into a new raw file before the 2026-10-15 deprecation" is closed by D-G, 2026-08-25, executed in the stage-00 re-pull brief. The re-pull takes the FULL v2 dataset rather than a 2021+ window, so no year is truncated; the declared re-freeze of all frozen SQ1/SQ2/SQ3 artefacts follows in one full run per D-G item 2. | `docs/decisions_sq2.md`, D-G items 1-2 | closed |

---

## Parked, 2026-08-25 (universes gate)

| date | item | origin | target brief |
|---|---|---|---|
| 2026-08-25 | `buildingDescriptionCode = 0` is accepted by filter 23 (`src/03_nfip_filters_applied.py:334-335`, `IN (1, 20, 0) OR IS NULL`) but is **not a legal value** in the OpenFEMA v2 dictionary, whose list runs `01 … 20`. Pre-existing; affects `owner_sfh`, so it was left unchanged for invariance and the same convention was carried into the universe predicates. To be measured and decided before the results chapter. | Task 5 gate of the passes-and-universes brief; dictionary read from `DataSetFields`, v2 | results-chapter preparation |


---

## Closures, 2026-09-29 (CL-4.1)

Per the protocol above: new rows, the original rows untouched.

| date | item | origin | target brief |
|---|---|---|---|
| 2026-09-29 | ABANDONED — 2026-08-21 "Brief-4 additions from Card, Mas & Rothstein (2008)": every part rests on 2022 (the 22→23 and 22→24 cohorts, FIAR 2022, set overlap 2022 vs 2023), and the 2022 pair was dropped by author decision. | CL-4.1 entry, docs/decisions_sq1.md | none |
| 2026-09-29 | PARTLY SUPERSEDED — 2026-08-25 "`buildingDescriptionCode = 0` is accepted by filter 23": the universe predicates it was carried into no longer exist (mobile_home and rental_sfh removed); the owner_sfh half stays open as written. | CL-4.1 entry, docs/decisions_sq1.md | as before |
| 2026-09-29 | CLOSED — 2026-08-21 "Re-freeze of the SQ1 regression baseline and the SQ2 smoke guards as ONE dated declaration": done by the re-freeze accepted 2026-09-15. | docs/decisions_sq2.md, "Re-freeze accepted (2026-09-15)" | none |
| 2026-09-29 | CLOSED — 2026-08-21 "LEDGER double-assignment pattern": checked, no silent override. | docs/decisions_sq1.md, CL-2 B1 (2026-09-17), "Closed on evidence" | none |
| 2026-09-29 | CLOSED — 2026-08-21 "`output/tables/sq4/` folder name is stale": the folder was retired by CL-1.5 Decision 1. | docs/decisions_sq2.md, CL-1.5 (2026-09-17) | none |
| 2026-09-29 | SUPERSEDED — 2026-08-21 "41 pre-existing suite failures": the inventory predates the re-freeze of 2026-09-15 (0 failed); today's failures are the data-bound set in README section 4. | docs/decisions_sq2.md, "Re-freeze accepted (2026-09-15)" | none |
| 2026-09-29 | CLOSED — 2026-08-21 "Regime coefficient table for the thesis primaries exists (10d); cite only after the HLS sets are in": the HLS sets are in. | docs/decisions_sq2.md, "HLS Part D closed, 2026-08-22" | none |
| 2026-09-29 | Not yet on the glossary (src/labels.py): 10_SQ2_threshold H3_OUTCOME_LABEL and pattern_label, 09/09d benchmark_label, 09b/09d robustness_label, 09c outcome texts, and the '#' header comments of 10, 10b, 10e and sq2_slopes. Relabelling needs an SQ1/SQ2 baseline re-capture. | CL-4.3 entry, docs/decisions_sq1.md | the next SQ1/SQ2 re-capture |
