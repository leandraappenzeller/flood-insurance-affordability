# Dead-code report — SQ3 per-state Hansen arm and 11b Part A

Task A1 of the SQ3 rebase brief, written BEFORE any deletion (Rule 7). Every
line range below was read from the working tree at commit `3549c65`; every
"remaining caller" was found by grep over `src/` and `tests/`.

Authority: author decision **D-E3** — the per-STATE Hansen threshold estimates
are struck entirely, not deferred. Rationale on record: AZ has ~540 tracts
across ≤15 counties; a county-cluster bootstrap on ≤15 clusters is below any
defensible floor, and `WEAK_ID_MIN_REGIME_COUNTIES=10` would near-certainly bind.

Both files' section-4 / Part-A arms are already inert at runtime — the baseline
run (Task 0) confirms they print a DISABLED/SKIPPED notice and produce no
artefacts. This report records what is being removed and proves nothing else
depends on it.

---

## 1. `src/11_SQ3_statecomparison.py` (2210 lines)

### 1.1 Symbols deleted

| Symbol | Lines | Remaining callers found by grep | Disposition |
|---|---|---|---|
| `FLAZ_FIGURE_SUBDIR` | 1327–1330 | **none** | already dead |
| `_FLAZ_OUTPUT_REDIRECTS` | 1580–1593 | 1664, 2111, 2113, 2115, 2117 (all deleted here); `11b:131` (deleted in §2) | dead after this commit |
| `FLAZ_THRESHOLD_SCOPES` | 1595 | **none** | already dead |
| `FLAZ_THRESHOLD_PRIMARY` | 1596 | 1683 (deleted here); `11b:116, 192, 218` (deleted in §2) | dead after this commit |
| `THRESHOLD_PRIMARY_SPEC` | 1598–1601 | 1678 (deleted here); `11b:117, 192` (deleted in §2) | dead after this commit |
| `_ROBUSTNESS_SAMPLE_TAGS` | 1602–1607 | 1687 (deleted here) | dead after this commit |
| `run_flaz_threshold` | 1610–1648 | 1659 (deleted here) | dead after this commit |
| `compute_threshold_results` | 1651–1689 | 2109 (deleted here) | dead after this commit |
| `print_threshold_section` | 1692–1818 | 2132 (deleted here) | dead after this commit |
| `_threshold_key_result` | 1821–1847 | 1818, 1877 (both deleted here) | dead after this commit |
| section-4 banner comment | 1569–1578 | — | comment block |

### 1.2 `_run_reused_quietly` — KEPT

The brief asked this to be checked. `_run_reused_quietly` (defined 648–673) has
a caller OTHER than `run_flaz_threshold`:

- `src/11_SQ3_statecomparison.py:1445` — `compute_indicator_results` wraps the
  **section 3.3 dose-response** re-run with it.

It therefore **stays**, along with its docstring. Only the sentence naming
`10_SQ2_threshold.main()` as "the documented compatibility path" is updated,
since that caller is going away.

### 1.3 Call sites edited (not whole-symbol deletions)

| Location | Lines | Change |
|---|---|---|
| header docstring, content list item 4 | 37–39 | drop the section-4 entry |
| header docstring, "Section 4 reuses…" | 44–45 | drop the sentence |
| header docstring, SCOPE NOTE | 59–67 | drop the block (it describes section 4 only) |
| header docstring, OUTPUT canonical | 92–93 | drop `threshold_*_flazil*` and `output/figures/sq3_flazil/*` |
| header docstring, OUTPUT report layer | 102–104 | drop the three `04_threshold_*.csv` entries |
| header docstring, run order | 108–109 | `10_SQ2_threshold` is no longer an input of this stage |
| `print_final_summary` | 1855, 1876–1877 | drop the `threshold` parameter and the "4. Threshold" block |
| `_write_sq3_result_dir` | 1970–1972, 1996–1998 | drop the `threshold` parameter and the three `04_threshold_*` saves |
| `main()` section-4 block | 2109–2117 | drop `compute_threshold_results` call and its four `manifest.add` lines |
| `main()` report block | 2120, 2132–2133 | drop `print_threshold_section` call and the `threshold` args |
| `stage_inputs()` | 2006–2031 | unchanged in content (it never declared a 10_SQ2_threshold input); docstring wording only |

