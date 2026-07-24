# Dead-code report — `src/10_SQ2_threshold.py`

**Task 4.2. Report only — no deletions in this commit.** Deletion happens in a
separate commit, only after Leandra confirms this report. Line numbers are as of
the `refactor(10): rename H4 to H3` commit (they shift as the file changes).

## Method

Reachability was computed from `main()` (the only entry point) by tracing the
call graph:

```
main -> build_base_panel, assemble_outcomes, build_controls, run_h3_analysis,
        build_h3_summary, print_h3_summary, write_run_manifest
run_h3_analysis -> prepare_outcome_sample, estimate_outcome_h3, holm_correction,
        _assign_level_jump_family, classify_slope_shape, assign_h3_verdict, ...
estimate_outcome_h3 -> build_threshold_grid, estimate_threshold, fit_null_model,
        existence_test, cluster_robust_vcov, slope_inference,
        bootstrap_threshold_and_slope, compute_weak_id_flags, _sample_definition_string
```

Anything not on a path from `main()` is **unreached by this script**. For each
unreached object I then checked (a) whether another script imports it
(`10_SQ2_indicators.py` loads this module and calls into it) and (b) whether a
near-identical definition exists in `10b_SQ2_robustness.py` /
`11_SQ3_statecomparison.py` (`grep -nE "^def <name>"`). No sibling script
defines its own copy of any function below, and only one unreached symbol is
imported externally (see "Keep").

## Corrections to the brief's candidate list

The brief listed these as unreached; they are in fact **reachable and must be kept**:

| Object | Line | Why it is live |
|---|---|---|
| `print_attrition_report` | 536–568 | called by `build_base_panel` (which `main()` calls) |
| `outcome_ratio_to_pp` | 2476–2478 | used by `build_h3_summary` / `print_h3_summary` since Task 1 (level-jump pp columns) |
| `policy_weighted_quantiles` | 571–588 | used by `build_threshold_grid` (live) |

## Keep — externally consumed (do NOT delete; move if this file is ever split)

| Object | Line | Consumer |
|---|---|---|
| `_national_income_tercile_cuts` | 2077–2098 | `10_SQ2_indicators.py` loads this module and calls `sq2._national_income_tercile_cuts(proc_dir)` — the canonical project-wide income-tercile cut. It is the **only copy in the repo**, so it must be **moved, not removed**, if the dead HBS/tercile block around it is deleted. |

## Delete — unreached in `main()` AND unused anywhere in the repo

Verified: not called by `main()`'s graph, not called via `tr.`/`sq2.` in
`10b`/`11`/`11b`/`11_coastal`, and no sibling redefinition exists.

### The legacy scope system (superseded by the fixed NATIONAL scope)

| Function | Lines | Recommendation |
|---|---|---|
| `_scope_label` | 403–415 | delete |
| `_scope_mask` | 417–424 | delete |
| `_expand_report_scopes` | 426–444 | delete |
| `_validate_scopes` | 446–488 | delete |
| `_print_scope_table` | 490–516 | delete |

### The legacy `run_hansen_analysis` orchestrator and its private call-tree

`main()` uses `estimate_outcome_h3` instead; `run_hansen_analysis` and
everything reachable only from it are dead.

