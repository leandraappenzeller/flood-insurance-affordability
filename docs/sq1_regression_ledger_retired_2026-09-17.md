# SQ1 regression ledger — retired declarations (record, 2026-09-17)

**What this is.** The spent declarations of the SQ1 change ledger, moved here
VERBATIM from `tests/test_sq1_regression.py` in CL-2 B7. Nothing was edited,
reordered or dropped: the code block below is lines 152–1052 of that file as
it stood at commit `c77cb02` (blob `f8613203da5b`), byte for byte apart from
line endings.

**Why it moved.** The test file used to say of these entries: "They are retired
rather than deleted. The declarations stay readable in this file." That sentence
was reversed by author decision of 2026-09-17 — see `docs/decisions_sq1.md`,
entry **"CL-2 B4 — register and docs: the restructure list is built inside CL-2
(2026-09-17)"**, section **4. Two dated reversals of "kept in the file as a
record"**. The mechanism stays in the test file (`LedgerEntry`, `_retire`,
`LEDGER`, the four tests); only the spent material left it.

**Status of everything below.** RETIRED. No entry here licenses anything:
`LEDGER` in the test file is empty, and no test ever read the `RETIRED` tuple
assembled at the end of this block. The retirement dates and reasons are in the
block itself (2026-07-28, 2026-08-02, 2026-09-15).

**How to read it.** It is Python source and refers to names defined in the test
file above the point where it was cut (`LedgerEntry`, `replace`). It contains
the two `LEDGER` assignments the file carried (the live-ledger slot and the
re-statement after the 2026-09-15 retirement, both `()`), which the test file
now states once, and the definition of `_retire`, which the test file keeps.

**Future retirements** are appended below this block, each with its date, in the
same verbatim form.

```python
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
```

## Retired 2026-09-18 — CL-2 B20 (R-1), the shared manifest builder

**What it declared.** The six pinned SQ1 manifests whose writers moved to
`core_io.stage_manifest` in `0370e9d`: 09's and 09b's for both income bases, 09d's
appendix manifest and 09e's. Each entry is column-level — `/script` and `/seed`, and
`/inputs/*` with `/seed` for 09d, which had no per-input list at all. The keys the
regression cannot see, `/stale_inputs_overridden` in all four writers' output and
`/warnings` in 09e's, are named in the reasons and were deliberately kept out of
`columns`: `_flatten` yields no key path for an empty container, so such a column
would never be reported as changed and `test_ledger_entries_are_live` would call the
entry dead.

**Why it is spent.** Declared in `1d4d5ef`, against the manifests committed in
`d3d6faa`, and verified LIVE there by `test_ledger_entries_are_live`. The baseline
re-captured in `4382820` made all six byte-identical to their frozen copies, so the
same test then reported every one of them as stale. The declarations below are the
text of `LEDGER` as it stood in `1d4d5ef`, byte for byte.

