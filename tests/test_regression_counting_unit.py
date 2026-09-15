"""
tests/test_regression_counting_unit.py — the counting-unit correction
=====================================================================
Three things are tested, and they answer three different questions.

TEST 1  THE COUNTING UNIT DESCRIBES ITSELF  (rewritten 2026-09-15, D-CU)
        Do the canonical artefacts state the snapshot counting unit they were
        built under — in the ROB3 table, the regenerated year label, the tract
        files' counting_unit column and the SQ1 manifest? Read from the author's
        committed/produced canonical artefacts; no pipeline stage runs for it.

        HISTORY. Until the one re-freeze this was BACKWARDS COMPATIBILITY: with
        config.IN_FORCE_MODE = "window" the refactored 07 -> 09 -> 09b chain was
        run in a temporary root and had to reproduce the frozen pre-correction
        artefacts in tests/baseline/ exactly, which is what separated "the
        counting unit changed" from "something else changed too". That proof was
        made (2026-07-27 freeze) and stands for the refactor it tested. docs/
        decisions_sq1.md D-CU retires window mode permanently, so the reproduction
        is retired with it and kept as documented history, not a live expectation.

TEST 2  THE PREDICATE ITSELF
        Does 07_acs_nfip_match.in_force_predicate() generate the SQL it claims to,
        in both modes, with and without the cancellation clause, with and
        without a table alias — and does each variant select the record counts
        measured by 03b_counting_unit_diagnostic.py?

TEST 3  DIRECTION OF CHANGE
        With config.IN_FORCE_MODE = "snapshot", only DIRECTIONAL expectations
        are asserted (roughly half the records; RR 2.0 share at least 0.999; the
        tract median premium rises). Exact snapshot-mode SQ1 values are
        deliberately NOT asserted anywhere in this file: they are the results the
        thesis author has not yet seen, and a test that pinned them would turn a
        finding into a fixture.

ISOLATION
---------
Nothing here writes into output/ or data/. Each pipeline run happens in a fresh
temporary project root containing a copy of src/ and config.py (with the
counting-unit settings overridden) and hard links to the read-only input files.
The scripts derive their base directory from their own __file__, so they read
and write entirely inside that temporary root.

No network access is required or attempted.

RUNTIME
-------
The two pipeline runs dominate: expect several minutes. Both are session-scoped,
so each mode is run at most once per pytest session, and both are skipped
automatically when the processed input data are not present.

RUN
---
  pytest tests/test_regression_counting_unit.py -v
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import types

import numpy as np
import pandas as pd
import pytest

# =============================================================
# PATHS
# =============================================================
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TESTS_DIR)
SRC_DIR = os.path.join(REPO_ROOT, "src")
BASELINE_DIR = os.path.join(TESTS_DIR, "baseline")


def _load_core():
    """sq1_core, a normal import now that the shared library carries no pipeline
    number. Needed to anchor the exempted literature constants to their
    definitions."""
    if SRC_DIR not in sys.path:
        sys.path.insert(0, SRC_DIR)
    import sq1_core
    return sq1_core


core = _load_core()


def core_vintage_categories() -> tuple[str, ...]:
    """The unmatched-tract categories ROB4 audits, read from 09b rather than
    restated, so the test cannot disagree with the code about what a vintage
    classification is."""
    spec = importlib.util.spec_from_file_location(
        "sq1_rob_regression", os.path.join(SRC_DIR, "09b_SQ1_robustness.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)                                # type: ignore[union-attr]
    return tuple(mod.VINTAGE_CATEGORIES)

NFIP_ANALYSIS = os.path.join(REPO_ROOT, "data", "processed", "nfip_sfh_analysis.parquet")

# Read-only inputs the 07 -> 09 -> 09b chain needs. Hard-linked (never copied and
# never written) into the temporary project root.
INPUT_FILES: tuple[str, ...] = (
    "data/processed/nfip_sfh_analysis.parquet",
    "data/processed/acs_analysis_2023.parquet",
    "data/processed/acs_analysis_2024.parquet",
    "data/raw/acs_B19013_2023.parquet",
    "data/raw/acs_B19013_2024.parquet",
    # 07 runs Step D once per income basis, and each basis reads its own RAW
    # pre-filter parquet to tell a suppressed median apart from a tract-vintage
    # mismatch. B25119 is needed for the B25119_owner pass even though only the
    # B19013 artefacts are compared against the freeze — 07 exits non-zero if
    # any basis cannot run.
    "data/raw/acs_B25119_2023.parquet",
    "data/raw/acs_B25119_2024.parquet",
    "data/raw/tab20_tract20_tract10_natl.txt",
    # The Census 2022 Connecticut relationship file: the second half of the CT
    # legacy-county -> planning-region tract rename (core_geo). 07 declares it a
    # REQUIRED input and refuses to start without it, deliberately - a silently
    # skipped geography fix is what left every CT tract unmatched before
    # 2026-08-08 - so a reproduction run needs it exactly as the real run does.
    "data/raw/acs22_cousub22_tract22_st09.txt",
    "data/reference/acs_income_reference.csv",
    # The CPI-U annual averages. 09 and 09b read them through
    # core_io.load_cpi_u() and refuse to start without them: the deflator is a
    # version-controlled reference table, not a hardcoded dict, and there is
    # deliberately no fallback. A reproduction run needs the same table.
    "data/reference/cpi_u_reference.csv",
)

# =============================================================
# CONNECTICUT RESTORATION — the baseline predates it (2026-08-08)
# =============================================================
# 07 now renames Connecticut's legacy county-based tract GEOIDs to the 2022
# planning-region GEOIDs (core_geo), so CT tracts join the ACS universe instead
# of leaving through Step D as "ct_reorg". The SQ1 sample grew, and every frozen
# artefact computed over that sample legitimately moved.
#
# MEASURED, by running 07 in this test's own window mode with and without the
# rename on the live inputs (2026-08-08):
#
#     matched tracts 2023      40,052 -> 40,475   (+423, all Connecticut)
#     matched tracts 2024      40,039 -> 40,462   (+423, all Connecticut)
#     policy terms 2023     5,012,607 -> 5,043,009  (+30,402)
#     policy terms 2024     4,881,114 -> 4,910,960  (+29,846)
#     unmatched "ct_reorg"        866 -> 20       (both years combined)
#
#     unmatched "suppressed"      125 -> 125      unchanged
#     unmatched "territory"       330 -> 330      unchanged
#     unmatched "vintage"           3 -> 3        unchanged
#     unmatched "vintage_rescued" 7,100 -> 7,100  unchanged
#
# The four unchanged rows are the point: outside Connecticut the pipeline is
# bit-identical, which is why only the tables below are declared and the rest of
# the freeze still has to reproduce exactly.
#
# The 20 residual "ct_reorg" tracts (10 per year, 519 policy terms) are CT tracts
# whose NFIP records carry a 2010-VINTAGE tract code. Those have no
# planning-region identity, so the rename does not apply to them and they are
# left where they were; see core_geo and the diagnostic report.
#
# WHY xfail(strict) AND NOT skip OR A RE-FREEZE. A skip would hide a genuine
# regression in these tables forever. A re-freeze is the author's to perform,
# from a canonical run in her own environment — the same rule the SQ2 smoke guard
# follows. strict=True means that the moment the baseline IS re-frozen these
# tests XPASS, the suite fails, and this whole block has to be deleted. It cannot
# be left behind by accident.
CT_RESTORATION_REASON: str = (
    "frozen before the Connecticut geography fix (2026-08-08): 07 now renames "
    "legacy CT tract GEOIDs to their planning-region GEOIDs, adding 423 CT "
    "tracts per year to the SQ1 sample. Re-freeze from a canonical run and "
    "delete CT_RESTORATION_* from this file."
)

# Frozen tables computed over the national tract sample, which now includes
# Connecticut. Every OTHER table in BASELINE_TABLES still reproduces exactly and
# is deliberately not listed.
CT_RESTORATION_TABLES: frozenset[str] = frozenset({
    "tables/sq1/primary/01_sample_and_rr2_audit.csv",
    "tables/sq1/primary/02_fiar_distribution_2024.csv",
    "tables/sq1/primary/03_benchmark_comparison_2024.csv",
    "tables/sq1/primary/05_context_change_2023_2024.csv",
    "tables/sq1/primary/06_fiar_percentiles_by_year.csv",
    "tables/sq1/primary/07_burden_band_comparison_2024.csv",
    "tables/sq1/illustrative/top_fiar_tracts_2024.csv",
    "tables/sq1/diagnostics/sample_attrition_reconciliation.csv",
    "tables/sq1/robustness/r01_income_vintage.csv",
    "tables/sq1/robustness/r03_minimum_policy_floor.csv",
    "tables/sq1/robustness/r05_upper_tail_concentration.csv",
})

# The tract files themselves: 423 more rows per year.
CT_RESTORATION_PARQUETS: frozenset[str] = frozenset({
    "fiar_tract_2023.parquet",
    "fiar_tract_2024.parquet",
})


# =============================================================
# VINTAGE-RESCUE REPAIR — the baseline predates it too (2026-08-08)
# =============================================================
# 07 now reconstructs a retired 2010 tract's ACS income ONLY where the official
# Census relationship makes the reconstruction exact: one_to_one or pure_split,
# where the 2020 successors partition the legacy tract with no gap and no
# overlap. A merge or many_to_many tract — where a successor also contains
# another 2010 tract — is excluded as "vintage_requires_allocation", because
# using it would mean splitting that successor between its predecessors and this
# project has no allocation rule.
#
# MEASURED on the live inputs in canonical snapshot mode (2026-08-08), so the
# counts below are POLICIES IN FORCE:
#
#                                   2023       2024
#   vintage candidates             1,734      1,713
#     one_to_one                       2          2
#     pure_split                     656        647
#     merge                           61         61
#     many_to_many                 1,015      1,003
#     unmapped                         0          0
#   reconstructed (exact)            658        649    (31,980 / 8,275)
#   excluded, requires allocation  1,076      1,064    (63,416 / 16,279)
#
#   matched tract file            26,591 -> 25,519   (2023)
#                                 26,560 -> 25,502   (2024)
#
# The shrinkage is the exclusion, not a loss of NFIP records: every excluded
# tract is still in fiar_unmatched_tracts_B19013.csv with its topology, and the
# Step-D ENTRY total of policies in force is unchanged to the record
# (2,349,037 in 2023, 2,326,351 in 2024, difference exactly 0).
#
# Directly matched rows are bit-identical before and after: 24,861 rows in 2023
# and 24,853 in 2024, same row set, same row order, maximum absolute numeric
# difference 0.0 across n_policies, mean_premium, median_premium,
# share_with_contents, share_RR2, median_hh_income and hh_total. That is why
# only the table below is declared and the rest of the freeze still has to
# reproduce exactly.
#
# Same reasoning as CT_RESTORATION_* above for why this is xfail(strict) and not
# a skip or a re-freeze: a skip would hide a real regression here forever, and
# re-freezing is the author's after a canonical run.
VINTAGE_REPAIR_REASON: str = (
    "frozen before the vintage-rescue repair (2026-08-08): 07 now reconstructs "
    "a retired 2010 tract only where the Census relationship is an exact "
    "partition, excluding 1,076 (2023) / 1,064 (2024) merge and many_to_many "
    "tracts that would need an allocation rule. Re-freeze from a canonical run "
    "and delete VINTAGE_REPAIR_* from this file."
)

# Frozen tables whose numbers move because the SQ1 sample no longer contains the
# allocation-requiring tracts. Every OTHER table not already listed under
# CT_RESTORATION_TABLES still reproduces exactly and is deliberately not here.
VINTAGE_REPAIR_TABLES: frozenset[str] = frozenset({
    "tables/sq1/illustrative/top_premium_tracts_2024.csv",
})


# The artefacts frozen by tests/baseline/ (see its README).
BASELINE_TABLES: tuple[str, ...] = (
    "tables/sq1/primary/01_sample_and_rr2_audit.csv",
    "tables/sq1/primary/02_fiar_distribution_2024.csv",
    "tables/sq1/primary/03_benchmark_comparison_2024.csv",
    "tables/sq1/primary/04_h1_summary_2024.csv",
    "tables/sq1/primary/05_context_change_2023_2024.csv",
    "tables/sq1/primary/06_fiar_percentiles_by_year.csv",
    "tables/sq1/primary/07_burden_band_comparison_2024.csv",
    "tables/sq1/illustrative/top_fiar_tracts_2024.csv",
    "tables/sq1/illustrative/top_premium_tracts_2024.csv",
    "tables/sq1/diagnostics/sample_attrition_reconciliation.csv",
    "tables/sq1/diagnostics/top_fiar_tracts_2024_no_policy_floor_UNSTABLE.csv",
    "tables/sq1/robustness/r01_income_vintage.csv",
    "tables/sq1/robustness/r02_no_contents_coverage_subsample.csv",
    "tables/sq1/robustness/r03_minimum_policy_floor.csv",
    "tables/sq1/robustness/r04_vintage_crosswalk_audit.csv",
    "tables/sq1/robustness/r04_vintage_crosswalk_tract_diagnostic.csv",
    "tables/sq1/robustness/r05_upper_tail_concentration.csv",
    "tables/sq1/robustness/r06_robustness_summary.csv",
)
BASELINE_PARQUETS: tuple[str, ...] = ("fiar_tract_2023.parquet", "fiar_tract_2024.parquet")

# The frozen files above keep the names they were frozen under. 07/09 now write
# one set per INCOME BASIS (matched_tract_{basis}_{year}, fiar_tract_{basis}_{year}),
# so a frozen name maps to the PRIMARY basis's produced name. B19013 is that
# basis: it is the denominator the frozen artefacts were built on.
REGRESSION_INCOME_BASIS: str = "B19013"


def produced_parquet_name(baseline_name: str) -> str:
    """Map a frozen baseline filename to the filename the pipeline writes today."""
    return baseline_name.replace("fiar_tract_", f"fiar_tract_{REGRESSION_INCOME_BASIS}_")

# Narrative columns whose TEXT the correction deliberately regenerated, listed
# file by file so the exemption is enumerated rather than open-ended.
#
# 05_context_change.role used to read "transition-year context" for the earlier
# year — a label hardcoded to a calendar year. It is now derived from that year's
# MEASURED RR 2.0 share (sq1_core.rr2_year_description), because the share depends
# on the counting unit: an annual window retains legacy-rated terms that expire
# early in the year, a snapshot does not, so the same year reads differently under
# the two definitions and a fixed label would be wrong under one of them.
#
# Only text is ever exempted here. Every numeric column in every frozen artefact
# is still compared exactly, so "the refactor changed no number" remains proven.
REGENERATED_TEXT: dict[str, frozenset[str]] = {
    "tables/sq1/primary/05_context_change_2023_2024.csv": frozenset({"role"}),
}

# Columns the correction ADDS to a frozen artefact, enumerated per file. All of
# them describe the counting unit; none changes a value. ROB3/ROB3b carry them so
# a floor of 10 or 25 can never be read without knowing whether the counted record
# is a policy in force or a policy term. An addition not listed here must fail.
ADDED_COLUMNS: dict[str, frozenset[str]] = {
    "tables/sq1/robustness/r03_minimum_policy_floor.csv":
        frozenset({"counting_unit", "in_force_mode", "snapshot_date"}),
    # The benchmark's DATA date and PUBLICATION year, split apart from the single
    # benchmark_year column that used to conflate them. Descriptive of the
    # literature reference, not of this project's sample.
    "tables/sq1/primary/03_benchmark_comparison_2024.csv":
        frozenset({"benchmark_data_date", "benchmark_publication_year"}),
    "tables/sq1/primary/04_h1_summary_2024.csv":
        frozenset({"benchmark_year", "benchmark_data_date"}),
    # Says whether the raw in-force totals were measured or are unavailable,
    # replacing a -1 sentinel in an integer count column.
    "tables/sq1/primary/01_sample_and_rr2_audit.csv":
        frozenset({"raw_in_force_totals_status"}),
    # The caveats that used to be set on DataFrame.attrs and were silently
    # dropped by to_csv. They carry text only.
    "tables/sq1/primary/05_context_change_2023_2024.csv": frozenset({"table_note"}),
    "tables/sq1/primary/07_burden_band_comparison_2024.csv": frozenset({"table_note"}),
    # A 95% county-block bootstrap interval for EVERY statistic in the
    # distribution table, plus the provenance of the resample that produced it.
    # No point estimate moves, so the frozen values are still compared exactly.
    "tables/sq1/primary/02_fiar_distribution_2024.csv":
        frozenset({"ci_low", "ci_high", "ci_low_percent", "ci_high_percent",
                   "ci_level", "bootstrap_unit", "bootstrap_draws", "valid_draws",
                   "seed", "shared_resample"}),
}

# The columns the CBO SOURCE CORRECTIONS of 2026-07-28 add. All of them are
# either transcriptions of a published CBO fact, an arithmetic comparison
# against one, or a statement about which comparisons are permitted. None is a
# new measurement of this project's sample under either counting unit, and none
# is read by any frozen column.
_CBO_ADDED_COLUMNS: dict[str, frozenset[str]] = {
    "tables/sq1/primary/03_benchmark_comparison_2024.csv": frozenset({
        # the premium comparison (CBO 2017, p. 19), nominal and real, two dates
        "cbo_premium_benchmark_usd", "cbo_premium_benchmark_universe",
        "cbo_premium_benchmark_data_date", "cbo_premium_benchmark_source",
        "cbo_premium_benchmark_real_usd",
        "premium_deflator", "premium_deflator_source", "premium_deflator_series_id",
        "premium_deflator_from_year", "premium_deflator_to_year",
        "cpi_u_benchmark_year", "cpi_u_analysis_year",
        "project_median_premium_primary_snapshot_usd",
        "project_median_premium_primary_snapshot_date",
        "project_median_premium_cbo_aligned_usd",
        "project_median_premium_cbo_aligned_date",
        "premium_comparison_aligned_snapshot",
        "premium_comparison_aligned_available",
        "premium_comparison_aligned_unavailable_reason",
        "premium_difference_nominal_percent_primary_snapshot",
        "premium_difference_real_percent_primary_snapshot",
        "premium_difference_nominal_percent_cbo_aligned",
        "premium_difference_real_percent_cbo_aligned",
        "premium_comparison_limitations", "premium_comparison_snapshot_note",
        # the coverage comparison (CBO 2017, p. 19), nominal only
        "cbo_coverage_benchmark_usd", "cbo_coverage_benchmark_source",
        "project_median_total_coverage_usd", "coverage_difference_nominal_percent",
        "coverage_comparison_deflated", "coverage_comparison_deflation_reason",
        "coverage_comparison_limitations",
        # why the aggregation is equal-weighted, from Box 3 rather than silence
        "project_aggregation_justification",
    }),
    "tables/sq1/primary/04_h1_summary_2024.csv": frozenset({
        "benchmark_qualitative_characterisation",
        "benchmark_qualitative_characterisation_source",
        "benchmark_qualitative_characterisation_value",
        "benchmark_qualitative_characterisation_is_normative",
        "estimate_vs_qualitative_characterisation",
        "benchmark_vs_qualitative_characterisation",
        "ci_spans_qualitative_characterisation",
    }),
    "tables/sq1/primary/07_burden_band_comparison_2024.csv": frozenset({
        "reference_band_share_unit", "comparable_to_reference",
        "non_comparability_reason",
    }),
}
for _rel, _cols in _CBO_ADDED_COLUMNS.items():
    ADDED_COLUMNS[_rel] = ADDED_COLUMNS.get(_rel, frozenset()) | _cols

# Tables that gained ROWS after the freeze. The frozen rows must still be
# reproduced exactly; the added ones are identified by a column value and
# dropped before the comparison, so this is a licence for the ADDITION only and
# never for a change to anything frozen.
ADDED_ROWS: dict[str, tuple[str, tuple[str, ...]]] = {
    # r06 gained the band-comparison family: primary table 07 previously had no
    # robustness coverage at all.
    "tables/sq1/robustness/r06_robustness_summary.csv":
        ("robustness_id", ("ROB3-band", "ROB3b-band")),
}

# Tables whose SHAPE changed after the freeze, with the mapping back to the frozen
# schema. These are not exempted: the adapter reconstructs the frozen columns from
# the new ones and the reconstruction is compared exactly, which proves the
# restructure preserved every number rather than merely asserting it did.
# Frozen artefacts whose CHECK was corrected after the freeze, so the frozen
# version records a construction that no longer exists and cannot be
# reconstructed from the new one. They are removed from the byte comparison —
# and NOT simply dropped: test_superseded_tables_have_their_corrected_structure
# asserts each one now has the structure the correction produces, so a
# superseded table is still checked, just against the corrected contract rather
# than against a superseded artefact.
#
# This list is the one place a frozen artefact may stop being compared, and each
# entry has to say which defect made the frozen version obsolete.
SUPERSEDED_TABLES: dict[str, str] = {
    "tables/sq1/robustness/r02_no_contents_coverage_subsample.csv":
        ("ROB2 was a single row that applied the policy floor to the no-contents "
         "subsample, changed the retained tract set, and compared the result "
         "against the full primary sample — three changes under a one-factor "
         "label. It is now a decomposition (ROB2a, ROB2b and two differences) on "
         "a fixed reference tract set. The frozen row's estimate was computed on "
         "a tract set the new check does not use, so it cannot be reconstructed."),
    "tables/sq1/robustness/r04_vintage_crosswalk_audit.csv":
        ("ROB4 matched only category == 'vintage', but 07 relabels a rescued "
         "tract 'vintage_rescued'. The frozen file therefore audited 1 tract "
         "where the corrected check audits every vintage-classified tract. The "
         "frozen numbers are the output of a filter that selected almost nothing."),
    "tables/sq1/robustness/r04_vintage_crosswalk_tract_diagnostic.csv":
        ("same dead filter as the audit summary above: the frozen per-tract "
         "diagnostic covers the tracts that filter happened to catch."),
    "tables/sq1/robustness/r06_robustness_summary.csv":
        ("the summary's ROW SET changed with the ROB2 decomposition (ROB2 -> "
         "ROB2a/ROB2b/two differences) and it gained ROB1b and the band family, "
         "so the frozen rows no longer have counterparts to compare against."),
}

RESTRUCTURED_TABLES: tuple[str, ...] = (
    "tables/sq1/diagnostics/sample_attrition_reconciliation.csv",
)


def to_frozen_attrition_schema(df: pd.DataFrame) -> pd.DataFrame:
    """Rebuild the frozen attrition schema from the restructured one.

    The frozen table packed three meanings into n_tracts / n_policies:

      stage rows ("level")   the count REMAINING after the stage
      ACS-join rows          a NEGATIVE count meaning "this many were removed",
                             or 0 for the rescue row
      unavailable            -1

    The restructure split those into n_tracts_remaining / n_tracts_removed (both
    non-negative), direction and value_status. That mapping is invertible, so the
    old column can be reconstructed exactly — which is a stronger statement than
    exempting the table would be.
    """
    def rebuild(remaining, removed, direction, status) -> int:
        if direction == "level":
            return -1 if status == "unavailable" else int(remaining)
        if direction == "restored":
            return 0
        # "removed": the frozen table stored a stage remainder for the policy
        # floor and a negative removal for the ACS join.
        if not pd.isna(remaining):
            return int(remaining)
        if pd.isna(removed):
            return -1
        return -int(removed)

    out = pd.DataFrame({
        "year": df["year"],
        "stage": df["stage"],
        "n_tracts": [
            rebuild(r.n_tracts_remaining, r.n_tracts_removed, r.direction, r.value_status)
            for r in df.itertuples()],
        "n_policies": [
            rebuild(r.n_policies_remaining, r.n_policies_removed, r.direction, r.value_status)
            for r in df.itertuples()],
        "cause": df["cause"],
    })
    return out

# Columns carrying a LITERATURE CONSTANT that a later commit corrected — the
# citation for the CBO benchmark, not a measurement of this project's data.
#
# These need their own category because benchmark_year is an INTEGER, and the
# rule above ("only text is ever exempted, so 'the refactor changed no number'
# remains proven") must not be quietly weakened to accommodate it. The
# distinction that makes the exemption safe is that these values are transcribed
# from a published report and are entirely independent of the counting unit: no
# in-force definition can change what year CBO's data describe. They are
# therefore not merely skipped but asserted against sq1_core's constants in
# test_corrected_benchmark_constants_are_the_core_constants below, so the
# exemption cannot hide an arbitrary value.
#
# Every column that IS a measurement of this project's sample remains compared
# exactly, integers and floats alike.
CORRECTED_LITERATURE_CONSTANTS: dict[str, frozenset[str]] = {
    "tables/sq1/primary/03_benchmark_comparison_2024.csv":
        frozenset({"benchmark_year", "benchmark_source", "conclusion",
                   # 2026-07-28: claimed CBO's coverage distribution was not
                   # held in this repository and could not be compared. The
                   # source has been read and the comparison is now reported.
                   "coverage_context"}),
    "tables/sq1/primary/04_h1_summary_2024.csv":
        frozenset({"thesis_ready_conclusion",
                   # 2026-07-28: said benchmark comparability was not verified
                   # against the source. It has been.
                   "main_limitation"}),
    "tables/sq1/primary/07_burden_band_comparison_2024.csv":
        frozenset({"reference_band_source",
                   # 2026-07-28: described CBO's reference share as a share of
                   # HOUSEHOLDS. The source says two thirds of the RATIOS, i.e.
                   # of tracts (p. 18).
                   "conclusion", "table_note"}),
}

# A comparison the corrections WITHDREW, rather than a value they changed.
#
# This needs its own category, and a stricter check than an exemption, because
# it touches a FLOAT column and the rule above is that no numeric column is ever
# merely skipped. CBO's reference share counts tracts (p. 18), so a share of
# POLICIES may not be differenced against it: table 07's policy-weighted row now
# carries NA there instead of a number. The check is therefore not "ignore this
# column" but "this column must be absent exactly where the estimands do not
# match, and reproduce the frozen value everywhere else".
WITHDRAWN_COMPARISONS: dict[str, tuple[str, str, object]] = {
    # rel -> (column withheld, column deciding it, value meaning "comparable")
    "tables/sq1/primary/07_burden_band_comparison_2024.csv":
        ("share_difference_percentage_points", "comparable_to_reference", True),
}

# SCRIPT RENAMES (author decision A-REN, 2026-08-02). Two source files were
# renamed to the project's snake_case convention:
#     07_ACSNFIPMatch.py     -> 07_acs_nfip_match.py
#     09d_benchmarkappendix.py -> 09d_benchmark_appendix.py
# Some frozen tables quote a script name inside a prose column (04_h1_summary's
# `supplementary_appendix` points the reader at the appendix script), so the text
# legitimately differs from the freeze by exactly that rename and nothing else.
#
# This is NOT an exemption. The frozen text has the rename applied to it and the
# comparison then runs as usual, so every other character still has to match
# exactly — a real edit to the sentence would still fail.
SCRIPT_RENAMES: dict[str, str] = {
    "07_ACSNFIPMatch": "07_acs_nfip_match",
    "09d_benchmarkappendix": "09d_benchmark_appendix",
}

RENAMED_SCRIPT_REFERENCES: dict[str, frozenset[str]] = {
    # rel -> the text columns that quote a renamed script
    "tables/sq1/primary/04_h1_summary_2024.csv": frozenset({"supplementary_appendix"}),
}


def apply_script_renames(frame, columns):
    """Return *frame* with SCRIPT_RENAMES applied inside the named text columns."""
    out = frame.copy()
    for col in columns:
        if col in out.columns:
            for old, new in SCRIPT_RENAMES.items():
                out[col] = out[col].astype(str).str.replace(old, new, regex=False)
    return out


# Float comparison for TEST 1. The pipeline is deterministic and the bootstrap is
# seeded, so the honest expectation is bit-equality; 1e-12 is the loosest
# tolerance the brief permits and exists only to absorb CSV round-tripping.
FLOAT_RTOL = 1e-12

# Record counts selected from data/processed/nfip_sfh_analysis.parquet. Every
# value below is a measurement of this project's own input data, not an
# expectation about a result.
#
# RE-PINNED at the one re-freeze (C4-R, 2026-09-15). Source: author suite run
# 2026-09-15 (HEAD 2cc88d3), re-pulled extract 2026-08-25 — the values
# TestPredicateRowCounts itself measured on the author's nfip_sfh_analysis.parquet
# (the failures read "assert <measured> == <old pin>"). The two cancellation-
# excluding year-end values were also measured independently in the C4-R agent
# session on 2026-09-14 and agree exactly. The pre-re-pull pins, measured by
# 03b_counting_unit_diagnostic.py on the old extract, were: 2023-12-31 2,541,971 /
# 2,497,756; 2024-12-31 2,505,033 / 2,463,139; 2024-06-30 2,510,918; 2024-08-31
# 2,498,513.
EXPECTED_RECORDS: dict[tuple[str, str, bool], int] = {
    # (mode, date, exclude_cancelled) -> records selected
    ("snapshot", "2023-12-31", False): 2_542_947,
    ("snapshot", "2023-12-31", True):  2_498_628,
    ("snapshot", "2024-12-31", False): 2_506_504,
    ("snapshot", "2024-12-31", True):  2_463_842,
    ("snapshot", "2024-06-30", False): 2_512_141,
    ("snapshot", "2024-08-31", False): 2_499_769,
}

# WINDOW MODE IS RETIRED (docs/decisions_sq1.md D-CU), and so are its two row-count
# pins (test_window_counts). The last measured values, from the same author suite
# run of 2026-09-15 on the re-pulled extract, are kept for the record and for ONE
# directional check only — TestSnapshotModeDirection's raw window/snapshot ratio,
# which is about the size of the correction, not about window mode being usable:
#     window 2023  5,192,648   (pre-re-pull pin 5,191,016)
#     window 2024  5,049,451   (pre-re-pull pin 5,047,004)
WINDOW_RECORDS_LAST_MEASURED: dict[int, int] = {2023: 5_192_648, 2024: 5_049_451}


# =============================================================
# SKIP CONDITIONS
# =============================================================

requires_nfip = pytest.mark.skipif(
    not os.path.exists(NFIP_ANALYSIS),
    reason=("data/processed/nfip_sfh_analysis.parquet is absent — run "
            "src/03_nfip_filters_applied.py first"))

requires_baseline = pytest.mark.skipif(
    not os.path.exists(os.path.join(BASELINE_DIR, "BASELINE_MANIFEST.json")),
    reason="tests/baseline/ has not been frozen")

requires_inputs = pytest.mark.skipif(
    any(not os.path.exists(os.path.join(REPO_ROOT, f)) for f in INPUT_FILES),
    reason="one or more pipeline input files are absent from data/")


# =============================================================
# LOADING 07 UNDER A GIVEN COUNTING-UNIT CONFIGURATION
# =============================================================

def load_match_module(
    mode: str,
    month_day: str = "12-31",
    exclude_cancelled: bool = True,
) -> types.ModuleType:
    """
    Import 07_acs_nfip_match.py fresh with the counting-unit settings overridden.

    07 reads the three settings from config at import time, so a fresh execution
    under patched config values is what makes both modes testable in one process.
    config itself is only mutated in memory; config.py on disk is never touched.
    """
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)
    if SRC_DIR not in sys.path:
        sys.path.insert(0, SRC_DIR)

    import config

    saved = (config.IN_FORCE_MODE,
             config.IN_FORCE_SNAPSHOT_MONTH_DAY,
             config.EXCLUDE_CANCELLED_AT_SNAPSHOT)
    config.IN_FORCE_MODE = mode
    config.IN_FORCE_SNAPSHOT_MONTH_DAY = month_day
    config.EXCLUDE_CANCELLED_AT_SNAPSHOT = exclude_cancelled
    try:
        spec = importlib.util.spec_from_file_location(
            f"_match_{mode}_{month_day}_{exclude_cancelled}",
            os.path.join(SRC_DIR, "07_acs_nfip_match.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)                      # type: ignore[union-attr]
    finally:
        (config.IN_FORCE_MODE,
         config.IN_FORCE_SNAPSHOT_MONTH_DAY,
         config.EXCLUDE_CANCELLED_AT_SNAPSHOT) = saved
    return module


# =============================================================
# RUNNING THE PIPELINE IN AN ISOLATED PROJECT ROOT
# =============================================================

def _link_or_copy(src: str, dst: str) -> None:
    """Hard-link *src* to *dst*, falling back to a copy across volumes. The
    linked files are inputs only; nothing in the pipeline writes to any of
    them, so the shared inode cannot be modified through the temporary root."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.link(src, dst)
    except (OSError, NotImplementedError):
        shutil.copyfile(src, dst)