| Function | Lines | Recommendation |
|---|---|---|
| `run_hansen_analysis` | 1590–1678 | delete |
| `cluster_bootstrap_tau_ci` | 1540–1588 | delete (own-addition tau CI; the H3 path uses `bootstrap_threshold_and_slope`'s percentile CI) |
| `lr_sequence_and_ci` | 1496–1538 | delete (Hansen LR-inversion CI; not used by the primary H3 path) |
| `estimate_eta_hat_sq` | 1358–1494 | delete (only called by `lr_sequence_and_ci`'s caller) |
| `_regime_difference` | 730–751 | delete (only called by `estimate_eta_hat_sq`) |

### HBS / income-tercile / external-comparison / H2 extensions (moved to 10b or dropped)

| Function | Lines | Recommendation |
|---|---|---|
| `compute_hbs` | 2138–2187 | delete |
| `hbs_by_income_tercile` | 2189–2227 | delete |
| `income_tercile_interaction` | 2229–2272 | delete |
| `external_threshold_comparison` | 2274–2336 | delete |
| `test_h2_year_change` | 2338–2469 | delete (the H2 year-change test lives in `10b_SQ2_robustness.py`) |
| `_income_tercile_masks` | 2100–2136 | delete **with** the three functions above (its only callers); it depends on `_national_income_tercile_cuts`, which stays |

### Unused helper

| Object | Lines | Recommendation |
|---|---|---|
| `_coef_getter` | 656–661 | delete — defined, never called (grep finds only its own `def`) |

## Delete — constants / imports feeding only the dead code above

Re-grep each name immediately before deleting (a future edit may add a live use).

| Symbol(s) | Where | Feeds | Recommendation |
|---|---|---|---|
| `OUTPUT_FIGURES_DIR` (import) | 229 | nothing (imported, never used) | drop from the `from config import ...` line |
| `REPORT_SCOPES`, `PRIMARY_SCOPE`, `MIN_SCOPE_TRACTS` | CONFIRM block (~231–298) | the scope system | delete with the scope functions |
| `MIN_H2_GROUP_TRACTS`, `N_BOOT_H2` | CONFIRM block | `test_h2_year_change` | delete with it |
| `MULTIPLE_TESTING` | CONFIRM block | nothing live (Holm is applied directly) | delete |
| `FIAR_DEFINITIONS` | ~358 | dead per-definition loop (`main()` uses `FIAR_DEFINITION_COLS["CBO"]` directly — **keep `FIAR_DEFINITION_COLS`**) | delete `FIAR_DEFINITIONS` only |
| `N_BOOT_EXISTENCE`, `N_BOOT_TAU_CI` | CONFIRM block | `run_hansen_analysis` / `cluster_bootstrap_tau_ci` defaults | delete with them |
| `EXTERNAL_PCTLS` | ~288 | `external_threshold_comparison` | delete with it |
| `SPEC_DEFAULT` | 296 | `run_hansen_analysis` / `income_tercile_interaction` defaults + docstring | delete with them; the live spec constant is `H3_PRIMARY_SPEC` |
| `THRESHOLD_H2_FILENAME`, `THRESHOLD_ESTIMATES_FILENAME`, `THRESHOLD_HBS_FILENAME`, `THRESHOLD_EXTERNAL_COMPARISON_FILENAME`, `THRESHOLD_INCOME_TERCILE_FILENAME` | 381–385 | dead writers | delete |
| `THRESHOLD_REGIME_PANEL_*` filename templates | ~375–382 | legacy CER/own-threshold panels not written by `main()` | delete (keep only `THRESHOLD_H3_PANEL_TMPL` / `THRESHOLD_H3_BOOTSTRAP_TMPL`) |
| `B19001_BOUNDS` | ~1942 | `compute_hbs` interpolation variant | delete with it |
| `HBS_LOW_COLS`, `HBS_MID_COLS`, `HBS_HIGH_COLS` | ~323–325 | `compute_hbs` | delete with it (keep `B19001_MIDPOINTS`/`B19001_COLS` only if still referenced — re-grep) |

## Summary

- **Keep:** `_national_income_tercile_cuts` (externally consumed), plus the three
  brief items that are actually live (`print_attrition_report`,
  `outcome_ratio_to_pp`, `policy_weighted_quantiles`).
- **Delete (functions):** 17 — the scope system (5), the `run_hansen_analysis`
  tree (5), the HBS/tercile/external/H2 extensions (6), and `_coef_getter`.
- **Delete (constants/import):** the CONFIRM-block knobs and filename templates
  that feed only the above, plus the unused `OUTPUT_FIGURES_DIR` import.
- No function is a repo-unique dependency of live code except
  `_national_income_tercile_cuts`, so nothing needs to be *moved* — everything
  else can be *removed* once confirmed.