**Renumbering:** sections 1–3 keep their numbers. The report becomes 1–3 with no
section 4. `print_section(4, ...)` disappears with `print_threshold_section`.

### 1.4 Bug fixed as a consequence

Deleting the "4. Threshold" block of `print_final_summary` removes the
`KeyError: 'scope'` crash recorded in `docs/sq3_baseline_hashes.md`. No separate
fix is needed — the crashing line is one of the deleted lines (1877).

---

## 2. `src/11b_SQ3_robustness.py` (654 lines)

Part A (threshold robustness, read-only) is removed in full. The module becomes
the NRI/tsunami-robustness reporter only.

### 2.1 Symbols deleted

| Symbol | Lines | Remaining callers found by grep | Disposition |
|---|---|---|---|
| `FLAZ_THRESHOLD_PRIMARY` binding | 116 | 192, 218 (both deleted here) | dead after this commit |
| `THRESHOLD_PRIMARY_SPEC` binding | 117 | 192 (deleted here) | dead after this commit |
| `_R = _SQ3._FLAZ_OUTPUT_REDIRECTS` | 131 | 132–135 (deleted here) | dead after this commit |
| `THRESHOLD_ESTIMATES_FILENAME` | 132 | 527, 552 (deleted here) | dead after this commit |
| `THRESHOLD_TERCILE_FILENAME` | 133 | 527, 553 (deleted here) | dead after this commit |
| `THRESHOLD_EXTERNAL_FILENAME` | 134 | 528, 554 (deleted here) | dead after this commit |
| `THRESHOLD_HBS_FILENAME` | 135 | 528, 555 (deleted here) | dead after this commit |
| `ROBUSTNESS_REPORT_CSV` | 137 | 591 (deleted here) | dead after this commit |
| `_ALT_SAMPLE_LABELS` | 155–163 | 222, 228 (deleted here) | dead after this commit |
| `_CER_ALT_ORDER` | 164–168 | 210 (deleted here) | dead after this commit |
| `_read_csv` | 175–185 | 552–555 (all deleted here) | dead after this commit |
| `_primary_cer_tau` | 188–194 | 208, 243, 587 (all deleted here) | dead after this commit |
| `print_cer_alt_sample_section` | 201–237 | 576 (deleted here) | dead after this commit |
| `print_own_threshold_section` | 240–259 | 577 (deleted here) | dead after this commit |
| `print_income_tercile_section` | 262–277 | 580 (deleted here) | dead after this commit |
| `print_external_comparison_section` | 280–294 | 581 (deleted here) | dead after this commit |
| `print_hbs_section` | 297–313 | 582 (deleted here) | dead after this commit |
| `print_robustness_summary` | 470–486 | 587 (deleted here) | dead after this commit |

### 2.2 Imported bindings that become dead

Grep over the whole file shows these are used ONLY by Part A (or already by
nothing at all), so they are removed from the binding block too:

| Binding | Line | Used at | Note |
|---|---|---|---|
| `SIGNIFICANCE_ALPHA` | 90 | **nowhere** | already dead before this commit |
| `significant_yes_no` | 103 | **nowhere** | already dead before this commit |
| `STATE_HIGH` | 112 | **nowhere** | already dead before this commit |
| `STATE_LOW` | 113 | **nowhere** | already dead before this commit |
| `fmt_ratio_pct` | 97 | 223, 224, 235, 253, 254, 257, 290, 291, 481, 483 — all Part A | dead after this commit |

