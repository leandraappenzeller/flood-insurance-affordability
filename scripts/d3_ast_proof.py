"""d3_ast_proof.py - a file was reordered and re-documented, not changed

PURPOSE   Per-file AST proof of a D3 batch against its anchor commit: checks
          A-D below, with the batch's approved edits applied.
INPUTS    the given files at the working tree and at the anchor (git show);
          src/, tests/, scripts/ for the reference checks
OUTPUTS   none (prints; exit 0 = PASS)
RUN       python scripts/d3_ast_proof.py --anchor <anchor> <file> ... - per D3
          batch, before each commit
REGISTER  D3.0-D3.5

READ-ONLY. For each FILE given (a path under src/, tests/ or scripts/), compares
the working tree with the same file at the anchor commit (git show ANCHOR:FILE):

  A  every def/class AST (any nesting level is inside its top-level node)
     identical with ALL docstrings stripped, after the approved string-literal
     edits of that file are applied in reverse, minus the approved deletions
  B  the same with docstrings KEPT, except the docstrings listed in
     DOCSTRING_EDITS[file] (module docstring always excluded)
  C  the top-level NON-def statements (imports, constants, globals, the main
     guard; module docstring excluded) identical and in the same order, after
     the reverse string edits, minus approved non-def deletions
  D  every deleted def/class has zero references in src/, tests/, scripts/
     at the working tree (AST names/attributes and code text); every deleted
     NON-def name has no Name node left in its module and no `<x>.name` use in
     a file that loads the module

The approved lists of each batch are keyed by its anchor (BATCHES): D3.0's by
5f60330 (the default), D3.1's by 4246338, D3.2's by 917d6f7, D3.3's by
4433e6e, D3.4's by 9962dc4, D3.5's by aa843b1, CL-4.12's by e56a0be, D4.6's
by 5764061 and D4.8b's by a83b441 (module docstrings only, nothing approved),
D4.5's by 38d8f4d (function docstrings, D45_DOCSTRING_EDITS).
A batch may also list approved non-def MOVES; the only one is "__main__"
(check C then compares the anchor sequence with its main guard taken out and
appended). D3.5 (tests/, scripts/)
adds five kinds: RENAMES (old test name -> new, bodies compared, the old name
unreferenced), REPLACED bodies (a helper now calls tests/helpers.py; signature
and docstring still compared, the new body printed), container ENTRY deletions
inside a module-level dict/tuple, single STATEMENT deletions inside a def, and
ADDED top-level statements (exact text); imports are compared one name at a
time, and a def turned into an import of the shared copy is REIMPORTED.
Comments are not in the AST; banner and comment edits are reviewed in the diff.
Exit 0 and "D3 AST PROOF: PASS ..." last, or exit 1 and "... FAIL ...".

The approved lists are the record of what D3 changed beyond order. Every
entry traces to the author's WEITER of the batch that added it.
"""

from __future__ import annotations

import argparse
import ast
import io
import os
import re
import subprocess
import sys
import tokenize
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANCHOR = "5f60330"

# file -> qualified names (dotted: "Class.method") whose docstring was edited
DOCSTRING_EDITS: dict[str, tuple[str, ...]] = {
    "nfip_universes.py": ("_occupancy_sql", "explore_filter_clauses",
                          "failure_flag_sql", "rule_set"),
    "core_geo.py": ("_read_ct_universes", "ct_tract_map"),
    "core_io.py": ("RunContext", "assert_not_primary_tree", "primary_input",
                   "primary_reads_extra", "provenance_block"),
    "sq1_core.py": ("fiar_formula", "BasisSpec", "basis_spec_from_manifest",
                    "compute_fiar_ratios", "county_block_bootstrap", "spearman_rho",
                    "valid_draws", "benchmark_effect_sizes",
                    "benchmark_inferential_status", "benchmark_verdict_directional",
                    "validate_fiar_frame"),
    "sq2_core.py": ("in_force_sql", "aggregate_outcome_year",
                    "aggregate_outcome_year_ct_harmonised", "rollup_cache",
                    "cluster_bootstrap_ci", "mwu_normal_approx", "holm_pvalues",
                    "print_comparison"),
    "07b_tract_units.py": ("read_unit_files", "add_means", "censoring_caps",
                           "_pass_record"),
}
# file -> (qualified def name or "<module>", old literal, new literal)
STRING_EDITS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "core_geo.py": (
        ("build_ct_tract_map",
         ". The Census inputs have changed shape; re-derive the diagnostic in "
         "output/tables/geography_diagnostics/connecticut/ before changing this "
         "constant.",
         ". The Census inputs have changed shape; re-check that the 2020 and 2022 "
         "tract-code sets are still identical and unique before changing this "
         "constant."),
    ),
    "core_io.py": (
        ("RunContext.years",
         "; exactly two are required. Sixty sites in the pipeline read "
         "min(YEARS)/max(YEARS) as 'baseline' and 'current' and are not "
         "defined for a third year.",
         "; exactly two are required. The pipeline reads "
         "min(YEARS)/max(YEARS) as 'baseline' and 'current' at many sites, "
         "none of them defined for a third year."),
        ("require_primary_run",
         "; see docs/decisions_sq4.md D-J",
         "; see PASS-1 in docs/decisions_sq1.md"),
    ),
    "07b_tract_units.py": (
        ("main",
         "; the two runs must share y0 exactly (PASS-1 ruling 1). Re-run 00 and "
         "03 in the pass.",
         "; the two runs must share y0 exactly (PASS-1, finding F-46). Re-run 00 "
         "and 03 in the pass."),
    ),
}
# file -> top-level def/class names deleted
DELETED_DEFS: dict[str, tuple[str, ...]] = {
    "core_geo.py": ("vintage_topology_of",),
    "core_io.py": ("text_columns", "RunContext.as_manifest_block"),
}

# --- D3.1 (anchor 4246338): the SQ1 stages ------------------------------------
D31_DOCSTRING_EDITS: dict[str, tuple[str, ...]] = {
    "09d_benchmark_appendix.py": ("AppendixOutputs", "write_manifest",
                                  "_resolve_run_dirs"),
    "09c_FIAR_response_link.py": (
        "_in_force_sql", "_baseline_fiar_path", "weighted_bivariate_influence",
        "weighted_reset", "spearman_permutation_pvalue", "_building_deductible_case_sql",
        "aggregate_year_outcomes", "_harmonise_ct_key", "build_link_panel",
        "compute_gradient", "compute_association", "_slope_diagnostics_for_association",
        "_response_results_dir", "_write_response_tables", "_dose_response_panel",
        "run_dose_response"),
    "09_SQ1_national.py": ("build_fiar_tract", "build_percentiles_by_year",
                           "build_income_moe_diagnostic", "assert_no_other_basis_written",
                           "_resolve_run_dirs", "_build_tables"),
    "09b_SQ1_robustness.py": (
        "assert_counting_unit_matches_config", "assert_primary_manifest_basis",
        "holm_adjust", "run_rob2_no_contents", "run_rob3_policy_floor",
        "_rob5_full_sample_levels", "run_rob5_concentration",
        "run_rob7_income_precision", "build_summary", "_resolve_run_dirs"),
}
D31_STRING_EDITS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "09d_benchmark_appendix.py": (
        ("load_primary",
         " still carries a Choi row. That comparison is appendix-only as of "
         "2026-07-27; a stale thesis-facing Choi row in the primary benchmark table "
         "would present it as a co-equal test of H1. Re-run "
         "`python src/09_SQ1_national.py`.",
         " still carries a Choi row. That comparison is appendix-only; a stale "
         "thesis-facing Choi row in the primary benchmark table would present it "
         "as a co-equal test of H1. Re-run `python src/09_SQ1_national.py`."),
    ),
    "09c_FIAR_response_link.py": (
        ("_dose_response_panel",
         "\n--- Step 5: build the FIAR x responses link panel ---",
         "\n--- Build the FIAR x responses link panel ---"),
        ("_dose_response_estimates",
         "\n--- Step 6/7: outcome=",
         "\n--- Gradient and association: outcome="),
        ("_write_slope_diagnostics",
         "    bootstraps; the residual export is an outlier screen for 13_figures.",
         "    bootstraps; the residual export is for the deferred W6 figures."),
        ("run_dose_response",
         "PART 2 — FIAR x coverage-response link (SQ1 dose-response premise)",
         "FIAR x coverage-response link (SQ1 dose-response premise)"),
    ),
    "09_SQ1_national.py": (
        ("report_sample_and_definitions",
         "  !! REGRESSION MODE: IN_FORCE_MODE = 'window' counts policy TERMS, not",
         "  !! IN_FORCE_MODE = 'window' counts policy TERMS, not policies in"),
        ("report_sample_and_definitions",
         "     policies in force. This run reproduces the pre-correction results",
         "     force. Window mode is retired (docs/decisions_sq1.md D-CU) and"),
        ("report_sample_and_definitions",
         "     and must NOT be used for thesis-facing numbers.",
         "     must NOT be used for thesis-facing numbers."),
    ),
}
D31_DELETED_DEFS: dict[str, tuple[str, ...]] = {}
# file -> NON-def names deleted: the module-level assignment of each name and any
# line inside the `if __name__ == "__main__":` guard that rebinds it.
D31_NONDEF_DELETIONS: dict[str, tuple[str, ...]] = {
    "09e_income_basis_comparison.py": ("_base",),
    "09c_FIAR_response_link.py": ("ALLOW_DIRTY", "FORCE_STALE", "_base"),
    "09_SQ1_national.py": ("_H1_SUMMARY_PARTS",),
    "09b_SQ1_robustness.py": ("_ROB2_PARTS", "_MAIN_PARTS"),
}

