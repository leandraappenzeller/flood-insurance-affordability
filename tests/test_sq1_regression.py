"""
TEST_SQ1_REGRESSION.PY — the SQ1 change ledger
============================================================================
PURPOSE
-------
Prove, artefact by artefact, that a change to the SQ1 script family moved
EXACTLY what it was supposed to move and nothing else.

The mechanism is a declared CHANGE LEDGER. Every artefact and column that a
commit is ALLOWED to change is listed in `LEDGER` below, with the task that
changes it and the reason. The test then asserts two things:

  1. every artefact NOT on the ledger is identical to the frozen baseline —
     byte-identical for parquet, numerically identical to within `RTOL` for CSV
     numeric columns and exactly equal for CSV string columns, and identical
     modulo the volatile keys for a run manifest;

  2. every artefact ON the ledger changed ONLY in the declared columns — a
     ledger entry is a licence to change the named columns, never a blanket
     exemption for the whole file.

An undeclared change fails the test. A declared change that did not happen also
fails it (`test_ledger_entries_are_live`), so the ledger cannot accumulate stale
entries that quietly excuse future drift.

THE BASELINE
------------
`tests/baseline/sq1_current/`, written by `tests/capture_sq1_baseline.py` at the
commit recorded in that directory's README. It is frozen: it is NOT re-captured
as the work proceeds, because a baseline that moves with the code proves
nothing. It is deliberately separate from `tests/baseline/tables/`, which is the
older annual-window fixture owned by `test_regression_counting_unit.py`.

WHAT THIS FILE MAY NEVER DO
---------------------------
  * run an analysis script (it compares artefacts already on disk);
  * re-capture or modify the baseline;
  * skip an artefact silently — a missing current artefact is a failure.

RUN
---
  python -m pytest tests/test_sq1_regression.py -v

If the SQ1 chain has not been run since the last edit, the comparison is against
stale artefacts. Run the chain first:
  python run_sq1.py --income-basis B19013
  python run_sq1.py --income-basis B25119_owner
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE_ARTEFACTS = os.path.join(REPO_ROOT, "tests", "baseline", "sq1_current", "artefacts")
BASELINE_MANIFEST = os.path.join(REPO_ROOT, "tests", "baseline", "sq1_current", "MANIFEST.sha256")

# Relative tolerance for numeric CSV comparison. The brief's requirement is
# 1e-12; float round-tripping through CSV text is exact well below that, so a
# difference above this threshold is a real change, never formatting noise.
RTOL: float = 1e-12

# =============================================================
# THE IGNORE LIST — one place, imported by anything that needs it
# =============================================================
# Manifest keys that CANNOT be identical between two runs of identical code, and
# whose difference therefore says nothing about BEHAVIOUR. Compared as
# slash-joined paths into the JSON tree. Anything not listed here IS compared.
#
# WHY /environment IS HERE, AND WHY THAT IS NOT A LEDGER ENTRY
# ------------------------------------------------------------
# This suite failed once on /environment/python_version, and that was the right
# behaviour from the wrong test. An interpreter difference is not a RESULT
# difference: it says the artefact was produced somewhere else, which is a fact
# about provenance, not about whether the code moved a number.
#
# Ledgering python_version would have been the wrong fix twice over. A ledger
# entry is a licence to change a field, so it would have made this suite blind
# to environment drift permanently — the one check that had just proved its
# worth by catching a run under the wrong interpreter. Instead the concern is
# SPLIT: this file stops asking the question, and
# tests/test_environment_agreement.py starts asking it directly, of every
# manifest under output/, against the interpreter actually running.
#
# The rule for adding to this list: a key belongs here only if two runs of
# IDENTICAL code on IDENTICAL inputs must differ in it. Anything that can be
# identical across such runs is a result and must be compared.
VOLATILE_MANIFEST_KEYS: tuple[str, ...] = (
    "/executed_utc",        # wall-clock time of the run
    "/runtime_seconds",     # wall-clock duration of the run
    "/git",                 # commit, branch and working-tree state
    "/environment",         # interpreter, platform and package versions —
                            # checked by test_environment_agreement.py instead
)


# =============================================================
# THE CHANGE LEDGER
# =============================================================

@dataclass(frozen=True)
class LedgerEntry:
    """One declared, intentional change.

    artefact  project-relative path, exactly as it appears in MANIFEST.sha256.
    columns   the columns this change is allowed to touch. ("*",) licenses the
              whole file and must carry a reason saying why a column-level
              declaration was not possible (a changed row COUNT, for example,
              cannot be expressed as a column list).
    change    added | modified | removed | restructured | new_file
    task      the brief's task number, so a reviewer can find the intent.
    reason    why the artefact moves. Read by a human, not by the test.
    """

    artefact: str
    columns: tuple[str, ...]
    change: str
    task: str
    reason: str


_MANIFESTS_PRIMARY = ("output/tables/sq1/sq1_primary_manifest.json",
                      "output/tables/sq1_B25119/sq1_primary_manifest.json")
_MANIFESTS_ROBUST = ("output/tables/sq1/sq1_robustness_manifest.json",
                     "output/tables/sq1_B25119/sq1_robustness_manifest.json")

# ---------------------------------------------------------------
# Task 2 — one script per stage, income basis as a CLI argument
# ---------------------------------------------------------------
# The brief asks commit 2 to pass with an EMPTY ledger. That is not reachable,
# and the reason is in the brief's own locked decisions rather than in the
# refactor: D2 removes the multi-basis loop, so a run no longer writes the OTHER
# basis's tract files and the manifest's `outputs` list necessarily gets shorter;
# and 5.5 requires 09b to read the basis from the primary manifest, which the
# manifest therefore has to record. Both are manifest-only.
#
# What the brief's requirement is actually protecting IS satisfied: every
# RESULT artefact — all 26 tables across both bases, and every parquet — is
# byte-identical to the frozen baseline. Nothing below touches a number.
_TASK2 = tuple(
    LedgerEntry(
        artefact=m,
        columns=("/income_basis/*",),
        change="added",
        task="2 (D1, 5.5)",
        reason=("the run now records WHICH ACS median was the FIAR denominator. "
                "09b reads this block and refuses to run against a primary tree "
                "built on another basis, which a prose docstring could not enforce."),
    )
    for m in _MANIFESTS_PRIMARY + _MANIFESTS_ROBUST
) + (
    # B19013 ONLY. The deleted B25119 edition already carried a single-element
    # INCOME_BASES, so it never wrote another basis's files and its `outputs`
    # list is unaffected — declaring it here too would be a stale licence.
    LedgerEntry(
        artefact="output/tables/sq1/sq1_primary_manifest.json",
        columns=("/outputs/*",),
        change="removed",
        task="2 (D2)",
        reason=("the multi-basis loop is gone: a run writes only its own basis's "
                "fiar_tract files, so B25119_owner's two parquet paths leave this "
                "list and every later index shifts. No file content changes."),
    ),
) + tuple(
    LedgerEntry(
        artefact=m,
        columns=("/robustness/implemented_in",),
        change="modified",
        task="2 (D1)",
        reason=("names the surviving single script and its --income-basis argument "
                "instead of the deleted per-basis edition 09b_SQ1_robustness_B19013.py."),
    )
    for m in _MANIFESTS_PRIMARY
)


# ---------------------------------------------------------------
# Task 3 — income-basis correctness and rescued-tract provenance
# ---------------------------------------------------------------
_TRACT_PARQUETS = tuple(
    f"data/processed/{stem}_{basis}_{year}.parquet"
    for stem in ("matched_tract", "fiar_tract")
    for basis in ("B19013", "B25119_owner")
    for year in (2023, 2024)
)

# Artefacts that record a SHA-256 of something else. When a hashed artefact
# legitimately changes, its digest changes too — a consequence, not a separate
# decision. Listed explicitly per key so this stays a licence for the two tract
# files that actually moved, not for provenance in general.
_HASH_CASCADE = (
    LedgerEntry(
        artefact="output/tables/sq1/sq1_primary_manifest.json",
        columns=("/inputs[0]/sha256", "/inputs[1]/sha256"),
        change="modified", task="3.3",
        reason=("digests of the matched_tract files, which gained the "
                "income_vintage_rescued column."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/sq1_primary_manifest.json",
        columns=("/inputs[0]/sha256", "/inputs[1]/sha256"),
        change="modified", task="3.3",
        reason=("digests of the matched_tract files, which gained the "
                "income_vintage_rescued column."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/sq1_robustness_manifest.json",
        columns=("/inputs[3]/sha256", "/inputs[4]/sha256"),
        change="modified", task="3.3",
        reason=("digests of the fiar_tract files, which gained the "
                "income_vintage_rescued column."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/sq1_robustness_manifest.json",
        columns=("/inputs[3]/sha256", "/inputs[4]/sha256",
                 "/depends_on_primary/sha256/01_sample_and_rr2_audit.csv",
                 "/depends_on_primary/sha256/02_fiar_distribution_2024.csv",
                 "/depends_on_primary/sha256/03_benchmark_comparison_2024.csv"),
        change="modified", task="3.1, 3.3",
        reason=("digests of the fiar_tract files and of the three B25119 primary "
                "tables whose formula / sample-definition strings were corrected."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        columns=("/input_hashes/data/processed/fiar_tract_B19013_2023.parquet",
                 "/input_hashes/data/processed/fiar_tract_B19013_2024.parquet"),
        change="modified", task="3.3",
        reason=("digests of the fiar_tract files, which gained the "
                "income_vintage_rescued column."),
    ),
)

_TASK3 = tuple(
    LedgerEntry(
        artefact=p,
        columns=("income_vintage_rescued",),
        change="added", task="3.3",
        reason=("whether this tract's income was IMPUTED by the vintage crosswalk "
                "rescue rather than read from ACS. Carried per tract because the "
                "imputation is basis-dependent and biased where no bracket table "
                "exists, so 09e must be able to exclude these tracts to isolate the "
                "denominator rather than the estimator."),
    )
    for p in _TRACT_PARQUETS
) + _HASH_CASCADE + (
    # NOTE: no B19013 table appears here. The basis-dependent formula builder
    # reproduces the B19013 strings byte-for-byte, which is what makes it safe.
    LedgerEntry(
        artefact="output/tables/sq1_B25119/primary/01_sample_and_rr2_audit.csv",
        columns=("fiar_cbo_formula", "sample"),
        change="modified", task="3.1",
        reason=("these columns claimed the denominator was 'tract median household "
                "income' while the run divided by the owner-occupied median. They "
                "now name the denominator actually used."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/primary/02_fiar_distribution_2024.csv",
        columns=("fiar_formula", "sample_definition"),
        change="modified", task="3.1",
        reason=("the formula and sample strings named the all-household median while "
                "the run divided by the owner-occupied median (B25119_002E)."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/primary/03_benchmark_comparison_2024.csv",
        columns=("project_fiar_formula", "project_sample"),
        change="modified", task="3.1",
        reason=("the benchmark comparison described its own denominator falsely; the "
                "strings now name the owner-occupied median it actually used."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/primary/07_burden_band_comparison_2024.csv",
        columns=("fiar_formula",),
        change="modified", task="3.1",
        reason=("same false denominator string as tables 01-03, corrected to the "
                "owner-occupied median."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/illustrative/top_fiar_tracts_2024.csv",
        columns=("sample_definition",),
        change="modified", task="3.1",
        reason=("the sample definition named ACS 5-year B19013 in a table built on "
                "the B25119 owner-occupied median."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/illustrative/top_premium_tracts_2024.csv",
        columns=("sample_definition",),
        change="modified", task="3.1",
        reason=("the sample definition named ACS 5-year B19013 in a table built on "
                "the B25119 owner-occupied median."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/sq1_primary_manifest.json",
        columns=("/fiar_definitions/FIAR_mean", "/fiar_definitions/FIAR_median",
                 "/sample/definition"),
        change="modified", task="3.1",
        reason=("the manifest recorded the B19013 formula strings for a run executed "
                "on the owner-occupied median."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/sq1_robustness_manifest.json",
        columns=("/fiar_definitions/FIAR_mean", "/fiar_definitions/FIAR_median"),
        change="modified", task="3.1",
        reason=("the manifest recorded the B19013 formula strings for a battery run "
                "on the owner-occupied median."),
    ),
)


# ---------------------------------------------------------------
# Task 4 — CBO benchmark data year and source pages (D5, D6)
# ---------------------------------------------------------------
_TREES = ("output/tables/sq1", "output/tables/sq1_B25119")

_TASK4 = tuple(
    LedgerEntry(
        artefact=f"{t}/primary/03_benchmark_comparison_2024.csv",
        columns=("benchmark_year", "benchmark_data_date",
                 "benchmark_publication_year", "benchmark_source", "conclusion"),
        change="modified", task="4 (D5, D6)",
        reason=("benchmark_year was the PUBLICATION year 2017; the compared policies "
                "were in force on 2016-08-31, so it is now 2016 and the data date and "
                "publication year sit beside it as their own columns. The source "
                "string cites pp. 19-21 rather than a single page, and the generated "
                "conclusion names the data date instead of implying a 2017 comparison."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/primary/04_h1_summary_2024.csv",
        columns=("benchmark_year", "benchmark_data_date", "thesis_ready_conclusion"),
        change="added", task="4 (D6)",
        reason=("the thesis-ready sentence said 'the 0.80% CBO (2017) benchmark', "
                "dating the COMPARISON by the publication year. It now cites CBO "
                "(2017) and dates the compared policies 2016-08-31, and the two "
                "dates are also stored as columns."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/primary/07_burden_band_comparison_2024.csv",
        columns=("reference_band_source",),
        change="modified", task="4 (D5, D6)",
        reason=("the band's source string cited a single page for a range that spans "
                "pp. 19-21, and did not record the date of the policies described."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/sq1_primary_manifest.json",
        columns=("/benchmarks[0]/source",
                 "/distributional_comparison/reference_band_source"),
        change="modified", task="4 (D5)",
        reason="the two source strings now cite pp. 19-21 rather than a single page.",
    )
    for t in _TREES
) + (
    LedgerEntry(
        artefact="output/tables/sq1/sq1_robustness_manifest.json",
        columns=("/depends_on_primary/sha256/03_benchmark_comparison_2024.csv",
                 "/depends_on_primary/sha256/04_h1_summary_2024.csv"),
        change="modified", task="4",
        reason="digests of the two primary tables whose benchmark dating was corrected.",
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/sq1_robustness_manifest.json",
        columns=("/depends_on_primary/sha256/04_h1_summary_2024.csv",),
        change="modified", task="4",
        reason=("digest of the H1 summary whose benchmark dating was corrected. Table "
                "03's digest is already licensed under Task 3 for this tree."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        columns=("/input_hashes/output/tables/sq1/primary/03_benchmark_comparison_2024.csv",),
        change="modified", task="4",
        reason="digest of the primary benchmark table whose dating was corrected.",
    ),
)


# ---------------------------------------------------------------
# Task 5 — mechanical defects (A2, A3, A4, A5, A7)
# ---------------------------------------------------------------
_TASK5 = tuple(
    LedgerEntry(
        artefact=f"{t}/primary/01_sample_and_rr2_audit.csv",
        columns=("raw_in_force_totals_status",),
        change="added", task="5 (A4)",
        reason=("says whether the raw in-force totals were measured or are "
                "unavailable. They used to be -1 when unavailable — a sentinel in "
                "an integer count column, and the same -1 that the attrition table "
                "used to mean 'removed'."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/primary/05_context_change_2023_2024.csv",
        columns=("table_note",),
        change="added", task="5 (A3)",
        reason=("the context caveat was set on DataFrame.attrs, which to_csv does "
                "not persist, so it never reached the written file. It is now a "
                "column and survives."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/primary/07_burden_band_comparison_2024.csv",
        columns=("table_note",),
        change="added", task="5 (A3)",
        reason=("the 'descriptive, not tested' caveat was set on DataFrame.attrs "
                "and lost on write. It is now a column."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/diagnostics/sample_attrition_reconciliation.csv",
        columns=("n_tracts", "n_policies",                       # removed
                 "n_tracts_removed", "n_policies_removed",
                 "n_tracts_remaining", "n_policies_remaining",
                 "direction", "value_status"),
        change="restructured", task="5 (A4)",
        reason=("n_tracts and n_policies each carried three meanings at once: a "
                "remaining count on stage rows, a NEGATIVE count meaning 'this "
                "many were removed' on ACS-join rows, and -1 meaning 'unknown'. "
                "Removal and remainder are now separate, always-non-negative "
                "columns; direction says what a stage does; value_status "
                "distinguishes measured from unavailable, so no sentinel number "
                "is needed and unknown is pd.NA."),
    )
    for t in _TREES
) + (
    LedgerEntry(
        artefact="output/tables/sq1/sq1_robustness_manifest.json",
        columns=("/depends_on_primary/sha256/01_sample_and_rr2_audit.csv",),
        change="modified", task="5 (A4)",
        reason="digest of the audit table, which gained raw_in_force_totals_status.",
    ),
    LedgerEntry(
        artefact="output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        columns=("/input_hashes/output/tables/sq1/primary/01_sample_and_rr2_audit.csv",),
        change="modified", task="5 (A4)",
        reason="digest of the audit table, which gained raw_in_force_totals_status.",
    ),
)


# ---------------------------------------------------------------
# Task 6 — inference completeness (A6, B2)
# ---------------------------------------------------------------
_TASK6 = tuple(
    LedgerEntry(
        artefact=f"{t}/primary/02_fiar_distribution_2024.csv",
        columns=("ci_low", "ci_high", "ci_low_percent", "ci_high_percent",
                 "ci_level", "bootstrap_unit", "bootstrap_draws", "valid_draws",
                 "seed", "shared_resample"),
        change="added", task="6 (A6)",
        reason=("every statistic in the primary distribution table now carries a "
                "95% county-block bootstrap interval — the percentiles, the IQR, "
                "both percentile ratios and both exceedance shares. They were bare "
                "point estimates beside a benchmark comparison that did carry an "
                "interval, which invited reading the spread as known more precisely "
                "than the centre. One shared resample per weighting, so the "
                "intervals are mutually coherent. No point estimate moves."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/robustness/r06_robustness_summary.csv",
        columns=("*",),
        change="added", task="6 (B2)",
        reason=("gains a 12-row band-comparison family (ROB3-band, ROB3b-band). "
                "Primary table 07 is a reported result that had no robustness "
                "coverage at all. A whole-file licence is used because the change "
                "is a ROW COUNT, which cannot be expressed as a column list; the "
                "pre-existing rows are unchanged."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/sq1_robustness_manifest.json",
        columns=("/checks/*", "/outputs/*",
                 "/depends_on_primary/sha256/05_context_change_2023_2024.csv",
                 "/depends_on_primary/sha256/07_burden_band_comparison_2024.csv"),
        change="added", task="6 (B2)",
        reason=("the checks array gains the band-comparison rows and every later "
                "index shifts; outputs gains r07_burden_band_robustness.csv; and "
                "tables 05 and 07 are now validated by the battery, so their "
                "digests appear in depends_on_primary for the first time."),
    )
    for t in _TREES
) + (
    LedgerEntry(
        artefact="output/tables/sq1/sq1_robustness_manifest.json",
        columns=("/depends_on_primary/sha256/02_fiar_distribution_2024.csv",),
        change="modified", task="6 (A6)",
        reason="digest of the distribution table, which gained the interval columns.",
    ),
)


# ---------------------------------------------------------------
# Task 7 — robustness battery corrections (B1, B3, B4, B5)
# ---------------------------------------------------------------
_TASK7 = tuple(
    LedgerEntry(
        artefact=f"{t}/robustness/r02_no_contents_coverage_subsample.csv",
        columns=("*",),
        change="restructured", task="7 (B3)",
        reason=("the single ROB2 row applied the policy floor to the no-contents "
                "SUBSAMPLE, changing the retained tract set too, and compared the "
                "result against the full primary sample — three changes under a "
                "one-factor label, in the file whose principle is one factor at a "
                "time. It is replaced by a decomposition on a fixed reference tract "
                "set T: ROB2a, ROB2b, and the two differences (policy composition "
                "within T, tract selection T vs full) each with its own interval. A "
                "whole-file licence is used because the row count and schema both "
                "change."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/robustness/r06_robustness_summary.csv",
        columns=("row_kind", "comparison_target", "benchmark_reading_primary",
                 "benchmark_reading_robust", "reading_unchanged",
                 "benchmark_reading_basis", "stability_criterion",
                 "audit_metric", "audit_value", "audit_criterion"),
        change="added", task="7 (B1, B4, B5)",
        reason=("B1: conclusion_stable now requires the second condition the design "
                "always claimed — within tolerance AND the benchmark reading "
                "unchanged. B4: ROB4's resolution rate leaves robustness_estimate "
                "(which holds FIAR ratios elsewhere) for audit_value, and row_kind "
                "separates audits from estimates. B5: comparison_target names what "
                "each row is compared against, because ROB1's reference is its own "
                "internal aggregate and was sitting in a column called "
                "primary_estimate."),
    )
    for t in _TREES
) + tuple(
    LedgerEntry(
        artefact=f"{t}/robustness/r04_vintage_crosswalk_tract_diagnostic.csv",
        columns=("*", "unmatched_category"),
        change="restructured", task="7 (D4)",
        reason=("ROB4 matched only category == 'vintage', but 07 relabels a rescued "
                "tract 'vintage_rescued' and every vintage tract is now rescued, so "
                "the check silently selected nothing, wrote no file, and left an "
                "older run's r04 on disk making a claim about a check that had not "
                "run. It now audits both categories, so the file has rows again."),
    )
    for t in _TREES

) + (
    # Declared per tree: the two stale r04 files left on disk happened to differ
    # in different columns, and a shared entry would over-declare for one of them.
    LedgerEntry(
        artefact="output/tables/sq1/robustness/r04_vintage_crosswalk_audit.csv",
        columns=("n_vintage_classified", "n_resolved", "n_unresolved",
                 "resolution_rate", "n_policies_unresolved",
                 "effect_on_sq1_results"),
        change="modified", task="7 (D4)",
        reason=("the same dead-filter fix: the audit summary is recomputed on the "
                "tracts actually classified vintage. effect_on_sq1_results no longer "
                "asserts that every audited tract 'failed the ACS join and is absent "
                "from the analysis sample', which stopped being true when the "
                "crosswalk rescue was added; it is derived per tract instead."),
    ),
) + tuple(
    LedgerEntry(
        artefact=f"{t}/robustness/r04_vintage_crosswalk_audit.csv",
        columns=("n_vintage_classified", "n_resolved", "effect_on_sq1_results"),
        change="modified", task="7 (D4)",
        reason=("the same dead-filter fix: the audit summary is recomputed on the "
                "tracts actually classified vintage. effect_on_sq1_results no longer "
                "asserts that every audited tract 'failed the ACS join and is absent "
                "from the analysis sample', which stopped being true when the "
                "crosswalk rescue was added; it is derived per tract instead."),
    )
    for t in ("output/tables/sq1_B25119",)
) + (
    LedgerEntry(
        artefact="output/tables/sq1/appendix/a04_choi_robustness_summary.csv",
        columns=("*",),
        change="modified", task="7 (B3)",
        reason=("the appendix reads 09b's no-contents check, whose id and sample "
                "changed with the decomposition; it now reads ROB2a, the direct "
                "successor row, on the fixed tract set T."),
    ),
    # a05 and the appendix's own result block are deliberately ABSENT here. The
    # appendix reads the decomposition's successor row (ROB2a) and reaches the
    # same conclusion it did before, so nothing in its summary moves — which is
    # the useful thing to know, and the ledger says it by staying silent.
    LedgerEntry(
        artefact="output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        columns=("/input_hashes/output/tables/sq1/robustness/"
                 "r02_no_contents_coverage_subsample.csv",),
        change="modified", task="7 (B3)",
        reason="digest of the restructured r02 the appendix reads.",
    ),
)


# ---------------------------------------------------------------
# Task 9 — the income margin of error (X3)
# ---------------------------------------------------------------
# X3 HELD: 04 pulls the income MOE and 05 checks it, but nothing carried it past
# the ACS join, so every SQ1 output used the tract income as though it were
# measured exactly.
_TASK9 = tuple(
    LedgerEntry(
        artefact=p,
        columns=("income_moe", "income_moe_source_column"),
        change="added", task="9 (X3)",
        reason=("the ACS 90% margin of error for the FIAR denominator, and the ACS "
                "column it came from. Carried to a fixed schema position with its "
                "source recorded beside it, so the column order stays "
                "basis-independent while the provenance stays unambiguous."),
    )
    for p in _TRACT_PARQUETS
) + tuple(
    LedgerEntry(
        artefact=f"{t}/sq1_robustness_manifest.json",
        columns=("/open_decisions/*",),
        change="added", task="9",
        reason=("ROB7's CV threshold is NOT pre-declared, so the check is reported "
                "as a grid and no row is the result. It is recorded here rather "
                "than in `checks` or r06, because those carry one row per check "
                "with a stability verdict and a grid row there would designate a "
                "threshold the author has not chosen."),
    )
    for t in _TREES
) + (
    LedgerEntry(
        artefact="output/tables/sq1_B25119/sq1_primary_manifest.json",
        columns=("/outputs/*",),
        change="added", task="9",
        reason=("the B25119 primary run now also writes the income-denominator "
                "precision diagnostic, so its outputs list gains an entry."),
    ),
)


# ---------------------------------------------------------------
# Task 10 — reproducibility infrastructure (D9)
# ---------------------------------------------------------------
_ALL_MANIFESTS = (_MANIFESTS_PRIMARY + _MANIFESTS_ROBUST
                  + ("output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",))

_TASK10 = tuple(
    LedgerEntry(
        artefact=m,
        columns=("/provenance/*",),
        change="added", task="10 (D9)",
        reason=("per-input path, SHA-256, size and modification time; the pinned "
                "environment files and their digests; and either data/provenance.json "
                "or, as now, an explicit list of the upstream acquisition facts that "
                "are STILL UNRECORDED. The subtree is licensed as a whole because "
                "its inputs[] entries carry a modification time, which legitimately "
                "changes whenever the chain regenerates its own inputs."),
    )
    for m in _ALL_MANIFESTS
) + (
    LedgerEntry(
        artefact="output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        columns=("/counting_unit/*",),
        change="added", task="10 (D9)",
        reason=("the appendix manifest was the one that recorded no counting unit. "
                "n_policies keeps its name across the counting-unit correction, so a "
                "manifest without this block cannot tell a reader whether its counts "
                "are policies in force or policy terms. It is echoed from 09's "
                "manifest rather than read from 07, which this file may never import."),
    ),
)

# Each commit appends its own entries. An entry is a licence to change the named
# columns of the named artefact — never a blanket exemption for the file.
LEDGER: tuple[LedgerEntry, ...] = (
    _TASK2 + _TASK3 + _TASK4 + _TASK5 + _TASK6 + _TASK7 + _TASK9 + _TASK10)


def ledger_for(artefact: str) -> list[LedgerEntry]:
    """Every ledger entry covering *artefact*."""
    return [e for e in LEDGER if e.artefact == artefact]


def licensed_columns(artefact: str) -> set[str]:
    """The union of columns any ledger entry licenses for *artefact*."""
    cols: set[str] = set()
    for e in ledger_for(artefact):
        cols.update(e.columns)
    return cols


def is_licensed(name: str, licensed: set[str]) -> bool:
    """Whether one changed column / JSON key is covered by the ledger.

    An entry ending in `/*` licenses a whole JSON SUBTREE. That exists for one
    honest reason: a manifest key like `/outputs[7]` is a position in a list, and
    when the list changes length every later index differs. Declaring forty
    shifted indices would describe the shift rather than the change. `/outputs/*`
    says what actually happened — this run writes a different set of files — and
    is still scoped to that one key, never to the manifest as a whole.
    """
    if name in licensed:
        return True
    for entry in licensed:
        if not entry.endswith("/*"):
            continue
        stem = entry[:-2]                       # "/outputs/*" -> "/outputs"
        # A child is reached either by a key ("/x/y") or by a list index
        # ("/x[3]"); both belong to the subtree the entry names.
        if name == stem or name.startswith(stem + "/") or name.startswith(stem + "["):
            return True
    return False


# =============================================================
# BASELINE ACCESS
# =============================================================

def read_baseline_manifest() -> dict[str, str]:
    """{project-relative path: sha256} for every frozen artefact."""
    if not os.path.exists(BASELINE_MANIFEST):
        pytest.skip(
            f"No SQ1 baseline at {BASELINE_MANIFEST}; "
            "run `python tests/capture_sq1_baseline.py` after running the chain.")
    out: dict[str, str] = {}
    with open(BASELINE_MANIFEST, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            digest, path = line.split("  ", 1)
            out[path] = digest
    return out


BASELINE = read_baseline_manifest() if os.path.exists(BASELINE_MANIFEST) else {}
ARTEFACTS = sorted(BASELINE)


def _pair(artefact: str) -> tuple[str, str]:
    """(frozen path, current path) for one artefact."""
    return (os.path.join(BASELINE_ARTEFACTS, artefact),
            os.path.join(REPO_ROOT, artefact))


# =============================================================
# COMPARISON PRIMITIVES
# =============================================================

def _flatten(obj: object, prefix: str = "") -> dict[str, object]:
    """A JSON tree as {slash-path: leaf value}."""
    out: dict[str, object] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(_flatten(v, f"{prefix}/{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(_flatten(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = obj
    return out


def _is_volatile(key: str) -> bool:
    return any(key == v or key.startswith(v + "/") or key.startswith(v + "[")
               for v in VOLATILE_MANIFEST_KEYS)


def _leaves_equal(a: object, b: object) -> bool:
    """Whether two JSON leaves are equal, counting NaN as equal to NaN.

    A manifest legitimately stores NaN where a quantity does not exist — ROB4's
    `primary_estimate`, for instance, because there is no primary estimate of a
    classification resolution rate. Plain `!=` reports NaN != NaN and would flag
    every such field as changed on every run.
    """
    if isinstance(a, float) and isinstance(b, float):
        if np.isnan(a) and np.isnan(b):
            return True
        return bool(np.isclose(a, b, rtol=RTOL, atol=0.0, equal_nan=False))
    return a == b


def diff_json(old_path: str, new_path: str) -> set[str]:
    """The set of non-volatile JSON key paths that differ."""
    with open(old_path, encoding="utf-8") as fh:
        old = _flatten(json.load(fh))
    with open(new_path, encoding="utf-8") as fh:
        new = _flatten(json.load(fh))
    keys = (set(old) | set(new)) - {k for k in set(old) | set(new) if _is_volatile(k)}
    return {k for k in keys
            if not _leaves_equal(old.get(k, "<absent>"), new.get(k, "<absent>"))}


def _columns_equal(a: pd.Series, b: pd.Series) -> bool:
    """Whether one column is unchanged: numerics within RTOL, everything else
    exactly, with NaN counted as equal to NaN in both cases."""
    if len(a) != len(b):
        return False
    if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
        av, bv = a.to_numpy(dtype=float), b.to_numpy(dtype=float)
        both_nan = np.isnan(av) & np.isnan(bv)
        close = np.isclose(av, bv, rtol=RTOL, atol=0.0, equal_nan=False)
        return bool(np.all(both_nan | close))
    av, bv = a.astype("object"), b.astype("object")
    return bool(((av == bv) | (av.isna() & bv.isna())).all())


def diff_csv(old_path: str, new_path: str) -> set[str]:
    """The set of column names that differ between two CSVs.

    A changed ROW COUNT cannot be attributed to any single column, so it is
    reported as the pseudo-column "*" — which only a ("*",) ledger entry can
    license. That is deliberate: a table that gained or lost rows is a
    structural change and must be declared as one.
    """
    old = pd.read_csv(old_path)
    new = pd.read_csv(new_path)
    changed = (set(old.columns) ^ set(new.columns))
    if len(old) != len(new):
        changed.add("*")
        return changed
    for col in set(old.columns) & set(new.columns):
        if not _columns_equal(old[col], new[col]):
            changed.add(col)
    return changed


def diff_parquet(old_path: str, new_path: str) -> set[str]:
    """The set of column names that differ between two parquet files."""
    old = pd.read_parquet(old_path)
    new = pd.read_parquet(new_path)
    changed = (set(old.columns) ^ set(new.columns))
    if len(old) != len(new):
        changed.add("*")
        return changed
    for col in set(old.columns) & set(new.columns):
        if not _columns_equal(old[col], new[col]):
            changed.add(col)
    return changed


def diff_artefact(artefact: str) -> set[str]:
    """Every changed column (CSV/parquet) or JSON key path, for one artefact."""
    old_path, new_path = _pair(artefact)
    if artefact.endswith(".json"):
        return diff_json(old_path, new_path)
    if artefact.endswith(".parquet"):
        return diff_parquet(old_path, new_path)
    return diff_csv(old_path, new_path)


# =============================================================
# TESTS
# =============================================================

@pytest.mark.parametrize("artefact", ARTEFACTS)
def test_artefact_present(artefact: str) -> None:
    """Every frozen artefact still exists. A regression baseline cannot be
    satisfied by deleting the artefact it describes."""
    _, current = _pair(artefact)
    assert os.path.exists(current), (
        f"{artefact} is in the baseline but absent from the working tree. "
        "Run the SQ1 chain, or declare its removal in the ledger.")


@pytest.mark.parametrize("artefact", ARTEFACTS)
def test_only_declared_changes(artefact: str) -> None:
    """The core assertion: nothing changed that the ledger did not license."""
    _, current = _pair(artefact)
    if not os.path.exists(current):
        pytest.skip("covered by test_artefact_present")

    changed = diff_artefact(artefact)
    licensed = licensed_columns(artefact)
    undeclared = (set() if "*" in licensed
                  else {c for c in changed if not is_licensed(c, licensed)})

    assert not undeclared, (
        f"\n{artefact} changed in {len(undeclared)} undeclared column(s)/key(s):\n"
        + "\n".join(f"    {c}" for c in sorted(undeclared))
        + "\n\nEither the change is unintended, or it belongs in LEDGER in "
          "tests/test_sq1_regression.py with the task and the reason.")


def test_ledger_entries_are_live() -> None:
    """Every ledger entry describes a change that actually happened.

    Without this, a stale entry would sit in the ledger licensing a column that
    no longer moves — and would silently excuse a future, unrelated change to
    that same column.
    """
    dead: list[str] = []
    for entry in LEDGER:
        _, current = _pair(entry.artefact)
        if entry.artefact not in BASELINE:
            if entry.change != "new_file":
                dead.append(f"{entry.artefact}: not in the baseline and not declared 'new_file'")
            continue
        if not os.path.exists(current):
            continue
        changed = diff_artefact(entry.artefact)
        if "*" in entry.columns:
            if not changed:
                dead.append(f"{entry.artefact}: declared changed, but is identical")
            continue
        # A declared column is live if it changed, or — for a subtree entry —
        # if anything inside that subtree changed.
        never = [c for c in entry.columns
                 if not any(is_licensed(ch, {c}) for ch in changed)]
        if never:
            dead.append(f"{entry.artefact}: declared column(s) {never} did not change")
    assert not dead, (
        "Stale ledger entries — declared changes that did not happen:\n"
        + "\n".join(f"    {d}" for d in dead))


def test_ledger_is_well_formed() -> None:
    """Every entry names a task and a reason, and a whole-file licence explains
    itself. A ledger without reasons is a list of exemptions."""
    for entry in LEDGER:
        assert entry.task, f"{entry.artefact}: ledger entry has no task"
        assert len(entry.reason) > 20, (
            f"{entry.artefact}: ledger reason is too short to be a reason: {entry.reason!r}")
        assert entry.columns, f"{entry.artefact}: ledger entry licenses no columns"
        assert entry.change in {"added", "modified", "removed", "restructured", "new_file"}, (
            f"{entry.artefact}: unknown change kind {entry.change!r}")
