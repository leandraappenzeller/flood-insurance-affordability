"""Tests that a change to SQ2 moves exactly what the change ledger declares.

The tests compare the SQ2 artefacts on disk with the frozen baseline in
tests/baseline/sq2_current. Every artefact and column a change may move
is listed in `LEDGER` with its task and reason. An artefact outside the
ledger must be unchanged, a ledger artefact may change only in its
declared columns, and every declared change must have happened
(`test_ledger_entries_are_live`), so stale entries cannot excuse later
drift.

Notes
-----
Reads the artefacts already on disk and the baseline that
tests/capture_sq2_baseline.py writes; runs no analysis and never changes
the baseline. Run the SQ2 chain first, or the comparison is against stale
artefacts. A missing current artefact fails; the data/processed/
intermediates skip while data/processed/ is empty. Without the baseline every
test skips with `PENDING_REASON`, because a suite that passed on a
missing baseline would report no regressions while checking nothing.

CSV numeric columns are compared within `RTOL`, string columns exactly
and manifests modulo their volatile keys (tests/regression_compare.py).
A byte-copied artefact is compared column by column, so an entry may name
columns. An artefact frozen as SHA-256 plus shape cannot be attributed to
a column, so `test_ledger_is_well_formed` allows only the whole-file
licence ("*",) for it.

An entry describes the transition between two frozen baselines. Add it
to `LEDGER`, run the chain and this module, and only then re-capture the
baseline, because a re-capture overwrites the evidence. A spent entry
moves into `RETIRED` through `_retire`: it keeps the record of what
changed and why, licenses nothing and is not checked for liveness.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, replace

import pytest

import helpers

# The artefact list, the strategies and the two file primitives come from the
# capture script: a list that disagreed with the script that wrote the baseline
# would give the ledger a blind spot that nothing reports.
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from capture_sq2_baseline import (  # noqa: E402 — path set immediately above
    ARTEFACT_DIR,
    ARTEFACTS,
    COPY_ARTEFACTS,
    HASH_SHAPE,
    HASH_SHAPE_ARTEFACTS,
    MANIFEST_PATH,
    REPO_ROOT,
    STRATEGY,
    parquet_shape,
    sha256_file,
)

# The comparison primitives are shared with the SQ1 ledger (tests/regression_compare.py).
from regression_compare import (  # noqa: E402 - the path is set above
    diff_csv,
    diff_json,
    is_licensed,
)

# The skip reason while no baseline is captured. The baseline exists, so the
# skip is dormant; it stays because the baseline is re-captured after every
# accepted numeric change.
PENDING_REASON = ("SQ2 baseline not captured "
                  "(tests/baseline/sq2_current/MANIFEST.json missing)")

BASELINE_PRESENT = os.path.exists(MANIFEST_PATH)

pytestmark = pytest.mark.skipif(not BASELINE_PRESENT, reason=PENDING_REASON)


# =============================================================
# THE CHANGE LEDGER
# =============================================================

@dataclass(frozen=True)
class LedgerEntry:
    """One declared, intentional change to an SQ2 artefact.

    Attributes
    ----------
    artefact : str
        Project-relative path, exactly as in MANIFEST.json.
    columns : tuple of str
        Columns or JSON key paths the change may touch. ("*",) licenses the
        whole file; its reason must say why no column-level declaration
        was possible, e.g. a changed row count or a hash_shape artefact.
    change : str
        One of added, modified, removed, restructured, new_file, moved.
        "moved" is a path change with identical bytes. It needs its own kind
        because the checks key on the path, so a move would otherwise read
        as a stale entry or an undeclared deletion.
    task : str
        Task identifier, so a reviewer can find the intent.
    reason : str
        Why the artefact moves; read by a human, not by the test.
    retired_on : str
        ISO date the entry was retired; empty while it is live.
    retired_reason : str
        Why it was retired; set with `retired_on` by `_retire`.
    """

    artefact: str
    columns: tuple[str, ...]
    change: str
    task: str
    reason: str
    retired_on: str = ""
    retired_reason: str = ""


def _retire(entries: tuple[LedgerEntry, ...], on: str,
            reason: str) -> tuple[LedgerEntry, ...]:
    """Stamp a retirement date and reason onto spent entries."""
    return tuple(replace(e, retired_on=on, retired_reason=reason) for e in entries)


# ===============================================================
# RETIREMENT — spent entries, kept for the record
# ===============================================================
# Each group has its own _retire() call, because _retire applies one date and
# one reason to all entries it receives. Nothing retired licenses anything.
# Retired entries keep their text exactly as committed.
RETIRED: tuple[LedgerEntry, ...] = _retire((
    LedgerEntry(
        artefact="data/processed/dyn_decomposition_tercile_national.csv",
        columns=("*",),
        change="new_file",
        task="P2 / W1 + W2 (SQ4 H8a)",
        reason=(
            "the Step-5 extensive/intensive coverage decomposition evaluated inside "
            "each canonical income tercile, plus an ALL row, an unknown row (tracts "
            "with no ACS income match — without it the dollar components would not "
            "add up to ALL), and one further row carrying "
            "extensive_share(low) - extensive_share(high) with a county-cluster "
            "bootstrap 95% CI. New file; nothing existing is read differently or "
            "written differently to produce it."),
    ),
    LedgerEntry(
        artefact="data/processed/dyn_zone_contrast_national.csv",
        columns=("*",),
        change="new_file",
        task="P2 / W3 (SQ4 H8c, D-zone)",
        reason=(
            "CER / CDI / DII / CTU computed separately for SFHA and non-SFHA policies, "
            "where SFHA is ratedFloodZone LIKE 'A%' OR LIKE 'V%' (decision D-zone in "
            "docs/decisions_sq4.md). The samples are the pipeline's own — baseline-year "
            "floor for CER, both-years floor for CDI/DII, MIN_POLICIES — applied by the "
            "same sample_mask call, at the (tract, zone) cell. New file."),
    ),
    LedgerEntry(
        artefact="data/processed/dyn_panel_tract_zone.parquet",
        columns=("*",),
        change="new_file",
        task="P2 / W3 (SQ4 H8c, D-zone)",
        reason=(
            "the tract x zone primitives the contrast is computed from — the same "
            "counts, coverage sums and deductible sums as dyn_panel_tract, split by "
            "flood zone, with cell-level in_cer_sample / in_cdidii_sample flags so a "
            "downstream reader applies the pipeline's floors rather than re-deriving "
            "them. New file; dyn_panel_tract itself is untouched."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/primary/sq2_indicators_manifest.json",
        columns=("/outputs/*",),
        change="added",
        task="P2 / W1+W2+W3 (SQ4 H8a, H8c) — factory final, commits 83b91b1 + d2303a9",
        reason=(
            "the final run writes three more files — "
            "dyn_decomposition_tercile_national.csv (W1/W2), "
            "dyn_zone_contrast_national.csv and dyn_panel_tract_zone.parquet (W3) — "
            "so the manifest's outputs list grows from 13 to 16 entries and every "
            "index from the insertion point onward shifts. The subtree is licensed "
            "as a whole for that reason; no other manifest key changes, and no "
            "input digest changes, because the new outputs are derived from inputs "
            "the run already read."),
    ),
), on="2026-07-31", reason=(
    "spent: realised by the factory final and absorbed into the baseline "
    "re-frozen on 2026-07-31 (author environment, commit d2303a9)")) + _retire((
    LedgerEntry(
        artefact="data/processed/dyn_decomposition_tercile_national.csv",
        columns=("*",),
        change="restructured",
        task="W4 (brief 2026-07-31 rev. b, task 1) — post-hoc H8a rate gaps",
        reason=(
            "the file gains THREE columns on the group rows (baseline_coverage, "
            "ext_rate, cushion_rate: the extensive and negated-intensive components "
            "over the tercile's sum of P_y0*Cbar_y0), a `selection` column on every "
            "statistic row, and TWO further statistic rows of row_kind "
            "'low_minus_high_rate_gap' carrying the two rate gaps with their "
            "county-block CIs. Two added rows means the row COUNT changes, which "
            "diff_csv reports as '*' and no column-level entry can license. The "
            "preregistered low_minus_high_gap row itself does NOT move: it is "
            "computed on the same draws from the same generator, and "
            "test_share_gap_row_is_bit_stable_through_the_refactor asserts that "
            "with `==` against the pre-W4 arithmetic."),
    ),
    LedgerEntry(
        artefact="data/processed/dyn_zone_contrast_national.csv",
        columns=("*",),
        change="restructured",
        task="W5 (brief 2026-07-31 rev. b, task 2) — exploratory zone extensions",
        reason=(
            "the two H8c zone rows keep every value they had and gain labelling "
            "columns (row_kind, tercile, tercile_basis, floor, min_policies_floor); "
            "beneath them the file gains the W5 rows — the E1 zone x income-tercile "
            "matrix under both cut bases and both cell floors, the canonical-cut "
            "composition rows, and the E3 premium-drift rows with their `caveat` "
            "column. A changed row count can only be declared as a whole file. Every "
            "new row is EXPLORATORY and says so through its floor / tercile_basis / "
            "caveat cells."),
    ),
    LedgerEntry(
        artefact="data/processed/dyn_panel_tract_zone.parquet",
        columns=("*",),
        change="added",
        task="W5/E3 (brief 2026-07-31 rev. b, task 2) — premium sums per cell",
        reason=(
            "two added columns, premium_sum_y0 and premium_sum_y1: the policyCost "
            "dollars behind each (tract, zone) cell, allocated through the identical "
            "crosswalk weights as the coverage dollars beside them. E3's mean-premium "
            "drift needs them and the file did not carry them (measured: 29 columns, "
            "no premium field). Frozen as SHA-256 + shape, so the whole-file licence "
            "is the only form a declaration can take. Additive: premium_sum is in "
            "ZONE_SUM_COLS and never in SUM_COLS, so dyn_panel_tract.parquet and "
            "every indicator built from it are untouched."),
    ),
), on="2026-07-31", reason=(
    "spent: realised by the author's W4/W5 factory final and absorbed into "
    "the baseline re-frozen on 2026-07-31 (author environment, python "
    "3.12.13)"))


# ---------------------------------------------------------------
# PATH MOVES
# ---------------------------------------------------------------
# Three artefacts moved with identical contents; only the baseline keys
# changed.
_DRULE_MOVES: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("*",),
        change="moved",
        task="D-RULE / P1 (cleanup brief Tranche B) — boundary-rule path move",
        reason=(
            "path move per D-RULE, contents unchanged: canonical result tables "
            "belong under output/tables/, not beside the intermediates they were "
            "built from. Moved from data/processed/threshold_h3_summary.csv with "
            "SHA-256 verified identical before and after the move. The whole-file "
            "licence is used because the artefact's KEY changed, not its columns; "
            "no column-level declaration can express a renamed path."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_hbs.csv",
        columns=("*",),
        change="moved",
        task="D-RULE / P1 (cleanup brief Tranche B) — boundary-rule path move",
        reason=(
            "path move per D-RULE, contents unchanged: moved from "
            "data/processed/threshold_h3_hbs.csv, SHA-256 identical before and "
            "after. Same whole-file reasoning as the summary table above."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=("*",),
        change="moved",
        task="D-RULE / P1 (cleanup brief Tranche B) — boundary-rule path move",
        reason=(
            "path move per D-RULE, contents unchanged: moved from "
            "data/processed/threshold_h3_robustness.csv, SHA-256 identical before "
            "and after. Written by 10b_SQ2_robustness, which now resolves its "
            "results directory through 10_SQ2_threshold.resolve_out_dirs so the "
            "two stages cannot disagree about where SQ2 results live."),
    ),
)

RETIRED = RETIRED + _retire(
    _DRULE_MOVES,
    on="2026-08-02",
    reason=("spent: path move realised in the cleanup Tranche B commit and "
            "superseded when the author re-froze the SQ2 baseline against "
            "the new paths on 2026-08-02 (author environment, python 3.12.13)"),
)

# ---------------------------------------------------------------
# UPSTREAM ONLY — the Stage-07 geography repair
# ---------------------------------------------------------------
# 09 writes the two fiar_tract_B19013 parquets that SQ2 reads. They moved
# because stage 07 changed; these entries license the upstream input and no
# SQ2 result.
_STAGE07_GEOGRAPHY_UPSTREAM: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(
        artefact=f"data/processed/fiar_tract_B19013_{year}.parquet",
        columns=("*",),
        change="modified",
        task="Stage-07 final geography repair (approved 2026-08-09)",
        reason=(
            "UPSTREAM INPUT, not an SQ2 result. 07 now harmonises Connecticut "
            "through core_geo and reconstructs a retired 2010 tract only from a "
            "complete exact partition of available 2020 successors, refusing "
            "merge/many_to_many geography and incomplete successor sets; the "
            "area-weighted successor-median fallback was withdrawn. The retained "
            "sample and two provenance columns therefore changed. A whole-file "
            "licence is the only form available: this artefact is frozen as "
            "SHA-256 + shape, so a change cannot be attributed to a column. SQ2 "
            "itself has not been re-run and no SQ2 output is licensed here."),
    )
    for year in (2023, 2024)
)


# ---------------------------------------------------------------
# The Stage-07 repair downstream, in 10_SQ2_indicators
# ---------------------------------------------------------------
# 10_SQ2_indicators cuts its income terciles on fiar_tract_B19013_2023
# (core_stats.national_income_tercile_cuts), and "unknown" means absent from
# that panel. Tracts the repair added to the panel joined a tercile; the "ALL"
# row of the decomposition stayed identical, so only the grouping moved.
_STAGE07_GEOGRAPHY_DOWNSTREAM: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="data/processed/dyn_income_group_national.csv",
        columns=("income_lo", "income_hi", "n_tracts", "n_counties",
                 "county_median", "county_mean", "pooled_aggregate",
                 "agg_ci_lo", "agg_ci_hi", "mwu_U", "mwu_p", "mwu_p_holm"),
        change="modified",
        task="Stage-07 final geography repair, downstream (approved 2026-08-09)",
        reason=(
            "the income-tercile CUT POINTS come from fiar_tract_B19013_2023.parquet "
            "through core_stats.national_income_tercile_cuts, and that file is "
            "licensed above as the repair itself. 277 tracts move out of the "
            "'unknown' group into low/medium/high, so every per-group count, "
            "aggregate, bootstrap CI and Mann-Whitney statistic moves with the "
            "membership. The tract SET is unchanged (24,528 before and after), "
            "which is why no sample column outside the grouping is declared."),
    ),
    LedgerEntry(
        artefact="data/processed/dyn_decomposition_tercile_national.csv",
        columns=("n_tracts", "total_coverage_change", "extensive_component",
                 "intensive_component", "extensive_share", "intensive_share",
                 "baseline_coverage", "ext_rate", "cushion_rate",
                 "point", "ci_lo", "ci_hi", "boot_se",
                 "n_counties_total", "eff_clusters"),
        change="modified",
        task="Stage-07 final geography repair, downstream (approved 2026-08-09)",
        reason=(
            "the per-tercile decomposition rows move with the same 277-tract "
            "regrouping, and the low-minus-high gap rows move because they are "
            "differences of those rows. The 'ALL' row is IDENTICAL to 1e-12 in "
            "every field, which is the evidence that only the grouping changed "
            "and no indicator formula did."),
    ),
    LedgerEntry(
        artefact="data/processed/dyn_income_levels_national.csv",
        columns=("n_tracts",
                 "n_policies_y0", "n_policies_y1", "n_policies_change",
                 "total_coverage_y0", "total_coverage_y1", "total_coverage_change",
                 "building_ded_y0", "building_ded_y1", "building_ded_change",
                 "contents_ded_y0", "contents_ded_y1", "contents_ded_change",
                 "combined_ded_y0", "combined_ded_y1", "combined_ded_change",
                 "share_contents_y0", "share_contents_y1", "share_contents_change"),
        change="modified",
        task="Stage-07 final geography repair, downstream (approved 2026-08-09)",
        reason=(
            "this table is the same tracts summed BY INCOME GROUP, so every level "
            "and every year-change moves with the 277-tract regrouping. The "
            "quantities themselves are unchanged sums over an unchanged tract set."),
    ),
    LedgerEntry(
        artefact="data/processed/dyn_zone_contrast_national.csv",
        columns=("tercile_cut_lo", "tercile_cut_hi",
                 "n_cells_cer", "n_cells_cdidii", "share_cells",
                 "P_y0", "P_y1", "P_y0_cer", "P_y1_cer", "share_policies_y0",
                 "CER", "CDI", "CTU",
                 "DII_building", "DII_contents", "DII_combined",
                 "share_contents_y0", "share_contents_y1",
                 "mean_premium_y0", "mean_premium_y1",
                 "premium_sum_y0", "premium_sum_y1", "premium_drift"),
        change="modified",
        task="Stage-07 final geography repair, downstream (approved 2026-08-09)",
        reason=(
            "the zone x tercile cells are cut by the tercile boundaries this "
            "repair moved -- tercile_cut_lo/hi are literally those cut points -- "
            "so every cell's membership, count and ratio-of-sums indicator moves. "
            "The SFHA/non-SFHA zone rule is untouched and no zone definition is "
            "declared."),
    ),
    LedgerEntry(
        artefact="data/processed/dyn_panel_tract.parquet",
        columns=("*",),
        change="modified",
        task="Stage-07 final geography repair, downstream (approved 2026-08-09)",
        reason=(
            "WHOLE-FILE BECAUSE THE ARCHITECTURE ALLOWS NOTHING NARROWER: this "
            "artefact is frozen as SHA-256 + shape (hash_shape), which "
            "test_ledger_is_well_formed requires to be declared ('*',) precisely "
            "because it is never compared column by column. The substantive change "
            "is the income_group column, which carries the 277-tract regrouping."),
    ),
    LedgerEntry(
        artefact="data/processed/dyn_panel_tract_zone.parquet",
        columns=("*",),
        change="modified",
        task="Stage-07 final geography repair, downstream (approved 2026-08-09)",
        reason=(
            "same hash_shape constraint as dyn_panel_tract.parquet above, and the "
            "same cause: the per-tract income_group the zone panel carries moves "
            "with the repaired tercile cut."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/primary/sq2_indicators_manifest.json",
        columns=(
            "/declared_inputs[2]/path", "/declared_inputs[2]/produced_by",
            "/declared_inputs[3]/path", "/declared_inputs[3]/produced_by",
            "/declared_inputs[4]/path",
            "/declared_inputs[5]/path", "/declared_inputs[5]/produced_by",
            "/declared_inputs[5]/status",
            "/inputs[2]/path", "/inputs[2]/sha256",
            "/inputs[3]/path", "/inputs[3]/sha256",
            "/inputs[4]/path", "/inputs[4]/sha256",
            "/inputs[5]/path", "/inputs[5]/sha256",
            "/provenance/inputs[2]/path", "/provenance/inputs[2]/sha256",
            "/provenance/inputs[2]/size_bytes", "/provenance/inputs[2]/modified_utc",
            "/provenance/inputs[3]/path", "/provenance/inputs[3]/sha256",
            "/provenance/inputs[3]/size_bytes", "/provenance/inputs[3]/modified_utc",
            "/provenance/inputs[4]/path", "/provenance/inputs[4]/sha256",
            "/provenance/inputs[4]/size_bytes",
            "/provenance/inputs[5]/path", "/provenance/inputs[5]/sha256",
            "/provenance/inputs[5]/size_bytes", "/provenance/inputs[5]/modified_utc",
            "/provenance/inputs[5]/status",
        ),
        change="modified",
        task="Stage-07 final geography repair, downstream (approved 2026-08-09)",
        reason=(
            "10_SQ2_indicators now DECLARES the Connecticut relationship file "
            "data/raw/acs22_cousub22_tract22_st09.txt as a stage input, inserted at "
            "index 2. Every listed key is that ONE insertion shifting the later "
            "entries by one position, plus the digest of fiar_tract_B19013_2023 "
            "which the repair changed and which this ledger licenses above. No "
            "input was dropped and no unrelated input was added: the baseline "
            "declares five inputs and the current run six, and the five are the "
            "same five files."),
    ),
)

# ---------------------------------------------------------------
# D-A — no multiplicity correction anywhere in SQ2
# ---------------------------------------------------------------
# docs/decisions_sq2.md, D-A. CER, CDI and DII are three separate questions,
# each concluded on its own raw p at H3_ALPHA; the Holm columns are removed.
# The entries are column-level because no estimate moved.
_DA_NO_MULTIPLICITY: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h2_year_change.csv",
        columns=("p_holm", "holm_family_size", "multiplicity_correction"),
        change="restructured",
        task="D-A — three independent tests, no Holm (commit 1a, 2026-08-20)",
        reason=(
            "H2 makes no union claim across CER/CDI/DII either, so assign_h2_verdict "
            "now takes the RAW two-sided p. NO H2 VERDICT CHANGES: all three "
            "confirmatory p-values sit far enough from alpha that the correction was "
            "never what decided them, and every estimate, CI bound and p is "
            "bit-identical to the baseline. The columns go because they described a "
            "family that no longer exists."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/sq2_robustness_manifest.json",
        columns=(
            "/inputs[2]/sha256",
            "/provenance/inputs[2]/sha256",
            "/provenance/inputs[2]/size_bytes",
            "/provenance/inputs[2]/modified_utc",
            "/warnings[0]", "/warnings[1]", "/warnings[2]",
            "/warnings[3]", "/warnings[4]", "/warnings[5]",
        ),
        change="modified",
        task="D-A — three independent tests, no Holm (commit 1a, 2026-08-20)",
        reason=(
            "inputs[2] is threshold_h3_summary.csv, which 10b reads and which this "
            "same commit legitimately changed above — so its digest, size and mtime "
            "move with it. The /warnings entries are the run's own dirty-worktree "
            "warnings, which differ because the run was made from a working tree "
            "carrying the 1a edits. Neither is a result."),
    ),
)


# ---------------------------------------------------------------
# D2 — bivariate, fully switching primary model
# ---------------------------------------------------------------
# docs/decisions_sq2.md, D2, and docs/preregistration_sq2.md, Entry 6. It moved
# the model, the sample and two schemas at once, so every entry is a
# whole-file licence.
_D2_BIVARIATE: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("*",),
        change="restructured",
        task="D2 — bivariate fully-switching primary (2026-08-07)",
        reason=(
            "the estimated model changed (no controls, one specification) AND the "
            "estimation sample changed (the completeness filter no longer names the "
            "controls, so tracts missing one are retained), so every estimate in the "
            "file moves. The SCHEMA also changes, which is why no column-level "
            "licence is possible: three columns are GONE with the deleted Wald "
            "diagnostic (switching_restriction_wald_conditional, "
            "switching_restriction_df, switching_restriction_p_conditional), "
            "n_before_control_filter is RENAMED n_before_completeness_filter because "
            "the filter it counted no longer exists, and model_specification changes "
            "value from switching_intercept to fully_switching. The row count is "
            "unchanged at three."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=("*",),
        change="restructured",
        task="D2 — bivariate fully-switching primary (2026-08-07)",
        reason=(
            "the ROW SET changes, which can only be declared whole-file. Three "
            "variants collapsed onto the new primary and were deleted "
            "(fully_switching, common_intercept, no_controls); two were added "
            "(with_controls, risk_controls_only), so the file goes from 10 variants "
            "times 3 outcomes to 9 times 3. Every remaining variant is also "
            "re-estimated under the new model and on its own completeness filter, and "
            "the four tau-comparison columns are now populated on the with-controls "
            "rows instead of the deleted no_controls rows."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_hbs.csv",
        columns=("*",),
        change="modified",
        task="D2 — bivariate fully-switching primary (2026-08-07)",
        reason=(
            "HBS is evaluated per tract at CER tau_hat on CER estimation sample. "
            "Both move: tau_hat is re-estimated under the bivariate model, and the "
            "sample gains the tracts that were previously dropped for a missing "
            "control. The row count therefore changes as well as the values, so a "
            "column-level licence could not cover it."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h2_year_change.csv",
        columns=("*",),
        change="modified",
        task="D2 — bivariate fully-switching primary (2026-08-07)",
        reason=(
            "H2 is NOT a threshold test and its rule is untouched, but it runs on "
            "tr.prepare_outcome_sample() by design, so that H2 and H3 describe the "
            "same tracts. That sample grew when the control filter went, so the "
            "weighted mean change, its bootstrap CI, both p-values and n move for "
            "every outcome including the descriptive CTU row. Whole-file because "
            "every numeric column is affected; the schema is unchanged."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/diagnostics/sq2_collinearity_by_regime.csv",
        columns=("*",),
        change="modified",
        task="D2 — bivariate fully-switching primary (2026-08-07)",
        reason=(
            "the diagnostic splits each outcome at the PRIMARY tau_hat, which moves, "
            "and it now runs on the with_controls sample rather than the primary one, "
            "since it conditions on all four controls and must be computed where all "
            "four are present. Its method is unchanged and its schema is unchanged; "
            "what changes is which tracts fall in which regime, and therefore every "
            "correlation, VIF and standard-error ratio in the file."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/sq2_robustness_manifest.json",
        columns=("*",),
        change="modified",
        task="D2 — bivariate fully-switching primary (2026-08-07)",
        reason=(
            "the manifest records the spec and the variant set the run used, both of "
            "which changed. A run manifest is compared as a JSON tree modulo the "
            "volatile keys, not column by column, so a whole-file licence is the only "
            "form available for it."),
    ),
)

RETIRED = RETIRED + _retire(
    _D2_BIVARIATE,
    on="2026-08-07",
    reason=("spent: realised by the author's final runs of 10_SQ2_threshold.py "
            "(commit e100b5c) and 10b_SQ2_robustness.py (commit b821a2b), verified "
            "against the OLD baseline on the same day -- the nine undeclared "
            "artefacts came back byte-identical and the six declared ones all moved "
            "-- and then frozen into the SQ2 baseline re-captured in the author's "
            "environment (python 3.12.13)"),
)
# ---------------------------------------------------------------
# D3 — the one-sided confirmatory slope test
# ---------------------------------------------------------------
# The slope null became H0: delta_beta <= 0 (H1: delta_beta > 0) instead of the
# two-sided H0: delta_beta = 0 (docs/decisions_sq2.md, D3). The estimator,
# grid, sample and draws are unchanged and only another tail of the same
# bootstrap distribution is read, so naming only the slope columns asserts
# that everything else stayed identical.
_D3_ONE_SIDED_SLOPE: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=(
            # Removed: the two-sided confirmatory test and what served it
            "slope_change_p_raw_two_sided", "slope_change_p_holm_two_sided",
            "slope_change_p_centered_two_sided", "slope_change_p_centered_holm_two_sided",
            "slope_change_methods_agree", "slope_change_supported",
            "slope_change_p_conditional_two_sided", "slope_change_p_conditional_one_sided",
            # Removed: the Stage-4A quantity under its old name, with its interval
            "beta_difference", "beta_difference_ci_low", "beta_difference_ci_high",
            "beta_difference_per_0p1pp_fiar",
            # Added: the one-sided test, and the quantity renamed to match its null
            "slope_hypothesis",
            "slope_p_one_sided", "slope_p_one_sided_holm", "slope_increase_supported",
            "delta_beta", "delta_beta_se", "delta_beta_z", "delta_beta_per_0p1pp_fiar",
        ),
        change="restructured",
        task="D3 - one-sided confirmatory slope test (2026-08-07)",
        reason=(
            "the confirmatory null becomes the INEQUALITY H0: delta_beta <= 0 against "
            "H1: delta_beta > 0, so every two-sided slope column goes: the four "
            "raw/Holm/centered p-values, the methods-agree flag, the supported flag "
            "and the two conditional p-values. Four columns replace them -- "
            "slope_hypothesis writes the null out in words so the side is readable "
            "off the row, slope_p_one_sided and slope_p_one_sided_holm carry the "
            "test, and slope_increase_supported carries its Holm-adjusted verdict. "
            "The Stage-4A QUANTITY is renamed beta_difference -> delta_beta to match "
            "the hypothesis it is tested under, taking its per-0.1pp twin with it, "
            "and gains delta_beta_se and delta_beta_z because the test is now an "
            "analytic HC0 z rather than a bootstrap percentile; the two "
            "beta_difference_ci_* bounds go with the interval that is no longer "
            "reported. "
            "CORRECTED 2026-08-10. The version of this entry written on 2026-08-07 "
            "was drafted against an intermediate implementation that carried an "
            "EXPLORATORY MIRROR/DECREASE family (slope_decrease_*, "
            "slope_hypothesis_mirror, slope_change_contradicted) and columns named "
            "slope_change_p_*_one_sided. The method lock did not keep any of them: "
            "grep over 10_SQ2_threshold.py and 10b_SQ2_robustness.py returns ZERO "
            "matches for every one of those eleven names. Declaring columns the code "
            "cannot produce would have failed test_ledger_entries_are_live at the "
            "final run while leaving the ten columns that DO change undeclared, so "
            "the tuple above is the transition verified against the frozen baseline "
            "and the live build_h3_summary() schema. "
            "NOT CLAIMED HERE, and owned elsewhere: alpha_below/alpha_above and the "
            "fitted-value columns belong to D7/D8's Stage-3/4B reporting; "
            "slope_evidence and shape_label are D7/D8's significance-gated labels; "
            "beta_difference_outside_bootstrap_ci is D6's, dying with the pairs "
            "bootstrap. slope_family_size is in both schemas and does not move."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=(
            "slope_change_p_raw_two_sided", "slope_change_p_holm_two_sided",
            "slope_change_supported",
            "slope_hypothesis",
            "slope_p_one_sided", "slope_p_one_sided_holm", "slope_increase_supported",
            "delta_beta", "delta_beta_se",
        ),
        change="restructured",
        task="D3 - one-sided confirmatory slope test (2026-08-07)",
        reason=(
            "the battery runs the SAME confirmatory test as the primary through the "
            "primary module's own functions, so its slope columns move the same way: "
            "the two-sided p-values and the supported flag out, the one-sided test, "
            "its Holm-adjusted verdict, the null in words and the renamed Delta-beta "
            "in. Corrected on 2026-08-10 with the summary entry above and for the "
            "same reason -- the mirror-family columns it used to declare do not exist "
            "in the live code. The variant set, the row count, every tau_hat and "
            "every existence column are untouched."),
    ),
)

# ---------------------------------------------------------------
# D9 — the H3 semantic safeguard
# ---------------------------------------------------------------
# The fitted level shift J = Yhat(tau+) - Yhat(tau-) is descriptive, because no
# continuity or jump test is run for it, so it does not enter the H3 verdict.
# Three summary columns say so (docs/decisions_sq2.md, D9); no estimate moves.
_D9_SEMANTIC_SAFEGUARD: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=(
            "fitted_pattern_descriptive",
            "level_shift_descriptive_note",
            "level_shift_inferential_status",
        ),
        change="added",
        task="D9 - H3 semantic safeguard (2026-08-10)",
        reason=(
            "Separates descriptive fitted threshold-pattern information from formal "
            "H3 inference. The fitted level shift does not enter the H3 verdict and "
            "is reported without a formal continuity/jump test. "
            "fitted_pattern_descriptive carries the four-category description of the "
            "fitted pattern, every value prefixed 'DESCRIPTIVE (not an H3 verdict)'; "
            "level_shift_descriptive_note carries the per-outcome sentence stating "
            "the shift's magnitude in percentage points together with the reason it "
            "is descriptive; level_shift_inferential_status carries the standing "
            "statement that the quantity has no p-value, no standard error, no "
            "confidence interval and no Holm family and reaches no verdict. "
            "SEMANTIC/PROVENANCE ONLY: no estimator, test, p-value, threshold "
            "estimate, confidence set, bootstrap or decision rule changed, so every "
            "OTHER column of this file must come back exactly as the D3/D4/D5/D6 "
            "entries predict and this entry licenses nothing beyond the three names "
            "above."),
    ),
)


# ---------------------------------------------------------------
# D4, D5, D6 and D7/D8
# ---------------------------------------------------------------
# The column lists were derived from build_h3_summary()'s dict literals. All 87
# summary columns that differ (44 removed, 43 added) are attributed: D3=20,
# D4=7, D6=30, D7/D8=27, D9=3.
_D4_EQUAL_TRACT: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("weighting", "regression_weighting", "analysis_unit",
                 "dependence_assumption", "heteroskedasticity",
                 "counties_below", "counties_above",
                 "tau_hat", "tau_hat_pct", "beta_below", "beta_above",
                 "n_tracts", "n_below", "n_above"),
        change="restructured",
        task="D4 - H3 becomes a TRACT-LEVEL equal-weight analysis (2026-08-07)",
        reason=(
            "the single column `weighting` (value 'policy') is replaced by four "
            "that state the estimand outright: analysis_unit, regression_weighting "
            "('equal; one tract = one observation'), dependence_assumption and "
            "heteroskedasticity. counties_below/counties_above go because county "
            "structure stopped defining this file's inference at D4 and a count of "
            "clusters per regime would imply it still does. The ESTIMATES move too "
            "-- tau_hat is the argmin of an unweighted SSE where it was a weighted "
            "one, so tau_hat, both regime slopes and the regime sizes move with it. "
            "Declared column-level rather than ('*',) because the row count is "
            "unchanged at three and every other column has its own decision."),
    ),
)

# D5 (`imposed_cer_tau` imposes the threshold) has no entry on purpose. It
# changes only the imposed-tau rows of threshold_h3_robustness.csv, in columns
# that D3 and D4 already declare; the ledger has no row-level scope, so a D5
# entry would license nothing extra.

_D6_HANSEN_LR_SET: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("tau_ci_low_cluster", "tau_ci_high_cluster",
                 "tau_ci_low_pct", "tau_ci_high_pct",
                 "tau_ci_method", "tau_ci_confidence_level", "tau_ci_ok",
                 "tau_ci_failure_reason", "tau_ci_low", "tau_ci_high",
                 "tau_ci_n_candidates", "tau_ci_n_accepted", "tau_ci_n_components",
                 "tau_ci_components", "tau_ci_disconnected",
                 "tau_ci_covers_full_support", "eta_hat_sq", "lr_critical_value",
                 "beta_below_boot_mean", "beta_above_boot_mean", "level_jump_boot_mean",
                 "tau_boot_sd", "tau_boot_iqr", "tau_boot_n_distinct",
                 "tau_boot_modal_share", "beta_difference_outside_bootstrap_ci",
                 "level_jump_outside_bootstrap_ci",
                 "bootstrap_draws_requested", "bootstrap_draws_valid",
                 "existence_bootstrap_draws",
                 "n_grid_candidates", "n_grid_candidates_existence"),
        change="restructured",
        task="D6 - Stage-2b is Hansen's heteroskedastic LR confidence SET (2026-08-08)",
        reason=(
            "the county-block bootstrap INTERVAL is replaced by Hansen's LR "
            "acceptance SET, so tau_ci_low_cluster/high_cluster and their _pct "
            "twins go and sixteen set-describing columns arrive: the method string, "
            "the confidence level, an ok flag with a failure reason, the outer "
            "bounds, the candidate and accepted counts, the connected-component "
            "count and boundaries, the disconnected and full-support flags, the "
            "nuisance scale and the critical value. The whole PAIRS BOOTSTRAP goes "
            "with the interval it produced -- the nine boot_mean / tau_boot_* / "
            "outside_bootstrap_ci columns -- and the two remaining bootstrap-draw "
            "counters are renamed to say which bootstrap they count, since only the "
            "existence wild bootstrap survives. The two grid-size columns are added "
            "because a SET is only interpretable against the candidate set it was "
            "selected from."),
    ),
)

_D7_D8_METHOD_LOCK: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("shape_label", "slope_evidence",
                 # Stage 3 reports both regime intercepts beside both slopes, the
                 # same "show the two fitted lines" change as the fitted_*_at_tau
                 # columns below: fitted-model reporting, not the slope
                 # hypothesis.
                 "alpha_below", "alpha_above",
                 "level_jump", "level_jump_ci_low", "level_jump_ci_high",
                 "level_jump_p_raw_two_sided", "level_jump_p_holm_two_sided",
                 "level_jump_p_centered_two_sided", "level_jump_p_centered_holm_two_sided",
                 "level_jump_methods_agree", "level_jump_supported",
                 "level_jump_se_conditional", "level_jump_family_size",
                 "level_jump_pp", "level_jump_ci_low_pp", "level_jump_ci_high_pp",
                 "fitted_below_at_tau", "fitted_above_at_tau",
                 "fitted_below_at_tau_pp", "fitted_above_at_tau_pp",
                 "estimated_level_discontinuity", "estimated_level_discontinuity_pp",
                 "level_discontinuity_inference",
                 "tau_ci_is_set_not_interval", "tau_ci_readout"),
        change="restructured",
        task="D7/D8 - Hansen method lock; Stage 4B carries no inference (2026-08-10)",
        reason=(
            "D7/D8 are declared JOINTLY because docs/decisions_sq2.md treats them "
            "as one lock, D8 superseding D7 only on which nonpar option is primary. "
            "Stage 4B loses every inferential column it had -- eleven level_jump_* "
            "p-values, CIs, SEs, flags and its Holm family size -- because no formal "
            "continuity/jump test is conducted, and the significance-gated "
            "shape_label and slope_evidence go with them. In their place the file "
            "reports the two fitted regime values at tau_hat, their difference in "
            "both ratio and percentage-point units, and a standing string naming "
            "that difference's inferential status. tau_ci_is_set_not_interval and "
            "tau_ci_readout state, in the artefact, that the Stage-2b object is a "
            "SET whose outer bounds are a convenience envelope. NOTE the nuisance-"
            "scale METHOD columns (eta_hat_sq, tau_ci_method) are declared under D6, "
            "which created them; D8 changes their VALUES, not their existence."),
    ),
)

# n_before_completeness_filter and n_full_exit_retained get no licence: they
# stay in build_h3_summary, and the suite fails if either disappears.

PENDING_UNTIL_AUTHOR_FINAL_RUN: tuple[LedgerEntry, ...] = (
    _D3_ONE_SIDED_SLOPE + _D4_EQUAL_TRACT + _D6_HANSEN_LR_SET
    + _D7_D8_METHOD_LOCK + _D9_SEMANTIC_SAFEGUARD)

# ===============================================================
# FINAL-RUN RECONCILIATION
# ===============================================================
# The blocks above predicted the schema from source. These entries add what
# the schema does not capture: values that moved because the sample moved
# (the Stage-07 repair and the CT harmonisation) or the estimator moved (D4,
# equal-tract weighting), artefacts other than the summary, and the robustness
# file's copy of the same schema changes.
_FINAL_RUN_RECONCILIATION: tuple[LedgerEntry, ...] = (

    # ---- threshold_h3_summary.csv: the 15 the predictions missed ----------
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("existence_p_raw", "existence_p_holm", "threshold_supported",
                 "outcome_h3_verdict", "pattern_label", "slope_family_size",
                 "beta_below_per_0p1pp_fiar", "beta_above_per_0p1pp_fiar",
                 "n_counties", "n_before_completeness_filter",
                 "n_full_exit_retained", "sample_definition", "realised_estimand",
                 "weak_identification_flag", "weak_identification_reason"),
        change="modified",
        task="D4 + Stage-07 geography, downstream of the summary schema entries",
        reason=(
            "VALUES, not schema -- every column here exists in both the baseline "
            "and the final file, and the schema-level moves are declared by the "
            "D3/D4/D6/D7-D8/D9 entries above. They move for three traceable "
            "reasons. DOWNSTREAM OF THE SAMPLE (fact 1): n_counties, "
            "n_before_completeness_filter and n_full_exit_retained are counts of "
            "it, and sample_definition and realised_estimand are prose that "
            "embeds those counts. DOWNSTREAM OF THE ESTIMATOR (fact 2): "
            "existence_p_raw and existence_p_holm come from a sup-LM statistic "
            "computed under equal-tract weighting on the new sample, so "
            "threshold_supported follows from the Holm-adjusted p and "
            "outcome_h3_verdict from that plus the slope result; "
            "beta_*_per_0p1pp_fiar are the regime slopes rescaled, and the slopes "
            "are declared under D4; pattern_label describes those slopes' signs. "
            "slope_family_size counts the outcomes that produced a p-value, which "
            "the estimation set determines. DIRECT UNDER D6: "
            "weak_identification_flag and _reason are the redesigned flag set -- "
            "the retired CI-width flag is gone and the boundary / flat-profile / "
            "insufficient-support triple replaces it, so the strings differ even "
            "where the boolean does not."),
    ),

    # ---- threshold_h3_robustness.csv: row set + its own schema ------------
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=("*",),
        change="restructured",
        task="approved six-variant robustness cleanup + D4 + D6 + D7/D8",
        reason=(
            "WHOLE-FILE BECAUSE THE ROW SET CHANGED, which the ledger's own "
            "semantics say cannot be declared column-wise. Nine rows are gone: "
            "with_controls and risk_controls_only were removed by author decision "
            "(controls change the estimand rather than checking the bivariate "
            "result), and unweighted went with D4, having existed only to "
            "contrast against the policy-weighted primary that no longer exists. "
            "27 rows (9 variants x 3 outcomes) become 18 (6 x 3), and the six "
            "survivors are primary, choi_fiar, trim_0.10, trim_0.20, "
            "imposed_cer_tau and building_only. "
            "ON TOP OF THE ROW CHANGE the file carries the SAME schema moves the "
            "summary does, because 10b runs the primary module's own estimator: "
            "the slope columns renamed one-sided (D3), beta_difference* -> "
            "delta_beta* with alpha_below/alpha_above added (D3 and D7/D8), the "
            "cluster CI columns replaced by the Hansen LR set with eta_hat_sq and "
            "lr_critical_value (D6), the fitted regime values and the descriptive "
            "level discontinuity (D7/D8), and shape_label / pattern_label / the "
            "retired bootstrap-diagnostic flags going with them. Every VALUE also "
            "moves under facts (1) and (2). A column-level licence would have to "
            "name essentially the whole file while still not covering the row "
            "change, so it would be less honest, not more precise."),
    ),

    # ---- threshold_h3_hbs.csv: row set -------------------------------------
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_hbs.csv",
        columns=("*",),
        change="restructured",
        task="Stage-07 final geography repair, downstream (approved 2026-08-09)",
        reason=(
            "WHOLE-FILE BECAUSE THE ROW SET CHANGED: 26,309 -> 25,505 rows, with "
            "285 tract keys added and 1,089 removed. This file is one row per "
            "tract of CER's estimation sample, so its row set IS that sample, and "
            "the sample is fact (1) -- the Stage-07 repair's exact-partition "
            "restriction on vintage rescue removes more retired-2010 tracts than "
            "it restores, and the net -804 is exactly the change in CER's "
            "n_tracts. The per-tract HBS values then move because tau_hat moved "
            "under D4 and Y* = median_premium / tau_hat is computed at it. The "
            "measure, the B19001 bracket interpolation and the premium basis are "
            "unchanged."),
    ),

    # ---- threshold_h2_year_change.csv --------------------------------------
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h2_year_change.csv",
        columns=("n_tracts", "n_counties", "total_weight", "weighting",
                 "mean_change", "mean_change_pp", "ci_low_pp", "ci_high_pp",
                 "p_two_raw", "p_one_adverse", "p_holm"),
        change="modified",
        task="Stage-07 geography, downstream of H2's shared estimation sample",
        reason=(
            "H2 IS NOT AN H3 TEST AND ITS RULE IS UNTOUCHED -- two-sided, policy-"
            "weighted, Holm over CER/CDI/DII, exactly as preregistration entry 5 "
            "fixes it. It moves because it runs on tr.prepare_outcome_sample() BY "
            "DESIGN, so that H2 and H3 describe the same tracts, and that sample "
            "is fact (1): 26,309 -> 25,505 tracts and 2,002 -> 2,014 counties for "
            "CER, 23,690 -> 23,462 and 1,916 -> 1,924 for CDI/DII. A different "
            "tract set gives a different total_weight, a different policy-weighted "
            "mean_change and its pp twin, different county-block bootstrap bounds "
            "and therefore different p-values at every stage of the Holm family. "
            "`weighting` is the one DIRECT change: the string now reads "
            "\"policy (w = baseline in-force policies) -- H2's own, unchanged by "
            "D4\", which records in the artefact that H2 keeps policy weighting "
            "where H3 does not. H2's weighting itself did NOT change."),
    ),

    # ---- sq2_robustness_manifest.json --------------------------------------
    LedgerEntry(
        artefact="output/tables/sq2/robustness/sq2_robustness_manifest.json",
        columns=(
            "/config/n_variants",
            "/declared_inputs[3]/path", "/declared_inputs[3]/produced_by",
            "/declared_inputs[3]/status",
            "/declared_inputs[4]/path", "/declared_inputs[4]/produced_by",
            "/declared_inputs[4]/status",
            "/inputs[1]/sha256",
            "/inputs[3]/path", "/inputs[3]/sha256",
            "/inputs[4]/path", "/inputs[4]/sha256",
            "/outputs[1]", "/outputs[2]", "/outputs[3]",
            "/provenance/inputs[1]/modified_utc", "/provenance/inputs[1]/sha256",
            "/provenance/inputs[1]/size_bytes",
            "/provenance/inputs[3]/modified_utc", "/provenance/inputs[3]/path",
            "/provenance/inputs[3]/sha256", "/provenance/inputs[3]/size_bytes",
            "/provenance/inputs[3]/status",
            "/provenance/inputs[4]/modified_utc", "/provenance/inputs[4]/path",
            "/provenance/inputs[4]/sha256", "/provenance/inputs[4]/size_bytes",
            "/provenance/inputs[4]/status",
            "/warnings[0]", "/warnings[1]", "/warnings[2]", "/warnings[3]",
            "/warnings[4]", "/warnings[5]", "/warnings[6]", "/warnings[7]",
            "/warnings[8]", "/warnings[9]", "/warnings[10]",
        ),
        change="modified",
        task="approved six-variant robustness cleanup + Stage-07 geography",
        reason=(
            "Four groups, no volatile-key exemption invented -- /executed_utc, "
            "/runtime_seconds, /git and /environment are already in "
            "VOLATILE_MANIFEST_KEYS and are not listed here; every key below is "
            "genuinely compared and genuinely moved. "
            "(a) /config/n_variants 9 -> 6, the approved cleanup, and the same "
            "cleanup rewrites /warnings, which lists one entry per (variant, "
            "outcome) whose verdict differs from the primary -- eleven baseline "
            "entries become six, and the six that remain name different cells "
            "because the estimator moved. "
            "(b) /outputs[1..3]: sq2_collinearity_by_regime.csv is no longer "
            "written, so the list shortens and the surviving paths shift index. "
            "(c) /declared_inputs[3..4] and /inputs[3..4] and their /provenance "
            "twins: the input LIST changed shape when the stage stopped declaring "
            "the collinearity inputs, so later entries shift position; the paths "
            "and digests at those indices are the shift, not new files. "
            "(d) /inputs[1]/sha256 and /provenance/inputs[1]/*: that entry is "
            "fiar_tract_B19013_2023.parquet, whose digest changed in the Stage-07 "
            "repair licensed at the top of this ledger. "
            "No key is licensed because it is inconvenient: each is one of these "
            "four, and the manifest's job is to record exactly this."),
    ),
)

RETIRED = RETIRED + _retire(
    _STAGE07_GEOGRAPHY_UPSTREAM + _STAGE07_GEOGRAPHY_DOWNSTREAM
    + PENDING_UNTIL_AUTHOR_FINAL_RUN + _FINAL_RUN_RECONCILIATION,
    on="2026-08-10",
    reason=("spent: realised by the author's final runs of 10_SQ2_threshold.py "
            "--mode final (commit 6478707) and 10b_SQ2_robustness.py (commit "
            "d9634bd), both against a clean working tree; verified against the OLD "
            "baseline on the same day with UNEXPLAINED = 0 and DUPLICATE "
            "ATTRIBUTION = 0 over 310 differences; then frozen into the SQ2 "
            "baseline re-captured at commit f5c4161."))

# ===============================================================
# D10 — the move to the Python 3.12.13 environment
# ===============================================================
# The unchanged SQ2 chain re-run under another interpreter moved only
# last-bit noise. RTOL absorbs all but eight column instances (1.2e-12 to
# 3.3e-12 relative), which are named one by one; a whole-file licence would
# have covered the artefacts that carry every H3 conclusion.
_D10_ENVIRONMENT_MIGRATION: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("beta_above", "beta_above_per_0p1pp_fiar",
                 "slope_p_one_sided", "slope_p_one_sided_holm"),
        change="modified",
        task="D10 - re-run under the author's Python 3.12.13 python_course env",
        reason=(
            "FLOATING-POINT ONLY, above RTOL only marginally. 57 of this file's "
            "225 cells differ and 53 of them are inside 1e-12; these four are the "
            "exceptions. DII beta_above moves 1.35e-14 in absolute terms "
            "(-0.006686192098350507 -> -0.006686192098336989), which is 2.02e-12 "
            "RELATIVE only because the coefficient is itself near zero -- the "
            "relative measure is inflated by a small denominator, not by a large "
            "movement, and beta_above_per_0p1pp_fiar is that same number times "
            "0.1. CDI slope_p_one_sided moves 4.09e-15 absolute "
            "(0.003535129738470745 -> 0.003535129738466656), 1.16e-12 relative, "
            "and its Holm twin is that p multiplied by 3. "
            "NOTHING DOWNSTREAM OF THESE FOUR CHANGES ITS VALUE: "
            "slope_increase_supported is still False/True/False and "
            "outcome_h3_verdict is still 'H3 not supported - no threshold "
            "evidence' / 'H3 supported' / 'H3 not supported - no threshold "
            "evidence'. CDI's Holm-adjusted slope p is 0.0106 against alpha 0.05 "
            "-- the decision has four orders of magnitude of headroom over a "
            "perturbation in its twelfth significant figure."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=("beta_above", "delta_beta",
                 "slope_p_one_sided", "slope_p_one_sided_holm"),
        change="modified",
        task="D10 - re-run under the author's Python 3.12.13 python_course env",
        reason=(
            "THE SAME ARITHMETIC NOISE, through the same estimator: 10b calls the "
            "primary module's own functions, so its slope columns move the way the "
            "summary's do. 213 of 1,062 cells differ across 12 of 59 columns; "
            "these four exceed RTOL, at a maximum of 3.26e-12 relative "
            "(delta_beta). "
            "THE ROW SET, THE VARIANT SET AND EVERY CONCLUSION ARE BIT-IDENTICAL: "
            "18 rows, the six approved variants, and not one non-numeric cell in "
            "the file differs -- every verdict string, threshold_supported, "
            "slope_increase_supported, verdict_changed_vs_primary, "
            "weak_identification_flag and weak_identification_reason is unchanged, "
            "as are tau_hat, tau_hat_pct, existence_p_raw, existence_p_holm and "
            "n_tracts in all 18 rows. The substantive finding is therefore "
            "preserved exactly: CDI is H3-supported in all six variants, CER and "
            "DII in none, and each non-supporting row still fails for the SAME "
            "stated reason it failed for under 3.14.6."),
    ),
)

RETIRED = RETIRED + _retire(
    _D10_ENVIRONMENT_MIGRATION,
    on="2026-08-11",
    reason=("spent: the author's re-runs of 10_SQ2_threshold.py --mode final "
            "(commit b40aaff, executed 2026-08-11T05:46Z) and 10b_SQ2_robustness.py "
            "--mode final (commit 254b717, executed 2026-08-11T05:55Z) under "
            "python_course / CPython 3.12.13, both against a clean working tree; "
            "reconciled against the 3.14.6 baseline with 8 differences, 8 declared, "
            "UNEXPLAINED = 0, DUPLICATE ATTRIBUTION = 0 and MATERIAL = 0; then "
            "frozen into the SQ2 baseline re-captured at commit 2c6ce41."))

# ---------------------------------------------------------------
# D-B — regime-size floor replaces the quantile trim
# ---------------------------------------------------------------
# docs/decisions_sq2.md, D-B. MIN_REGIME_FRAC replaces TRIM_FRACTION, so the
# threshold grid and every quantity estimated at tau_hat move. The sample does
# not, so the entries name the moved columns wherever the row set allows.
_DB_REGIME_FLOOR: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=("*",),
        change="restructured",
        task="D-B — regime-size floor, trim retired (commit 1b, 2026-08-20)",
        reason=(
            "WHOLE-FILE LICENCE, and the reason is the ROW COUNT: the variant set "
            "changes from 6 to 7 (18 -> 21 rows). trim_0.10 and trim_0.20 are retired "
            "with the rule they varied; regime_floor_0.025, regime_floor_0.10 and "
            "trim_0.15_legacy replace them. A file whose rows are not the same rows "
            "cannot be compared column by column, so no column-level entry is "
            "available. The precision lost here is recovered by an assertion the "
            "ledger cannot express: tests/test_sq2_cleanup.py pins that the "
            "trim_0.15_legacy row reproduces the pre-D-B primary, and that comparison "
            "was verified on 18 fields x 3 outcomes at abs diff 0. "
            "THIS ENTRY ALSO CARRIES D-A's CHANGE TO THIS FILE, which had a "
            "column-level entry of its own until 1b changed the row count out from "
            "under it: existence_p_holm / slope_p_one_sided_holm / "
            "inherited_existence_p_holm removed, inherited_existence_p_raw and "
            "multiplicity_correction added, and the CER verdict moved in the "
            "'primary' row (the 'trim_0.20' row that also moved no longer exists). "
            "Both transitions are un-frozen against the same baseline, so one licence "
            "covers the file until it is re-captured."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/sq2_robustness_manifest.json",
        columns=("/config/n_variants",),
        change="modified",
        task="D-B — regime-size floor, trim retired (commit 1b, 2026-08-20)",
        reason="6 variants -> 7. Nothing else in the manifest moves.",
    ),
)


# ---------------------------------------------------------------
# C2 — intersection-union Stage 4A, censoring controls, two candidates
#      (docs/decisions_sq2.md, D-C to D-F)
# ---------------------------------------------------------------
_C2_SPECIFICATION: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("*",),
        change="restructured",
        task="C2 — IUT + censoring controls + second candidate (2026-08-20)",
        reason=(
            "WHOLE-FILE LICENCE, and the reason is the ROW COUNT: the summary goes "
            "from 3 rows to 12 (2 threshold candidates x 3 outcomes x 2 "
            "specifications). A file whose rows are not the same rows cannot be "
            "compared column by column, so no column-level entry is available and "
            "the precise 1a and 1b declarations for this artefact are folded in "
            "here rather than left to read as stale. "
            "WHAT THIS ENTRY CARRIES. (1a, D-A) the four Holm columns removed, "
            "multiplicity_correction added, CER's threshold_supported False -> True "
            "and its verdict NO_THRESHOLD -> NO_SLOPE_INCREASE. (1b, D-B) the grid "
            "moved: CDI tau 0.010084 -> 0.018955, DII 0.008266 -> 0.018654, CER "
            "unchanged, and every quantity estimated at tau_hat with them. "
            "(C2, D-C/D-D/D-E/D-F) Stage 4A became an intersection-union test, so "
            "beta_above_se / beta_above_z / beta_above_p_one_sided / "
            "beta_above_supported are new and the verdict vocabulary gained a fifth "
            "category; Stage 4B gained the delta-method jump test "
            "(level_jump_*_jumpspec, bivariate rows only, NaN plus a note on "
            "controlled rows); the row identity columns (threshold_variable, "
            "specification, control_cols, n_controls, primary_specification, "
            "is_thesis_primary_cell) are new; the "
            "weak-identification flags and estimation_ok are now exported (C2.5); "
            "and admissibility_rule records the grid rule on the row. "
            "THE SUBSTANTIVE CONSEQUENCE, stated because a whole-file licence would "
            "otherwise hide it: NO CELL REACHES 'H3 supported'. CDI was H3-supported "
            "at b52e8de; under the IUT its bivariate cell has delta_beta p = 4.0e-10 "
            "but beta_above p = 0.199, so the second component does not reject, and "
            "its controlled primary cell does not steepen at all (delta_beta "
            "-1.240). Nothing was re-specified to produce that; it is what the "
            "author's own H3 wording asks for."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=("*",),
        change="restructured",
        task="C2 — IUT applied in the battery too (2026-08-20)",
        reason=(
            "the battery must apply the SAME Stage-4A rule as the primary, so every "
            "row gains beta_above_* and the jump columns, and CDI's verdict moves to "
            "the fifth category in the variants where it steepens toward a "
            "non-adverse slope. Whole-file for the same row-count reason as 1b's "
            "entry, which this supersedes and carries."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_candidate_comparison.csv",
        columns=("*",),
        change="new_file",
        task="C2.4 — FIAR vs poverty_rate on the common sample (2026-08-20)",
        reason=(
            "new artefact: Hansen (2000) Section 5 comparison of the two threshold "
            "candidates, per outcome, on tracts complete on BOTH. Reported "
            "descriptively; FIAR remains the preregistered threshold variable."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_poverty_missing_profile.csv",
        columns=("*",),
        change="new_file",
        task="C2.4 — who the 644 poverty-NaN tracts are (2026-08-20)",
        reason=(
            "new artefact: the 644 panel tracts with no poverty_rate, by state, with "
            "their policy counts. All are ACS join misses, none suppressed. They are "
            "dropped from the poverty candidate and from the common sample and "
            "retained in every FIAR row, so who they are is part of reading the "
            "comparison."),
    ),
)

# threshold_h2_year_change.csv is not in _DB_REGIME_FLOOR: H2 estimates no
# threshold, so the grid change cannot reach it.
# ---------------------------------------------------------------
# Per-cell intermediates — every cell writes, every consumer selects
# ---------------------------------------------------------------
_CELL_INTERMEDIATES: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        # Only the added column is declared: test_ledger_entries_are_live checks
        # each named column against diff_artefact's changed set, where a removed
        # column never appears, so naming `wrote_intermediates` would fail
        # liveness. The reason records the drop.
        columns=("intermediates_stem",),
        change="modified",
        task="per-cell intermediates (2026-08-21)",
        reason=(
            "COLUMN SWAP, AND NOTHING ELSE. `wrote_intermediates` is dropped and "
            "`intermediates_stem` added; every other column of every row is "
            "byte-identical, which tests/test_sq2_intermediates.py asserts "
            "column-wise rather than leaving to this prose. "
            "WHY. The boolean recorded which SINGLE cell 10 was willing to write "
            "intermediates for -- FIAR/bivariate, chosen for the regime-fit "
            "figures. Every other consumer then inherited that cell silently, so "
            "the DII residual structure and the Moran's I quoted in the limitation "
            "paragraph described the BIVARIATE fit while the thesis primary for "
            "CDI and DII is the CONTROLLED one. All twelve cells write now, the "
            "stem carries the cell's identity, and the boolean has nothing left to "
            "say: with every cell writing it would be True twelve times over. "
            "NO ESTIMATE MOVES. No sample, grid, coefficient, p-value or verdict "
            "is touched by this commit."),
    ),
)

# ---------------------------------------------------------------
# Part C — the HLS grid-bootstrap set replaces Stage 2b
# ---------------------------------------------------------------
_PARTC_HLS_SET: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/robustness/sq2_robustness_manifest.json",
        columns=("/outputs[2]", "/outputs[3]"),
        change="modified",
        task="Part C, 10b manifest declaration amendment (b5a8f902)",
        reason=(
            "threshold_h3_hls_set_b999.csv (B=999 sensitivity, HLS set) is now "
            "declared in the stage's outputs; /outputs[2] is the insertion, "
            "/outputs[3] is the positional shift of output/logs/sq2_robustness.log "
            "caused by it (one addition, no removal or rename; see the parked item "
            "on positional outputs lists)."),
    ),
)

# ===============================================================
# THE RE-FREEZE ON THE OPENFEMA V2 RE-PULL
# ===============================================================
# Only the intentional schema changes are declared. The re-pull moved nearly
# every number in every artefact, which is a baseline replacement, not a
# licensable transition.
_REFREEZE_2026_09: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("hls_ok", "hls_failure_reason",
                 "eta_bandwidth", "eta_diagnostic_nonpar2_bandwidth"),
        change="added",
        task="T-012 / T-013, pre-freeze schema completion (1657ca7)",
        reason=(
            "build_h3_summary gains four columns, 99 -> 103. T-012: hls_ok and "
            "hls_failure_reason say whether the PRIMARY Stage-2b set (the HLS "
            "grid bootstrap) exists for the cell — tau_ci_* describes only the "
            "Hansen comparison layer, so the summary could previously show LR "
            "bounds while the primary set had silently failed. T-013: "
            "eta_bandwidth and eta_diagnostic_nonpar2_bandwidth were computed "
            "per cell since 2026-08-10 and written nowhere, so the only record "
            "of Hansen's degenerate nonpar=2 plug-in was a diagnostic artefact "
            "that re-running this stage does not refresh. Schema only: no value "
            "logic changed, and no existing column is touched."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/primary/sq2_indicators_manifest.json",
        columns=("/pair", "/universe", "/pass_role"),
        change="added",
        task="X-004a, manifest provenance (1657ca7)",
        reason=(
            "core_io.stage_manifest now emits RunContext.as_pass_block(), so "
            "every manifest states which pass and universe produced it and an "
            "artefact found on disk can be attributed without its directory. "
            "`years` is deliberately absent from that block — resolving it "
            "imports the gitignored config, which would make every manifest "
            "build fail in a fresh clone."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/sq2_robustness_manifest.json",
        columns=("/pair", "/universe", "/pass_role"),
        change="added",
        task="X-004a, manifest provenance (1657ca7)",
        reason="as above; 10b_SQ2_robustness writes through stage_manifest too.",
    ),
)

RETIRED = RETIRED + _retire(
    _DA_NO_MULTIPLICITY + _DB_REGIME_FLOOR
    + tuple(e for e in _C2_SPECIFICATION if e.change != "new_file")
    + _CELL_INTERMEDIATES + _PARTC_HLS_SET + _REFREEZE_2026_09,
    on="2026-09-15",
    reason=("spent: verified LIVE at 05ce105 (run B, --mode final, anchor 1657ca7) "
            "against the pre-811796a baseline by test_ledger_entries_are_live "
            "(C4-R, 2026-09-15), then realised in the SQ2 baseline re-captured "
            "from the same artefacts in commit 811796a"),
)

# ===============================================================
# eta_bandwidth removed; the HLS set enters the baseline
# ===============================================================
_B5_2026_09: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("eta_bandwidth",),
        change="removed",
        task="X-020, CL-1 B5 (2026-09-16)",
        reason=(
            "eta_bandwidth was STRUCTURALLY NULL in all twelve cells: the primary "
            "nonpar=1 quadratic nuisance-scale path returns no bandwidth, so the "
            "key the summary read never existed. Column removed, 103 -> 102. "
            "eta_diagnostic_nonpar2_bandwidth (populated) stays; no value logic "
            "changed and no other column is touched."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_hls_set.csv",
        columns=("*",),
        change="new_file",
        task="B5a with X-019, CL-1 B5 (2026-09-16)",
        reason=(
            "the PRIMARY Stage-2b confidence set (HLS grid bootstrap, primary since "
            "2026-08-22) enters the frozen SQ2 baseline. Captured with the X-019 "
            "column mandatory_points_coincident (survivors the unique union counts "
            "once, so G = n_reference + n_survivors - mandatory_points_coincident "
            "holds exactly); every existing column is expected value-identical to "
            "the committed file."),
    ),
)

RETIRED = RETIRED + _retire(
    _B5_2026_09,
    on="2026-09-16",
    reason=("spent: verified LIVE in the threshold-cleanup worktree at 725a930 "
            "against the pre-capture baseline by test_ledger_entries_are_live "
            "(CL-1 B5 step 2 part 1), then realised in the SQ2 baseline "
            "re-captured from the same artefacts in this commit"),
)

# ===============================================================
# LABELS FROM THE GLOSSARY
# ===============================================================
# Text only: the labels and constant sentences of 10_SQ2_threshold and 10b
# come from src/lib/labels.py. No number, row or column moves.
_D2_2026_10: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=("outcome_label", "sample_definition", "multiplicity_correction",
                 "outcome_h3_verdict", "pattern_label", "slope_hypothesis_components"),
        change="modified",
        task="D2 (2026-10-01), labels onto the glossary",
        reason=(
            "TEXT ONLY. outcome_label = labels.label(k, False) without the margin "
            "words; sample_definition names the poverty share, not FIAR, in the six "
            "poverty-cell rows; multiplicity_correction = labels 'multiplicity_none'; "
            "pattern_label = labels 'slope_pattern'; outcome_h3_verdict and "
            "slope_hypothesis_components write tau-hat for 'tau' and 'the threshold "
            "variable' for 'FIAR' (the verdict constant is shared by the poverty "
            "cells). Every number is unchanged."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=("variant_description", "tau_ci_method", "multiplicity_correction",
                 "pattern_label", "verdict", "primary_verdict"),
        change="modified",
        task="D2 (2026-10-01), labels onto the glossary",
        reason=(
            "TEXT ONLY, the same constants as the summary plus the choi_fiar, "
            "imposed_cer_tau and building_only variant descriptions and the "
            "imposed-tau tau_ci_method, now in glossary names. "
            "verdict_changed_vs_primary is unchanged: both sides of its comparison "
            "use the same constant."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h2_year_change.csv",
        columns=("multiplicity_correction",),
        change="modified",
        task="D2 (2026-10-01), labels onto the glossary",
        reason="TEXT ONLY: labels 'multiplicity_none' (full names at first mention)",
    ),
)

RETIRED = RETIRED + _retire(
    _D2_2026_10,
    on="2026-10-01",
    reason=("spent: verified LIVE by test_ledger_entries_are_live after the D2 "
            "re-capture (labels only, scripts/d2_label_diff.py exit 0 on every "
            "stage), then realised in the SQ2 baseline re-captured the same day"),
)

# ===============================================================
# THE FULL-CHAIN CONFIRMATION RUN
# ===============================================================
# The run re-wrote the 07b panel that 10_SQ2_indicators reads (index [7] in both
# input lists). 07b's parquet writer is byte-deterministic, so the bytes moved
# because 07b built a different frame.
_CHAIN_2026_10: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/sq2_indicators_manifest.json",
        columns=("/inputs[7]/sha256",
                 "/provenance/inputs[7]/sha256",
                 "/provenance/inputs[7]/size_bytes"),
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
            "SQ2 baseline re-captured by the author in c0f9b30"),
)

# ===============================================================
# CONTENT DIGESTS OF THE INPUT RECORDS
# ===============================================================
# Manifests record a content digest beside the byte digest of every untracked
# intermediate a stage reads (core_io.content_digest_eligible). The first run
# added the key to each eligible input record; 07b also rewrote the unit panel
# sorted by unit_id. modified_utc is volatile (regression_compare) and needs no
# licence.
_D42_CONTENT_DIGEST: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(
        artefact=path,
        columns=("/inputs[*]/content_sha256", "/provenance/inputs[*]/content_sha256"),
        change="added",
        task="D4.2, content digests of D4.1 (F-134/F-135) realised by a chain run",
        reason=("D4.1 records the content-v1 digest of every untracked intermediate "
                "a stage reads beside its byte digest; the first run after it adds "
                "the key to each eligible input record. Nothing else in the "
                "manifest is licensed."),
    )
    for path in (
        "output/tables/provenance/tract_units_manifest.json",
        "output/tables/sq2/primary/sq2_indicators_manifest.json",
        "output/tables/sq2/robustness/sq2_robustness_manifest.json",
    )
) + (
    LedgerEntry(
        artefact="output/tables/sq2/primary/sq2_indicators_manifest.json",
        columns=("/inputs[7]/sha256",
                 "/provenance/inputs[7]/sha256",
                 "/provenance/inputs[7]/size_bytes",),
        change="modified",
        task="D4.2f, the D4 night run's byte rewrites of unchanged content",
        reason=("07b rewrote unit_panel_2023_2024.parquet (+39 bytes) ORDER BY unit_id "
                "(D4.1); every table reading it byte-identical in the night run; "
                "content digest recorded from this run on"),
    ),
)
RETIRED = RETIRED + _retire(
    _D42_CONTENT_DIGEST,
    on="2026-10-08",
    reason=("spent: verified LIVE by test_ledger_entries_are_live against the "
            "pre-capture baseline (D4 night run, 9b6fcbb+), then realised in "
            "the SQ2 baseline re-captured by the author in f300218"),
)

# ===============================================================
# 10 AND 10b RECORD EVERY INPUT THEY READ
# ===============================================================
# 10_SQ2_threshold's stage_inputs declares 07b's two unit files and sq2_hls's
# mandatory points, and its manifest hashes the whole declaration; 10b takes
# 10's declaration. Every index of the input lists shifts, so the entries
# license the three input subtrees and nothing else.
_D48_DECLARED_READS: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(
        artefact=path,
        columns=("/inputs/*", "/provenance/inputs/*", "/declared_inputs/*"),
        change="restructured",
        task="D4.8, 10 / 10b declare and hash every input they read",
        reason=("stage_inputs gains 07b's unit files and the HLS mandatory points, "
                "and 10's manifest hashes the declaration (D4.6-2, D4.6-4); the "
                "input lists grow and reorder. No output, table or other key moves."),
    )
    for path in (
        "output/tables/sq2/primary/threshold_h3_manifest.json",
        "output/tables/sq2/robustness/sq2_robustness_manifest.json",
    )
)
RETIRED = RETIRED + _retire(
    _D48_DECLARED_READS,
    on="2026-10-09",
    reason=("spent: verified LIVE by test_ledger_entries_are_live against the "
            "pre-capture baseline (run_d48), then realised in the SQ2 "
            "baseline re-captured by the author in 8be98bc"),
)

# ---------------------------------------------------------------
# THE DII IS THE BUILDING DEDUCTIBLE
# ---------------------------------------------------------------
# The DII of H2 and H3 is the building deductible; the combined deductible
# becomes 10b's combined_deductible variant (DII only) and an H2 row with role
# "robustness". Every CER and CDI row stays byte-identical; the column licences
# are what the DII rows of each table move.
_SQ2DED_SUMMARY_COLUMNS: tuple[str, ...] = (
    "alpha_above", "alpha_below", "beta_above", "beta_above_p_one_sided",
    "beta_above_per_0p1pp_fiar", "beta_above_se", "beta_above_z", "beta_below",
    "beta_below_per_0p1pp_fiar", "delta_beta", "delta_beta_per_0p1pp_fiar", "delta_beta_se",
    "delta_beta_z", "estimated_level_discontinuity", "estimated_level_discontinuity_pp",
    "eta_diagnostic_nonpar2_bandwidth", "eta_hat_sq", "existence_p_raw",
    "fitted_above_at_tau", "fitted_above_at_tau_pp", "fitted_below_at_tau",
    "fitted_below_at_tau_pp", "fitted_pattern_descriptive", "level_jump_p_one_sided_jumpspec",
    "level_jump_pp", "level_jump_se_jumpspec", "level_jump_z_jumpspec",
    "level_shift_descriptive_note", "n_above", "n_below", "outcome_h3_verdict", "outcome_sd",
    "pattern_label", "realised_estimand", "slope_p_one_sided", "tau_ci_components",
    "tau_ci_covers_full_support", "tau_ci_disconnected", "tau_ci_high", "tau_ci_high_pct",
    "tau_ci_low", "tau_ci_low_pct", "tau_ci_n_accepted", "tau_ci_n_components",
    "tau_ci_readout", "tau_hat", "tau_hat_pct", "threshold_supported")
_SQ2DED_HLS_SET_COLUMNS: tuple[str, ...] = (
    "gamma_tilde", "hansen_set_high", "hansen_set_low", "hansen_set_n_components",
    "hls_n_components", "hls_set_high", "hls_set_low", "hls_set_width_pp",
    "hls_touches_floor_low", "sse_ratio_tilde_over_hat", "tau_hat", "xi_hat")
_SQ2DED_MANDATORY_POINTS_KEYS: tuple[str, ...] = (
    "/inputs[7]/sha256", "/provenance/inputs[7]/sha256", "/provenance/inputs[7]/size_bytes")
_SQ2DED_TASK = "SQ2-DED, the H2/H3 DII is the building deductible"
_SQ2DED_REASON = (
    "SQ2-DED: 10's DII column is the building deductible change (was the combined "
    "building + contents deductible since C1); the four DII rows move, every CER and "
    "CDI row is byte-identical")
_SQ2DED_2026_10: tuple[LedgerEntry, ...] = (
    LedgerEntry("output/tables/sq2/primary/threshold_h3_summary.csv",
                _SQ2DED_SUMMARY_COLUMNS, "modified", _SQ2DED_TASK, _SQ2DED_REASON),
    LedgerEntry("output/tables/sq2/primary/threshold_h3_hls_set.csv",
                _SQ2DED_HLS_SET_COLUMNS, "modified", _SQ2DED_TASK, _SQ2DED_REASON),
    LedgerEntry("output/tables/sq2/robustness/threshold_h3_robustness.csv", ("*",),
                "restructured", _SQ2DED_TASK,
                "SQ2-DED: WHOLE-FILE BECAUSE THE ROW SET CHANGED (21 -> 22): the new "
                "variant combined_deductible adds one DII row; every DII row moves "
                "(building_only's DII is the primary's, copied); every CER and CDI row "
                "is byte-identical"),
    LedgerEntry("output/tables/sq2/robustness/threshold_h2_year_change.csv", ("*",),
                "restructured", _SQ2DED_TASK,
                "SQ2-DED: WHOLE-FILE BECAUSE THE ROW SET CHANGED (4 -> 5): the DII row is "
                "the building deductible, a DII_combined row with role robustness is "
                "appended; the CER, CDI and CTU rows are byte-identical"),
    LedgerEntry("output/tables/sq2/primary/threshold_h3_manifest.json",
                _SQ2DED_MANDATORY_POINTS_KEYS, "modified", _SQ2DED_TASK,
                "SQ2-DED: 10 hashes sq2_hls's mandatory points (input 7), whose 44 DII "
                "rows moved"),
    LedgerEntry("output/tables/sq2/robustness/sq2_robustness_manifest.json",
                _SQ2DED_MANDATORY_POINTS_KEYS + ("/config/n_variants", "/warnings[0]",
                                                 "/warnings[1]"),
                "modified", _SQ2DED_TASK,
                "SQ2-DED: the mandatory points (input 7) as in 10's manifest; eight "
                "variants (combined_deductible added); the verdict-change warnings "
                "follow the new DII primary"),
)
RETIRED = RETIRED + _retire(
    _SQ2DED_2026_10,
    on="2026-10-17",
    reason=("spent: verified LIVE by test_ledger_entries_are_live against the "
            "pre-capture baseline (run_sq2ded, 0c1ab4a), then realised in the "
            "SQ2 baseline re-captured from the same artefacts at 0c1ab4a"),
)

# ===============================================================
# LIVE — four SQ2 tables the thesis does not cite
# ===============================================================
# 10 no longer writes threshold_h3_candidate_comparison.csv,
# threshold_h3_poverty_missing_profile.csv and threshold_h3_hbs.csv; 10b no
# longer writes threshold_h3_hls_set_b999.csv. The two C2 new_file entries
# named the first two, so they are retired. What remains to license is the two
# frozen manifests' list of written files. The level-jump note entries below
# are live too.
RETIRED = RETIRED + _retire(
    tuple(e for e in _C2_SPECIFICATION if e.change == "new_file"),
    on="2026-10-28",
    reason=("spent: CL-5.11 removed both artefacts (the common-sample candidate "
            "comparison and the poverty-missing profile) with their producer code"),
)
_CL511_2026_10: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_manifest.json",
        columns=("/outputs/*",),
        change="modified",
        task="CL-5.11 (2026-10-28), uncited SQ2 tables removed",
        reason=("10 stops writing threshold_h3_candidate_comparison.csv, "
                "threshold_h3_poverty_missing_profile.csv and threshold_h3_hbs.csv, "
                "so /outputs lists three files fewer; no number moves"),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/sq2_robustness_manifest.json",
        columns=("/outputs/*",),
        change="modified",
        task="CL-5.11 (2026-10-28), uncited SQ2 tables removed",
        reason=("10b stops writing threshold_h3_hls_set_b999.csv (the B = 999 "
                "sensitivity of one cell), so /outputs lists one file fewer"),
    ),
)
_CL513_2026_10: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(
        artefact=artefact,
        columns=("level_jump_note",),
        change="modified",
        task="CL-5.13 (2026-10-28), source check",
        reason=("the level-jump note says what Hidalgo, Lee & Seo (2019, Prop. 1, "
                "Remark 1 and p. 295) say; text only, no number moves"),
    )
    for artefact in ("output/tables/sq2/primary/threshold_h3_summary.csv",
                     "output/tables/sq2/robustness/threshold_h3_robustness.csv"))
# diff_csv reports a removed column as changed, so a "removed" entry is live.
_CL6_2026_10: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=("tau_hat_diff_vs_primary", "tau_hat_reldiff_vs_primary",
                 "primary_tau_in_variant_ci", "variant_tau_in_primary_ci"),
        change="removed",
        task="CL-6 (2026-10-29), code review",
        reason=("10b no longer writes the four tau-comparison columns, which no "
                "variant ever filled; no number moves"),
    ),
)
# CL-7, the full code review (2026-10-29): decision A2 (10b's battery on each
# outcome's primary specification), the hls_set_width rename, the cell matrix
# in 10's config, and wording. A re-freeze from the CL-7 run spends them.
_CL7_TASK = "CL-7 (2026-10-29), full code review"
_CL7_TEXT = ("text only: capitals, 'cross-year retention', '95 %' and similar wording; no number"
            " moves")
# artefact -> (columns, change kind, reason); _CL7_TEXT where the reason is None.
_CL7_CHANGES: dict[str, tuple[tuple[str, ...], str, str | None]] = {
    "output/tables/sq2/robustness/threshold_h2_year_change.csv": (
        ("caveat_realised_sample", "multiplicity_correction", "weighting"),
        "restructured",
        ("each row states its realised sample (caveat_realised_sample); weighting and "
         "multiplicity text without capitals")),
    "output/tables/sq2/robustness/sq2_robustness_manifest.json": (
        ("/warnings", "/warnings[0]"),
        "modified",
        ("A2: on the primary specification no variant changes the DII verdict, so the combined-"
         "deductible warning is gone")),
    "output/tables/sq2/primary/threshold_h3_summary.csv": (
        ("admissibility_rule", "analysis_unit", "fiar_definition", "fitted_pattern_descriptive",
         "level_discontinuity_inference", "level_shift_descriptive_note",
         "level_shift_inferential_status", "multiplicity_correction", "regression_weighting",
         "sample_definition", "tau_ci_readout"),
        "modified",
        ("text, and fiar_definition is n/a on the six poverty rows; the analysis unit names the"
         " 07b tract unit; no number moves")),
    "output/tables/sq2/robustness/threshold_h3_robustness.csv": (
        ("alpha_above", "alpha_below", "beta_above", "beta_above_p_one_sided", "beta_above_se",
         "beta_above_supported", "beta_above_z", "beta_below", "bootstrap_draws_valid",
         "control_set", "delta_beta", "delta_beta_se", "estimated_level_discontinuity",
         "eta_hat_sq", "existence_p_raw", "fitted_above_at_tau", "fitted_below_at_tau",
         "level_discontinuity_inference", "level_jump_p_one_sided_jumpspec",
         "level_jump_se_jumpspec", "level_jump_z_jumpspec", "multiplicity_correction",
         "n_controls", "pattern_label", "primary_verdict", "slope_increase_supported",
         "slope_p_one_sided", "tau_ci_covers_full_support", "tau_ci_disconnected",
         "tau_ci_failure_reason", "tau_ci_high", "tau_ci_high_pct", "tau_ci_low",
         "tau_ci_low_pct", "tau_ci_n_accepted", "tau_ci_n_components", "tau_ci_ok", "tau_hat",
         "tau_hat_pct", "threshold_supported", "variant_description", "verdict",
         "verdict_changed_vs_primary"),
        "modified",
        ("A2: the battery runs on each outcome's thesis-primary specification (CER bivariate, "
         "CDI and DII with their censoring controls), so every CDI and DII row is re-estimated;"
         " bootstrap_draws_valid is dropped; wording")),
    "output/tables/sq2/primary/threshold_h3_hls_set.csv": (
        ("hls_set_width", "hls_set_width_pp"),
        "restructured",
        ("hls_set_width_pp is renamed hls_set_width, because the value is a ratio, not "
         "percentage points")),
    "output/tables/sq2/primary/threshold_h3_manifest.json": (
        ("/config/admissibility_rule", "/config/controls", "/config/controls/CDI/bivariate",
         "/config/controls/CDI/censoring_controls[0]", "/config/controls/CER/bivariate",
         "/config/controls/CER/censoring_controls[0]", "/config/controls/DII/bivariate",
         "/config/controls/DII/censoring_controls[0]",
         "/config/controls/DII/censoring_controls[1]", "/config/primary_specification/CDI",
         "/config/primary_specification/CER", "/config/primary_specification/DII",
         "/config/q_col", "/config/specifications[0]", "/config/specifications[1]",
         "/config/threshold_candidates/FIAR", "/config/threshold_candidates/poverty",
         "/config/weighting"),
        "modified",
        ("the config records the whole cell matrix (candidates, specifications, controls, "
         "primary specification) instead of one q_col; the weighting names the 07b tract unit")),
    "data/processed/dyn_decomposition_tercile_national.csv": (
        ("hypothesis",),
        "modified",
        "the hypothesis column drops the stale SQ4 wording; no number moves"),
}
_CL7_2026_10: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(artefact, columns, change, _CL7_TASK, reason or _CL7_TEXT)
    for artefact, (columns, change, reason) in _CL7_CHANGES.items())
RETIRED = RETIRED + _retire(
    _CL511_2026_10 + _CL513_2026_10 + _CL6_2026_10 + _CL7_2026_10,
    on="2026-10-29",
    reason="spent: the baseline was re-frozen from the CL-7 run (author environment)",
)

# COLUMN-NAMES (2026-11-04, docs/decisions_sq1.md): Batch A renames the result
# columns whose names said something their values are not, and 07b adds its
# float sums on one DuckDB thread (DUCKDB-THREADS). No value moves.
_COLUMN_NAMES_TASK: str = "COLUMN-NAMES (Batch A, 2026-11-04)"
_COLUMN_NAMES: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h2_year_change.csv",
        columns=
            ("ci_high_pp", "ci_high_x100", "ci_low_pp", "ci_low_x100", "mean_change_pp",
             "mean_change_x100", "unit"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "mean_change_pp, ci_low_pp and ci_high_pp are renamed *_x100, because they are "
            "percent for CER, CDI and DII and percentage points only for CTU; the new column "
            "unit says which")),
    LedgerEntry(
        artefact="output/tables/sq2/primary/sq2_indicators_manifest.json",
        columns=
            ("/inputs[*]/content_sha256", "/inputs[*]/sha256",
             "/provenance/inputs[*]/content_sha256", "/provenance/inputs[*]/sha256",
             "/provenance/inputs[*]/size_bytes"),
        change="modified",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "input digests move: 07b's float sums changed once in the last bit when they "
            "moved to one DuckDB thread (DUCKDB-THREADS), and input tables carry the renamed "
            "columns")),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/sq2_robustness_manifest.json",
        columns=
            ("/inputs[*]/content_sha256", "/inputs[*]/sha256",
             "/provenance/inputs[*]/content_sha256", "/provenance/inputs[*]/sha256",
             "/provenance/inputs[*]/size_bytes"),
        change="modified",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "input digests move: 07b's float sums changed once in the last bit when they "
            "moved to one DuckDB thread (DUCKDB-THREADS), and input tables carry the renamed "
            "columns")),
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=
            ("beta_above_per_0p1pp_fiar", "beta_above_per_0p1pp_q", "beta_below_per_0p1pp_fiar",
             "beta_below_per_0p1pp_q", "delta_beta_p_one_sided", "delta_beta_per_0p1pp_fiar",
             "delta_beta_per_0p1pp_q", "delta_beta_supported", "fitted_above_at_tau_pct",
             "fitted_above_at_tau_pp", "fitted_below_at_tau_pct", "fitted_below_at_tau_pp",
             "hansen_lr_set_components", "hansen_lr_set_confidence_level",
             "hansen_lr_set_covers_full_support", "hansen_lr_set_disconnected",
             "hansen_lr_set_failure_reason", "hansen_lr_set_high", "hansen_lr_set_high_pct",
             "hansen_lr_set_is_set_not_interval", "hansen_lr_set_low", "hansen_lr_set_low_pct",
             "hansen_lr_set_method", "hansen_lr_set_n_accepted", "hansen_lr_set_n_candidates",
             "hansen_lr_set_n_components", "hansen_lr_set_ok", "hansen_lr_set_readout",
             "hansen_lr_set_touches_grid_bound", "hls_set_high_pct", "hls_set_low_pct",
             "iut_p_one_sided", "slope_increase_supported", "slope_p_one_sided",
             "tau_ci_components", "tau_ci_confidence_level", "tau_ci_covers_full_support",
             "tau_ci_disconnected", "tau_ci_failure_reason", "tau_ci_high", "tau_ci_high_pct",
             "tau_ci_is_set_not_interval", "tau_ci_low", "tau_ci_low_pct", "tau_ci_method",
             "tau_ci_n_accepted", "tau_ci_n_candidates", "tau_ci_n_components", "tau_ci_ok",
             "tau_ci_readout", "tau_ci_touches_grid_bound"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "tau_ci_* is renamed hansen_lr_set_* (Hansen's LR set is a comparison, the thesis "
            "set is the HLS set), slope_p_one_sided and slope_increase_supported delta_beta_* "
            "(they test H3c alone), *_per_0p1pp_fiar *_per_0p1pp_q and fitted_*_at_tau_pp "
            "*_pct; new hls_set_low_pct, hls_set_high_pct and iut_p_one_sided")),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/threshold_h3_robustness.csv",
        columns=
            ("delta_beta_p_one_sided", "delta_beta_supported", "hansen_lr_set_confidence_level",
             "hansen_lr_set_covers_full_support", "hansen_lr_set_disconnected",
             "hansen_lr_set_failure_reason", "hansen_lr_set_high", "hansen_lr_set_high_pct",
             "hansen_lr_set_low", "hansen_lr_set_low_pct", "hansen_lr_set_method",
             "hansen_lr_set_n_accepted", "hansen_lr_set_n_components", "hansen_lr_set_ok",
             "iut_p_one_sided", "slope_increase_supported", "slope_p_one_sided",
             "tau_ci_confidence_level", "tau_ci_covers_full_support", "tau_ci_disconnected",
             "tau_ci_failure_reason", "tau_ci_high", "tau_ci_high_pct", "tau_ci_low",
             "tau_ci_low_pct", "tau_ci_method", "tau_ci_n_accepted", "tau_ci_n_components",
             "tau_ci_ok"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "the renames of the summary; new iut_p_one_sided")),
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_manifest.json",
        columns=
            ("/inputs[*]/content_sha256", "/inputs[*]/sha256",
             "/provenance/inputs[*]/content_sha256", "/provenance/inputs[*]/sha256",
             "/provenance/inputs[*]/size_bytes"),
        change="modified",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "input digests move: 07b's float sums changed once in the last bit when they "
            "moved to one DuckDB thread (DUCKDB-THREADS), and input tables carry the renamed "
            "columns")),
)
RETIRED = RETIRED + _retire(
    _COLUMN_NAMES,
    on="2026-11-04",
    reason="spent: the baseline was re-frozen from the Batch A run (author environment)",
)

# Batch C (2026-11-04): the H8a/H8c steps of 10_SQ2_indicators are removed as
# dead code (BATCH-C in docs/decisions_sq1.md). The three files they wrote
# leave the baseline (tests/capture_sq2_baseline.py), and the stage's manifest
# lists three outputs fewer.
_DEAD_CODE: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/sq2_indicators_manifest.json",
        columns=("/outputs/*",),
        change="removed",
        task="BATCH-C (2026-11-04), dead code",
        reason=(
            "the stage no longer writes dyn_decomposition_tercile_national.csv, "
            "dyn_zone_contrast_national.csv and dyn_panel_unit_zone.parquet, so its "
            "outputs list is three entries shorter and the later entries shift; no "
            "other key changes")),
)
RETIRED = RETIRED + _retire(
    _DEAD_CODE,
    on="2026-11-04",
    reason="spent: the baseline was re-frozen from the Batch C run (author environment)",
)
LEDGER: tuple[LedgerEntry, ...] = ()


def ledger_for(artefact: str) -> list[LedgerEntry]:
    """Return every live ledger entry covering an artefact.

    Parameters
    ----------
    artefact : str
        Project-relative artefact path.

    Returns
    -------
    list of LedgerEntry
        The entries of `LEDGER` for `artefact`.
    """
    return helpers.ledger_for(LEDGER, artefact)


def licensed_columns(artefact: str) -> set[str]:
    """Return the union of columns the live ledger licenses for an artefact.

    Parameters
    ----------
    artefact : str
        Project-relative artefact path.

    Returns
    -------
    set of str
        Licensed columns or key paths; contains "*" for a whole-file licence.
    """
    return helpers.licensed_columns(LEDGER, artefact)


# =============================================================
# BASELINE ACCESS
# =============================================================

def read_baseline() -> dict[str, dict]:
    """Read the frozen record of every artefact from MANIFEST.json.

    Returns
    -------
    dict
        Project-relative path to its frozen record.
    """
    with open(MANIFEST_PATH, encoding="utf-8") as fh:
        return json.load(fh)["artefacts"]


BASELINE: dict[str, dict] = read_baseline() if BASELINE_PRESENT else {}

# Parametrisation comes from the capture script's static list, not from the
# baseline, so the pending state still names every artefact it is waiting for.
ALL_ARTEFACTS: tuple[str, ...] = tuple(path for path, _ in ARTEFACTS)


def _pair(artefact: str) -> tuple[str, str]:
    """Return the frozen and the current path of a byte-copied artefact."""
    return (os.path.join(ARTEFACT_DIR, artefact),
            os.path.join(REPO_ROOT, artefact))


# =============================================================
# COMPARISON PRIMITIVES
# =============================================================


def diff_artefact(artefact: str) -> set[str]:
    """Return every changed CSV column or JSON key path of an artefact.

    Parameters
    ----------
    artefact : str
        Project-relative path of a byte-copied artefact.

    Returns
    -------
    set of str
        Changed columns (CSV) or key paths (JSON).

    Raises
    ------
    AssertionError
        If the artefact is neither CSV nor JSON.
    """
    old_path, new_path = _pair(artefact)
    if artefact.endswith(".json"):
        return diff_json(old_path, new_path)
    if artefact.endswith(".csv"):
        return diff_csv(old_path, new_path, comment="#")
    raise AssertionError(
        f"{artefact} is frozen by byte copy but is neither .csv nor .json; "
        "add a comparison primitive for its format rather than skipping it.")


# =============================================================
# TESTS
# =============================================================

@pytest.mark.parametrize("artefact", ALL_ARTEFACTS)
def test_artefact_present(artefact: str) -> None:
    """Check that every frozen artefact still exists.

    Deleting an artefact must not satisfy its regression baseline. In a
    checkout without data/processed/ the intermediates skip.
    """
    processed = os.path.join(REPO_ROOT, "data", "processed")
    if artefact.startswith("data/processed/") and not (
            os.path.isdir(processed) and os.listdir(processed)):
        pytest.skip("data/processed/ is empty: it is not tracked; run the chain")
    current = os.path.join(REPO_ROOT, artefact)
    assert os.path.exists(current), (
        f"{artefact} is in the baseline but absent from the working tree. "
        "Run the SQ2 chain, or declare its removal in the ledger.")


@pytest.mark.parametrize("artefact", COPY_ARTEFACTS)
def test_only_declared_changes(artefact: str) -> None:
    """Check that a byte-copied artefact changed only where licensed."""
    current = os.path.join(REPO_ROOT, artefact)
    if not os.path.exists(current):
        pytest.skip("covered by test_artefact_present")

    licensed = licensed_columns(artefact)
    if "*" in licensed:
        # With the whole file licensed the column diff cannot change the
        # outcome, and for a moved artefact it cannot be computed, because the
        # frozen copy sits under the old path.
        pytest.skip("declared in the ledger as a whole-file change")
    changed = diff_artefact(artefact)
    undeclared = {c for c in changed if not is_licensed(c, licensed)}

    assert not undeclared, (
        f"\n{artefact} changed in {len(undeclared)} undeclared column(s)/key(s):\n"
        + "\n".join(f"    {c}" for c in sorted(undeclared))
        + "\n\nEither the change is unintended, or it belongs in LEDGER in "
          "tests/test_sq2_regression.py with the task and the reason.")


@pytest.mark.parametrize("artefact", HASH_SHAPE_ARTEFACTS)
def test_hash_and_shape_unchanged(artefact: str) -> None:
    """Check an artefact frozen as SHA-256 plus shape.

    The digest decides; the shape is reported beside it, so a failure says
    whether rows, columns or values within an unchanged shape moved.
    """
    current = os.path.join(REPO_ROOT, artefact)
    if not os.path.exists(current):
        pytest.skip("covered by test_artefact_present")
    if "*" in licensed_columns(artefact):
        pytest.skip("declared in the ledger as a whole-file change")

    frozen = BASELINE[artefact]
    rows, columns = parquet_shape(current)
    digest = sha256_file(current)

    if digest == frozen["sha256"]:
        return

    detail = [f"    sha256 {frozen['sha256'][:16]}… -> {digest[:16]}…"]
    if rows != frozen["n_rows"]:
        detail.append(f"    rows   {frozen['n_rows']} -> {rows}")
    gained = [c for c in columns if c not in frozen["columns"]]
    lost = [c for c in frozen["columns"] if c not in columns]
    if gained:
        detail.append(f"    columns gained: {gained}")
    if lost:
        detail.append(f"    columns lost:   {lost}")
    if rows == frozen["n_rows"] and not gained and not lost:
        detail.append("    shape is unchanged, so VALUES moved inside it")

    raise AssertionError(
        f"\n{artefact} differs from the frozen baseline:\n"
        + "\n".join(detail)
        + "\n\nThis artefact is frozen as SHA-256 + shape, so the change cannot "
          "be attributed to a column. Declare it in LEDGER with the whole-file "
          "licence (\"*\",) and a reason, or find out why it moved.")


def test_ledger_entries_are_live() -> None:
    """Check that every live ledger entry describes a change that happened.

    A stale entry would license a column that no longer moves and excuse a
    later, unrelated change to it.
    """
    dead: list[str] = []
    for entry in LEDGER:
        current = os.path.join(REPO_ROOT, entry.artefact)
        if entry.artefact not in BASELINE:
            # A new_file has no baseline entry yet; a moved one has it under
            # the old path. Neither is a stale declaration.
            if entry.change not in ("new_file", "moved"):
                dead.append(f"{entry.artefact}: not in the baseline and not "
                            f"declared 'new_file' or 'moved'")
            continue
        if not os.path.exists(current):
            continue
        if STRATEGY[entry.artefact] == HASH_SHAPE:
            if sha256_file(current) == BASELINE[entry.artefact]["sha256"]:
                dead.append(f"{entry.artefact}: declared changed, but is byte-identical")
            continue
        changed = diff_artefact(entry.artefact)
        if "*" in entry.columns:
            if not changed:
                dead.append(f"{entry.artefact}: declared changed, but is identical")
            continue
        never = [c for c in entry.columns
                 if not any(is_licensed(ch, {c}) for ch in changed)]
        if never:
            dead.append(f"{entry.artefact}: declared column(s) {never} did not change")
    assert not dead, (
        "Stale ledger entries — declared changes that did not happen:\n"
        + "\n".join(f"    {d}" for d in dead))


def test_ledger_is_well_formed() -> None:
    """Check that every entry has a task, a reason and a covered artefact.

    A ledger without reasons is a list of exemptions.
    """
    for entry in LEDGER:
        assert entry.task, f"{entry.artefact}: ledger entry has no task"
        assert len(entry.reason) > 20, (
            f"{entry.artefact}: ledger reason is too short to be a reason: {entry.reason!r}")
        assert entry.columns, f"{entry.artefact}: ledger entry licenses no columns"
        assert entry.change in {"added", "modified", "removed", "restructured",
                                "new_file", "moved"}, (
            f"{entry.artefact}: unknown change kind {entry.change!r}")
        assert entry.artefact in STRATEGY or entry.change == "new_file", (
            f"{entry.artefact}: not part of the SQ2 baseline artefact set. Add it to "
            "ARTEFACTS in tests/capture_sq2_baseline.py, or correct the path.")
        # A hash_shape artefact is compared by digest, so a column-level licence
        # would name columns this suite never inspects and license nothing.
        if STRATEGY.get(entry.artefact) == HASH_SHAPE:
            assert entry.columns == ("*",), (
                f"{entry.artefact} is frozen as SHA-256 + shape, which cannot be "
                f"compared column by column, so it can only be declared with the "
                f"whole-file licence (\"*\",) — not {entry.columns!r}.")


def test_baseline_covers_every_listed_artefact() -> None:
    """Check that the frozen manifest covers exactly the listed artefacts.

    A baseline captured against an older artefact list would leave the
    difference unchecked; the capture script's `verify_present` guards the
    other side.
    """
    frozen = set(BASELINE)
    listed = set(ALL_ARTEFACTS)
    assert frozen == listed, (
        "The frozen baseline and the artefact list disagree:\n"
        f"    frozen but not listed: {sorted(frozen - listed)}\n"
        f"    listed but not frozen: {sorted(listed - frozen)}\n"
        "Re-capture the baseline, or reconcile ARTEFACTS in "
        "tests/capture_sq2_baseline.py.")


# =============================================================
# THE COMPARISON ITSELF - what diff_json can and cannot see
# =============================================================

# One class for both regression modules, run on this module's JSON artefacts.
TestEmptyContainersAreLeaves = helpers.empty_container_footprint_class(
    [a for a in COPY_ARTEFACTS if a.endswith(".json")])