# --- D3.2 (anchor 917d6f7): the SQ2 stages ------------------------------------
D32_DOCSTRING_EDITS: dict[str, tuple[str, ...]] = {
    "10_SQ2_threshold.py": ("_geo_paths",),
    "10e_SQ2_slopes.py": ("main",),
}
# 10_SQ2_indicators.py: no def docstring is edited; its argparse description is
# __doc__'s first line, so the new module header changes --help text (console).
D32_STRING_EDITS: dict[str, tuple[tuple[str, str, str], ...]] = {}
D32_DELETED_DEFS: dict[str, tuple[str, ...]] = {
    "10_SQ2_indicators.py": ("apply_filter",),
}
D32_NONDEF_DELETIONS: dict[str, tuple[str, ...]] = {
    "10_SQ2_threshold.py": ("H3_PATTERNS", "ALLOW_DIRTY", "FORCE_STALE"),
    "10_SQ2_indicators.py": ("AttritionLog", "NFIP_MAX_CONTENTS_COVERAGE",
                             "ALLOW_DIRTY", "FORCE_STALE"),
    "10b_SQ2_robustness.py": ("ALLOW_DIRTY", "FORCE_STALE"),
    "10d_SQ2_regime_coefficients.py": ("ALLOW_DIRTY",),
    "sq2_eta_diagnostics.py": ("FIGURE_SOURCES",),
}
# file -> approved non-def MOVES; "__main__" = the main guard moves to the end
D32_NONDEF_MOVES: dict[str, tuple[str, ...]] = {
    "sq2_hls.py": ("__main__",),
}

# --- D3.3 (anchor 4433e6e): SQ3, figures, case studies, long run ---------------
D33_DOCSTRING_EDITS: dict[str, tuple[str, ...]] = {
    "14_casestudies.py": ("load_fiar_by_year", "stage_inputs"),
}
D33_STRING_EDITS: dict[str, tuple[tuple[str, str, str], ...]] = {
    # D3.3 item 3 (A-6): the premium caveat the rebuilt figure quotes.
    "sq1_core.py": (
        ("<module>",
         "premium: CBO reports the median across policies; this project's series is "
         "the policy-weighted mean of tract median premiums",
         "premium: both are the median across policies, but CBO's covers primary "
         "single-family non-condominium policies at 31 August 2016 and this "
         "project's its filtered single-family sample at 31 December"),
    ),
    "14_casestudies.py": (
        ("print_indicator_section",
         "Primary inference = the slope CI. Confounder-adjusted burden thresholds are "
         "reported nationally (10_SQ2_threshold.py) and at coastal/inland group scope "
         "(11_SQ3_coastal_inland.py, retired 2026-08-14) — there is no per-state "
         "threshold (D-E3).",
         "Primary inference = the slope CI. Confounder-adjusted burden thresholds are "
         "reported nationally (10_SQ2_threshold.py); there is no per-state threshold "
         "(D-E3)."),
    ),
}
D33_DELETED_DEFS: dict[str, tuple[str, ...]] = {}
D33_NONDEF_DELETIONS: dict[str, tuple[str, ...]] = {
    "10_SQ2_threshold.py": ("_base",),
    "10_SQ2_indicators.py": ("_base",),
    "11_SQ3_equity.py": ("ALLOW_DIRTY", "FORCE_STALE"),
    "14_casestudies.py": ("ALLOW_DIRTY", "FORCE_STALE", "TERRITORY_STATE_FIPS"),
    "14b_casestudies_robustness.py": ("ALLOW_DIRTY", "FORCE_STALE"),
    "15_nfip_long_run_policy_count.py": ("ALLOW_DIRTY", "FORCE_STALE"),
}

# --- D3.4 (anchor 9962dc4): data stages 00-08 ---------------------------------
D34_DOCSTRING_EDITS: dict[str, tuple[str, ...]] = {}
D34_STRING_EDITS: dict[str, tuple[tuple[str, str, str], ...]] = {}
D34_DELETED_DEFS: dict[str, tuple[str, ...]] = {}
D34_NONDEF_DELETIONS: dict[str, tuple[str, ...]] = {
    "07_acs_nfip_match.py": ("ALLOW_DIRTY", "FORCE_STALE"),
    "00_nfip_data_load.py": ("ALLOW_DIRTY", "FORCE_STALE", "OCCUPANCY_TYPE_SQL"),
    "01_nfip_explore.py": ("ALLOW_DIRTY",),
    **{f: ("ALLOW_DIRTY", "FORCE_STALE") for f in (
        "02_nfip_quality_check.py", "03_nfip_filters_applied.py",
        "03b_counting_unit_diagnostic.py", "03c_rate_generation_cohorts.py",
        "04_acs_data_load.py", "04b_acs_race_load.py", "05_acs_quality_check.py",
        "06_acs_filters_applied.py", "08_NRI.py")},
}