def build_isolated_root(
    root: str,
    mode: str,
    month_day: str = "12-31",
    exclude_cancelled: bool = True,
) -> str:
    """Create a self-contained project root at *root*: src/, a config.py with the
    counting-unit settings overridden, and hard links to the read-only inputs."""
    os.makedirs(os.path.join(root, "src"), exist_ok=True)
    for name in os.listdir(SRC_DIR):
        if name.endswith(".py"):
            shutil.copyfile(os.path.join(SRC_DIR, name), os.path.join(root, "src", name))

    with open(os.path.join(REPO_ROOT, "config.py"), encoding="utf-8") as fh:
        config_text = fh.read()
    override = (
        "\n\n# --- overridden by tests/test_regression_counting_unit.py ---\n"
        f"IN_FORCE_MODE = {mode!r}\n"
        f"IN_FORCE_SNAPSHOT_MONTH_DAY = {month_day!r}\n"
        f"EXCLUDE_CANCELLED_AT_SNAPSHOT = {exclude_cancelled!r}\n"
    )
    with open(os.path.join(root, "config.py"), "w", encoding="utf-8") as fh:
        fh.write(config_text + override)

    for rel in INPUT_FILES:
        _link_or_copy(os.path.join(REPO_ROOT, rel), os.path.join(root, rel))
    return root


