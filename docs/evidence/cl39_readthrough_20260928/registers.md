# CL-3.9 README "Known open items": what the registers verify

Read-only, worktree C:\wt_cl1 at HEAD a4a38c8 (2026-09-28). All line numbers are HEAD lines.
Tags: VERIFIED = read on disk / in git at HEAD; INFERRED = my reading, no single line says it.

## 0. Structural finding up front

- The SQ3 entry that defines F-20..F-24 is NOT in docs/decisions_sq3.md. It is in
  **docs/decisions_sq1.md:3011** ("## SQ3 - rebuilt on standard models (2026-09-28)"). VERIFIED.
- docs/decisions_sq3.md is the RETIRED coastal/inland SQ3 record (banner :3-12); its last entry is 2026-08-11.
- docs/decisions_sq4.md is the record of the Equity analysis, i.e. today's SQ3 (migration note :2122-2150).
- Since mid-September, all new entries (CL-2, SQ1-F, C24, SQ3 rebuild, CL-3.5, CL-3.6) go into decisions_sq1.md,
  whatever their subject. No register entry exists for CL-3.7 (5d6a49b), CL-3.8 (efbf05c), 2e4b843 or a4a38c8:
  `grep "CL-3.7\|CL-3.8"` over docs/ and README.md returns 0 hits. VERIFIED.

## 1. Candidates

### 1. C20 - CER treatment of retired 2010 tract codes: decided, not applied. STATUS: decided-not-applied (OPEN)
- Definition: docs/decisions_sq1.md:1814-1818 (SQ1-F finding list, 2026-09-22): of 11 zero-count tracts, 9 carry
  retired 2010 codes, 2 are 2020-universe tracts; "OPEN, its own batch under 4.5; the CER embargo stands until it".
- Decision + embargo: docs/decisions_sq1.md:1625-1636 (4.5, 2026-09-22 [author]): "no CER number from 09c or from
  SQ2 enters the thesis until C20's treatment is applied"; treatment = each retired 2010 code merged with its
  2020 successors, exclusion of retired codes as sensitivity.
- Still open at SQ1-F close: docs/decisions_sq1.md:2091 ("C20, its own batch under 4.5; the CER embargo until then").
- LATEST status: docs/decisions_sq1.md:2712-2760 ("### 3. C20: dated, mislabelled, and costed too low", entry of 2026-09-25):
  - decision date 2026-09-22, recorded outside the repo (:2716-2720);
  - treatment = merge retired code + 2020 successors into one unit, one FIAR, for CER, CDI and DII in 09c AND SQ2;
    author's label "T2" collides with the survey's "T1" - "reads the description, not the label" (:2722-2729);
  - batch is 07, 09, 09c and SQ2, not a 09c batch (:2731-2739);
  - **embargo wording is undecided**: author's note "until the treatment is DECIDED" (true since 2026-09-22) vs
    SQ1-F 4.5 "until ... APPLIED" (not true): "Which governs is undecided and is recorded here as open" (:2750-2753);
  - CER computed at four sites (09c:899, 10_SQ2_threshold.py:1873, sq3_changes_core.py:44 [now deleted],
    10_SQ2_indicators.py:1199); the embargo names two (:2755-2757).
  No later entry mentions C20 (grep, VERIFIED). Code has no C20 treatment (git grep "C20" in src/tests: 0 hits).