# --- D3.5 (anchor aa843b1): tests/ and scripts/ --------------------------------
# Keys are basenames, as above; tests/ and scripts/ basenames are unique.
# Findings of the batch (F-117 onward; nothing below was changed for them):
# F-117 Part A counted C-1 as six ids; it is seven. test_that_parse_found_something
#       read the anchor through _stage_00_occupancy and cannot outlive it, so
#       twelve ids were deleted, not eleven (B-1 2, B-2 2, C-1 7, C-2 1).
# F-118 argparse descriptions taken as __doc__.split("\n")[1] are now empty
#       (the title moved to line 0): scripts/c20_rescue_code_diagnostic.py,
#       scripts/d3_ast_proof.py, tests/capture_sq1_baseline.py,
#       tests/capture_sq2_baseline.py. --help text only; [0] fixes it.
# F-119 tests/baseline/pass_invariance/README.md still lists rows 12/13 (the B-1
#       SQ3 pins); it was already stale (rows 10, 15). No test reads it.
# F-120 docs/evidence/sq1f_census_reports_20260921/ (da_appendix_B.txt:249,
#       da_inventory_final.tsv:1860) cite R-4's old name; frozen evidence, kept.
# F-121 capture_sq2_baseline.environment_info still says src/ is not on the
#       path and falls back without core_io; since D3.5 the module puts src/
#       on the path and imports core_io.sha256_file at import time.
# F-122 scripts/d2_author_steps.py: `subprocess` imported, unused; ledger-on
#       guards only on its own line, which ledger-retire removes, so a second
#       ledger-on would re-license the retired _D2_2026_10 entries. Kept as run.
# F-123 duplicates outside the four ruled groups remain: _write_manifest_json
#       and _touch (sq1_appendix, sq1_core), the summary fixture (sq2_controls,
#       sq2_iut), test_sq1_appendix._sha256 (= core_io.sha256_file).
# F-124 test header fields are generated: COVERS from the AST (src callables,
#       more than six abbreviated "+N more"; 14's and 15's filled by hand), DATA
#       skip counts from the anchor run minus the deleted ids.
D35_DELETED_DEFS: dict[str, tuple[str, ...]] = {
    "conftest.py": ("clean_policy", "clean_df", "duckdb_con", "policies_in_duckdb"),
    "test_pass_invariance.py": (
        "TestFrozenModelBlocks.test_h6a_primary_margins_are_unchanged",
        "TestFrozenModelBlocks.test_h6b_primary_margins_are_unchanged"),
    "test_universe_filters.py": (
        "AnchorUnavailable", "_read_anchor_blob", "_anchor_source",
        "TestOwnerSfhIsUnchanged.test_the_explore_filter_clauses_match_stage_03",
        "TestOwnerSfhIsUnchanged._stage_00_occupancy",
        "TestOwnerSfhIsUnchanged.test_that_parse_found_something",
        "TestOwnerSfhIsUnchanged.test_the_occupancy_predicate_matches_stage_00",
        "TestAnchorAvailability"),
    "capture_sq1_baseline.py": ("sha256_file",),
    "capture_sq2_baseline.py": ("sha256_file",),
    "test_sq2_controls.py": ("frozen_summary", "test_bivariate_rows_reproduce_the_freeze"),
}
# Imports are compared one bound name at a time in this batch, so a deleted
# import name is a non-def deletion like an assignment.
D35_NONDEF_DELETIONS: dict[str, tuple[str, ...]] = {
    "conftest.py": ("Callable", "Generator", "duckdb"),
    "test_universe_filters.py": ("ANCHOR",),
    "capture_sq1_baseline.py": ("hashlib",),
    "capture_sq2_baseline.py": ("hashlib",),
    "test_sq2_controls.py": ("FREEZE", "subprocess"),
    **{f: ("importlib",) for f in (
        "test_09b_upstream_alignment.py", "test_sq1_appendix.py")},
    **{f: ("importlib",) for f in (
        "test_stage07_repair.py", "test_vintage_topology.py", "test_ct_geography.py")},
}
# file -> {non-def name: (keys,)}: entries deleted INSIDE a module-level
# container constant (a dict: by key; a tuple/list: the element that is, or
# starts with, the key). The rest of the statement must be unchanged.
D35_CONTAINER_DELETIONS: dict[str, dict[str, tuple[str, ...]]] = {
    "test_pass_invariance.py": {"PINS": (
        "output/tables/sq3/h6a_levels/01_h6a_primary_margins_2024.csv",
        "output/tables/sq3/h6b_changes/01_h6b_primary_margins_2023_2024.csv")},
    "capture_sq2_baseline.py": {"ARTEFACTS": (
        "output/tables/sq2/diagnostics/sq2_collinearity_by_regime.csv",)},
}
# file -> {old qualified test name: new name}: renamed defs, bodies compared
D35_RENAMES: dict[str, dict[str, str]] = {
    "test_raw_inputs_provenance_fetch.py": {
        "TestRealDifferences.test_a_missing_join_key_column_fails_loudly":
            "test_a_missing_join_key_column_gets_a_fail_verdict"},
    "test_nfip_v2_provenance_pull.py": {
        "TestMergeProvenance.test_merging_an_invalid_entry_raises_before_anything_is_written":
            "test_merging_an_invalid_entry_raises"},
    "test_hansen_replication.py": {
        "TestValidationProvenanceAndScope.test_growth_r_really_does_print_863":
            "test_growth_r_contains_863"},
    "test_nfip_long_run_policy_count.py": {
        "test_both_figures_are_written": "test_the_two_stock_figure_names_are_pinned"},
}
# file -> qualified defs whose BODY was replaced by a call into tests/helpers.py
# (the shared copy); signature and docstring are still compared (check B with
# the body stripped), and the new body is printed for review
D35_REPLACED: dict[str, tuple[str, ...]] = {
    "test_stage07_repair.py": ("_load_stage", "crosswalk"),
    "test_vintage_topology.py": ("_load_stage", "fixture_crosswalk"),
    "test_ct_geography.py": ("_load_stage",),
    "test_09b_upstream_alignment.py": ("_load",),
    "test_sq1_appendix.py": ("_load",),
    "test_sq1_regression.py": ("ledger_for", "licensed_columns", "_scalar_leaves",
                               "_empty_container_paths"),
    "test_sq2_regression.py": ("ledger_for", "licensed_columns", "_scalar_leaves",
                               "_empty_container_paths"),
    "test_threshold.py": ("make_synthetic_threshold_data",),
    "test_threshold_h3.py": ("_synth_threshold",),
}
# file -> exact `ast.unparse` text of top-level statements ADDED (imports)
D35_NONDEF_ADDED: dict[str, tuple[str, ...]] = {
    **{f: ("import helpers",) for f in (
        "test_stage07_repair.py", "test_vintage_topology.py", "test_ct_geography.py",
        "test_09b_upstream_alignment.py", "test_sq1_appendix.py",
        "test_sq1_regression.py", "test_sq2_regression.py", "test_threshold.py",
        "test_threshold_h3.py")},
    "capture_sq1_baseline.py": (
        "_SRC = os.path.join(REPO_ROOT, 'src')",
        "if _SRC not in sys.path:\n    sys.path.insert(0, _SRC)",
        "from core_io import sha256_file"),
    "capture_sq2_baseline.py": (
        "_SRC = os.path.join(REPO_ROOT, 'src')",
        "if _SRC not in sys.path:\n    sys.path.insert(0, _SRC)",
        "from core_io import sha256_file"),
}
# file -> top-level defs deleted because the file now IMPORTS the one shared copy
# under the same name (listed in D35_DELETED_DEFS too; the import must bind it)
D35_REIMPORTED: dict[str, tuple[str, ...]] = {
    "capture_sq1_baseline.py": ("sha256_file",),
    "capture_sq2_baseline.py": ("sha256_file",),
}
# file -> ((qualified def, `ast.unparse` text of one statement deleted inside it),)
D35_STMT_DELETIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "test_threshold.py": (("TestEtaHatSq.test_centered_scaled_quadratic_matches_raw_q",
                           "w = rng.uniform(50, 500, n)"),),
}

# --- CL-4.12 (anchor e56a0be): the one deductible table (item 0), the public
# B19001 interpolation name (item 4). Two more kinds: SUBSTITUTIONS (an
# expression or statement of the anchor rewritten, e.g. a reference to the moved
# table) and MOVED_IN (a constant identical to the anchor's in another file).
_DED = "nfip_universes.DEDUCTIBLE_USD"
_B19 = "interpolate_median_from_b19001"
CL412_DOCSTRING_EDITS: dict[str, tuple[str, ...]] = {
    "sq2_core.py": ("aggregate_outcome_year",),
    "09c_FIAR_response_link.py": ("_building_deductible_case_sql",),
    "10_SQ2_indicators.py": ("_deductible_case_sql", "deductible_distribution"),
    "sq2_dii_diagnostic.py": ("_ded_case",),
    "test_fiar_response.py": ("TestOutcomeFormulas.test_deductible_code_mapping_drives_dii",),
    "07_acs_nfip_match.py": ("rescue_vintage_tracts",),
    "capture_sq2_baseline.py": ("environment_info",),      # item 5, F-121
    "test_dynamic_indicators.py": ("TestDeductibleMapping",),
}
CL412_NONDEF_DELETIONS: dict[str, tuple[str, ...]] = {
    "test_sq2_regression.py": ("COPY",),          # item 5, A-4
    "test_sq1_appendix.py": ("hashlib",),          # item 5, F-123
    "sq2_core.py": ("DEDUCTIBLE_USD",),
    "09c_FIAR_response_link.py": ("DEDUCTIBLE_USD",),
    "10_SQ2_indicators.py": ("DEDUCTIBLE_MAP",),
}
CL412_MOVED_IN: dict[str, tuple[tuple[str, str], ...]] = {
    "nfip_universes.py": (("src/sq2_core.py", "DEDUCTIBLE_USD"),),
}
CL412_NONDEF_ADDED: dict[str, tuple[str, ...]] = {
    **{f: ("import nfip_universes",) for f in (
        "sq2_core.py", "09c_FIAR_response_link.py", "10_SQ2_indicators.py",
        "02_nfip_quality_check.py", "sq2_dii_diagnostic.py", "test_fiar_response.py",
        "test_sq2_dii_diagnostic.py")},
    "test_sq1_core.py": ("import helpers",),
    "helpers.py": ("import json",),
}
CL412_STMT_DELETIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "02_nfip_quality_check.py": (("check_building_deductible_code", "deductible_map = ..."),
                                 ("check_contents_deductible_code", "deductible_map = ...")),
}
CL412_SUBSTITUTIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "sq2_core.py": (("DEDUCTIBLE_USD", _DED),),
    "09c_FIAR_response_link.py": (("DEDUCTIBLE_USD", _DED),),
    "10_SQ2_indicators.py": (("DEDUCTIBLE_MAP", _DED),),
    "02_nfip_quality_check.py": (("deductible_map", _DED),),
    "07b_tract_units.py": (("import sq2_core", "import nfip_universes"),
                           ("sq2_core.DEDUCTIBLE_USD", _DED),
                           ("_MATCH._" + _B19, "_MATCH." + _B19)),
    "sq2_dii_diagnostic.py": (("sq2_core.DEDUCTIBLE_USD", _DED),),
    "test_fiar_response.py": (("fr.DEDUCTIBLE_USD", _DED),),
    "test_sq2_dii_diagnostic.py": (("sq2_core.DEDUCTIBLE_USD", _DED),),
    # item 4 (F-111): the public B19001 interpolation name, at every call site
    "07_acs_nfip_match.py": (("_" + _B19, _B19),),
    "test_b19001_definitions_agree.py": (("match._" + _B19, "match." + _B19),),
    "test_stage07_repair.py": (("EQ._" + _B19, "EQ." + _B19),),
    "test_tract_units.py": (("M07._" + _B19, "M07." + _B19),),
    # item 5 (F-118): the argparse description is the title, line 0
    **{f: (("__doc__.split('\\n')[1]", "__doc__.split('\\n')[0]"),) for f in (
        "c20_rescue_code_diagnostic.py", "capture_sq1_baseline.py",
        "capture_sq2_baseline.py")},
}
# item 5 (F-123): helper bodies replaced by calls into tests/helpers.py, core_io
# or the conftest fixture ("*": the signature changed too)
CL412_REPLACED: dict[str, tuple[str, ...]] = {
    "test_sq1_appendix.py": ("_write_manifest_json", "_touch", "_sha256"),
    "test_sq1_core.py": ("_write_manifest_json", "_touch"),
    "test_sq2_controls.py": ("summary*",),
    "test_sq2_iut.py": ("summary*",),
}
CL412_NEW_DEFS: dict[str, tuple[str, ...]] = {
    "helpers.py": ("write_manifest_json", "touch"),
    "conftest.py": ("sq2_threshold_summary",),
}
CL412_RENAMES: dict[str, dict[str, str]] = {
    "07_acs_nfip_match.py": {"_" + _B19: _B19},
}

