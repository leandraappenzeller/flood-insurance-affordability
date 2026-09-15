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

RETIREMENT
----------
A ledger entry describes a TRANSITION from one frozen baseline to the next. Once
the chain has been run and the baseline re-frozen from that run, the transition
has happened: the declared columns no longer differ from the baseline, and the
entry is spent. It is then RETIRED — moved into `RETIRED` below, stamped with
the date and the reason — rather than deleted, so the record of what changed and
why survives in this file. `LEDGER` holds only entries that are still live;
retired entries license nothing and are not checked for liveness.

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
from dataclasses import dataclass, field, replace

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
    change    added | modified | removed | restructured | new_file | moved

              "moved" is a PATH change with identical bytes — the artefact
              left one location for another and nothing about its contents
              differs. It is distinct from "removed" because nothing was
              deleted, and from "modified" because no number changed; the
              only thing that moved is the key.
    task      the brief's task number, so a reviewer can find the intent.
    reason    why the artefact moves. Read by a human, not by the test.

    retired_on      ISO date the entry was retired, empty while it is live.
    retired_reason  why it was retired. Both are set by `_retire` when the
                    declared change has been realised and frozen into the
                    baseline; a retired entry stays readable here but licenses
                    nothing, because it is not in `LEDGER`.
    """

    artefact: str
    columns: tuple[str, ...]
    change: str
    task: str
    reason: str
    retired_on: str = ""
    retired_reason: str = ""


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
) + (
    # The /open_decisions/* entry that used to sit here has been RETIRED, not
    # deleted in error. It licensed ROB7's record inside the manifest's
    # open_decisions block. ROB7's reporting form is now fixed as a grid, so its
    # record moved to /grid_reported_checks (licensed below, under the CBO
    # block) and open_decisions became an empty list. An empty list flattens to
    # nothing, so that key now MATCHES the baseline, where it did not exist —
    # and a ledger entry describing a change that no longer happens is exactly
    # what test_ledger_entries_are_live exists to catch.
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

# ===============================================================
# THE CBO SOURCE CORRECTIONS (2026-07-28)
# ===============================================================
# The author read CBO (2017) page by page and recorded, per fact, the printed
# page. That check found two factual errors in this project's output, resolved
# every open comparability question, and produced three comparisons the code did
# not report. Every entry below is a consequence of reading the source; none is
# a change of method, and no estimate, interval or verdict moves.
#
# WHAT DID NOT CHANGE, and is the reason this block is all strings and new
# columns: every FIAR value, every bootstrap interval, every effect size and
# both H1 verdicts are byte-identical to the baseline. The parquet files, tables
# 01, 02, 05 and 06, and the whole robustness battery are untouched.

_CBO_TABLE_03 = tuple(
    LedgerEntry(
        artefact=f"{t}/primary/03_benchmark_comparison_2024.csv",
        columns=(
            # --- Task 5.1: the premium comparison ---
            "cbo_premium_benchmark_usd", "cbo_premium_benchmark_universe",
            "cbo_premium_benchmark_data_date", "cbo_premium_benchmark_source",
            "cbo_premium_benchmark_real_usd",
            "premium_deflator", "premium_deflator_source",
            "premium_deflator_series_id", "premium_deflator_from_year",
            "premium_deflator_to_year",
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
            # --- Task 5.2: the coverage comparison ---
            "cbo_coverage_benchmark_usd", "cbo_coverage_benchmark_source",
            "project_median_total_coverage_usd",
            "coverage_difference_nominal_percent",
            "coverage_comparison_deflated",
            "coverage_comparison_deflation_reason",
            "coverage_comparison_limitations",
            # --- Task 4: the equal-weighting justification ---
            "project_aggregation_justification",
            # --- Task 11: a false statement removed ---
            "coverage_context",
        ),
        change="added", task="CBO 4, 5, 11",
        reason=(
            "two comparisons against CBO that do not involve the income "
            "denominator, and are therefore free of the one gap that keeps the "
            "ratio comparison a close analog: the policy-level median PREMIUM "
            "against CBO's $450 (p. 19), nominal and real and at both snapshot "
            "dates, and the median COVERAGE against CBO's $280,000 (p. 19), "
            "nominal only because the statutory building limit is a nominal cap. "
            "project_aggregation_justification records WHY the aggregation is "
            "equal-weighted, from Box 3 rather than from its silence. "
            "coverage_context is MODIFIED, not added: it claimed CBO's coverage "
            "distribution was not held in this repository and could not be "
            "compared, which is now false. No estimate, interval or verdict in "
            "this table moves."),
    )
    for t in _TREES
)

_CBO_TABLE_04 = tuple(
    LedgerEntry(
        artefact=f"{t}/primary/04_h1_summary_2024.csv",
        columns=(
            "thesis_ready_conclusion", "main_limitation",
            "benchmark_qualitative_characterisation",
            "benchmark_qualitative_characterisation_source",
            "benchmark_qualitative_characterisation_value",
            "benchmark_qualitative_characterisation_is_normative",
            "estimate_vs_qualitative_characterisation",
            "benchmark_vs_qualitative_characterisation",
            "ci_spans_qualitative_characterisation",
        ),
        change="added", task="CBO 9, 11",
        reason=(
            "the conclusion now carries CBO's own qualitative characterisation of "
            "its result (p. 2) and states WHERE each quantity falls against it, "
            "so a reader who knows the source is not left to work that out. The "
            "positions are MEASURED and stored as their own columns rather than "
            "asserted in prose: the brief's dictated sentence claimed both the "
            "project estimate and the benchmark fell inside CBO's 'less than 1 "
            "percent', which is false — the measured 2024 estimate is above one "
            "percent. main_limitation is MODIFIED: it said benchmark "
            "comparability was not verified against the source, which is no "
            "longer true now that the source has been read. THE VERDICT LOGIC IS "
            "UNTOUCHED: overall_h1_verdict, cbo_verdict and every number in this "
            "table are byte-identical."),
    )
    for t in _TREES
)

_CBO_TABLE_07 = tuple(
    LedgerEntry(
        artefact=f"{t}/primary/07_burden_band_comparison_2024.csv",
        columns=("reference_band_share_unit", "comparable_to_reference",
                 "non_comparability_reason", "share_difference_percentage_points",
                 "conclusion"),
        change="added", task="CBO 3",
        reason=(
            "A FACTUAL CORRECTION. This table described CBO's reference share as "
            "a share of HOUSEHOLDS. The source says the central two thirds OF THE "
            "RATIOS (p. 18), and a ratio there is one tract's median premium over "
            "that tract's median income, so the reference counts TRACTS. "
            "reference_band_share_unit now records the unit in the table itself. "
            "The correction has a consequence: a share of tracts may only be "
            "differenced against this project's EQUAL-weighted share, so "
            "share_difference_percentage_points is MODIFIED to pd.NA on the "
            "policy-weighted row, which measures a share of policies. That row is "
            "kept — its share and its central interval remain meaningful — and "
            "flagged with comparable_to_reference and a stated reason. The "
            "central-two-thirds interval is unrestricted under both weightings, "
            "because it is a property of this project's own distribution. No "
            "measured share, interval or band edge moves."),
    )
    for t in _TREES
)

_CBO_MANIFESTS = tuple(
    LedgerEntry(
        artefact=m,
        columns=("/inputs/*",),
        change="added", task="CBO 6",
        reason=(
            "data/reference/cpi_u_reference.csv joins the hashed inputs. The CPI-U "
            "values were hardcoded in 09 with a source comment pointing at the BLS "
            "landing page rather than at the series the values came from, naming no "
            "series ID, no geography and no seasonal-adjustment status. They are "
            "now a version-controlled reference table read by core_io.load_cpi_u, "
            "and every manifest that deflates records its digest. The subtree is "
            "licensed as a whole because the list gained an entry and every later "
            "index shifted."),
    )
    for m in _MANIFESTS_PRIMARY + _MANIFESTS_ROBUST
) + tuple(
    LedgerEntry(
        artefact=m,
        columns=("/distributional_comparison/per_weighting[1]/"
                 "share_difference_percentage_points",),
        change="modified", task="CBO 3",
        reason=(
            "the manifest's echo of table 07's policy-weighted row. Set to null "
            "for the same reason as the table: CBO's reference share counts "
            "tracts, so a share of policies is not the same estimand and its "
            "difference against the reference is withheld rather than computed."),
    )
    for m in _MANIFESTS_PRIMARY
) + tuple(
    LedgerEntry(
        artefact=m,
        columns=("/grid_reported_checks/*",),
        change="added", task="ROB7 grid (previous pass), materialised by this re-run",
        reason=(
            "ROB7's record moves out of `open_decisions` and into its own block. "
            "The CV threshold is no longer an open decision: the reporting form is "
            "FIXED as a grid and no row on the grid is the result, so a block "
            "named `open_decisions` was describing it wrongly. `open_decisions` is "
            "kept as an empty list rather than removed, so 'no open decisions' is "
            "stated rather than inferred from a missing key — which is why its own "
            "ledger entry is retired here: an empty list flattens to nothing and "
            "now matches the baseline, where the key did not exist. The grid, the "
            "sample rule and every ROB7 estimate are unchanged."),
    )
    for m in _MANIFESTS_ROBUST
)

_CBO = _CBO_TABLE_03 + _CBO_TABLE_04 + _CBO_TABLE_07 + _CBO_MANIFESTS


# ===============================================================
# RETIREMENT — spent entries, kept for the record
# ===============================================================
# Every entry above was declared against the baseline frozen BEFORE the author
# ran the chain end to end. She has since run 07, 09, 09b, 09c, 09d and 09e for
# both income bases in her own environment and re-frozen the baseline from that
# run, so each declared change is now IN the baseline: the columns no longer
# differ, and every entry above is spent.
#
# They are retired rather than deleted. The declarations stay readable in this
# file — what moved, under which task, and why — but they are not in `LEDGER`,
# so they license nothing and `test_ledger_entries_are_live` does not count
# them. A future change to any of these columns is undeclared drift again, and
# must be declared afresh.

_RETIRED_2026_07_28 = ("realised by the author's full-chain run and superseded "
                       "when the baseline was re-frozen from it")


def _retire(entries: tuple[LedgerEntry, ...], on: str,
            reason: str) -> tuple[LedgerEntry, ...]:
    """Stamp a retirement date and reason onto spent entries."""
    return tuple(replace(e, retired_on=on, retired_reason=reason) for e in entries)


# The counting-unit correction and rescued-tract provenance (Task 3), the
# core_io / core_stats extraction and the reproducibility infrastructure it
# carries (Tasks 9, 10), and the CBO source corrections (the 2026-07-28 block)
# are all in here.
RETIRED: tuple[LedgerEntry, ...] = _retire(
    _TASK2 + _TASK3 + _TASK4 + _TASK5 + _TASK6 + _TASK7 + _TASK9 + _TASK10
    + _CBO,
    on="2026-07-28",
    reason=_RETIRED_2026_07_28,
)


# The D-RULE path move (cleanup brief, Tranche B): 09c's two result tables
# left data/processed/ for output/tables/sq1/response/. Contents unchanged —
# SHA-256 taken before and after the move, identical both times — so these
# entries licensed a KEY change and nothing else. Declared under the OLD paths,
# because those were the keys the baseline held at the time; they were retired
# when the author re-froze against the new ones on 2026-08-02.
_DRULE_MOVES: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="data/processed/fiar_response_gradient.csv",
        columns=("*",),
        change="moved",
        task="D-RULE / P1 (cleanup brief Tranche B)",
        reason=(
            "path move per D-RULE, contents unchanged: moved to "
            "output/tables/sq1/response/fiar_response_gradient.csv. It is a "
            "RESULT table and belongs under output/tables/; it had been "
            "stranded in data/processed/ only because 13_figures read it "
            "there by a fixed path, and that reader moved with it in the same "
            "commit."),
    ),
    LedgerEntry(
        artefact="data/processed/fiar_response_association.csv",
        columns=("*",),
        change="moved",
        task="D-RULE / P1 (cleanup brief Tranche B)",
        reason=(
            "path move per D-RULE, contents unchanged: moved to "
            "output/tables/sq1/response/fiar_response_association.csv, "
            "alongside the gradient table it is reported with."),
    ),
)

# Retired 2026-08-02: the re-freeze has happened — the baseline now holds the
# new keys and the old ones are gone, so both entries are spent.
RETIRED = RETIRED + _retire(
    _DRULE_MOVES,
    on="2026-08-02",
    reason=("spent: path move realised in the cleanup Tranche B commit and "
            "superseded when the author re-froze the SQ1 baseline against "
            "the new paths on 2026-08-02 (author environment, python 3.12.13)"),
)

# ---------------------------------------------------------------
# THE LIVE LEDGER
# ---------------------------------------------------------------
# Each commit appends its own entries. An entry is a licence to change the named
# columns of the named artefact — never a blanket exemption for the file. Empty
# means what it says: the working tree currently matches the frozen baseline in
# every artefact, and nothing is licensed to differ.
LEDGER: tuple[LedgerEntry, ...] = ()

# ===============================================================
# THE ONE RE-FREEZE (2026-09-14) — STEP 1: DECLARED, NOT YET LIVE
#   (STEP 2 EXECUTED 2026-09-15, tranche C4-R: see the retirement below the block.
#    The paragraph that follows is the STEP-1 record, left as it was written.)
# ===============================================================
# X-004d gave the four SQ1 stages that build their manifest BY HAND — 09, 09b,
# 09d, 09e — the same pair/universe/pass_role block core_io.stage_manifest emits
# for everyone else (commit 951d740, in 1657ca7). The code is committed; no
# artefact on disk carries the keys yet, because the author has not re-run the
# chain. Adding these to LEDGER now would fail test_ledger_entries_are_live for
# the right reason, so the block is declared and left out of LEDGER.
#
# STEP 2, at the re-freeze: append _REFREEZE_2026_09 to LEDGER, let liveness
# verify it against the author's fresh artefacts, then re-capture the baseline.
#
# ALL SEVEN manifests in the frozen SQ1 baseline gain the keys, by one of two
# mechanisms. Six are the BESPOKE writers of X-004d (09 and 09b each write both
# income bases, 09d the Choi appendix, 09e the income-basis comparison); the
# seventh, 09c's response-link manifest, goes through core_io.stage_manifest and
# gains them via X-004a. The licence is identical either way, so the two are one
# block with the mechanism named per artefact.
_REFREEZE_BESPOKE_SQ1 = (
    "output/tables/sq1/sq1_primary_manifest.json",                   # 09
    "output/tables/sq1_B25119/sq1_primary_manifest.json",            # 09, B25119
    "output/tables/sq1/sq1_robustness_manifest.json",                # 09b
    "output/tables/sq1_B25119/sq1_robustness_manifest.json",         # 09b, B25119
    "output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",    # 09d
    "output/tables/sq1/sq1_income_basis_manifest.json",              # 09e
)
_REFREEZE_VIA_STAGE_MANIFEST_SQ1 = (
    "output/tables/sq1/sq1_response_link_manifest.json",             # 09c
)

_REFREEZE_2026_09: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(
        artefact=artefact,
        columns=("/pair", "/universe", "/pass_role"),
        change="added",
        task=("X-004d, manifest provenance in the bespoke SQ1 writers (1657ca7)"
              if artefact in _REFREEZE_BESPOKE_SQ1
              else "X-004a, manifest provenance via stage_manifest (1657ca7)"),
        reason=(
            ("this stage builds its manifest dict by hand instead of through "
             "core_io.stage_manifest, so X-004a did not reach it: these would "
             "have been the only manifests at the re-freeze without a pass "
             "block. It now asks core_io.run_context().as_pass_block() for the "
             "same three fields from the same mechanism. "
             if artefact in _REFREEZE_BESPOKE_SQ1
             else "this stage writes through core_io.stage_manifest, which now "
                  "emits RunContext.as_pass_block() for every stage. ")
            + "`years` is deliberately absent from that block — resolving it "
              "imports the gitignored config, which would make every manifest "
              "build fail in a fresh clone."),
    )
    for artefact in _REFREEZE_BESPOKE_SQ1 + _REFREEZE_VIA_STAGE_MANIFEST_SQ1
)

# STEP 2, EXECUTED 2026-09-15 (tranche C4-R). _REFREEZE_2026_09 was appended to
# LEDGER and liveness measured BEFORE retirement, entry by entry, in throwaway
# worktrees, each time against the baseline as it stood before that artefact was
# re-captured:
#
#   at 05ce105 (run B, --mode final, anchor 1657ca7; baseline before 811796a):
#       six entries LIVE — both sq1_primary_manifest.json, sq1 robustness,
#       Choi appendix, income basis, response link. The seventh,
#       sq1_B25119/sq1_robustness_manifest.json, was STALE there: run B had not
#       re-run 09b for B25119 (its manifest still carried executed_utc
#       2026-07-28), so test_ledger_entries_are_live FAILED on exactly that entry.
#   at db576c8 (the S1 heal: 09b --income-basis B25119_owner re-run post-X-021,
#       executed_utc 2026-09-15T09:31:27Z; baseline blob cc293f7 of 2026-07-28):
#       that seventh entry LIVE.
#
#   git worktree add --detach C:\wt_verify <commit>
#   python -m pytest -o addopts="" -p no:cacheprovider \
#       tests/test_sq1_regression.py::test_ledger_entries_are_live
#
# The six were then realised in the baseline by 811796a and the seventh by
# 7bc13ec; at the re-freeze tip (1d99e59) all seven are identical to it. Spent.
RETIRED = RETIRED + _retire(
    _REFREEZE_2026_09,
    on="2026-09-15",
    reason=("spent: verified LIVE against the pre-re-capture baseline by "
            "test_ledger_entries_are_live (C4-R, 2026-09-15) — six at 05ce105 "
            "(run B) and sq1_B25119/sq1_robustness_manifest.json at db576c8 (S1 "
            "heal) — then realised in the SQ1 baseline re-captured in 811796a "
            "and 7bc13ec respectively"),
)
# Nothing is live after the re-freeze: every SQ1 artefact matches its baseline,
# and the next change to any of them is undeclared drift until declared afresh.
LEDGER = ()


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
    if any(e.change == "moved" for e in ledger_for(artefact)):
        # Declared path move: the artefact still exists, at its new address,
        # and this baseline still holds the old key until the author
        # re-freezes. Absence HERE is the declared change, not a deletion.
        pytest.skip("declared in the ledger as a path move (D-RULE)")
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
        assert entry.change in {"added", "modified", "removed", "restructured",
                                "new_file", "moved"}, (
            f"{entry.artefact}: unknown change kind {entry.change!r}")