- "CER figures carry a caveat": **NOT FOUND**. Searched `caveat` (case-insens.) in all four registers,
  sq2_parked_items.md, README.md, src/*.py, and `provisional|pending|embargo|treatment` in src/13_figures.py.
  No register line says CER figures carry a C20 caveat, and 13_figures.py carries none. What the register does
  support is the EMBARGO (no CER number into the thesis), with its governing wording undecided.
- Related (not C20): F-20, docs/decisions_sq1.md:3048-3050: H5a (CER) "not assessable" in the rebuilt SQ3.

### 2. C22 - Connecticut not harmonised in the coverage-pie join. STATUS: OPEN
- Definition: docs/decisions_sq1.md:1825-1828 (2026-09-22): 13_figures left-joins raw NFIP counts to ACS keys
  without core_geo; "OPEN, 13's, CL-3.5".
- Sent to CL-3.5: docs/decisions_sq1.md:2121.
- LATEST: docs/decisions_sq1.md:3088-3089 (CL-3.5, 2026-09-28): "Still open: C22 (Connecticut rename in the two
  coverage pies) is its own content batch".
- Code confirms at HEAD: src/13_figures.py:1552-1554 (draw_coverage_by_income_tercile docstring: NFIP key is
  legacy-coded for CT, ACS key planning-region-coded, "the join below does not harmonise them (register C22...)").
- Wording correction: the issue is NOT "Connecticut appearing in two pies"; it is that in the two coverage pies
  CT's NFIP counts do not join to CT's ACS tracts (legacy vs planning-region codes), so CT tracts land in
  "No policies". (The last clause is INFERRED from the left join + fillna(0) at 13_figures.py:1577-1578.)
- Tension: CL-3.5 says "geography joins through core_geo" (:3075) while C22 stays open (:3088) - join_tracts
  pads/cuts but does not rename CT.

### 3. F-22, F-23, F-24 (docs/decisions_sq1.md, NOT decisions_sq3.md)
All three defined at docs/decisions_sq1.md:3054-3059 in "## SQ3 - rebuilt on standard models (2026-09-28)".
No later entry mentions any of them (grep F-2[234]: only these lines). VERIFIED.
- **F-22** (:3054-3055) OPEN: H6b fitted values reach 455,000 USD; whether the analysis set holds only 1-4-family
  policies (cap 350,000) is not measured.
- **F-23** (:3056-3057) OPEN: 11_SQ3_equity.py writes under BASE_DIR, not RUN_ROOT - not pass-safe; same class as
  X-025; "fix before any FIA_PAIR run". Code confirms: src/11_SQ3_equity.py:91 (BASE_DIR), :610, :728; no
  run_root/require_primary_run in the file; 11_SQ3_equity not in core_io.PRIMARY_ONLY_STAGES (src/core_io.py:385-395).
- **F-24** (:3058-3059): "Five files under scripts/ still import the deleted sq3_* cores (extension scope). They
  do not run; census before the extension."
  - Register support for "closed by CL-3.7": **NONE** - no entry records CL-3.7 or F-24's closure.
  - Tree support: YES. At 3cd1536 (the SQ3 entry's anchor) exactly five scripts import sq3_*:
    scripts/equity_2022_audit/a40_equity_adapter.py, a44_levels_and_sensitivity.py, a49_race_extension.py,
    scripts/equity_baseline_vintage_patch.py, scripts/equity_baseline_vintage_sample_drift.py. All five are
    deleted in 5d6a49b (CL-3.7, message: "32 scripts (9 one-offs plus scripts/equity_2022_audit/)").
    At HEAD `git grep -E "(from|import) +sq3_"` over scripts/ src/ tests/ = 0 hits. VERIFIED.
  - So F-24 is RESOLVED IN THE TREE, UNRECORDED IN THE REGISTER.
  - Residual of the same class (not F-24's wording, a finding): scripts/nfip_sfh_denominator_audit.py:44 loads
    11_SQ3_equity.py via core_io.load_sibling and :268 calls `_EQ.load_sample(include_zeros=True)`; the rebuilt
    11_SQ3_equity.py defines no load_sample (its defs: :144-609). That script would fail at :268. Inert comment:
    scripts/raw_inputs_provenance_fetch.py:119 names src/sq3_equity_core.py:133.
- Same section, also relevant: F-19 (:3065-3066, "OPEN: fourteen scripts in scripts/equity_2022_audit/ hold an
  absolute Temp path") - its subject was deleted in 5d6a49b too; also unrecorded. F-18 CLOSED (:3063-3064).
  F-20, F-21 (:3048-3053) are findings on results, not open fixes.

### 4. H4e - community premium relief: NOT ESTIMATED. STATUS: open (deferred to the extension)
- Register: docs/decisions_sq1.md:3028-3029: "H4e (community premium relief) is not estimated here; it needs 07's
  in-force predicate and waits for the extension work."
- Header of src/11_SQ3_equity.py: :23 ("H4e community premium relief NOT ESTIMATED HERE"), :48-52 (CRS class is a
  policy-level field; tract aggregation needs 07's in-force predicate; a second copy would violate D-CU; "belongs
  in 07 or in a stage that loads 07"). Also written to the manifest: :704.
- No other register mentions H4e (grep). Note: the H4-H7 labels are the rebuilt SQ3's; decisions_sq4.md /
  preregistration_sq4.md use the older H6-H9 labels.

### 5. X-025 - 09/09b root mixing; standing rule "never run with FIA_PAIR / FIA_UNIVERSE set". STATUS: OPEN (parked)
- Definition: docs/decisions_sq1.md:643-700 (2026-09-17); standing rule (i) at :690-691; fix "MANDATORY before any
  universe run" (:679-680); parked to a batch "immediately before any pass / universe work (mobile homes, the
  2022-2025 integration)" (:686-688).
- Updates: :1012-1013 (point iii removed with run_sq1.py); :1227-1232 (CL-2: two sites; rule stands);
  :2119-2120 (SQ1-F: "X-025, parked, unchanged"); :2459-2460 (C30 rule 1 cites it).
- LATEST mention: :3057 (F-23 "Same class as X-025"). LATEST status statement: :2119-2120.
- Code: still pointed at from src/09_SQ1_national.py:2845 and src/09b_SQ1_robustness.py:3022; 09/09b are not in
  PRIMARY_ONLY_STAGES (src/core_io.py:385-395), so nothing enforces the rule. VERIFIED.

### 6. 2022 / 2025 extension: not started. STATUS: decided in scope, NOT STARTED (INFERRED - no line says "not started")
- Scope decisions: docs/decisions_sq4.md:2152-2176 (2026-08-25: 2022 targeted extension; item 4 "2025 in SQ3:
  OPEN ... Decision after the re-pull, before any 2025 estimate is read") and D-J :2178-2201 (time-pass scope).
  NB both are written against the DELETED SQ3 tree (sq3_equity_core, 11b-11e) and the old H6a/H6b labels.
- Parked: docs/sq2_parked_items.md:40 (third transition 2024->2025 with q = FIAR 2024, target "brief 4");
  decisions_sq4.md:2227-2231 (X-005: implement before any [2024, 2025] run).
- Latest references, all future tense: docs/decisions_sq1.md:3029 ("waits for the extension work"), :3059
  ("census before the extension"), :3066 ("Extension scope"); decisions_sq2.md:1891 ("PARKED to the extension
  tranche", 2026-09-16); decisions_sq1.md:798-801 / :1235 (R-8 and X-025 on the "pre-extension" list).
- Tree: no pairs/ or universes/ tracked (git ls-files: 0); only output/tables/archive/equity_2022_extension_audit/
  (the 2022 audit, not an extension run). Its producer scripts/equity_2022_audit/ was deleted in 5d6a49b.

## 2. Registers: rules, coverage, state

### Append-only rule, as stated
- decisions_sq1.md: NO file-level statement. Its header (:14-16) says only that it is "not the pre-registration".
  Entry-level: :2554 "The entry is append-only and stands as written."; :3009 "A citation in a register is a
  record of where a file was, not a pointer to be corrected."; :3118 "Register citations of old paths are
  records and were not edited."
- decisions_sq2.md:15-19: "The body below is the relocated text, reproduced verbatim. It has not been rewritten,
  summarised or brought up to date, ... the entry is the record of what was true when it was written, and
  `git log` is the record of what happened after. Corrections belong in a new dated entry, never in an edit to
  the text below." (:13 says preregistration_sq2.md "is append-only".)
- decisions_sq3.md:11-12: "Nothing below is rewritten. Every entry keeps its original date, label and wording."
- decisions_sq4.md:15-16: "This file is append-only — corrections belong in a new dated entry, never in an edit
  to an entry above."
- sq2_parked_items.md:8-10: "**Append only.** A row is never edited or deleted once written. An item that is done,
  superseded or abandoned gets a **new row** recording that, referencing the original by its date and opening
  words. The original row stays where it is."
- preregistration_sq1/_sq2/_sq4.md (each at :12-14 / :13-15 / :14-16): "This document is append-only: sections are
  never edited after the date they carry. ... Where a later section supersedes an earlier one, the later one wins."

### What each register covers
- decisions_sq1.md (:1-4): SQ1 decision record, D1-D9 "as implemented" from 2026-07-27; since CL-2 also the
  catch-all for cross-cutting cleanup entries (SQ1-F, C24, SQ3 rebuild, CL-3.5, CL-3.6).
- decisions_sq2.md (:1-9): SQ2 (threshold / indicators) decision record, created 2026-07-29 by verbatim relocation
  from decisions_sq1.md at 9b1578d; also carries CL-1 / CL-1.5 entries.
- decisions_sq3.md (:1-17): RETIRED 2026-08-14 - the former coastal/inland SQ3; the FL/AZ/IL comparison survives
  as case studies (src/14_casestudies.py).
- decisions_sq4.md (:1-5, :2122-2150): the Equity analysis decided while numbered SQ4; renumbered SQ4 -> SQ3 on
  2026-08-14 "structural only", filename kept because the decisions were taken under that label.
- SQ4's status per decisions_sq4.md: :2124-2126 "The analysis recorded in this file is the thesis's **SQ3** as of
  2026-08-14. It was numbered **SQ4** throughout the decisions above"; D-SQ4-FREEZE :1990-1994 "closes the SQ4
  equity analysis". Stale header lines: :10 "Outstanding: the SQ4 specification entry ... is not yet written" and
  :14-15 "docs/preregistration_sq4.md ... does not exist yet" (it does exist; superseded by D-SPEC :36 and the
  file itself). The migration note also names src/11b/11c, docs/sq3_results_manifest.md, scripts/sq4_*.py which
  are all gone at HEAD. The Equity models it records were replaced by the 2026-09-28 rebuild (decisions_sq1.md:3016-3022).
- sq2_parked_items.md (:1-5): "the brief-5 list" - deferred SQ2 work; last section "Parked, 2026-08-25
  (universes gate)" :91.

### Preregistrations
- docs/preregistration_sq1.md:1-8: SQ1 counting-unit correction, written 2026-07-27 before 07/09 were re-run
  under the new counting unit.
- docs/preregistration_sq2.md:1-9: SQ2 threshold analysis, written 2026-07-29 before the first valid SQ2 threshold
  estimate; explicitly not written blind (smoke results seen).
- docs/preregistration_sq4.md:1-9: "SQ4 equity" (H6-H9), written 2026-07-30 before any H6-H9 estimation code;
  texts reproduce decisions_sq4.md D-SPEC verbatim. This is today's SQ3's pre-registration under the old label.

### docs/evidence/
Contents (VERIFIED, find): d3c_b5_remeasure_20260916.txt; h7_measurement/ (audit/01-11 CSV/MD, 5 PNGs,
h7_measurement_audit.md, measurement/input_b25118_2024_metadata.json); sq1f_census_reports_20260921/ (13 census files).
Descriptions:
- docs/decisions_sq1.md:3002-3004 (method rule, 2026-09-25): "Evidence that a tracked file cites belongs in the
  repository, not in a scratch folder. docs/evidence/ is that place, with a -text rule, because an evidence
  file's bytes are the record."
- docs/decisions_sq1.md:2985-2990: d3c_b5_remeasure_20260916.txt tracked, 76,669 bytes, sha256 96ea33cc...
- docs/decisions_sq1.md:3110-3111 (CL-3.6): output/tables/** is -text "like docs/evidence".
- .gitattributes:12: `docs/evidence/**  -text`.
- tests/: no test names docs/evidence (git grep 0). tests/test_pass_invariance.py:105 still cites the old
  C:\cl1_runs path (deliberately, per :3007-3009).
- sq1f_census_reports_20260921 was moved from archive/2026-09-21_sq1f_census_reports/ in a4a38c8 (commit
  message only); the register still cites the archive/ path (:1316, :1434, :1722) - records, not edited.
- h7_measurement/ was added in 50ee904 ("docs(output): register entry for CL-3.6") but the CL-3.6 entry
  (:3093-3118) does not mention it; NO description anywhere in docs/ or tests/.

### docs/sq2_hls_grid_bootstrap_algorithm.md governs the SQ2 method?
- No register states it. decisions_sq2.md mentions HLS decisions (:1106-1112, 2026-08-21/22) but never the file name.
- The statements are in code: src/sq2_hls.py:7-11 ("EVERY EQUATION HERE IS CITED BY ITS SECTION IN
  docs/sq2_hls_grid_bootstrap_algorithm.md, which is the author's transcription ... nothing marked READING or
  DEVIATION in that file is re-opened here"); src/10_SQ2_threshold.py:13-16 (primary uncertainty = HLS grid-bootstrap
  set, "(2026-08-22, docs/sq2_hls_grid_bootstrap_algorithm.md)"); src/sq2_hls_mc.py:13, :152; src/sq2_hls_diagnostics.py:9.
- The file's own status line: docs/sq2_hls_grid_bootstrap_algorithm.md:5 (transcribed 2026-08-21, deviations are
  author decisions). Parked pagination item: docs/sq2_parked_items.md:44.

### Commit-message convention
- No register and not README.md states a message FORMAT (git history uses `type(scope): subject`, e.g. HEAD
  a4a38c8, but nothing documents it; the only in-register instances are quoted commits, decisions_sq1.md:2644-2648).
- Rules about commit messages that ARE stated: decisions_sq1.md:1019-1021 ("Move history belongs in the commit
  message, because a comment describing a move turns misleading at the first later edit"); :1536-1537 (grammar:
  "report first, commit on verdict, one commit per batch, never push, no per-batch register lines");
  :1544-1553 (W-C compressed artefact pattern: code commits, author's artefact commit, ledger proven not committed).

### Latest entry heading per register
- decisions_sq1.md:3093 "## CL-3.6 - one layout for output/tables (2026-09-28)"
- decisions_sq2.md:1911 "## CL-1.5 — SQ4-residue triage: four author decisions (2026-09-17)"
- decisions_sq3.md:1515 "## Specification status after D-E43" (last dated: :1477 "Phase-2E main-text figure
  architecture (2026-08-11)")
- decisions_sq4.md:2207 "## Run-context architecture (A3) and pass decisions of 2026-09-14 (2026-09-14)"
- sq2_parked_items.md:91 "## Parked, 2026-08-25 (universes gate)"

## 3. Side observations for the README task (not asked, VERIFIED)
- README.md:74 lists "the provenance inventory" under docs/; docs/provenance_inventory.md was deleted in 5d6a49b.
- README.md:96 and :100 name stages 10c and 13b; neither exists in src/ at HEAD (10c removed in 2e4b843, 13b with the SQ3 rebuild).