# --- D4.5 docstrings (generated from the batch lists; do not edit by hand) ---
# D4.5 (anchor 38d8f4d): docstrings only, author ruling option (a) - every
# function whose docstring a D4.5 commit added, replaced or extended. Check A
# and C compare everything else; check B every other docstring.
D45_DOCSTRING_EDITS: dict[str, tuple[str, ...]] = {
    "00_nfip_data_load.py": (
        "main",
    ),
    "01_nfip_explore.py": (
        "header_from_column", "main", "print_distribution", "print_skip",
    ),
    "02_nfip_quality_check.py": (
        "check_building_replacement_cost", "check_cancellation_date",
        "check_contents_deductible_code", "check_county_code", "check_crs_class_code",
        "check_elevated_building", "check_flood_zone_current", "check_grandfathering_type_code",
        "check_id", "check_mandatory_purchase_flag", "check_occupancy_type", "check_policy_cost",
        "check_post_firm_indicator", "check_property_state", "check_rollover_transfer_code",
        "check_zip_code", "stage_inputs",
    ),
    "03_nfip_filters_applied.py": (
        "main",
    ),
    "03b_counting_unit_diagnostic.py": (
        "connect", "main", "part_b_cancellation", "part_d_phantom_snapshot",
        "part_e_coverage_caps", "report", "scalar",
    ),
    "03c_rate_generation_cohorts.py": (
        "connect", "main", "report", "stage_inputs",
    ),
    "04_acs_data_load.py": (
        "main", "print_suppression_summary", "save_table",
    ),
    "04b_acs_race_load.py": (
        "download_table", "main", "raw_path", "stage_inputs", "validate_race_panel",
    ),
    "05_acs_quality_check.py": (
        "stage_inputs",
    ),
    "06_acs_filters_applied.py": (
        "main", "stage_inputs",
    ),
    "07b_tract_units.py": (
        "censoring_caps", "code_counts", "main", "pair_label", "read_unit_files",
        "size_distribution", "stage_inputs", "sum_covariates", "tract_units_path",
        "unit_aggregates", "unit_panel_path",
    ),
    "08_NRI.py": (
        "main", "verify",
    ),
    "09_SQ1_national.py": (
        "build_band_comparison", "build_benchmark_comparison",
        "build_cbo_premium_and_coverage_comparison", "build_context_table",
        "build_distribution_table", "build_illustrative_tables",
        "build_income_weighting_replication", "build_sample_audit", "build_unstable_ranking",
        "in_force_predicate_at", "load_matched_tracts", "main",
        "policy_level_premium_and_coverage", "producer_manifest", "report_band",
        "report_benchmarks", "report_context", "report_debug", "report_distribution",
        "report_h1", "report_header", "report_illustrations", "report_manifest",
        "report_robustness_pointer", "report_sample_and_definitions", "write_manifest",
    ),
    "09b_SQ1_robustness.py": (
        "build_summary", "concentration_ratios", "fiar_tract_filename",
        "load_and_validate_primary", "main", "primary_distribution_stat", "primary_estimate",
        "report_detail", "report_outputs", "report_stability", "report_validation",
        "report_warnings", "run_rob1b_income_vintage_tract_level", "run_rob2_no_contents",
        "run_rob3_policy_floor", "run_rob4_vintage_crosswalk", "run_rob5_concentration",
        "stage_inputs", "unmatched_tracts_filename", "write_manifest", "write_table",
    ),
    "09c_FIAR_response_link.py": (
        "build_link_panel", "compute_association", "compute_gradient",
        "spearman_permutation_pvalue", "weighted_bivariate_influence", "weighted_mean",
        "weighted_reset", "write_manifest",
    ),
    "09d_benchmark_appendix.py": (
        "assert_identical_samples", "build_benchmark_comparison", "build_distribution",
        "derive_conclusion", "load_primary", "load_robustness", "load_tract_year", "main",
        "report", "robustness_manifest_entries", "set_basis_from_primary_manifest",
        "write_manifest",
    ),
    "09e_income_basis_comparison.py": (
        "compare_one", "load_basis_year", "main", "report", "write_manifest",
    ),
    "10_SQ2_indicators.py": (
        "aggregate_indicators", "build_panel", "county_bootstrap", "income_group_tests", "main",
        "margin_decomposition", "morans_i_county_block", "sample_mask", "tract_level_indicators",
        "unit_harmonize", "write_run_manifest", "zone_composition", "zone_expr_sql",
        "zone_extensions", "zone_premium_drift", "zone_tercile_matrix",
    ),
    "10_SQ2_threshold.py": (
        "accepted_set_components", "apply_outcome_base_filters", "assign_h3_verdict",
        "build_analysis_frame", "build_base_panel", "build_candidate_comparison",
        "build_h3_summary", "build_threshold_grid_hansen_trim", "compute_weak_id_flags",
        "drop_incomplete", "fiar_ratio_to_pct", "fit_null_model", "hbs_by_income_tercile",
        "intermediates_stem", "manifest_inputs", "outcome_ratio_to_pp", "prepare_cell_sample",
        "print_candidate_comparison", "print_hbs_report", "regime_relationship",
        "regime_residual_diagnostics", "regime_vif_table", "resolve_out_dirs", "run_h3_analysis",
        "unit_file_paths",
    ),
    "10b_SQ2_robustness.py": (
        "assign_h2_verdict", "main", "run_robustness",
    ),
    "10d_SQ2_regime_coefficients.py": (
        "main", "manifest_read_paths",
    ),
    "10e_SQ2_slopes.py": (
        "manifest_input_paths",
    ),
    "11_SQ3_equity.py": (
        "add_controls", "add_poverty_forms", "ame_scale", "build_tract_table",
        "coefficient_rows", "design", "diagnostic_errors", "draw_diagnostics", "draw_h7",
        "draw_share_panels", "h4_curve_note", "load_unit_table", "main", "marginal_effect_rows",
        "max_coverage_share", "model_controls", "policy_counts_2024", "quadratic_total_ame",
        "role", "run_years", "safe_div", "select_sample", "unit_panel_relpath",
    ),
    "11b_SQ3_coverage_gaps.py": (
        "build_tract_frame", "counts_table", "draw_states", "logit_table", "main",
        "profile_table", "state_table",
    ),
    "11c_SQ3_group_means.py": (
        "assign_tercile", "bin_counts", "bin_rows", "bins_note", "ci_note", "clip_limits",
        "cluster_mean", "cut_note", "draw_bins", "draw_lowess", "draw_majority", "draw_terciles",
        "group_name", "initial_edges", "lowess_curve", "lowess_note", "lowess_rows", "main",
        "majority_rows", "mean_row", "panel_name", "panels_note", "period_note", "sign",
        "tercile_cuts", "tercile_rows", "universe_name",
    ),
    "13_figures.py": (
        "Figure.output", "assert_unmatched_categories_supported", "cluster_mean_ci",
        "draw_acs_mismatch_by_state", "draw_fiar_response", "draw_income_distribution_national",
        "draw_income_vs_fiar", "draw_income_vs_fiar_by_contents", "draw_indicators_by_tercile",
        "draw_premium_map", "draw_state_share_bars", "h3_verdict_insufficient", "in_this_run",
        "main", "raw_bins", "run", "sq2_threshold_module", "unmet_inputs", "year_color",
    ),
    "14_casestudies.py": (
        "OutputManifest.add", "OutputManifest.rel_items", "ci_excludes_zero",
        "compute_fiar_results", "compute_flood_risk_results", "compute_state_fiar_levels",
        "compute_state_rank_levels_ci", "describe_state_flood_risk_profile", "dyn_fl_az_tests",
        "fmt_ci", "fmt_dollar", "fmt_rank", "fmt_signed", "is_debug_report", "is_full_report",
        "load_fiar_by_year", "print_fiar_section", "print_final_summary",
        "print_flood_risk_section", "print_indicator_section", "print_key_result", "print_note",
        "print_output_manifest", "print_report_title", "print_section", "print_subsection",
        "significance_label", "significant_yes_no", "threshold_existence_conclusion",
    ),
    "14b_casestudies_robustness.py": (
        "compute_tsunami_robustness", "print_tsunami_robustness_section",
    ),
    "15_nfip_long_run_policy_count.py": (
        "OpenFemaClient.count", "OpenFemaClient.save", "OpenFemaClient.snapshot",
        "counting_unit_diagnostic", "gate_verdicts", "load_sfh_cpi", "local_series", "main",
        "month_windows", "monthly_effective_completeness", "national_from_jurisdictions",
        "portfolio_gap_note", "sfh_analysis_medians", "sfh_portfolio_reference",
        "sfh_portfolio_table", "sfh_premium_table", "sfh_safety_and_premium", "sfh_safety_check",
        "write_diagnostic_figure", "write_sfh_portfolio_figure", "write_sfh_premium_figure",
    ),
    "audit_reproducibility.py": (
        "audit_stage_features", "audit_staleness", "main", "report",
    ),
    "c20_measure_pins.py": (
        "frozen_block", "main", "pins_block",
    ),
    "c20_rescue_code_diagnostic.py": (
        "main",
    ),
    "conftest.py": (
        "pytest_sessionstart",
    ),
    "core_geo.py": (
        "build_ct_tract_map", "ct_tract_map", "format_ct_report", "geoid", "join_tracts",
        "successor_rescue",
    ),
    "core_io.py": (
        "RunContext.as_pass_block", "RunContext.is_primary", "RunContext.years", "Tee.close",
        "Tee.flush", "Tee.write", "apply_filter", "environment_info", "figure_hashes",
        "file_provenance", "git_state", "input_record", "load_sibling", "primary_reads_extra",
        "primary_years", "provenance_block", "recorded_input_hashes", "run_root",
        "stage_manifest",
    ),
    "cpi_u_fetch.py": (
        "main", "user_agent",
    ),
    "create_test_sample.py": (
        "main",
    ),
    "d2_author_steps.py": (
        "ledger_on", "ledger_retire", "read", "repin", "replace_once", "sha256", "write",
    ),
    "d2_label_diff.py": (
        "as_float", "git", "main", "modified_tables", "same_number", "show",
    ),
    "helpers.py": (
        "empty_container_paths",
    ),
    "io_index.py": (
        "data_flow_md", "drift", "main", "mermaid", "module_docstring_lines", "readers",
        "tracked",
    ),
    "labels.py": (
        "abbr", "cap", "definition", "label", "name", "period", "tercile", "text_height", "tick",
        "title", "wrap",
    ),
    "nfip_universes.py": (
        "explore_filter_sql", "occupancy_predicate", "rule_set",
    ),
    "nfip_v2_provenance_pull.py": (
        "main", "parquet_schema_map", "sha256_file",
    ),
    "raw_inputs_provenance_fetch.py": (
        "fetch_nri", "fetch_relationship", "main", "sha256_bytes", "write_markdown",
    ),
    "sfh_denominator_fetch_b25032.py": (
        "fetch_year", "main",
    ),
    "snapshot_2025_feasibility_build.py": (
        "add", "main",
    ),
    "sq1_core.py": (
        "band_comparison_metrics", "basis_paths", "benchmark_direction",
        "benchmark_effect_sizes", "benchmark_inferential_status", "benchmark_inside_ci",
        "central_mass_percentiles", "fiar_formulas", "percentile_ci", "sample_definition",
        "share_above_keys", "weighted_share_above", "weighted_share_within",
    ),
    "sq2_build_durlauf_johnson.py": (
        "apply_hansen_filters", "build", "load_raw", "main",
    ),
    "sq2_cap_diagnostic.py": (
        "cap_bin", "main", "make_figure",
    ),
    "sq2_core.py": (
        "aggregate_outcome_year_ct_harmonised", "holm_pvalues", "indicators_from_component_sums",
        "mwu_normal_approx", "rollup_geo", "rows_by_group", "state_county_bootstrap",
    ),
    "sq2_dii_diagnostic.py": (
        "binned_means", "main", "make_figure",
    ),
    "sq2_eta_diagnostics.py": (
        "load_outcome", "main", "make_figure", "nadaraya_watson_eta",
    ),
    "sq2_hls.py": (
        "build_hls_grid", "cell_mandatory_points", "cv_grid", "load_mandatory_points",
        "panel_input_paths", "threshold_design",
    ),
    "sq2_hls_diagnostics.py": (
        "draw_eta", "e7_grids", "e8_cells", "main", "run_e7", "run_e8", "run_e9", "run_e9_cell",
        "sc_write", "scale_comparison_main", "sha256_of", "validate", "write_artefact",
    ),
    "sq2_hls_mc.py": (
        "assert_delta_literals", "bootstrap_grid", "cell_seed", "estimation_grid", "run_cell",
    ),
    "sq2_segmented.py": (
        "analyse_cell", "build_table", "lr_set_components", "main", "search_range",
    ),
    "sq2_slopes.py": (
        "accepted_set_for_cell", "assert_matches_committed_panel", "assert_tau_hat_pin",
        "cell_design", "cell_key", "component_ids", "second_threshold_for_cell",
        "slopes_over_set_for_cell", "summarise_cell",
    ),
    "sq2_trim_diagnostic.py": (
        "build_profile", "deepest_local_minima", "load_panel", "main", "make_figure",
        "sse_profile", "trim_ladder_row",
    ),
    "sq2_validate_hansen.py": (
        "block_blocked", "block_estimation_split1", "block_existence", "build_validation_table",
        "hansen_design", "main", "main_validation", "run", "run_validation_artefact",
    ),
    "test_09b_upstream_alignment.py": (
        "con", "primary", "topology",
    ),
    "test_acs_data_load.py": (
        "acs",
    ),
    "test_counting_unit_cap_check.py": (
        "b03",
    ),
    "test_d2_author_steps.py": (
        "ledger", "steps",
    ),
    "test_figures_full_run.py": (
        "fig",
    ),
    "test_figures_premium_income.py": (
        "fig",
    ),
    "test_figures_registry.py": (
        "fig",
    ),
    "test_hansen_replication.py": (
        "design", "tr",
    ),
    "test_nfip_long_run_policy_count.py": (
        "mod", "mod_index_base", "series", "source", "synth_result",
    ),
    "test_nfip_sfh_median_premium.py": (
        "extract", "mod",
    ),
    "test_nfip_sfh_portfolio.py": (
        "extract", "mod",
    ),
    "test_nfip_v2_provenance_pull.py": (
        "good_doc", "good_entry",
    ),
    "test_raw_inputs_provenance_fetch.py": (
        "frame", "verdicts",
    ),
    "test_regression_counting_unit.py": (
        "read_audit", "read_fiar_tract",
    ),
    "test_sq2_candidates.py": (
        "cand", "pov_missing", "summary", "tr",
    ),
    "test_sq2_cap_diagnostic.py": (
        "cap_2023", "diag",
    ),
    "test_sq2_cleanup.py": (
        "tr",
    ),
    "test_sq2_controls.py": (
        "summary", "tr",
    ),
    "test_sq2_dii_diagnostic.py": (
        "diag", "frozen_dii", "sensitivity", "sq2_core",
    ),
    "test_sq2_eta_diagnostics.py": (
        "mod",
    ),
    "test_sq2_intermediates.py": (
        "fig_src", "proc_dir", "summary", "tr",
    ),
    "test_sq2_iut.py": (
        "summary", "tr",
    ),
    "test_sq2_regime_coefficients.py": (
        "coefs", "means", "mod", "summary", "tr",
    ),
    "test_sq2_slopes.py": (
        "hls_mod", "threshold_mod",
    ),
    "test_sq2_trim_diagnostic.py": (
        "stage", "summary",
    ),
    "test_stage07_repair.py": (
        "acs_frame", "crosswalk",
    ),
    "test_stage_declarations.py": (
        "tr",
    ),
    "test_vintage_topology.py": (
        "eq_method", "fixture_crosswalk",
    ),
}
# --- end D4.5 ---