Bindings that stay because Part B still uses them: `REPORT_WIDTH` (605, 607),
`fmt_signed` (425, 439), `significance_label` (440), `fmt_p` (439),
`fmt_dollar` (421–422), `fmt_rank` (423–424), `print_section`, `print_subsection`,
`print_key_result`, `print_note`, `_print_table`, `OutputManifest`,
`_tee_stdout_to`, `_configure_logging`, `_validate_report_mode`, `log`,
`COMPARISON_STATES`, `US_STATES_AND_DC`, `REFERENCE_UNIVERSE_LABEL`,
`SQ3_RESULT_SUBDIR`, the NRI prefixes and loaders.

### 2.3 Call sites edited

| Location | Lines | Change |
|---|---|---|
| header docstring, Part A block | 9–13 | drop; renumber Part B to be the module's only family |
| header docstring, INPUT Part A block | 32–37 | drop the four `threshold_*_flazil` inputs |
| header docstring, OUTPUT | 45 | drop `05_threshold_robustness_report.csv` |
| header docstring, run order | 49–50 | 11_SQ3 no longer writes threshold CSVs for this stage |
| `main()` StageInput block | 520–535 | drop the four optional threshold-CSV inputs; keep the rank-summary input |
| `main()` reads | 548–555 | drop the four `_read_csv` calls |
| `main()` report body | 568–582 | drop sections 2 and 3; the tsunami check becomes the only battery |
| `main()` verdict | 586–587 | drop `print_robustness_summary` |
| `main()` persist | 590–593 | drop the `alt` table write |

### 2.4 Separate one-line fix included in this commit

`11b_SQ3_robustness.py:628` raises `NameError: name 'REPORT_MODE' is not defined`
(see `docs/sq3_baseline_hashes.md`). Unlike the section-4 `KeyError`, this is NOT
fixed by the Part A deletion — line 628 is outside Part A. The module docstring
(line 27) already states that `REPORT_MODE` is reused from
`11_SQ3_statecomparison.py`, so the fix is to add the missing binding
`REPORT_MODE = _SQ3.REPORT_MODE` to the binding block, making the code match its
documented contract. Without it, 11b cannot complete and Package A's post-check
re-run cannot pass.

---

## 3. Tests

`tests/test_sq3_statecomparison.py` holds 12 tests. Read in full and grepped:
they bind only `policy_weighted_rank`, `policy_weighted_quantiles`,
`describe_state_flood_risk_profile`, `REPORT_MODE` / `_validate_report_mode` /
`is_full_report` / `is_debug_report`, `fmt_ratio_pct`, `significance_label`,
`significant_yes_no`, `ci_excludes_zero`, `threshold_existence_conclusion` and
`compute_state_fiar_levels`.

**None of them binds any symbol in §1.1 or §2.1.** The suite must stay green
untouched.

Two pure helpers that section 4 *used* are **retained**, not deleted:

- `threshold_existence_conclusion` (11_SQ3:561–565) — covered by
  `test_significance_and_ci_helpers`. Deleting it would break the suite, which
  D-E3 does not ask for.
- `protective_one_sided_p` (11_SQ3:568–579) — **DELETED 2026-08-02** (author
  decision A-DEAD, cleanup brief Tranche E). It was retained here in the hope
  that Package C's coastal/inland H3 report would adopt it. Package C did not:
  the coastal/inland cut is DESCRIPTIVE (D-E2), so it attaches no verdict
  machinery at all and had no use for a two-tailed verdict helper. At deletion
  it had no callers, no test, and was superseded by the MWU design. Git history
  is the archive; the reasoning below is kept as the record of why it survived
  as long as it did.

  *Triage (superseded): Note.* If Package C does not adopt it, it should be deleted or given
  a test in a follow-up pass.

---

## 4. Grep-to-zero proof required after deletion

```
grep -rn "flaz_threshold\|_FLAZ_OUTPUT_REDIRECTS\|THRESHOLD_PRIMARY_SPEC" src/ tests/
```

Expected: 0 hits, except `src/11_SQ3_coastal_inland.py`'s own
`_COASTAL_INLAND_THRESHOLD_REDIRECTS` dict and the two comments that reference
`run_flaz_threshold` by name — both are owned by Package C and rewritten there.