```python
_B20_MANIFEST_BUILDER = (
    LedgerEntry(
        artefact="output/tables/sq1/sq1_primary_manifest.json",
        columns=("/script", "/seed"),
        change="added",
        task="CL-2 B20 (R-1)",
        reason=("09's manifest is now built by core_io.stage_manifest (CL-2 "
                "B20). Three top-level keys are added: /script and /seed, "
                "which the regression sees and which this entry licenses, and "
                "/stale_inputs_overridden, an empty list it cannot see. No "
                "existing non-volatile value changes, and no key is removed "
                "outside the volatile git block. /seed is 42, the value the "
                "manifest already carries at /inference/seed."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/sq1_primary_manifest.json",
        columns=("/script", "/seed"),
        change="added",
        task="CL-2 B20 (R-1)",
        reason=("09's manifest is now built by core_io.stage_manifest (CL-2 "
                "B20). Three top-level keys are added: /script and /seed, "
                "which the regression sees and which this entry licenses, and "
                "/stale_inputs_overridden, an empty list it cannot see. No "
                "existing non-volatile value changes, and no key is removed "
                "outside the volatile git block. /seed is 42, the value the "
                "manifest already carries at /inference/seed."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/sq1_robustness_manifest.json",
        columns=("/script", "/seed"),
        change="added",
        task="CL-2 B20 (R-1)",
        reason=("09b's manifest is now built by core_io.stage_manifest (CL-2 "
                "B20). Three top-level keys are added: /script and /seed, "
                "licensed here, and /stale_inputs_overridden, an empty list "
                "the regression cannot see. No existing non-volatile value "
                "changes, and no key is removed outside the volatile git "
                "block. /seed is 42, the value the manifest already carries "
                "at /inference/seed."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/sq1_robustness_manifest.json",
        columns=("/script", "/seed"),
        change="added",
        task="CL-2 B20 (R-1)",
        reason=("09b's manifest is now built by core_io.stage_manifest (CL-2 "
                "B20). Three top-level keys are added: /script and /seed, "
                "licensed here, and /stale_inputs_overridden, an empty list "
                "the regression cannot see. No existing non-volatile value "
                "changes, and no key is removed outside the volatile git "
                "block. /seed is 42, the value the manifest already carries "
                "at /inference/seed."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/sq1_income_basis_manifest.json",
        columns=("/script", "/seed"),
        change="added",
        task="CL-2 B20 (R-1)",
        reason=("09e's manifest is now built by core_io.stage_manifest (CL-2 "
                "B20). Four top-level keys are added: /script and /seed, "
                "licensed here, and /stale_inputs_overridden and /warnings, "
                "empty lists the regression cannot see. No existing "
                "non-volatile value changes, and no key is removed outside "
                "the volatile git block. /seed is 42, the value the manifest "
                "already carries at /inference/seed."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        columns=("/inputs/*", "/seed"),
        change="added",
        task="CL-2 B20 (R-1)",
        reason=("09d's manifest is now built by core_io.stage_manifest (CL-2 "
                "B20). Three top-level keys are added: /inputs, the builder's "
                "per-input list for the two tract parquets, which this "
                "manifest never had — it carries /input_hashes, unchanged — "
                "and /seed, both licensed here, and /stale_inputs_overridden, "
                "an empty list the regression cannot see. /script already "
                "existed and keeps its value. No existing non-volatile value "
                "changes, and no key is removed outside the volatile git "
                "block. /seed is 42, the value the manifest already carries "
                "at /inference/seed."),
    ),
)
RETIRED = RETIRED + _retire(
    _B20_MANIFEST_BUILDER,
    on="2026-09-18",
    reason=("spent: declared in 1d4d5ef against the six manifests committed in "
            "d3d6faa and verified LIVE there by test_ledger_entries_are_live, then "
            "realised in the SQ1 baseline re-captured in 4382820"),
)
# Nothing is live again: the test file's LEDGER returns to the empty tuple.
LEDGER = ()
```

## Retired 2026-09-22 — SQ1-F C17, the 09c re-run with the Connecticut rename

**What it declared.** The four pinned artefacts of `09c_FIAR_response_link.py`
after finding C17: 09c built its two NFIP outcome aggregates on the raw
`censusTract` key and joined them to the planning-region-keyed fiar_tract panel,
so 281 Connecticut tracts read as full exits. The association, gradient and
slope-diagnostics tables are declared modified, each with the changed-column set
measured by the test module's own `diff_csv`; the response-link manifest is
declared added under `/inputs/*`, `/provenance/inputs/*` and `/declared_inputs/*`,
the two Census geography files having become declared inputs.

**Why it is spent.** Declared in `4dfaccd` against the artefacts committed in
`e24acbc` (the code fix is `f7d6b47`) and verified LIVE there by
`test_ledger_entries_are_live` (152 passed). The baseline re-capture of 2026-09-22
made all four byte-identical to their frozen copies, so the same test then
reported every entry as stale. The declarations below are the text of `LEDGER`
as it stood in `4dfaccd`, byte for byte.