# The approved lists of each batch, keyed by its anchor (a commit-hash prefix).
BATCHES: dict[str, dict[str, dict]] = {
    "5f60330": {"docstrings": DOCSTRING_EDITS, "strings": STRING_EDITS,
                "defs": DELETED_DEFS, "nondefs": {}},
    "4246338": {"docstrings": D31_DOCSTRING_EDITS, "strings": D31_STRING_EDITS,
                "defs": D31_DELETED_DEFS, "nondefs": D31_NONDEF_DELETIONS},
    "917d6f7": {"docstrings": D32_DOCSTRING_EDITS, "strings": D32_STRING_EDITS,
                "defs": D32_DELETED_DEFS, "nondefs": D32_NONDEF_DELETIONS,
                "moves": D32_NONDEF_MOVES},
    "4433e6e": {"docstrings": D33_DOCSTRING_EDITS, "strings": D33_STRING_EDITS,
                "defs": D33_DELETED_DEFS, "nondefs": D33_NONDEF_DELETIONS},
    "9962dc4": {"docstrings": D34_DOCSTRING_EDITS, "strings": D34_STRING_EDITS,
                "defs": D34_DELETED_DEFS, "nondefs": D34_NONDEF_DELETIONS},
    "aa843b1": {"docstrings": {}, "strings": {},
                "defs": D35_DELETED_DEFS, "nondefs": D35_NONDEF_DELETIONS,
                "containers": D35_CONTAINER_DELETIONS, "renames": D35_RENAMES,
                "replaced": D35_REPLACED, "added": D35_NONDEF_ADDED,
                "stmts": D35_STMT_DELETIONS, "reimported": D35_REIMPORTED,
                "split_imports": True},
    "e56a0be": {"docstrings": CL412_DOCSTRING_EDITS, "strings": {},
                "defs": {}, "nondefs": CL412_NONDEF_DELETIONS,
                "renames": CL412_RENAMES, "added": CL412_NONDEF_ADDED,
                "stmts": CL412_STMT_DELETIONS, "substitutions": CL412_SUBSTITUTIONS,
                "moved_in": CL412_MOVED_IN, "replaced": CL412_REPLACED,
                "new_defs": CL412_NEW_DEFS, "split_imports": True},
    # D4.6 (anchor 5764061): the INPUTS / OUTPUTS fields of the stage headers,
    # i.e. module docstrings only - nothing approved, every check runs bare.
    "5764061": {"docstrings": {}, "strings": {}, "defs": {}, "nondefs": {}},
    # D4.8b (anchor a83b441): the headers the run_d48 manifests changed - module
    # docstrings only, nothing approved.
    "a83b441": {"docstrings": {}, "strings": {}, "defs": {}, "nondefs": {}},
    # D4.5 (anchor 38d8f4d): docstrings only (D45_DOCSTRING_EDITS).
    "38d8f4d": {"docstrings": D45_DOCSTRING_EDITS, "strings": {}, "defs": {},
                "nondefs": {}},
}