def run_pipeline(root: str, scripts: tuple[str, ...]) -> None:
    """Run the given pipeline scripts inside *root*, failing loudly with the
    captured output if any of them exits non-zero."""
    env = dict(os.environ)
    # 07 prints a U+2713 in its vintage-orphan diagnostic; on Windows a piped
    # stdout defaults to cp1252 and the run dies on the encode, not on the data.
    env["PYTHONIOENCODING"] = "utf-8"
    for script in scripts:
        # --allow-dirty is passed to every script that accepts it: the temp
        # project root is not a git checkout, and a reproduction run of a frozen
        # baseline is not a thesis artefact either way.
        cmd = [sys.executable, os.path.join("src", script)]
        if script.startswith(("09_", "09b_", "09c_", "09d_", "09e_")):
            cmd.append("--allow-dirty")
        proc = subprocess.run(
            cmd, cwd=root, env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        if proc.returncode != 0:
            raise AssertionError(
                f"{script} failed in {root} (exit {proc.returncode}).\n"
                f"--- stdout tail ---\n{proc.stdout[-3000:]}\n"
                f"--- stderr tail ---\n{proc.stderr[-3000:]}")


# window_run — RETIRED 2026-09-15 with window mode (D-CU). It built an isolated
# root with IN_FORCE_MODE = 'window' and ran 07 -> 09 -> 09b in it for TEST 1's
# reproduction. Note for the record: the child processes inherit os.environ, and a
# PYTHONPATH naming the repository comes before the temp root on sys.path, so the
# children can import the repository's config.py instead of the overridden copy.
# That is the likely reason the 2026-09-15 author suite run — whose shell carried
# the X-018 PYTHONPATH workaround — recorded in_force_mode 'snapshot' from a
# "window" run. snapshot_run below shares the mechanism but not the symptom, since
# the repository's config IS snapshot.


@pytest.fixture(scope="session")
def snapshot_run(tmp_path_factory) -> str:
    """07 -> 09 under IN_FORCE_MODE = 'snapshot' at the primary 31 December date.
    09b is not run here: every directional expectation in TEST 3 is answerable
    from the primary artefacts, and a robustness battery would double the
    runtime without testing anything new about the counting unit."""
    root = build_isolated_root(str(tmp_path_factory.mktemp("snapshot_mode")), "snapshot")
    run_pipeline(root, ("07_acs_nfip_match.py", "09_SQ1_national.py"))
    return root


# =============================================================
# COMPARISON HELPERS
# =============================================================

def assert_frames_identical(
    expected: pd.DataFrame,
    actual: pd.DataFrame,
    label: str,
    allow_extra_columns: frozenset[str] = frozenset(),
    regenerated_text_columns: frozenset[str] = frozenset(),
) -> None:
    """
    Assert *actual* reproduces *expected* on every column of *expected*: zero
    tolerance on integers and on text, FLOAT_RTOL on floats.

    Columns in *actual* that are not in *expected* must be listed in
    *allow_extra_columns* — the counting-unit correction adds exactly one such
    column (counting_unit) and an unannounced second one has to fail.

    *regenerated_text_columns* names narrative columns whose TEXT the correction
    deliberately rewrote (see REGENERATED_TEXT below). They are exempted from the
    equality check and asserted separately; no numeric column is ever exempt, so
    the guarantee "the refactor changed no number" is untouched.
    """
    missing = [c for c in expected.columns if c not in actual.columns]
    assert not missing, f"[{label}] columns missing from the rerun: {missing}"

    extra = set(actual.columns) - set(expected.columns)
    assert extra <= allow_extra_columns, (
        f"[{label}] unexpected new column(s): {sorted(extra - allow_extra_columns)}")

    assert len(actual) == len(expected), (
        f"[{label}] row count changed: {len(expected):,} -> {len(actual):,}")

    for col in expected.columns:
        if col in regenerated_text_columns:
            continue
        exp, act = expected[col], actual[col].reset_index(drop=True)
        exp = exp.reset_index(drop=True)
        if pd.api.types.is_integer_dtype(exp) and pd.api.types.is_integer_dtype(act):
            bad = exp.to_numpy() != act.to_numpy()
            assert not bad.any(), (
                f"[{label}.{col}] {int(bad.sum())} integer value(s) changed, "
                f"first at row {int(np.argmax(bad))}: "
                f"{exp.to_numpy()[bad][0]} -> {act.to_numpy()[bad][0]}")
        elif pd.api.types.is_numeric_dtype(exp) and pd.api.types.is_numeric_dtype(act):
            np.testing.assert_allclose(
                act.to_numpy(dtype=float), exp.to_numpy(dtype=float),
                rtol=FLOAT_RTOL, atol=0.0, equal_nan=True,
                err_msg=f"[{label}.{col}] float value(s) changed")
        else:
            exp_s = exp.astype("string").fillna("<NA>")
            act_s = act.astype("string").fillna("<NA>")
            bad = (exp_s != act_s).to_numpy()
            assert not bad.any(), (
                f"[{label}.{col}] {int(bad.sum())} text value(s) changed, "
                f"first at row {int(np.argmax(bad))}:\n"
                f"  expected: {exp_s.to_numpy()[bad][0]!r}\n"
                f"  actual  : {act_s.to_numpy()[bad][0]!r}")


def read_audit(root: str) -> pd.DataFrame:
    return pd.read_csv(os.path.join(
        root, "output", "tables", "sq1", "primary", "01_sample_and_rr2_audit.csv"))


def read_fiar_tract(root: str, year: int) -> pd.DataFrame:
    return pd.read_parquet(os.path.join(
        root, "data", "processed",
        f"fiar_tract_{REGRESSION_INCOME_BASIS}_{year}.parquet"))


# =============================================================
# BASELINE CROSS-CHECK  (no pipeline run; fast)
# =============================================================

@requires_baseline
class TestBaselineCrossCheck:
    """
    The frozen baseline must match the values the thesis author recorded
    independently before the correction began. A mismatch means the baseline was
    produced on different input data, in which case it is not a baseline for this
    correction and the expectations here must NOT be adjusted to fit it.
    """

    def test_retained_tracts_and_policies(self) -> None:
        audit = pd.read_csv(os.path.join(
            BASELINE_DIR, "tables/sq1/primary/01_sample_and_rr2_audit.csv"))
        by_year = audit.set_index("year")
        assert int(by_year.loc[2023, "n_tracts"]) == 40_052
        assert int(by_year.loc[2023, "n_policies"]) == 5_012_607
        assert int(by_year.loc[2024, "n_tracts"]) == 40_039
        assert int(by_year.loc[2024, "n_policies"]) == 4_881_114

    def test_rr2_shares(self) -> None:
        audit = pd.read_csv(os.path.join(
            BASELINE_DIR, "tables/sq1/primary/01_sample_and_rr2_audit.csv"))
        by_year = audit.set_index("year")
        assert round(float(by_year.loc[2023, "share_policies_rr2"]), 6) == 0.916354
        assert round(float(by_year.loc[2024, "share_policies_rr2"]), 6) == 0.999994

    def test_benchmark_comparison(self) -> None:
        bench = pd.read_csv(os.path.join(
            BASELINE_DIR, "tables/sq1/primary/03_benchmark_comparison_2024.csv")).iloc[0]
        assert round(float(bench["estimate"]), 4) == 0.0095
        assert round(float(bench["ci_low"]), 4) == 0.0093
        assert round(float(bench["ci_high"]), 4) == 0.0098
        assert round(float(bench["difference_percentage_points"]), 2) == 0.15
        assert round(float(bench["relative_difference_percent"]), 1) == 19.3

    def test_policy_weighted_percentiles(self) -> None:
        pct = pd.read_csv(os.path.join(
            BASELINE_DIR, "tables/sq1/primary/06_fiar_percentiles_by_year.csv"))
        row = pct.set_index("year").loc[2024]
        assert round(float(row["P50"]), 4) == 0.0092
        assert round(float(row["P90"]), 4) == 0.0184
        assert round(float(row["P95"]), 4) == 0.0238

    def test_coverage_profile(self) -> None:
        bench = pd.read_csv(os.path.join(
            BASELINE_DIR, "tables/sq1/primary/03_benchmark_comparison_2024.csv")).iloc[0]
        assert float(bench["sample_median_building_coverage"]) == 250_000.0
        assert round(float(bench["sample_mean_building_coverage"])) == 225_248
        assert round(float(bench["share_policies_at_building_limit"]), 3) == 0.739
        assert round(float(bench["share_policies_with_contents"]), 3) == 0.839

    def test_robustness_relative_differences(self) -> None:
        summary = pd.read_csv(os.path.join(
            BASELINE_DIR, "tables/sq1/robustness/r06_robustness_summary.csv"))
        by_id = summary.set_index("robustness_id")["relative_difference"]
        assert round(float(by_id.loc["ROB2"]), 1) == 24.9
        assert round(float(by_id.loc["ROB3"]), 1) == 2.4

    def test_manifest_records_window_definition(self) -> None:
        with open(os.path.join(BASELINE_DIR, "BASELINE_MANIFEST.json"), encoding="utf-8") as fh:
            manifest = json.load(fh)
        assert "annual window" in manifest["in_force_definition_at_freeze"]
        assert manifest["min_policies_per_tract_at_freeze"] == 10
        assert len(manifest["files"]) == len(BASELINE_TABLES) + len(BASELINE_PARQUETS)


# =============================================================
# TEST 2 — THE PREDICATE ITSELF
# =============================================================

class TestPredicateSQL:
    """The generated SQL, asserted as a string. Both modes, both settings of the
    cancellation flag, with and without an alias."""

    def test_window_mode_is_the_pre_correction_condition(self) -> None:
        sql = load_match_module("window").in_force_predicate(2024)
        assert sql == ("policyEffectiveDate  <= '2024-12-31'\n"
                       "      AND policyTerminationDate >= '2024-01-01'")

    def test_window_mode_ignores_the_cancellation_flag(self) -> None:
        """Window mode must reproduce pre-correction results under EVERY setting
        of EXCLUDE_CANCELLED_AT_SNAPSHOT — otherwise the regression guarantee
        depends on a flag that has nothing to do with it."""
        on = load_match_module("window", exclude_cancelled=True).in_force_predicate(2023)
        off = load_match_module("window", exclude_cancelled=False).in_force_predicate(2023)
        assert on == off
        assert "cancellation" not in on.lower()

    def test_window_mode_with_alias(self) -> None:
        sql = load_match_module("window").in_force_predicate(2024, alias="p")
        assert sql == ("p.policyEffectiveDate  <= '2024-12-31'\n"
                       "      AND p.policyTerminationDate >= '2024-01-01'")

    def test_snapshot_mode_with_cancellation_clause(self) -> None:
        sql = load_match_module("snapshot", "12-31", True).in_force_predicate(2024)
        assert sql == ("policyEffectiveDate  <= DATE '2024-12-31'\n"
                       "      AND policyTerminationDate  > DATE '2024-12-31'\n"
                       "      AND (cancellationDateOfFloodPolicy IS NULL\n"
                       "           OR cancellationDateOfFloodPolicy > DATE '2024-12-31')")

    def test_snapshot_mode_without_cancellation_clause(self) -> None:
        sql = load_match_module("snapshot", "12-31", False).in_force_predicate(2024)
        assert sql == ("policyEffectiveDate  <= DATE '2024-12-31'\n"
                       "      AND policyTerminationDate  > DATE '2024-12-31'")

    def test_snapshot_mode_with_alias(self) -> None:
        sql = load_match_module("snapshot", "12-31", True).in_force_predicate(2024, alias="p")
        assert sql == ("p.policyEffectiveDate  <= DATE '2024-12-31'\n"
                       "      AND p.policyTerminationDate  > DATE '2024-12-31'\n"
                       "      AND (p.cancellationDateOfFloodPolicy IS NULL\n"
                       "           OR p.cancellationDateOfFloodPolicy > DATE '2024-12-31')")

    def test_snapshot_month_day_is_honoured(self) -> None:
        module = load_match_module("snapshot", "08-31", False)
        assert module.in_force_snapshot_date(2024) == "2024-08-31"
        assert "DATE '2024-08-31'" in module.in_force_predicate(2024)

    def test_counting_unit_label_states_the_definition(self) -> None:
        window = load_match_module("window").counting_unit_label(2024)
        assert "terms" in window.lower() and "2024" in window

        excl = load_match_module("snapshot", "12-31", True).counting_unit_label(2024)
        assert excl == ("policies in force at 2024-12-31, excluding records "
                        "cancelled on or before that date")

        incl = load_match_module("snapshot", "12-31", False).counting_unit_label(2024)
        assert incl == ("policies in force at 2024-12-31, including records "
                        "already cancelled on that date")


@requires_nfip
class TestPredicateRowCounts:
    """Each generated snapshot variant, executed against nfip_sfh_analysis.parquet.
    The expected counts are measurements on the re-pulled extract; see
    EXPECTED_RECORDS for their source."""

    @staticmethod
    def _count(sql_predicate: str) -> int:
        import duckdb
        con = duckdb.connect()
        try:
            con.execute("SET memory_limit='3GB'")
            con.execute("SET threads=2")
            path = NFIP_ANALYSIS.replace("\\", "/")
            return int(con.execute(
                f"SELECT COUNT(*) FROM read_parquet('{path}') "
                f"WHERE {sql_predicate}").fetchone()[0])
        finally:
            con.close()

    def test_window_counts(self) -> None:
        """RETIRED 2026-09-15 with window mode (docs/decisions_sq1.md D-CU).

        Parametrised over 2023 and 2024, it pinned the records the window predicate
        selects. Window mode will not be used again, so a pin on its selection
        guards nothing the thesis reads. The last measured values are kept in
        WINDOW_RECORDS_LAST_MEASURED. The window SQL string itself is still checked
        in TestPredicateSQL for as long as the branch exists in 07.
        """
        pytest.skip("retired 2026-09-15 with window mode (D-CU); last measured values "
                    "in WINDOW_RECORDS_LAST_MEASURED")

    @pytest.mark.parametrize(("year", "month_day", "exclude"), [
        (2023, "12-31", False),
        (2023, "12-31", True),
        (2024, "12-31", False),
        (2024, "12-31", True),
        (2024, "06-30", False),
        (2024, "08-31", False),
    ])
    def test_snapshot_counts(self, year: int, month_day: str, exclude: bool) -> None:
        module = load_match_module("snapshot", month_day, exclude)
        expected = EXPECTED_RECORDS[("snapshot", f"{year}-{month_day}", exclude)]
        assert self._count(module.in_force_predicate(year)) == expected

    def test_alias_does_not_change_the_selection(self) -> None:
        """The alias is a formatting concern; it must never change which records
        are selected."""
        module = load_match_module("snapshot", "12-31", True)
        plain = self._count(module.in_force_predicate(2024))
        import duckdb
        con = duckdb.connect()
        try:
            path = NFIP_ANALYSIS.replace("\\", "/")
            aliased = int(con.execute(
                f"SELECT COUNT(*) FROM read_parquet('{path}') p "
                f"WHERE {module.in_force_predicate(2024, alias='p')}").fetchone()[0])
        finally:
            con.close()
        assert plain == aliased == EXPECTED_RECORDS[("snapshot", "2024-12-31", True)]


# =============================================================
# TEST 1 — THE COUNTING UNIT DESCRIBES ITSELF  (D-CU, 2026-09-15)
# =============================================================

def _canonical(*parts: str) -> str:
    """A canonical artefact of the primary tree, or a skip naming the missing file.
    Nothing is run to produce it: these tests read what the author's run wrote."""
    path = os.path.join(REPO_ROOT, *parts)
    if not os.path.exists(path):
        pytest.skip(f"{os.path.relpath(path, REPO_ROOT)} is not on this tree "
                    f"(produced by the author's canonical run)")
    return path


def _snapshot_label(year: int) -> str:
    """The canonical counting unit, spelled out rather than asked of 07, so this
    file does not assert that 07 agrees with itself (TestPredicateSQL pins the
    function to the same text)."""
    return (f"policies in force at {year}-12-31, excluding records cancelled on or "
            "before that date")


class TestCountingUnitSelfDescription:
    """
    Every canonical artefact that carries the counting unit must state the one
    the thesis uses: a point-in-time snapshot at 31 December, excluding records
    already cancelled on that date (docs/decisions_sq1.md D-CU).

    WAS TestWindowModeReproducesBaseline. Its claim — the refactor that moved the
    in-force condition into one function changed no number, shown by reproducing
    the frozen pre-correction artefacts under window mode — was proven at the
    2026-07-27 freeze and is history now: D-CU retires window mode permanently,
    and the window-mode reproduction is retired with it (see
    test_window_mode_reproduction_is_retired). The self-description checks that
    were attached to that run are kept, re-pointed at the canonical snapshot
    artefacts, which is what they now have to be true of.
    """

    def test_window_mode_reproduction_is_retired(self) -> None:
        """RETIRED 2026-09-15 (docs/decisions_sq1.md D-CU), kept as a record.

        Retired with the window_run fixture: test_table_reproduced_exactly
        (the 18 BASELINE_TABLES, among them
        top_fiar_tracts_2024_no_policy_floor_UNSTABLE.csv, which was the one
        red parameter on 2026-09-15) and test_fiar_tract_reproduced_exactly (the
        two BASELINE_PARQUETS), which compared a window-mode rerun against
        tests/baseline/tables and tests/baseline/data, frozen 2026-07-27 on the
        pre-re-pull extract; and test_nothing_was_written_into_the_repository,
        which guarded that rerun's isolation. The xfail/exemption registries
        above (CT_RESTORATION_*, VINTAGE_REPAIR_*, ADDED_*, SUPERSEDED_TABLES,
        RESTRUCTURED_TABLES, CORRECTED_LITERATURE_CONSTANTS,
        WITHDRAWN_COMPARISONS, SCRIPT_RENAMES) are that comparison's record and
        stay readable for it; SUPERSEDED_TABLES still drives the structure check
        below. tests/baseline/tables and tests/baseline/data stay in the tree —
        TestBaselineCrossCheck and TestSnapshotModeDirection still read them.
        """
        pytest.skip("retired 2026-09-15 with window mode (D-CU): the window-mode "
                    "reproduction of the pre-correction baseline is history")

    def _retired_table_reproduced_exactly(self, request, window_run: str,
                                          rel: str) -> None:
        """THE RETIRED REPRODUCTION, kept verbatim as the record of what was
        compared. Not collected (no test_ prefix), and window_run no longer
        exists."""
        if rel in CT_RESTORATION_TABLES:
            request.node.add_marker(
                pytest.mark.xfail(strict=True, reason=CT_RESTORATION_REASON))
        if rel in VINTAGE_REPAIR_TABLES:
            request.node.add_marker(
                pytest.mark.xfail(strict=True, reason=VINTAGE_REPAIR_REASON))
        if rel in SUPERSEDED_TABLES:
            pytest.skip(f"superseded after the freeze: {SUPERSEDED_TABLES[rel]}")
        expected = pd.read_csv(os.path.join(BASELINE_DIR, rel))
        actual = pd.read_csv(os.path.join(window_run, "output", rel))
        if rel in ADDED_ROWS:
            col, added = ADDED_ROWS[rel]
            actual = actual[~actual[col].isin(added)].reset_index(drop=True)
        if rel in RESTRUCTURED_TABLES:
            # Compare through the inverse of the restructure, so every frozen
            # number still has to be reproduced exactly.
            actual = to_frozen_attrition_schema(actual)
        if rel in RENAMED_SCRIPT_REFERENCES:
            # Normalise the FROZEN side, so the comparison below is still
            # exact on every character the rename did not touch.
            expected = apply_script_renames(
                expected, RENAMED_SCRIPT_REFERENCES[rel])
        withheld: frozenset[str] = frozenset()
        if rel in WITHDRAWN_COMPARISONS:
            col, decided_by, comparable_value = WITHDRAWN_COMPARISONS[rel]
            withheld = frozenset({col})
            # Asserted, not skipped: NA exactly where the estimands do not match,
            # and the frozen value reproduced exactly everywhere else.
            for i, is_comparable in enumerate(actual[decided_by]):
                value = actual[col].iloc[i]
                if bool(is_comparable) == bool(comparable_value):
                    assert float(value) == pytest.approx(
                        float(expected[col].iloc[i]), rel=FLOAT_RTOL), (
                        f"[{rel}.{col}] row {i} is comparable to the reference and "
                        f"must reproduce the frozen value")
                else:
                    assert pd.isna(value), (
                        f"[{rel}.{col}] row {i} is NOT comparable to the reference "
                        f"(a share of policies against CBO's share of tracts) and "
                        f"must be NA, not {value!r}")

        assert_frames_identical(
            expected, actual, rel,
            allow_extra_columns=ADDED_COLUMNS.get(rel, frozenset()),
            regenerated_text_columns=(
                REGENERATED_TEXT.get(rel, frozenset())
                | CORRECTED_LITERATURE_CONSTANTS.get(rel, frozenset())
                | withheld))

    def test_corrected_benchmark_constants_are_the_core_constants(self) -> None:
        """The benchmark columns exempted above must carry sq1_core's constants.

        Exempting a column from the reproduction check is only safe if something
        else pins its value. These are literature constants, independent of the
        counting unit, so the right anchor is sq1_core rather than the frozen
        artefact — but they must be anchored to SOMETHING, or the exemption is a
        blank cheque for any future value. (Read from the canonical table since
        2026-09-15: the constants do not depend on the counting unit, so the
        check survives the retired window rerun unchanged.)
        """
        bench = pd.read_csv(_canonical(
            "output", "tables", "sq1", "primary", "03_benchmark_comparison_2024.csv"))
        row = bench[bench["benchmark_id"] == "CBO"].iloc[0]
        assert int(row["benchmark_year"]) == core.CBO_BENCHMARK_YEAR == 2016, (
            "benchmark_year must be the DATA year (2016), not the publication year")
        assert str(row["benchmark_data_date"]) == core.CBO_BENCHMARK_DATA_DATE
        assert int(row["benchmark_publication_year"]) == core.CBO_BENCHMARK_PUBLICATION_YEAR
        # PER-FACT PAGE, NOT A RANGE (changed 2026-07-28). The rule used to be
        # the opposite: cite "pp. 19-21" and claim no per-fact page, because
        # which printed page carried which figure had not been verified. The
        # author has since read the source and recorded the page for each fact,
        # so the range is no longer the most precise honest citation — and a
        # source string that still carried it would be hiding a known page
        # behind an unknown one.
        source = str(row["benchmark_source"])
        assert source == core.CBO_SOURCE_MEDIAN, (
            "benchmark_source must be sq1_core's per-fact source string for the "
            "median, so the exemption stays anchored to a constant")
        assert "p. 18" in source, (
            "the CBO median is on p. 18; the source string must say so")
        assert "pp. 19-21" not in source, (
            "the page RANGE is superseded. It was the honest citation only while "
            "the per-fact pages were unverified; they are now recorded, and "
            "reintroducing the range would hide a known page behind an unknown "
            "one. See docs/decisions_sq1.md, D5.")
        # The value itself is NOT exempt and must be unchanged.
        assert float(row["benchmark_value"]) == core.CBO_BENCHMARK

    @pytest.mark.parametrize("rel", sorted(SUPERSEDED_TABLES))
    def test_superseded_tables_have_their_corrected_structure(self, rel: str) -> None:
        """A superseded table is still CHECKED — against the corrected contract.

        Removing an artefact from the byte comparison without replacing the check
        would turn "this construction was corrected" into "this construction is
        no longer verified". Each assertion below states what the correction was
        supposed to produce. (Read from the canonical table since 2026-09-15; the
        contract is structural and does not depend on the counting unit.)
        """
        df = pd.read_csv(_canonical("output", *rel.split("/")))
        assert not df.empty, f"{rel} is empty: the corrected check produced nothing"

        if rel.endswith("r02_no_contents_coverage_subsample.csv"):
            # The decomposition: two level rows and two difference rows per year,
            # on a fixed reference tract set.
            assert set(df["robustness_id"]) == {
                "ROB2a", "ROB2b", "ROB2a-ROB2b", "ROB2b-primary"}
            assert set(df["row_kind"]) == {"estimate", "difference"}
            diffs = df[df["row_kind"] == "difference"]
            assert diffs["difference_ci_low"].notna().all(), (
                "each difference must carry its own interval")
            assert diffs["difference_ci_high"].notna().all()
            # One tract set for both level rows, which is what makes the
            # composition difference a composition difference.
            assert df["n_tracts_reference_set"].nunique() == len(set(df["year"]))

        elif rel.endswith("r04_vintage_crosswalk_audit.csv"):
            # The dead filter is gone: the audit covers the vintage-classified
            # tracts, which number in the thousands, not one. UPDATED for the
            # Stage-07 alignment repair, which made ROB4 an audit of the THREE
            # final vintage outcomes rather than a crosswalk-presence check: the
            # counts and the consistency share carry their outcome-aware names,
            # and the outcomes must partition the candidate set.
            assert (df["n_vintage_candidates"] > 1).all()
            assert df["share_consistent"].between(0.0, 1.0).all()
            assert df["accounting_balanced"].all(), (
                "the vintage outcomes must partition the candidate set")
            assert (df["n_rescued"] + df["n_requires_allocation"] + df["n_unrescued"]
                    + df["n_unresolved_vintage_label"] == df["n_vintage_candidates"]).all()

        elif rel.endswith("r04_vintage_crosswalk_tract_diagnostic.csv"):
            # Same repair: the per-tract diagnostic names the outcome in
            # `category` and carries the topology that decided it.
            assert "category" in df.columns
            assert set(df["category"]) <= set(core_vintage_categories())
            assert "vintage_topology_relationship_file" in df.columns
            assert len(df) > 1

        elif rel.endswith("r06_robustness_summary.csv"):
            # Estimate rows and audit rows are distinguishable, every row names
            # what it is compared against, and no audit row carries an estimate.
            assert {"row_kind", "comparison_target"} <= set(df.columns)
            assert df["comparison_target"].notna().all()
            audits = df[df["row_kind"] == "audit"]
            assert len(audits) >= 1, "ROB4 must appear as an audit row"
            assert audits["primary_estimate"].isna().all()
            assert audits["robustness_estimate"].isna().all()
            assert audits["audit_value"].notna().all()
            assert set(df["robustness_id"]) >= {"ROB1", "ROB2a", "ROB2b", "ROB4"}

    def test_rob3_records_the_counting_unit(self) -> None:
        """The columns added to ROB3/ROB3b must state the counting unit both
        sides were built under — that is the whole point of adding them.
        (Asserted 'window' and 'terms' against the window rerun until 2026-09-15.)"""
        r03 = pd.read_csv(_canonical(
            "output", "tables", "sq1", "robustness", "r03_minimum_policy_floor.csv"))
        assert set(r03["in_force_mode"]) == {"snapshot"}
        assert set(r03["snapshot_date"]) == {"2023-12-31", "2024-12-31"}
        assert set(r03["counting_unit"]) <= {_snapshot_label(2023), _snapshot_label(2024)}
        for date, label in zip(r03["snapshot_date"], r03["counting_unit"]):
            assert label == _snapshot_label(int(str(date)[:4])), (date, label)

    def test_the_regenerated_year_label_carries_the_measured_share(self) -> None:
        """The one narrative column exempted above must still say something true
        and specific: the earlier year's label, derived from its own measured
        RR 2.0 share, with that share embedded in the string.

        THE PRECISION FOLLOWS THE BRANCH (2026-09-15). The producer,
        sq1_core.rr2_year_description, writes the share at 4 decimals when the
        year is fully implemented (share >= 09's RR2_FULL_IMPLEMENTATION_THRESHOLD,
        0.999) and at 2 decimals in a transition year. The window rerun gave a
        transition-year 2023 (91.64%), so ".2f" was the format this test knew;
        under snapshot 2023 is fully implemented (99.9994% in run B), where ".2f"
        would read "100.00%" — a share the label must not claim.
        """
        ctx = pd.read_csv(_canonical(
            "output", "tables", "sq1", "primary", "05_context_change_2023_2024.csv")
        ).set_index("year")
        share = float(ctx.loc[2023, "share_policies_rr2"])
        role = str(ctx.loc[2023, "role"])
        assert role.startswith("context year - ")
        if share >= 0.999:
            shown = f"{100 * share:.4f}%"
            assert "fully implemented" in role, role
        else:
            shown = f"{100 * share:.2f}%"
            assert "transition year" in role, role
        assert shown in role, f"role {role!r} does not carry the measured share {shown}"
        assert role == "context year - " + core.rr2_year_description(
            {"share_policies_rr2": share}, 0.999)
        assert str(ctx.loc[2024, "role"]) == "primary H1 year"

    def _retired_fiar_tract_reproduced_exactly(self, request, window_run: str,
                                               name: str) -> None:
        """THE RETIRED PARQUET REPRODUCTION, kept verbatim as the record of what
        was compared. Not collected (no test_ prefix)."""
        if name in CT_RESTORATION_PARQUETS:
            request.node.add_marker(
                pytest.mark.xfail(strict=True, reason=CT_RESTORATION_REASON))
        expected = pd.read_parquet(os.path.join(BASELINE_DIR, "data", name))
        actual = pd.read_parquet(os.path.join(
            window_run, "data", "processed", produced_parquet_name(name)))
        # Every exemption is a column that DESCRIBES the frame without changing a
        # value, so the counting-unit reproduction this test exists to prove is
        # unaffected by any of them:
        #   counting_unit           what one n_policies record is
        #   income_basis            which ACS variable median_hh_income was read from
        #   income_vintage_rescued  whether that income was imputed by the vintage
        #                           crosswalk rescue rather than read from ACS
        #   income_moe              the ACS 90% margin of error for that income
        #   income_moe_source_column  which ACS column the MOE was read from
        assert_frames_identical(expected, actual, name,
                                allow_extra_columns=frozenset({
                                    "counting_unit",
                                    "income_basis",
                                    "income_vintage_rescued",
                                    "income_moe",
                                    "income_moe_source_column"}))

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_counting_unit_column_present_and_self_describing(self, year: int) -> None:
        """(Parametrised over the two BASELINE_PARQUETS of the window rerun and
        asserting 'terms' until 2026-09-15.)"""
        name = f"fiar_tract_{REGRESSION_INCOME_BASIS}_{year}.parquet"
        actual = pd.read_parquet(_canonical("data", "processed", name))
        assert "counting_unit" in actual.columns
        values = set(actual["counting_unit"].unique())
        assert len(values) == 1, f"{name} carries {len(values)} counting units"
        assert values == {_snapshot_label(year)}

    def test_manifest_records_the_counting_unit(self) -> None:
        """(Asserted window mode and the annual-window SQL until 2026-09-15.)"""
        with open(_canonical("output", "tables", "sq1", "sq1_primary_manifest.json"),
                  encoding="utf-8") as fh:
            manifest = json.load(fh)
        block = manifest["counting_unit"]
        assert block["in_force_mode"] == "snapshot"
        assert block["snapshot_month_day"] == "12-31"
        assert block["exclude_cancelled_at_snapshot"] is True
        for year in ("2023", "2024"):
            assert block["resolved_snapshot_date"][year] == f"{year}-12-31"
            assert block["label"][year] == _snapshot_label(int(year))
            sql = block["sql_predicate"][year]
            assert f"policyTerminationDate  > DATE '{year}-12-31'" in sql
            assert f"cancellationDateOfFloodPolicy > DATE '{year}-12-31'" in sql
            assert f"policyTerminationDate >= '{year}-01-01'" not in sql


# =============================================================
# TEST 3 — DIRECTION OF CHANGE
# =============================================================

@requires_nfip
@requires_inputs
class TestSnapshotModeDirection:
    """
    DIRECTIONAL ONLY. These assertions must hold under the corrected definition
    whatever the SQ1 estimates turn out to be. No exact snapshot-mode SQ1 value
    is asserted anywhere: those are unseen results, and pinning them in a test
    would silently convert a finding into an expectation.
    """

    def test_retained_policies_roughly_halve(self, snapshot_run: str) -> None:
        snap = read_audit(snapshot_run).set_index("year")
        base = pd.read_csv(os.path.join(
            BASELINE_DIR, "tables/sq1/primary/01_sample_and_rr2_audit.csv")).set_index("year")
        for year in (2023, 2024):
            ratio = int(base.loc[year, "n_policies"]) / int(snap.loc[year, "n_policies"])
            assert 1.9 <= ratio <= 2.2, (
                f"{year}: window/snapshot retained-policy ratio {ratio:.3f} is outside "
                "[1.9, 2.2] — the two-terms-per-household premise does not hold here")

    def test_raw_in_force_ratio_is_about_two(self, snapshot_run: str) -> None:
        counts = pd.read_csv(os.path.join(
            snapshot_run, "data", "processed",
            f"fiar_sample_counts_{REGRESSION_INCOME_BASIS}.csv")).set_index("year")
        for year, window_records in WINDOW_RECORDS_LAST_MEASURED.items():
            ratio = window_records / int(counts.loc[year, "n_policies_raw"])
            assert 1.9 <= ratio <= 2.2, (
                f"{year}: raw window/snapshot record ratio {ratio:.3f} is outside [1.9, 2.2]")

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_rr2_share_is_effectively_complete(self, snapshot_run: str, year: int) -> None:
        """Under the snapshot definition the legacy-rated terms that expire early
        in the year are no longer in the stock, so BOTH years should read as
        effectively fully RR 2.0-rated."""
        audit = read_audit(snapshot_run).set_index("year")
        share = float(audit.loc[year, "share_policies_rr2"])
        assert share >= 0.999, f"{year}: share_policies_rr2 = {share:.6f} < 0.999"

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_tract_median_premium_rises(self, snapshot_run: str, year: int) -> None:
        """Paired at tract level, so the comparison isolates the definition rather
        than a change in which tracts are retained."""
        snap = read_fiar_tract(snapshot_run, year)[["fips11", "median_premium"]]
        base = pd.read_parquet(
            os.path.join(BASELINE_DIR, "data", f"fiar_tract_{year}.parquet"),
            columns=["fips11", "median_premium"])
        paired = base.merge(snap, on="fips11", suffixes=("_window", "_snapshot"))
        assert len(paired) > 0, f"{year}: no tracts present under both definitions"
        med_window = float(paired["median_premium_window"].median())
        med_snapshot = float(paired["median_premium_snapshot"].median())
        assert med_snapshot > med_window, (
            f"{year}: tract median premium did not rise "
            f"({med_window:,.0f} -> {med_snapshot:,.0f})")

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_counting_unit_is_recorded_as_a_snapshot(self, snapshot_run: str, year: int) -> None:
        df = read_fiar_tract(snapshot_run, year)
        values = set(df["counting_unit"].unique())
        assert values == {f"policies in force at {year}-12-31, excluding records "
                          "cancelled on or before that date"}

    def test_sample_definition_states_the_counting_unit(self, snapshot_run: str) -> None:
        bench = pd.read_csv(os.path.join(
            snapshot_run, "output", "tables", "sq1", "primary",
            "03_benchmark_comparison_2024.csv")).iloc[0]
        sample = str(bench["project_sample"])
        assert "point-in-time snapshot" in sample
        assert "12-31" in sample

    def test_manifest_records_the_snapshot(self, snapshot_run: str) -> None:
        with open(os.path.join(snapshot_run, "output", "tables", "sq1",
                               "sq1_primary_manifest.json"), encoding="utf-8") as fh:
            manifest = json.load(fh)
        block = manifest["counting_unit"]
        assert block["in_force_mode"] == "snapshot"
        assert block["exclude_cancelled_at_snapshot"] is True
        assert block["resolved_snapshot_date"]["2024"] == "2024-12-31"
        assert "cancellationDateOfFloodPolicy" in block["sql_predicate"]["2024"]