```python
_SQ1F_C17 = (
    LedgerEntry(
        artefact="output/tables/sq1/response/fiar_response_association.csv",
        columns=("n_counties",
                 "n_policies",
                 "n_tracts",
                 "rho_ci_hi",
                 "rho_ci_lo",
                 "semi_elast_ci_hi",
                 "semi_elast_ci_lo",
                 "semi_elasticity_per_doubling",
                 "slope_ci_hi",
                 "slope_ci_lo",
                 "slope_per_pp_fiar",
                 "spearman_rho",
                 "y_pw_mean",),
        change="modified",
        task="SQ1-F C17",
        reason=("09c joined its raw-key NFIP aggregates to the planning-region-keyed fiar_tract "
                "panel, so the 281 planning-coded Connecticut tracts read as full exits and "
                "carried no survivor values; both aggregates now go through the Connecticut "
                "rename before the join (finding C17). "
                "CER keeps its sample; CDI/DII gain the 281 Connecticut survivors."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/response/fiar_response_gradient.csv",
        columns=("fiar_hi",
                 "fiar_lo",
                 "fiar_pw_median",
                 "n_counties",
                 "n_policies",
                 "n_tracts",
                 "y_ew_mean",
                 "y_ew_median",
                 "y_pw_ci_hi",
                 "y_pw_ci_lo",
                 "y_pw_mean",
                 "y_pw_se",),
        change="modified",
        task="SQ1-F C17",
        reason=("09c joined its raw-key NFIP aggregates to the planning-region-keyed fiar_tract "
                "panel, so the 281 planning-coded Connecticut tracts read as full exits and "
                "carried no survivor values; both aggregates now go through the Connecticut "
                "rename before the join (finding C17). "
                "CER bins keep membership and weights and move only in the response "
                "columns; the CDI/DII deciles are recomputed on the enlarged survivor sample."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/response/fiar_response_slope_diagnostics.csv",
        columns=("cooks_d_max",
                 "cooks_d_p99",
                 "intercept",
                 "leverage_max",
                 "leverage_p99",
                 "moran_E",
                 "moran_I",
                 "moran_p",
                 "moran_z",
                 "n",
                 "n_counties",
                 "r2_weighted",
                 "reset_F",
                 "reset_df2",
                 "reset_p",
                 "slope",),
        change="modified",
        task="SQ1-F C17",
        reason=("09c joined its raw-key NFIP aggregates to the planning-region-keyed fiar_tract "
                "panel, so the 281 planning-coded Connecticut tracts read as full exits and "
                "carried no survivor values; both aggregates now go through the Connecticut "
                "rename before the join (finding C17). "
                "Every slope is refit; CER rows keep n, n_counties and the degrees of freedom."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/sq1_response_link_manifest.json",
        columns=("/inputs/*",
                 "/provenance/inputs/*",
                 "/declared_inputs/*",),
        change="added",
        task="SQ1-F C17",
        reason=("the two Census geography files the Connecticut rename reads are now declared "
                "stage inputs, appended to /inputs, /provenance/inputs and /declared_inputs "
                "(finding C17); the three existing inputs and the outputs are unchanged."),
    ),
)
RETIRED = RETIRED + _retire(
    _SQ1F_C17,
    on="2026-09-22",
    reason=("spent: the four changes of the 09c re-run with the Connecticut "
            "rename (finding C17) were declared, verified LIVE against the "
            "pinned baseline by test_ledger_entries_are_live, and realised in "
            "the SQ1 baseline re-captured on 2026-09-22; nothing is licensed "
            "to differ"),
)
# Nothing is live again: the test file's LEDGER returns to the empty tuple.
LEDGER = ()
```

## Retired 2026-09-22 — SQ1-F combined round, the text and provenance re-run

**What it declared.** Seven of the eight pinned artefacts that the SQ1-F
combined round changed in the run committed as `93b66e9`, at the code of
`614fb32` (c1 `2913aa6`, the text batch; c2 `614fb32`, the provenance batch):
the B25119_owner H1 summary (the basis-conditional limitation clause, C10) and
the B25119_owner robustness manifest that hashes it; a05 ("position held", C8)
and the appendix manifest (`/script`); the 09e comparison table and the
income-basis manifest (zero by construction, C9 and N2); and the response-link
manifest (five declared outputs, C5a). Each entry is column-level, its changed
set measured by the test module's own `diff_csv` and `diff_json`; the
response-link manifest is licensed under `/outputs/*`. The eighth changed file
of that commit, the B25119_owner primary manifest, moved in volatile keys only
and needed no entry.

**Why it is spent, and why it was never committed.** Under the compressed
artefact pattern the entries were PROVEN LIVE in the author's tree only: the
seven-entry patch applied to `tests/test_sq1_regression.py` on top of `93b66e9`,
the two ledger tests and the 150 artefact tests passed (152 passed), and the
patch was reverted. The baseline re-capture of 2026-09-22 then made all eight
changed artefacts byte-identical to their frozen copies with the `LEDGER` of the
test file still `()`: no commit ever carried these entries, and the test file is
untouched by this archive commit. The seven LedgerEntry declarations below are
those of that proven patch, byte for byte; only the enclosing assignment
differs.