def _batch(anchor: str) -> dict[str, dict]:
    for key, lists in BATCHES.items():
        if anchor.startswith(key) or key.startswith(anchor):
            return lists
    raise SystemExit(f"no approved lists for anchor {anchor!r}; known: {sorted(BATCHES)}")


def _git_show(repo: str, anchor: str, rel: str) -> str:
    return subprocess.run(["git", "show", f"{anchor}:{rel}"], cwd=repo, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def _is_doc(stmt: ast.stmt) -> bool:
    return (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str))


def _walk_defs(node: ast.AST, prefix: str = ""):
    """(qualname, node) for every def/class inside *node*, depth-first."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            q = f"{prefix}{child.name}"
            yield q, child
            yield from _walk_defs(child, q + ".")
        else:
            yield from _walk_defs(child, prefix)


def _reverse_strings(node: ast.AST, qual_top: str, edits) -> int:
    """Replace approved NEW literals by OLD inside the def they belong to."""
    hits = 0
    scopes = [(qual_top, node)] + [(f"{qual_top}.{q}", n) for q, n in _walk_defs(node)] \
        if qual_top != "<module>" else [("<module>", node)]
    for where, old, new in edits:
        for q, n in scopes:
            if q != where:
                continue
            for c in ast.walk(n):
                if isinstance(c, ast.Constant) and c.value == new:
                    c.value = old
                    hits += 1
    return hits


def _dump(node: ast.AST, strip: str, keep_doc_for: set[str], qual_top: str) -> str:
    n = ast.parse(ast.unparse(node)).body[0]
    targets = [(qual_top, n)] + [(f"{qual_top}.{q}", c) for q, c in _walk_defs(n)] \
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else []
    for q, c in targets:
        drop = strip == "all" or (strip == "listed" and q in keep_doc_for)
        if drop and c.body and _is_doc(c.body[0]):
            c.body = c.body[1:] or [ast.Pass()]
    return ast.dump(n, include_attributes=False)


def _split(text: str, rel: str, edits, reverse: bool):
    body = ast.parse(text).body
    if body and _is_doc(body[0]):
        body = body[1:]
    applied = 0
    if reverse:
        for node in body:
            q = node.name if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else "<module>"
            mine = [e for e in edits if e[0] == q or e[0].startswith(q + ".")]
            if q == "<module>":
                mine = [e for e in edits if e[0] == "<module>"]
            applied += _reverse_strings(node, q, mine)
    defs = {n.name: n for n in body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    rest = [n for n in body if not isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    return defs, rest, applied


def _code_text(path: str) -> str:
    """The file with comments and string tokens blanked (code text only)."""
    src = Path(path).read_text(encoding="utf-8", errors="replace")
    out = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type not in (tokenize.COMMENT, tokenize.STRING):
                out.append(tok.string)
    except (tokenize.TokenError, IndentationError):
        return src
    return " ".join(out)


def _references(repo: str, name: str) -> list[str]:
    hits = []
    pat = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])")
    for d in ("src", "tests", "scripts"):
        for dp, dns, fs in os.walk(os.path.join(repo, d)):
            dns[:] = [x for x in dns if x != "__pycache__"]
            for f in fs:
                if f.endswith(".py"):
                    p = os.path.join(dp, f)
                    if pat.search(_code_text(p)):
                        hits.append(os.path.relpath(p, repo).replace(os.sep, "/"))
    return hits


def _own_definition(repo: str, ref: str, name: str, rel: str) -> bool:
    """True when *ref* defines its OWN top-level def/class *name* and does not
    load the module *rel*: its uses are of its own copy, not of the deleted one
    (03, 06, 07 and 10 each define an apply_filter)."""
    text = Path(os.path.join(repo, ref)).read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(text)
    if not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
               and n.name == name for n in tree.body):
        return False
    stem = os.path.splitext(os.path.basename(rel))[0]
    return not any(isinstance(c, ast.Call) and any(
        isinstance(a, ast.Constant) and isinstance(a.value, str)
        and a.value.endswith(stem + ".py") for a in c.args) for c in ast.walk(tree))


def _bound(stmt: ast.stmt) -> set[str]:
    """The plain names an assignment statement, or a one-name import, binds
    (empty for anything else)."""
    if isinstance(stmt, (ast.Import, ast.ImportFrom)) and len(stmt.names) == 1:
        a = stmt.names[0]
        return {a.asname or a.name.split(".")[0]}
    if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
        return set()
    targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
    return {t.id for t in targets if isinstance(t, ast.Name)}


def _is_main_guard(stmt: ast.stmt) -> bool:
    return isinstance(stmt, ast.If) and "__main__" in ast.unparse(stmt.test)


def _drop_nondefs(rest: list[ast.stmt], names: set[str]) -> tuple[list[ast.stmt], set[str]]:
    """*rest* without the module-level assignments of *names* and without the
    lines of the main guard that rebind them; also the names actually found."""
    kept, found = [], set()
    for stmt in rest:
        b = _bound(stmt)
        if b and b <= names:
            found |= b
            continue
        if _is_main_guard(stmt):
            body = []
            for inner in stmt.body:
                ib = _bound(inner)
                if ib and ib <= names:
                    found |= ib
                    continue
                body.append(inner)
            stmt.body = body
        kept.append(stmt)
    return kept, found


def _one_name_imports(rest: list[ast.stmt]) -> list[ast.stmt]:
    """*rest* with every multi-name import split into one import per name."""
    out: list[ast.stmt] = []
    for stmt in rest:
        if isinstance(stmt, ast.Import) and len(stmt.names) > 1:
            out += [ast.Import(names=[a]) for a in stmt.names]
        elif isinstance(stmt, ast.ImportFrom) and len(stmt.names) > 1:
            out += [ast.ImportFrom(module=stmt.module, names=[a], level=stmt.level)
                    for a in stmt.names]
        else:
            out.append(stmt)
    return out


def _find_def(defs: dict[str, ast.AST], qual: str):
    """The def/class node *qual* ("name" or "Class.member...") in *defs*."""
    top, _, rest = qual.partition(".")
    node = defs.get(top)
    if node is None or not rest:
        return node
    for q, c in _walk_defs(node):
        if q == rest:
            return c
    return None


def _delete_stmt(node: ast.AST, text: str) -> bool:
    """Remove the first statement inside *node* whose unparse is *text*; a *text*
    of the form "<name> = ..." removes the first assignment binding <name>."""
    m = re.fullmatch(r"(\w+) = \.\.\.", text)
    for parent in ast.walk(node):
        for field in ("body", "orelse", "finalbody"):
            seq = getattr(parent, field, None)
            if isinstance(seq, list):
                for i, s in enumerate(seq):
                    if isinstance(s, ast.stmt) and (
                            (m and _bound(s) == {m.group(1)})
                            or (not m and ast.unparse(s) == text)):
                        del seq[i]
                        return True
    return False


class _Substitute(ast.NodeTransformer):
    """Replace every node equal (ast.dump) to *old* by a copy of *new*. Applied to
    the ANCHOR tree, so an approved `old -> new` rewrite of a reference compares
    equal; anything else that changed still shows."""

    def __init__(self, old: str, new: str) -> None:
        o, n = ast.parse(old).body[0], ast.parse(new).body[0]
        self.old = ast.dump(o.value if isinstance(o, ast.Expr) else o)
        self.new = n.value if isinstance(n, ast.Expr) else n
        self.hits = 0

    def visit(self, node: ast.AST) -> ast.AST:
        if ast.dump(node) == self.old:
            self.hits += 1
            return ast.parse(ast.unparse(self.new)).body[0] if isinstance(
                self.new, ast.stmt) else ast.parse(ast.unparse(self.new), mode="eval").body
        return super().visit(node)


def _delete_entries(rest: list[ast.stmt], name: str, keys: tuple[str, ...]) -> int:
    """Delete *keys* from the container constant bound to *name*; the count."""
    gone = 0
    for stmt in rest:
        if name not in _bound(stmt):
            continue
        v = stmt.value
        if isinstance(v, ast.Dict):
            keep = [(k, x) for k, x in zip(v.keys, v.values, strict=True)
                    if not (isinstance(k, ast.Constant) and k.value in keys)]
            gone += len(v.keys) - len(keep)
            v.keys, v.values = [k for k, _ in keep], [x for _, x in keep]
        elif isinstance(v, (ast.Tuple, ast.List)):
            def hit(e):
                if isinstance(e, ast.Constant):
                    return e.value in keys
                return (isinstance(e, (ast.Tuple, ast.List)) and e.elts
                        and isinstance(e.elts[0], ast.Constant) and e.elts[0].value in keys)
            keep = [e for e in v.elts if not hit(e)]
            gone += len(v.elts) - len(keep)
            v.elts = keep
    return gone


def _module_references(repo: str, rel: str, new_text: str, name: str) -> list[str]:
    """Where a deleted NON-def name is still used: any Name node in its own module,
    and any `<x>.name` attribute in a file that loads the module."""
    hits = []
    if any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(ast.parse(new_text))):
        hits.append(rel)
    stem = os.path.splitext(os.path.basename(rel))[0]
    for d in ("src", "tests", "scripts"):
        for dp, dns, fs in os.walk(os.path.join(repo, d)):
            dns[:] = [x for x in dns if x != "__pycache__"]
            for f in fs:
                p = os.path.join(dp, f)
                if not f.endswith(".py") or os.path.abspath(p) == os.path.abspath(
                        os.path.join(repo, rel)):
                    continue
                text = Path(p).read_text(encoding="utf-8", errors="replace")
                if stem not in text:
                    continue
                # "loads the module": its file name is a string argument of a call
                # (load_sibling, os.path.join, spec_from_file_location, ...); a
                # mention in prose or in a producer label is not a load.
                if not any(isinstance(c, ast.Call) and any(
                        isinstance(a, ast.Constant) and isinstance(a.value, str)
                        and a.value.endswith(stem + ".py") for a in c.args)
                        for c in ast.walk(ast.parse(text))):
                    continue
                # Conservative: any `<x>.name` in a file that loads the module counts,
                # except an instance or class attribute (self./cls.), which cannot be
                # the module's global; so does the name as a string ARGUMENT of
                # setattr/getattr/hasattr/delattr (monkeypatch.setattr included),
                # the way a global is reached by name. A literal elsewhere (e.g.
                # globals()["ALLOW_DIRTY"] in that file's own guard) is its own.
                tree = ast.parse(text)
                byname = ("setattr", "getattr", "hasattr", "delattr")
                named = {id(a) for c in ast.walk(tree) if isinstance(c, ast.Call)
                         and (getattr(c.func, "id", None)
                              or getattr(c.func, "attr", None)) in byname
                         for a in c.args}
                # A `<module>.name` on a plainly IMPORTED module is that module's
                # global, not the deleted one (CL-4.12: nfip_universes.DEDUCTIBLE_USD
                # in a file that also loads 09c, whose copy was deleted).
                imported = {a.asname or a.name.split(".")[0] for c in ast.walk(tree)
                            if isinstance(c, ast.Import) for a in c.names}
                for n in ast.walk(tree):
                    if (isinstance(n, ast.Constant) and n.value == name
                            and id(n) in named) or (
                            isinstance(n, ast.Attribute) and n.attr == name
                            and not (isinstance(n.value, ast.Name)
                                     and n.value.id in ("self", "cls", *imported))):
                        hits.append(os.path.relpath(p, repo).replace(os.sep, "/"))
                        break
    return hits


def prove(repo: str, anchor: str, rel: str) -> tuple[bool, str]:
    """Checks A-C for one file against *anchor*; (passed, the printed result line)."""
    base = os.path.basename(rel)
    lists = _batch(anchor)
    old_text = _git_show(repo, anchor, rel)
    new_text = Path(os.path.join(repo, rel)).read_text(encoding="utf-8")
    s_edits = lists["strings"].get(base, ())
    d_edits = set(lists["docstrings"].get(base, ()))
    deleted = set(lists["defs"].get(base, ()))
    nondel = set(lists["nondefs"].get(base, ()))
    moves = set(lists.get("moves", {}).get(base, ()))

    renames = lists.get("renames", {}).get(base, {})
    replaced = tuple(lists.get("replaced", {}).get(base, ()))
    added = tuple(lists.get("added", {}).get(base, ()))
    stmts = tuple(lists.get("stmts", {}).get(base, ()))
    containers = lists.get("containers", {}).get(base, {})
    reimported = set(lists.get("reimported", {}).get(base, ()))

    old_defs, old_rest, _ = _split(old_text, rel, (), False)
    new_defs, new_rest, applied = _split(new_text, rel, s_edits, True)
    fails: list[str] = []
    notes: list[str] = []
    if lists.get("split_imports"):
        old_rest, new_rest = _one_name_imports(old_rest), _one_name_imports(new_rest)
    for old_x, new_x in lists.get("substitutions", {}).get(base, ()):
        sub = _Substitute(old_x, new_x)
        old_defs = {k: sub.visit(v) for k, v in old_defs.items()}
        old_rest = [sub.visit(s) for s in old_rest]
        if not sub.hits:
            fails.append(f"approved substitution {old_x!r} -> {new_x!r} not in the anchor file")
        notes.append(f"  substituted     {base}: {old_x} -> {new_x} ({sub.hits}x)")
    for src_rel, name in lists.get("moved_in", {}).get(base, ()):
        src = [s for s in _one_name_imports(ast.parse(_git_show(repo, anchor, src_rel)).body)
               if name in _bound(s)]
        hit = [s for s in new_rest if src and ast.dump(s) == ast.dump(src[0])]
        if len(src) != 1 or not hit:
            fails.append(f"moved-in {name} from {src_rel}: not identical to the anchor's")
        else:
            new_rest = [s for s in new_rest if s is not hit[0]]
            notes.append(f"  moved in        {base}: {name} from {src_rel} (identical)")
    for old_q, new_name in sorted(renames.items()):
        node = _find_def(old_defs, old_q)
        if node is None:
            fails.append(f"approved rename {old_q} not in the anchor file")
            continue
        top, _, member = old_q.partition(".")
        node.name = new_name
        if not member:
            old_defs[new_name] = old_defs.pop(top)
        new_q = old_q.rpartition(".")[0] + "." + new_name if member else new_name
        if _find_def(new_defs, new_q) is None:
            fails.append(f"renamed {old_q} -> {new_name}: {new_q} not defined")
        old_leaf = old_q.rpartition(".")[2]
        refs = [r for r in _references(repo, old_leaf)
                if not _own_definition(repo, r, old_leaf, rel)]
        if refs:
            fails.append(f"D: renamed-away {old_leaf} still referenced in {', '.join(refs)}")
        notes.append(f"  renamed         {base}: {old_q} -> {new_name}")
    for q, text in stmts:
        node = _find_def(old_defs, q)
        if node is None or not _delete_stmt(node, text):
            fails.append(f"approved statement deletion in {q} not found: {text!r}")
        else:
            notes.append(f"  deleted stmt    {base}: {q}: {text}")
    for name, keys in sorted(containers.items()):
        gone = _delete_entries(old_rest, name, keys)
        if gone != len(keys):
            fails.append(f"container {name}: {gone} of {len(keys)} approved entries found")
        for k in keys:
            notes.append(f"  deleted entry   {base}: {name}[{k!r}]")
    for text in added:
        hit = [s for s in new_rest if ast.unparse(s) == text]
        if not hit:
            fails.append(f"approved added statement not found: {text!r}")
        else:
            new_rest = [s for s in new_rest if s is not hit[0]]
            notes.append(f"  added non-def   {base}: {text}")
    for q_spec in replaced:
        # "name*": the signature was approved to change too (CL-4.12: a fixture
        # that now requests the shared conftest fixture); it is printed.
        sig = q_spec.endswith("*")
        q = q_spec.rstrip("*")
        o, n = _find_def(old_defs, q), _find_def(new_defs, q)
        if o is None or n is None:
            fails.append(f"replaced {q}: missing in the {'anchor' if o is None else 'new'} file")
            continue
        body = n.body[1:] if n.body and _is_doc(n.body[0]) else n.body
        notes.append(f"  replaced body   {base}: {q}"
                     + (f"({ast.unparse(n.args)})" if sig else "") + " -> "
                     + " / ".join(ast.unparse(s) for s in body))
        if sig:
            o.args = n.args
        for d in (o, n):
            d.body = [d.body[0]] if d.body and _is_doc(d.body[0]) else [ast.Pass()]
    for name in lists.get("new_defs", {}).get(base, ()):
        if name in old_defs or name not in new_defs:
            fails.append(f"approved new def {name}: already in the anchor or not added")
            continue
        new_defs = {k: v for k, v in new_defs.items() if k != name}
        notes.append(f"  new def         {base}: {name}")
    for what in sorted(moves):
        if what != "__main__":
            fails.append(f"unknown approved move {what!r}")
            continue
        guards = [s for s in old_rest if _is_main_guard(s)]
        if len(guards) != 1:
            fails.append(f"approved move {what}: {len(guards)} main guards "
                         f"in the anchor file")
        else:
            old_rest = [s for s in old_rest if s is not guards[0]] + guards
    if nondel:
        old_rest, found = _drop_nondefs(old_rest, nondel)
        for name in sorted(nondel - found):
            fails.append(f"approved non-def deletion {name} not in the anchor file")
        for name in sorted(nondel):
            refs = _module_references(repo, rel, new_text, name)
            if refs:
                fails.append(f"D: deleted non-def {name} still used in {', '.join(refs)}")
    if applied < len(s_edits):
        fails.append(f"only {applied} of {len(s_edits)} approved string edits found")
    for name in sorted(deleted):
        top, _, member = name.partition(".")
        if member:                        # a method / nested def of a top-level class
            cls = old_defs.get(top)
            hit = [c for c in (cls.body if cls else [])
                   if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                   and c.name == member]
            if not hit:
                fails.append(f"approved deletion {name} not in the anchor file")
            else:
                cls.body = [c for c in cls.body if c is not hit[0]]
            if top in new_defs and any(
                    isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                    and c.name == member for c in new_defs[top].body):
                fails.append(f"approved deletion {name} still defined")
        else:
            if name not in old_defs:
                fails.append(f"approved deletion {name} not in the anchor file")
            if name in new_defs:
                fails.append(f"approved deletion {name} still defined")
        if name in reimported:            # the def became an import of the shared copy
            if not any(name in _bound(s) for s in _one_name_imports(
                    ast.parse(new_text).body)):
                fails.append(f"reimported {name}: no import binds it")
            notes.append(f"  def -> import   {base}: {name}")
            continue
        refs = [r for r in _references(repo, member or name)
                if not _own_definition(repo, r, member or name, rel)]
        if refs:
            fails.append(f"D: deleted {name} still referenced in {', '.join(refs)}")
    old_keep = {k: v for k, v in old_defs.items() if k not in deleted}

    for label, strip in (("A", "all"), ("B", "listed")):
        o = {k: _dump(v, strip, d_edits, k) for k, v in old_keep.items()}
        n = {k: _dump(v, strip, d_edits, k) for k, v in new_defs.items()}
        for k in sorted(o.keys() - n.keys()):
            fails.append(f"{label}: missing {k}")
        for k in sorted(n.keys() - o.keys()):
            fails.append(f"{label}: added {k}")
        for k in sorted(o.keys() & n.keys()):
            if o[k] != n[k]:
                fails.append(f"{label}: changed {k}")
    o_c = [ast.dump(s, include_attributes=False) for s in old_rest]
    n_c = [ast.dump(s, include_attributes=False) for s in new_rest]
    if o_c != n_c:
        i = next((j for j, (x, y) in enumerate(zip(o_c, n_c, strict=False)) if x != y),
                 min(len(o_c), len(n_c)))
        fails.append(f"C: non-def sequence differs at position {i} "
                     f"(old {len(o_c)}, new {len(n_c)})")

    for f in fails:
        print(f"  FAIL {base}: {f}")
    for q in sorted(d_edits):
        print(f"  docstring edit  {base}: {q}")
    for q, old, new in s_edits:
        print(f"  string edit     {base}: {q}: {old[:60]!r} -> {new[:60]!r}")
    for name in sorted(deleted):
        print(f"  deleted         {base}: {name}")
    for name in sorted(nondel):
        print(f"  deleted non-def {base}: {name}")
    for what in sorted(moves):
        print(f"  moved non-def   {base}: {what} guard to the end of the file")
    for n in notes:
        print(n)
    verdict = "FAIL" if fails else "PASS"
    line = (f"D3 AST PROOF {base}: {verdict} - {len(new_defs)} defs, {len(n_c)} non-defs, "
            f"{len(deleted) + len(nondel)} deletion(s), {len(d_edits)} docstring edit(s), "
            f"{len(s_edits)} string edit(s)")
    print(line)
    return not fails, line


def main() -> int:
    """Prove every file named on the command line against --anchor; exit 0 on PASS."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+", help="paths relative to the repo, e.g. src/core_io.py")
    ap.add_argument("--anchor", default=ANCHOR)
    ap.add_argument("--repo", default=REPO)
    a = ap.parse_args()
    ok = True
    for rel in a.files:
        ok &= prove(a.repo, a.anchor, rel.replace("\\", "/"))[0]
    print(f"D3 AST PROOF: {'PASS' if ok else 'FAIL'} - {len(a.files)} file(s) against {a.anchor}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