```python
_SQ1F_COMBINED_ROUND = (
    LedgerEntry(
        artefact="output/tables/sq1_B25119/primary/04_h1_summary_2024.csv",
        columns=("main_limitation",),
        change="modified",
        task="SQ1-F combined round",
        reason=("the H1 limitation clause is basis-conditional (C10): the B25119_owner table "
                "names its own denominator and no longer carries the all-household "
                "upper-bound reading; the B19013 table is byte-identical."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/appendix/a05_choi_appendix_summary.csv",
        columns=("robustness_reading",),
        change="modified",
        task="SQ1-F combined round",
        reason=("09d's robustness reading says that the qualitative position held instead "
                "of using the word 09b reserves for its tolerance-and-reading criterion (C8)."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/diagnostics/09e_income_basis_comparison.csv",
        columns=("rescue_confound_note",
                 "rescue_confound_pp",),
        change="modified",
        task="SQ1-F combined round",
        reason=("the rescue confound of this basis pair is zero by construction: 09e writes "
                "NaN and a note instead of reporting 0.0 as an estimate (C9)."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/sq1_income_basis_manifest.json",
        columns=("/the_two_differences/vintage_rescue_estimator",
                 "/the_two_differences/why_two_rows",),
        change="modified",
        task="SQ1-F combined round",
        reason=("the manifest describes the B25119_owner vintage rule as 07 applies it and "
                "states that both comparison rows are the same sample (C9, N2)."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/sq1_response_link_manifest.json",
        columns=("/outputs/*",),
        change="added",
        task="SQ1-F combined round",
        reason=("09c declares every file it writes: the slope-diagnostics table and the "
                "residual parquet are appended to /outputs after the log (C5a)."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        columns=("/script",),
        change="modified",
        task="SQ1-F combined round",
        reason=("09d names its script by bare file name in its manifest, as the other four "
                "SQ1 stages do."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1_B25119/sq1_robustness_manifest.json",
        columns=("/depends_on_primary/sha256/04_h1_summary_2024.csv",),
        change="modified",
        task="SQ1-F combined round",
        reason=("09b B25119_owner re-ran after table 04 changed and records the new hash of "
                "the primary table it depends on (a consequence of C10); every r-table is "
                "byte-identical."),
    ),
)
RETIRED = RETIRED + _retire(
    _SQ1F_COMBINED_ROUND,
    on="2026-09-22",
    reason=("spent: the seven changes of the SQ1-F combined round (C10, C8, C9 with "
            "N2, C5a, the 09d script name and 09b's dependence on table 04) were "
            "proven live against the pinned baseline in the author's tree, patch "
            "applied and reverted, and realised in the SQ1 baseline re-captured on "
            "2026-09-22; nothing is licensed to differ"),
)
# The test file's LEDGER stayed the empty tuple throughout: these entries were
# proven in a working tree, never committed there.
LEDGER = ()
```

## Retired 2026-09-25 — C23, 09's sample text and the B25119 re-run

**What it declared.** The eight pinned artefacts that C23 changed, all under
`output/tables/sq1_B25119/`. Six are tables in which only the prose column
moved: `sample` in `01_sample_and_rr2_audit` and in the diagnostic
`income_weighting_replication`, `sample_definition` in
`02_fiar_distribution_2024` and in both illustrative tables, and
`project_sample` in `03_benchmark_comparison_2024`. The seventh is the primary
manifest, under `/sample/definition` and `/sample/vintage_rescue`, the two
keys 09 now writes conditionally on the basis's `rescue_from_brackets` flag.
The eighth is the robustness manifest, under the three
`/depends_on_primary/sha256/` keys of tables 01, 02 and 03, whose digests 09b
records at its own run time. Every entry is column-level and none carries a
`('*',)` licence, because no row count and no number moves. The code change is
`183a36c`; 09 re-ran there and 09b at `bfac24b`, and the two artefact commits
are `bfac24b` and `42717bd`.

**Why it is spent, and why it was never committed.** Under the compressed
artefact pattern the entries were PROVEN LIVE in the author's tree only. A
text substitution put `_C23` into `tests/test_sq1_regression.py` in place of
the empty tuple, and against the baseline as it stood before the re-freeze the
regression module and `test_environment_agreement` passed 272 of 272: every
declared column really did differ. The capture tool agreed without reading the
ledger at all, reporting `0 missing, 0 added, 8 changed` before the re-freeze
and all 75 byte-identical after. With the same entries still live AFTER the
re-freeze, the module failed in exactly one test,
`test_ledger_entries_are_live`, and that failure named all eight artefacts
with the columns each had declared and the words "did not change" — the
transition had happened and the entries were spent. The substitution was then
reversed byte for byte: the file's sha256 returned to
`b95d72f0cd34a4047c99127b4d254cac126fd27490d2bf81a99165041a776086`, its value
before the round, and 272 passed again. The re-capture is committed as
`44a8734` with the test file's `LEDGER` still `()`, so no commit ever carried
these entries and the test file is untouched by this archive commit. The eight
declarations below, and the `_C23 = (` that encloses them, are byte for byte
those of the proven substitution; only the line that bound `LEDGER` to it
differs.

```python
_C23 = (
    LedgerEntry(
        artefact='output/tables/sq1_B25119/primary/01_sample_and_rr2_audit.csv',
        columns=('sample',),
        change="modified",
        task="C23",
        reason=("the sample text now says what the B25119_owner run does: retired 2010-vintage "
                "tracts are excluded, not reconstructed (07 withholds the rescue for a basis "
                "without a bracket table); only the prose column moves, no number."),
    ),
    LedgerEntry(
        artefact='output/tables/sq1_B25119/primary/02_fiar_distribution_2024.csv',
        columns=('sample_definition',),
        change="modified",
        task="C23",
        reason=("the sample text now says what the B25119_owner run does: retired 2010-vintage "
                "tracts are excluded, not reconstructed (07 withholds the rescue for a basis "
                "without a bracket table); only the prose column moves, no number."),
    ),
    LedgerEntry(
        artefact='output/tables/sq1_B25119/primary/03_benchmark_comparison_2024.csv',
        columns=('project_sample',),
        change="modified",
        task="C23",
        reason=("the sample text now says what the B25119_owner run does: retired 2010-vintage "
                "tracts are excluded, not reconstructed (07 withholds the rescue for a basis "
                "without a bracket table); only the prose column moves, no number."),
    ),
    LedgerEntry(
        artefact='output/tables/sq1_B25119/diagnostics/income_weighting_replication.csv',
        columns=('sample',),
        change="modified",
        task="C23",
        reason=("the sample text now says what the B25119_owner run does: retired 2010-vintage "
                "tracts are excluded, not reconstructed (07 withholds the rescue for a basis "
                "without a bracket table); only the prose column moves, no number."),
    ),
    LedgerEntry(
        artefact='output/tables/sq1_B25119/illustrative/top_fiar_tracts_2024.csv',
        columns=('sample_definition',),
        change="modified",
        task="C23",
        reason=("the sample text now says what the B25119_owner run does: retired 2010-vintage "
                "tracts are excluded, not reconstructed (07 withholds the rescue for a basis "
                "without a bracket table); only the prose column moves, no number."),
    ),
    LedgerEntry(
        artefact='output/tables/sq1_B25119/illustrative/top_premium_tracts_2024.csv',
        columns=('sample_definition',),
        change="modified",
        task="C23",
        reason=("the sample text now says what the B25119_owner run does: retired 2010-vintage "
                "tracts are excluded, not reconstructed (07 withholds the rescue for a basis "
                "without a bracket table); only the prose column moves, no number."),
    ),
    LedgerEntry(
        artefact='output/tables/sq1_B25119/sq1_primary_manifest.json',
        columns=('/sample/definition', '/sample/vintage_rescue'),
        change="modified",
        task="C23",
        reason=("09's /sample/definition and /sample/vintage_rescue are now conditional on "
                "rescue_from_brackets; for B25119_owner both state the exclusion. No numeric "
                "key moves."),
    ),
    LedgerEntry(
        artefact='output/tables/sq1_B25119/sq1_robustness_manifest.json',
        columns=(
            '/depends_on_primary/sha256/01_sample_and_rr2_audit.csv',
            '/depends_on_primary/sha256/02_fiar_distribution_2024.csv',
            '/depends_on_primary/sha256/03_benchmark_comparison_2024.csv',
        ),
        change="modified",
        task="C23",
        reason=("09b records the digests of the primary tables at its run time; 01, 02 and 03 "
                "changed in their prose column, so their recorded digests move. No robustness "
                "number moves."),
    ),
)
RETIRED = RETIRED + _retire(
    _C23,
    on="2026-09-25",
    reason=("spent: C23's eight declarations were proven live in the author's tree "
            "against the baseline as it stood before the re-freeze, and realised in "
            "the SQ1 baseline re-captured on 2026-09-25 (commit 44a8734); the "
            "declared columns no longer differ and nothing is licensed"),
)
# Nothing is live again: the test file's LEDGER returns to the empty tuple.
LEDGER = ()
```

## Retired 2026-10-06 — CH-1, the full-chain run's unit_panel record

**What it declared.** One entry, on
`output/tables/sq1/primary/response/sq1_response_link_manifest.json`, at key
level: `/inputs[4]/sha256`, `/provenance/inputs[4]/sha256` and
`/provenance/inputs[4]/size_bytes`, the record of
`data/processed/unit_panel_2023_2024.parquet` (07b), which 09c reads. The
full-chain confirmation run of 2026-10-05 (b5f2d9e) re-wrote the panel:
sha256 `844e65bb…` -> `5e85290b…`, 20669954 -> 20669962 bytes. Nothing else in
the manifest moved, and no SQ1 table moved. The SQ2 twin, on
`sq2_indicators_manifest.json` at index `[7]`, is retired in
`tests/test_sq2_regression.py` under the same name.

**Why it is spent.** Committed live in `837ace3` (CH-1 step 1), where
`test_ledger_entries_are_live` measured all three keys LIVE against the
baseline before the re-capture. The author re-captured the SQ1 baseline from
the same run in `c0f9b30`. With the entry still live there, the same test
reported all three keys "did not change": the transition had happened. The
test file's `LEDGER` returns to `()`, byte for byte its state at `31ac0af`.

**One deliberate departure from verbatim.** The reason text below is
corrected, by author instruction of 2026-10-06, from the one committed with
the live entry in `837ace3`, which read: "full-chain confirmation run
2026-10-05 (b5f2d9e): 07b rewrote unit_panel_2023_2024.parquet; parquet bytes
not stable across writes; content identical (09c and 10_SQ2_indicators
byte-identical)". Every other line is that of `837ace3`.

**F-134, as measured (2026-10-06).** The panel on disk, read back and
re-written three times with 07b's own call (`df.to_parquet(path,
index=False)`) into a scratch directory, reproduced its sha256 `5e85290b…`
and its 20669962 bytes each time. The writer is byte-deterministic, and the
bytes moved because 07b built a different frame. 07b changed in four commits
between the two writes (`78e0bdf`, `4ff9c9f`, `0bd5889`, `ad28dee`), while
07b's own manifest is unchanged apart from run time, duration and code commit.
The old file cannot be recovered, because only its sha256, size and mtime are
frozen, so WHICH bytes differ cannot be shown. Post hand-in fix: a content
digest of the table next to the file sha256 in the manifests' input records,
so that a byte move with identical content does not move them.

```python
_CHAIN_2026_10: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq1/primary/response/sq1_response_link_manifest.json",
        columns=("/inputs[4]/sha256",
                 "/provenance/inputs[4]/sha256",
                 "/provenance/inputs[4]/size_bytes"),
        change="modified",
        task="CH-1, full-chain confirmation run 2026-10-05 (b5f2d9e)",
        reason=(
            "full-chain run 2026-10-05 (b5f2d9e): 07b re-ran on four intervening "
            "code commits incl. 0bd5889 (F-125, deductible table as ints); "
            "to_parquet is byte-deterministic (F-134), so the panel's bytes "
            "changed (+8 bytes, likely a dtype of the deductible-sum columns); "
            "every table reading the panel (09c, 10_SQ2_indicators, 11, 14) is "
            "byte-identical."),
    ),
)
RETIRED = RETIRED + _retire(
    _CHAIN_2026_10,
    on="2026-10-06",
    reason=("spent: verified LIVE at 837ace3 by test_ledger_entries_are_live "
            "against the pre-capture baseline (CH-1 step 1), then realised in the "
            "SQ1 baseline re-captured by the author in c0f9b30"),
)
# Nothing is live again: the test file's LEDGER returns to the empty tuple.
LEDGER = ()
```

## Retired 2026-10-08 — D4.2, the content digests realised

**What it declared.** Twelve entries. Seven, one per frozen SQ1 manifest that
carries an eligible input record (a `data/processed/*.parquet|csv` file,
`core_io.content_digest_eligible`), licence the added `content_sha256` -
`/provenance/inputs[*]/content_sha256` everywhere, and `/inputs[*]/...` too
where that list carries it (09c's and 09d's; 09, 09b and 09e hash their own
top-level inputs without it). D4.1 (`f537a7b`, F-134/F-135) records a content
digest beside the byte digest of every such input; the first chain run after
it adds the key. Five more (D4.2f) licence, by name, the byte rewrites of
unchanged content the night run made: the `fiar_sample_counts_*` /
`fiar_unmatched_tracts_*` inputs (LF writers of D4.1; the CRLF form of each new
file reproduces the frozen sha256), the SQ1 tables pinned in 09b's
`depends_on_primary` and 09d's `input_hashes` (renormalised to LF, F-49; same
check), and 07b's `unit_panel_2023_2024.parquet` (+39 bytes, written ORDER BY
unit_id since D4.1; every table reading it byte-identical in the run). The SQ2
twin (three content entries and one unit-panel entry) is retired in
`tests/test_sq2_regression.py` under the same name.

**Why it is spent.** Staged switched off in `9b6fcbb` (D4.2). After the D4
night run (`9b6fcbb+`) the switch was set on and `test_ledger_entries_are_live`
measured every entry LIVE against the baseline before the re-capture; the
author re-captured the SQ1 baseline from the same run in `f300218`. The test
file's `LEDGER` returns to `()`, byte for byte its state at `1146f28`.

```python
_D42_CONTENT_DIGEST: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        columns=("/inputs[*]/content_sha256",
                 "/provenance/inputs[*]/content_sha256",),
        change="added",
        task="D4.2, content digests of D4.1 (F-134/F-135) realised by a chain run",
        reason=("D4.1 records the content-v1 digest of every untracked intermediate a "
                "stage reads beside its byte digest; the first run after it adds the "
                "key to each eligible input record."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/diagnostics/sq1_income_basis_manifest.json",
        columns=("/provenance/inputs[*]/content_sha256",),
        change="added",
        task="D4.2, content digests of D4.1 (F-134/F-135) realised by a chain run",
        reason=("D4.1 records the content-v1 digest of every untracked intermediate a "
                "stage reads beside its byte digest; the first run after it adds the "
                "key to each eligible input record."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/owner_income_B25119/primary/sq1_primary_manifest.json",
        columns=("/provenance/inputs[*]/content_sha256",),
        change="added",
        task="D4.2, content digests of D4.1 (F-134/F-135) realised by a chain run",
        reason=("D4.1 records the content-v1 digest of every untracked intermediate a "
                "stage reads beside its byte digest; the first run after it adds the "
                "key to each eligible input record."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/owner_income_B25119/robustness/sq1_robustness_manifest.json",
        columns=("/provenance/inputs[*]/content_sha256",),
        change="added",
        task="D4.2, content digests of D4.1 (F-134/F-135) realised by a chain run",
        reason=("D4.1 records the content-v1 digest of every untracked intermediate a "
                "stage reads beside its byte digest; the first run after it adds the "
                "key to each eligible input record."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/primary/response/sq1_response_link_manifest.json",
        columns=("/inputs[*]/content_sha256",
                 "/provenance/inputs[*]/content_sha256",),
        change="added",
        task="D4.2, content digests of D4.1 (F-134/F-135) realised by a chain run",
        reason=("D4.1 records the content-v1 digest of every untracked intermediate a "
                "stage reads beside its byte digest; the first run after it adds the "
                "key to each eligible input record."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/primary/sq1_primary_manifest.json",
        columns=("/provenance/inputs[*]/content_sha256",),
        change="added",
        task="D4.2, content digests of D4.1 (F-134/F-135) realised by a chain run",
        reason=("D4.1 records the content-v1 digest of every untracked intermediate a "
                "stage reads beside its byte digest; the first run after it adds the "
                "key to each eligible input record."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/robustness/sq1_robustness_manifest.json",
        columns=("/provenance/inputs[*]/content_sha256",),
        change="added",
        task="D4.2, content digests of D4.1 (F-134/F-135) realised by a chain run",
        reason=("D4.1 records the content-v1 digest of every untracked intermediate a "
                "stage reads beside its byte digest; the first run after it adds the "
                "key to each eligible input record."),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/primary/sq1_primary_manifest.json",
        columns=("/inputs[2]/sha256",
                 "/inputs[3]/sha256",
                 "/provenance/inputs[2]/sha256",
                 "/provenance/inputs[2]/size_bytes",
                 "/provenance/inputs[3]/sha256",
                 "/provenance/inputs[3]/size_bytes",),
        change="modified",
        task="D4.2f, the D4 night run's byte rewrites of unchanged content",
        reason=("LF rewrite by the D4.1 writers; content digest recorded from this run "
                "on (data/processed/fiar_sample_counts_B19013.csv [2], "
                "fiar_unmatched_tracts_B19013.csv [3])"),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/owner_income_B25119/primary/sq1_primary_manifest.json",
        columns=("/inputs[2]/sha256",
                 "/inputs[3]/sha256",
                 "/provenance/inputs[2]/sha256",
                 "/provenance/inputs[2]/size_bytes",
                 "/provenance/inputs[3]/sha256",
                 "/provenance/inputs[3]/size_bytes",),
        change="modified",
        task="D4.2f, the D4 night run's byte rewrites of unchanged content",
        reason=("LF rewrite by the D4.1 writers; content digest recorded from this run "
                "on (data/processed/fiar_sample_counts_B25119_owner.csv [2], "
                "fiar_unmatched_tracts_B25119_owner.csv [3])"),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/robustness/sq1_robustness_manifest.json",
        columns=("/inputs[3]/sha256",
                 "/provenance/inputs[3]/sha256",
                 "/provenance/inputs[3]/size_bytes",
                 "/depends_on_primary/sha256/*",),
        change="modified",
        task="D4.2f, the D4 night run's byte rewrites of unchanged content",
        reason=("LF rewrite by the D4.1 writers; content digest recorded from this run "
                "on (data/processed/fiar_unmatched_tracts_B19013.csv [3]); "
                "depends_on_primary: the seven primary tables renormalised to LF (F-49)"),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/owner_income_B25119/robustness/sq1_robustness_manifest.json",
        columns=("/inputs[3]/sha256",
                 "/provenance/inputs[3]/sha256",
                 "/provenance/inputs[3]/size_bytes",
                 "/depends_on_primary/sha256/*",),
        change="modified",
        task="D4.2f, the D4 night run's byte rewrites of unchanged content",
        reason=("LF rewrite by the D4.1 writers; content digest recorded from this run "
                "on (data/processed/fiar_unmatched_tracts_B25119_owner.csv [3]); "
                "depends_on_primary: the seven primary tables renormalised to LF (F-49)"),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        columns=("/input_hashes/output/tables/sq1/primary/01_sample_and_rr2_audit.csv",
                 "/input_hashes/output/tables/sq1/primary/03_benchmark_comparison_2024.csv",
                 "/input_hashes/output/tables/sq1/robustness/r02_no_contents_coverage_subsample.csv",
                 "/input_hashes/output/tables/sq1/robustness/r03_minimum_policy_floor.csv",),
        change="modified",
        task="D4.2f, the D4 night run's byte rewrites of unchanged content",
        reason=("the four SQ1 tables 09d reads, renormalised to LF (F-49); content "
                "unchanged (the CRLF form reproduces each frozen hash)"),
    ),
    LedgerEntry(
        artefact="output/tables/sq1/primary/response/sq1_response_link_manifest.json",
        columns=("/inputs[4]/sha256",
                 "/provenance/inputs[4]/sha256",
                 "/provenance/inputs[4]/size_bytes",),
        change="modified",
        task="D4.2f, the D4 night run's byte rewrites of unchanged content",
        reason=("07b rewrote unit_panel_2023_2024.parquet (+39 bytes) ORDER BY unit_id "
                "(D4.1); every table reading it byte-identical in the night run; "
                "content digest recorded from this run on"),
    ),
)
# retired 2026-10-08: spent: verified LIVE by test_ledger_entries_are_live against the pre-capture baseline (D4 night run, 9b6fcbb+), then realised in the baselines re-captured by the author in f300218
```

## Retired 2026-10-09 — D4.4, the content digests in 09 / 09b / 09e /inputs

**What it declared.** Five entries, one per SQ1 manifest whose top-level
`/inputs` list 09, 09b or 09e build themselves: 09's `sq1_primary_manifest.json`
and 09b's `sq1_robustness_manifest.json` on both income bases, and 09e's
`sq1_income_basis_manifest.json`. Each licences `/inputs[*]/content_sha256`,
added and nothing else. D4.2 retired the content digests everywhere
`stage_manifest` builds the input records; these three stages pass their own
list, which carried path and sha256 only, so F-135's content comparison did not
reach it (found at the D4 night run, D4.2f). Since D4.4 they build it with
`core_io.input_record`, which adds `content_sha256` for every `data/processed`
input.

**Why it is spent.** Staged switched off in `0c37656` (D4.4). `run_d44b`
re-ran 09 and 09b on both bases and 09e under the night-run guard (manifests
only) with a sha256 pin on 09's `fiar_tract_*.parquet` (byte-identical, so no
stage that pins them moved). With the switch on, `test_ledger_entries_are_live`
measured all five entries LIVE against the baseline before the re-capture; the
author re-captured the SQ1 baseline from the same run in `0c8b133`. The test
file's `LEDGER` returns to `()`, byte for byte its state before `0c37656`.

```python
_D44_INPUT_DIGEST: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(
        artefact=path,
        columns=("/inputs[*]/content_sha256",),
        change="added",
        task="D4.4, content digests in the 09 / 09b / 09e top-level input lists",
        reason=("09, 09b and 09e build their /inputs with core_io.input_record, "
                "which records content_sha256 for every data/processed input; the "
                "first run after D4.4 adds the key. Nothing else is licensed."),
    )
    for path in (
        "output/tables/sq1/diagnostics/sq1_income_basis_manifest.json",
        "output/tables/sq1/owner_income_B25119/primary/sq1_primary_manifest.json",
        "output/tables/sq1/owner_income_B25119/robustness/sq1_robustness_manifest.json",
        "output/tables/sq1/primary/sq1_primary_manifest.json",
        "output/tables/sq1/robustness/sq1_robustness_manifest.json",
    )
)
# retired 2026-10-09: spent: verified LIVE by test_ledger_entries_are_live against the pre-capture baseline (run_d44b), then realised in the SQ1 baseline re-captured by the author in 0c8b133
```
