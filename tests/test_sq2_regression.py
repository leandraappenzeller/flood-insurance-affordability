"""test_sq2_regression.py - the SQ2 change ledger

COVERS    capture_sq2_baseline, regression_compare
PINS      frozen baseline tests/baseline/sq2_current
FIXTURES  -
DATA      needs the SQ2 artefacts on disk (duplicates skip); 9 of 41 ids skip
          without it
REGISTER  C2; C4-R; CL-1; D-A; D-B; D-C; D-D; D-E; D-F; D-RULE; D10; D2; D3;
          D4; D5; D6; D7; D8; D9; X-019; X-020

PURPOSE
-------
Prove, artefact by artefact, that a change to the SQ2 script family moved
EXACTLY what it was supposed to move and nothing else.

The mechanism is the one `tests/test_sq1_regression.py` established, applied to
the SQ2 artefact set: a declared CHANGE LEDGER. Every artefact and column that a
commit is ALLOWED to change is listed in `LEDGER` below, with the task that
changes it and the reason. The test then asserts two things:

  1. every artefact NOT on the ledger is identical to the frozen baseline —
     numerically identical to within `RTOL` for CSV numeric columns, exactly
     equal for CSV string columns, identical modulo the volatile keys for a run
     manifest, and identical by SHA-256 and shape for a `hash_shape` artefact;

  2. every artefact ON the ledger changed ONLY in the declared columns — a
     ledger entry is a licence to change the named columns, never a blanket
     exemption for the whole file.

An undeclared change fails the test. A declared change that did not happen also
fails it (`test_ledger_entries_are_live`), so the ledger cannot accumulate stale
entries that quietly excuse future drift.

THE TWO STRATEGIES, AND WHAT EACH CAN DECLARE
---------------------------------------------
`tests/capture_sq2_baseline.py` freezes nine artefacts by byte copy and three
large parquet files as SHA-256 + (rows, columns). That asymmetry has a
consequence this file enforces rather than hides:

  * a `copy` artefact is compared column by column, so a ledger entry may name
    individual columns;
  * a `hash_shape` artefact is compared as a digest, so a difference cannot be
    attributed to a column. A ledger entry covering one must therefore use the
    whole-file licence `("*",)`, and `test_ledger_is_well_formed` rejects any
    column-level entry for such an artefact instead of letting it silently
    licence nothing.

RETIREMENT
----------
A ledger entry describes a TRANSITION from one frozen baseline to the next. Once
the chain has been run and the baseline re-frozen from that run, the transition
has happened: the declared columns no longer differ from the baseline, and the
entry is spent. It is then RETIRED — moved into `RETIRED` below, stamped with
the date and the reason — rather than deleted, so the record of what changed and
why survives in this file. `LEDGER` holds only entries that are still live;
retired entries license nothing and are not checked for liveness.

THE BASELINE, AND WHY THIS SUITE MAY SKIP
-----------------------------------------
`tests/baseline/sq2_current/`, written by `tests/capture_sq2_baseline.py` in the
AUTHOR's environment. Until she has captured it, the directory does not exist —
and this module then SKIPS every test with the reason recorded in
`PENDING_REASON`. It never passes and never fails in that state. A suite that
passed on a missing baseline would report "no regressions" while checking
nothing, which is worse than reporting nothing at all.

WHAT THIS FILE MAY NEVER DO
---------------------------
  * run an analysis script (it compares artefacts already on disk);
  * re-capture or modify the baseline;
  * skip an artefact silently — a missing current artefact is a failure, and a
    missing BASELINE skips the whole module loudly and by name.

RUN
---
  python -m pytest tests/test_sq2_regression.py -v

If the SQ2 chain has not been run since the last edit, the comparison is against
stale artefacts. Run the chain first:
  python src/10_SQ2_indicators.py
  python src/10_SQ2_threshold.py  --mode final
  python src/10b_SQ2_robustness.py
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, replace

import pytest

import helpers

# The artefact list, the strategies and the two file primitives come from the
# capture script rather than being restated here. One source: a list that
# disagreed with the script that wrote the baseline would be a ledger with a
# blind spot, and nothing would report it.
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

# The exact reason every test carries while the author's capture is outstanding.
#
# The capture HAS happened — the baseline is present and this module has been
# comparing against it since the author froze it, so the skip below is dormant.
# The mechanism stays because it is not a one-off: a baseline is re-frozen after
# every accepted numeric change, and between a `--freeze` that is planned and one
# that is done, this is what stops the suite reporting "no regressions" while
# checking nothing. Noted on 2026-08-02 so that a reader who finds "Phase 2
# pending" does not take it for the current state of the repository.
PENDING_REASON = "sq2 baseline not yet captured by the author (Phase 2 pending)"

BASELINE_PRESENT = os.path.exists(MANIFEST_PATH)

# Module-level: with no baseline there is nothing to compare against, so every
# test below skips rather than passing vacuously.
pytestmark = pytest.mark.skipif(not BASELINE_PRESENT, reason=PENDING_REASON)


# =============================================================
# THE CHANGE LEDGER
# =============================================================

@dataclass(frozen=True)
class LedgerEntry:
    """One declared, intentional change.

    artefact  project-relative path, exactly as it appears in MANIFEST.json.
    columns   the columns this change is allowed to touch. ("*",) licenses the
              whole file and must carry a reason saying why a column-level
              declaration was not possible — a changed row COUNT, for example,
              or a `hash_shape` artefact, which is not compared column-wise at
              all.
    change    added | modified | removed | restructured | new_file | moved

              "moved" is a PATH change with identical bytes: the artefact left
              one location for another and nothing about its contents differs.
              It needs its own kind because both mechanisms below key on the
              path — a moved artefact is a NEW key in the baseline and its old
              key disappears — so without it a path move reads as either a
              stale entry or an undeclared deletion.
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


def _retire(entries: tuple[LedgerEntry, ...], on: str,
            reason: str) -> tuple[LedgerEntry, ...]:
    """Stamp a retirement date and reason onto spent entries."""
    return tuple(replace(e, retired_on=on, retired_reason=reason) for e in entries)


# ===============================================================
# RETIREMENT — spent entries, kept for the record
# ===============================================================
# TWO groups, concatenated. Each is stamped by its OWN _retire() call, because
# _retire applies one date and one reason to everything handed to it and the two
# groups were spent by two different final cycles. Nothing here licenses anything.
#
# Group 1 — all four Phase-3/3b entries: realised by the author's factory final
# (commits 83b91b1 + d2303a9), frozen into the baseline re-captured on
# 2026-07-31 at d2303a9. They license nothing anymore.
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
    # Group 2 — the three W4/W5 entries added by task 3 of the brief of
    # 2026-07-31 rev. b (commit ed80cbe). Realised by the author's W4/W5 final
    # cycle (factory re-run at f77e264, 12 final at 2c306cd) and absorbed into
    # the baseline re-frozen the same day. Their text is reproduced exactly as
    # committed: a retired entry is the project's record of what changed and
    # why, so retirement moves it, never rewords it.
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
# ACTIVE
# ---------------------------------------------------------------
# Each commit appends its own entries. An entry is a licence to change the named
# columns of the named artefact — never a blanket exemption for the file.
#
# The three entries below are the D-RULE path move (cleanup brief, Tranche B).
# They are unusual: the CONTENTS did not change at all. The move was performed by
# shutil.move with SHA-256 taken before and after, and the digests are identical,
# so nothing about the numbers was licensed here. What the ledger had to absorb
# was that the baseline MANIFEST keys were old paths while the artefact list
# named new ones — which `test_baseline_covers_every_listed_artefact` reported
# as a mismatch until the author re-froze. That was expected and stated in the
# brief; it was a re-freeze, not a regression.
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

# Retired 2026-08-02: the re-freeze has happened — the baseline manifest now
# carries the new paths and the artefacts are byte-identical, so all three
# entries are spent.
RETIRED = RETIRED + _retire(
    _DRULE_MOVES,
    on="2026-08-02",
    reason=("spent: path move realised in the cleanup Tranche B commit and "
            "superseded when the author re-froze the SQ2 baseline against "
            "the new paths on 2026-08-02 (author environment, python 3.12.13)"),
)

# ---------------------------------------------------------------
# UPSTREAM ONLY — the Stage-07 geography repair (2026-08-09)
# ---------------------------------------------------------------
# 09 writes the two fiar_tract_B19013 parquets and SQ2 reads them. They moved
# because STAGE 07 changed, not because anything in the SQ2 family did:
# Connecticut is now harmonised through core_geo, and a retired 2010 tract is
# reconstructed only where the official relationship makes its 2020 successors a
# COMPLETE exact partition — merge/many_to_many cases require an allocation rule
# and are refused, an incomplete successor set is refused, and the withdrawn
# area-weighted successor-median fallback is gone. The sample is therefore
# 25,505 tracts in 2023 and 25,486 in 2024, and each row carries two new
# provenance columns (vintage_topology, income_rescue_method).
#
# THIS DECLARES THE UPSTREAM INPUT AND NOTHING ELSE. No SQ2 result is licensed
# by it and no SQ2 baseline is re-frozen here: 10_SQ2_indicators.py and
# 10_SQ2_threshold.py have NOT been re-run against the repaired tract files, so
# every SQ2 artefact must still come back byte-identical to its frozen baseline
# and this suite is meant to fail if one does not. When SQ2 is recomputed, its
# own results are declared then — not now, and not by this entry.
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
# LIVE — the Stage-07 repair's DOWNSTREAM consequences in 10_SQ2_indicators
# ---------------------------------------------------------------
# These seven artefacts already differ from the baseline, so unlike the D3-D9
# blocks below they satisfy test_ledger_entries_are_live TODAY and belong in
# LEDGER rather than in PENDING.
#
# THE CAUSAL CHAIN, MEASURED RATHER THAN ASSERTED. The repair changed
# fiar_tract_B19013_2023.parquet (already licensed above). 10_SQ2_indicators
# reads that file through core_stats.national_income_tercile_cuts to place every
# tract in an income tercile, and `income_group == "unknown"` means exactly
# "absent from that panel" -- verified on the live panel: 314 unknown tracts, of
# which 314 are absent from fiar_tract and 0 are present. So a tract that the
# repair added to the FIAR panel stops being "unknown" and joins a tercile.
#
# THE DECISIVE EVIDENCE THAT NOTHING ELSE MOVED. In
# dyn_decomposition_tercile_national.csv the tercile counts move by
# +26 / +86 / +165 with unknown at -277 -- and 26 + 86 + 165 - 277 = 0. The
# CER sample is 24,528 tracts before and after. The "ALL" row, which is computed
# over that whole sample and is INDEPENDENT of the income grouping, is identical
# to 1e-12 in every one of its nine numeric fields (n_tracts,
# total_coverage_change, extensive_component, intensive_component,
# extensive_share, intensive_share, baseline_coverage, ext_rate, cushion_rate).
#
# That is what rules out the nine commits between the baseline's indicator run
# (bf1d471, 2026-07-31) and the current one (097c736, 2026-08-09) -- the sq2_core
# extractions, the dead-name deletions, the mode rename. An indicator formula, a
# roll-up, a sample rule or a deductible map that had moved would have moved the
# ALL row too. None did. The ONLY thing that changed is which income group each
# of an unchanged set of tracts belongs to.
#
# The tercile cut points moved accordingly, from (75330, 106300) to
# (75313.0, 106391.81), which is the same repair reaching the same function.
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
# D-A — no multiplicity correction anywhere in SQ2 (commit 1a, 2026-08-20)
# ---------------------------------------------------------------
# docs/decisions_sq2.md, entry D-A. CER, CDI and DII are three separate
# questions about three separate margins; each is now concluded on its OWN RAW p
# at H3_ALPHA. The Holm columns are removed rather than blanked, because a column
# named for a correction that is not applied invites a reader to go looking for
# the adjusted number.
#
# WHY EVERY ENTRY IS COLUMN-LEVEL AND NOT ("*",). This change is precisely
# locatable: no estimate moves. tau_hat, both regime lines, every standard error
# and every raw p are BIT-IDENTICAL to the frozen baseline in all three tables
# (verified before the ledger was written), and commit 1a leaves the threshold
# grid untouched — the grid change is commit 1b and will carry its own entries.
# A whole-file licence here would hide that, and would also hide the one thing
# worth seeing: `slope_increase_supported` is NOT in any list below, because no
# outcome's slope flag flipped. Only the EXISTENCE flag moved, and only for CER.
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

LEDGER: tuple[LedgerEntry, ...] = (
    _STAGE07_GEOGRAPHY_UPSTREAM + _STAGE07_GEOGRAPHY_DOWNSTREAM)


# ---------------------------------------------------------------
# PENDING — declared here, moved into LEDGER by the AUTHOR's final run
# ---------------------------------------------------------------
# D2 (2026-08-07): the primary model became BIVARIATE and fully switching, and
# the completeness filter stopped naming the controls. See docs/decisions_sq2.md
# entry D2 and preregistration Entry 6 (ratified 2026-08-07).
#
# WHY THESE SIT IN PENDING AND NOT IN LEDGER. The code change is done; the
# artefacts on disk are not, because only the author may produce them. Until she
# re-runs the chain, every artefact below still MATCHES the frozen baseline, and
# a LEDGER entry declaring a change that has not happened fails
# test_ledger_entries_are_live -- correctly, since that test exists to stop the
# ledger accumulating declarations nobody realised. So they wait here.
#
# THE ORDER MATTERS, and it is not the obvious one:
#   1. author runs   src/10_SQ2_threshold.py --mode final,  then
#                    src/10b_SQ2_robustness.py
#   2. MOVE these entries into LEDGER
#   3. python -m pytest tests/test_sq2_regression.py   <- the actual check: it
#      proves the run moved exactly these artefacts and nothing else. This step
#      is the whole point and CANNOT be done after a re-freeze, because a
#      re-freeze overwrites the evidence it compares against.
#   4. python tests/capture_sq2_baseline.py            <- only now
#   5. retire the entries with _retire(), dated, naming the freeze.
#
# EVERY ENTRY IS A WHOLE-FILE LICENCE, and each says why below. That is a real
# loss of precision and is not hidden: this change moves the model, the sample
# and two artefact schemas at once, so there is no subset of columns that could
# honestly be named.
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

# NOT declared, and deliberately: 10_SQ2_indicators.py was not touched, so
# sq2_indicators_manifest.json, the four dyn_*_national.csv files and the two
# dyn_panel_tract parquets must come back byte-identical. So must the two
# fiar_tract_B19013 parquets, which 09 writes. If any of them moves, that is an
# undeclared change and this suite is meant to fail on it.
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
# PENDING — D3, the one-sided confirmatory slope test (2026-08-07)
# ---------------------------------------------------------------
# The confirmatory slope null became the INEQUALITY H0: delta_beta <= 0 (H1:
# delta_beta > 0), replacing the two-sided H0: delta_beta = 0. See
# docs/decisions_sq2.md entry D3.
#
# SAME PLACE, SAME REASON AS D2 BEFORE IT: the code change is done, the artefacts
# are not, because only the author may produce them. Until she re-runs, both files
# below still MATCH the frozen baseline and a LEDGER entry would fail
# test_ledger_entries_are_live. The procedure is the one D2 used, unchanged:
#   1. author runs  src/10_SQ2_threshold.py --mode final,  then
#                   src/10b_SQ2_robustness.py
#   2. MOVE this block into LEDGER  (LEDGER = _D3_ONE_SIDED_SLOPE)
#   3. python -m pytest tests/test_sq2_regression.py   <- the actual check
#   4. python tests/capture_sq2_baseline.py            <- only now
#   5. retire with _retire(), dated, naming the freeze.
#
# THESE ARE COLUMN-LEVEL LICENCES, NOT WHOLE-FILE ONES, and that is the point.
# D2 moved the model and the sample, so nothing narrower than ("*",) was honest.
# D3 moves neither: the estimator, the grid, the sample, the seeds and the draw
# generation are untouched, and a different TAIL of the same bootstrap
# distribution is read. So tau_hat, both cluster CI bounds, both regime slopes,
# beta_difference and its CI, every existence column and every level-jump column
# must come back IDENTICAL, and naming only the slope columns is what asserts it.
# Measured in smoke mode before this was written: tau_hat is bit-identical to the
# baseline for all three outcomes.
#
# EXPECTED NOT TO MOVE, and therefore deliberately NOT declared:
#   shape_label, slope_evidence, outcome_h3_verdict (summary) and shape_label,
#   verdict (robustness). In the frozen baseline no outcome of the summary has a
#   supported slope change and every shape_label reads "No statistically clear
#   slope change"; the one-sided p-values are near the corresponding two-sided
#   half and stay far above H3_ALPHA, so no verdict should flip. If one does, this
#   entry is INCOMPLETE rather than wrong -- extend it with the column and the
#   reason instead of widening it to ("*",).
_D3_ONE_SIDED_SLOPE: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        columns=(
            # GONE — the two-sided confirmatory test and everything that served it
            "slope_change_p_raw_two_sided", "slope_change_p_holm_two_sided",
            "slope_change_p_centered_two_sided", "slope_change_p_centered_holm_two_sided",
            "slope_change_methods_agree", "slope_change_supported",
            "slope_change_p_conditional_two_sided", "slope_change_p_conditional_one_sided",
            # GONE — the Stage-4A quantity under its old name and its old interval
            "beta_difference", "beta_difference_ci_low", "beta_difference_ci_high",
            "beta_difference_per_0p1pp_fiar",
            # NEW — the one-sided test, and the quantity renamed to match its null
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

# NOT declared, and deliberately: threshold_h3_hbs.csv depends on CER's tau_hat,
# which does not move, so it must come back byte-identical. So must
# threshold_h2_year_change.csv and diagnostics/sq2_collinearity_by_regime.csv --
# H2 is two-sided and untouched by D3, and the collinearity diagnostic reads no
# slope p-value at all. So must sq2_robustness_manifest.json: 10b writes the same
# outputs from the same inputs. If any of them moves, that is an undeclared change
# and this suite is meant to fail on it.
# ---------------------------------------------------------------
# PENDING — D9, the H3 semantic safeguard (2026-08-10)
# ---------------------------------------------------------------
# The fitted level shift J = Yhat(tau+) - Yhat(tau-) is DESCRIPTIVE, because no
# formal continuity/jump test is conducted for it. It therefore contributes
# nothing to the H3 verdict, and three columns were added to the summary so that
# an artefact says so rather than relying on a reader knowing it. See
# docs/decisions_sq2.md entry D9.
#
# SAME PLACE AND SAME REASON AS D2 AND D3 BEFORE IT: the code change is done, the
# artefact is not, because only the author may produce it. Until she re-runs,
# threshold_h3_summary.csv still MATCHES the frozen baseline and a LEDGER entry
# would fail test_ledger_entries_are_live. Procedure unchanged:
#   1. author runs  src/10_SQ2_threshold.py --mode final,  then
#                   src/10b_SQ2_robustness.py
#   2. MOVE this block into LEDGER  (with the D3 block; see step 2 note below)
#   3. python -m pytest tests/test_sq2_regression.py   <- the actual check
#   4. python tests/capture_sq2_baseline.py            <- only now
#   5. retire with _retire(), dated, naming the freeze.
#
# THIS IS A SEMANTIC / PROVENANCE CHANGE, NOT A RESULT CHANGE. Not one estimate
# moves because of it: no estimator, test, p-value, threshold estimate,
# confidence set, bootstrap or decision rule was touched by D9. The three columns
# are prose ABOUT quantities that were already in the file.
#
# THREE COLUMNS, NOT TWO. The author's instruction named
# fitted_pattern_descriptive and level_shift_inferential_status. The live code
# writes a third beside them, level_shift_descriptive_note, which carries the
# per-outcome sentence with the level shift's MAGNITUDE in percentage points.
# It is declared here because the ledger must describe what the code does, not
# what the instruction anticipated; leaving it undeclared would make the final
# run fail on an undeclared column.
#
# NO RENAME IS DECLARED, and that is deliberate. An intermediate working-tree
# column named h3_threshold_pattern existed between the D8 and D9 edits of
# 2026-08-10 and was renamed to fitted_pattern_descriptive before anything was
# run. It never reached this baseline, any committed artefact or any thesis
# output (verified: `git log -S h3_threshold_pattern -- tests/baseline/
# output/tables/sq2/` is empty, and the frozen summary does not contain the
# string). Declaring a removal of a column the baseline never held would be a
# declaration of a change that did not happen, which is exactly what
# test_ledger_entries_are_live exists to catch. So this is an ADDITION of three
# columns and nothing else.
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

# NOT declared, and deliberately: threshold_h3_robustness.csv gains NONE of these
# three columns -- 10b builds its own frame and does not call build_h3_summary,
# verified by AST over its dict literals. Nor do threshold_h3_hbs.csv,
# threshold_h2_year_change.csv or sq2_robustness_manifest.json, which D9 does not
# touch at all. If any of them moves, that is an undeclared change and this suite
# is meant to fail on it.

# ---------------------------------------------------------------
# PENDING — D4, D5, D6 and D7/D8 (2026-08-07 .. 2026-08-10)
# ---------------------------------------------------------------
# ALL FOUR ARE CODE-COMPLETE AND ARTEFACT-PENDING, exactly like D3 and D9. The
# threshold artefacts on disk are byte-identical to this baseline in every one of
# the six files the SQ2 baseline freezes for them, so a LEDGER entry for any of
# them would fail test_ledger_entries_are_live today. Measured, not assumed: of
# the fifteen frozen artefacts only nine differ, and not one of the nine is a
# threshold artefact.
#
# The column lists below are therefore PREDICTIONS of the schema the author's
# final run will produce. They were derived from the live source rather than
# guessed: an AST walk of build_h3_summary()'s dict literals gives the exact
# column set the current code emits (75 columns), compared against this
# baseline's 76. build_h3_summary uses no ** spread and no loop pass-through, so
# that column set is complete.
#
# 87 columns differ in total (44 removed, 43 added), and EVERY ONE is attributed:
# D3=20, D4=7, D6=30, D7/D8=27, D9=3. UNEXPLAINED = 0. Verified against the
# frozen baseline and the live build_h3_summary() schema on 2026-08-10.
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

# D5 - `imposed_cer_tau` genuinely imposes the threshold (2026-08-07).
# NO ENTRY IS MANUFACTURED FOR IT HERE. D5 changes only the imposed-tau ROWS of
# threshold_h3_robustness.csv, and that file is currently byte-identical to the
# baseline, so there is nothing live to declare. When the author re-runs, D5's
# movement lands in columns this ledger already declares for D3 and D4 on that
# same file; the ledger has no row-level scope, so a separate D5 entry naming the
# same columns would license nothing extra and would read as a second, competing
# declaration of the same cells. Recorded here so the absence is a decision
# rather than an oversight.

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
                 # Stage 3 now reports BOTH regime intercepts beside both slopes,
                 # which is the same "show the two fitted lines" change as the
                 # fitted_*_at_tau columns below. Moved here from D3 on 2026-08-10:
                 # they are not part of the slope HYPOTHESIS, they are part of the
                 # fitted-model REPORTING.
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

# RESOLVED 2026-08-10 — n_before_completeness_filter and n_full_exit_retained.
# Both were in this baseline, both are computed by estimate_outcome_h3, and both
# stopped being EMITTED as summary columns in bbf7c5a "WIP: SQ2 refactor through
# Stage 2 diagnostics" (2026-08-07) with no decision approving it. Rather than
# ledger a schema regression nobody approved, the two lines were RESTORED to
# build_h3_summary. The file is back on the baseline schema for those two
# columns, so they need no licence here and none is given: after the final run
# they must come back with values, not vanish. If either disappears again this
# suite is meant to fail on it.

PENDING_UNTIL_AUTHOR_FINAL_RUN: tuple[LedgerEntry, ...] = (
    _D3_ONE_SIDED_SLOPE + _D4_EQUAL_TRACT + _D6_HANSEN_LR_SET
    + _D7_D8_METHOD_LOCK + _D9_SEMANTIC_SAFEGUARD)

# STEP 2 OF THE PROCEDURE, EXECUTED 2026-08-10. The author's final runs are done
# -- 10_SQ2_threshold.py --mode final at commit 6478707 and 10b_SQ2_robustness.py
# at d9634bd, both against a clean tree -- so the pending declarations are now
# LIVE and test_ledger_entries_are_live checks them for real. It sits HERE and
# not at the LEDGER assignment further up because the pending blocks are not
# defined yet at that point.

# ===============================================================
# POST-FINAL-RUN RECONCILIATION (2026-08-10)
# ===============================================================
# The pending blocks above were PREDICTIONS, derived from build_h3_summary()'s
# source before the final run existed. They were right about the schema and
# incomplete about everything the schema does not capture: values that move
# because an upstream sample moved, artefacts other than the summary, and the
# robustness file's own copy of the same schema changes.
#
# These entries close that gap against the artefacts that now exist. Each names
# its causal chain, and each distinguishes a DIRECT change (the decision changes
# this field) from a DOWNSTREAM one (the decision moved an upstream quantity and
# this is derived from it).
#
# THE TWO UPSTREAM FACTS THAT DRIVE MOST OF IT, both already licensed above:
#
#   (1) THE SAMPLE MOVED. fiar_tract_B19013_2023.parquet changed in the Stage-07
#       geography repair, and 10_SQ2_threshold's CT harmonisation put the SQ2
#       threshold path on the same tract keys. CER: 26,309 -> 25,505 tracts and
#       2,002 -> 2,014 counties; CDI/DII: 23,690 -> 23,462 and 1,916 -> 1,924.
#       The county gain is Connecticut's planning regions joining; the tract loss
#       is the repair's exact-partition restriction on vintage rescue.
#
#   (2) THE ESTIMATOR MOVED. D4 replaced policy weighting with equal-tract
#       weighting, so every estimate computed on that sample moves with it.
#
# Anything derived from either moves as a matter of arithmetic. That is stated
# per entry rather than waved at.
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

# STEP 5 OF THE PROCEDURE, EXECUTED 2026-08-10: every licence above is SPENT.
# The baseline was re-captured from the final artefacts (commit f5c4161), so the
# declared differences no longer exist to be licensed and test_ledger_entries_are_live
# would fail on all twenty -- correctly, because that test exists to stop the
# ledger accumulating exemptions nobody realised. They are retired rather than
# deleted, so the record of what moved and why survives in this file.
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
# LIVE — D10: canonical environment migration 3.14.6 -> 3.12.13 (2026-08-11)
# ===============================================================
# WHAT HAPPENED, AND WHAT DID NOT
#
# The SQ2 chain was re-run, unchanged, under the author's actual thesis
# environment: miniforge3/envs/python_course, CPython 3.12.13 conda-forge win-64.
# The previous freeze had been produced under a standalone CPython 3.14.6 that no
# other stage in this repository has ever used. NO METHOD, NO SPECIFICATION AND
# NO INPUT MOVED, and that is verified rather than asserted: both manifests record
# an IDENTICAL config block (seed 42, n_boot 2000 primary / 500 robustness,
# mode=final, alpha 0.05, trim 0.15, min_regime_frac 0.10, spec fully_switching,
# equal-tract weighting, CBO FIAR, q_col FIAR_median) and IDENTICAL input sha256
# digests. Only /environment, /executed_utc, /git and /runtime_seconds differ, and
# all four are already in VOLATILE_MANIFEST_KEYS, so no manifest key is declared
# below and none needs to be.
#
# WHY THERE IS ANYTHING TO DECLARE AT ALL
#
# Of the fifteen frozen artefacts, TWELVE are byte-identical across the two
# interpreters — including threshold_h3_hbs.csv, all 5,950,128 bytes and 25,505
# per-tract rows of it, and threshold_h2_year_change.csv with its county-block
# bootstrap p-values. Byte-identity there pins the estimation sample, the regime
# split and tau_hat exactly.
#
# In the two summary artefacts every DECISION field is likewise bit-identical:
# tau_hat and tau_hat_pct to the last digit for all three outcomes, n_tracts /
# n_below / n_above / n_counties, existence_p_raw and existence_p_holm,
# threshold_supported, slope_increase_supported, outcome_h3_verdict, and the whole
# Hansen LR set — n_candidates, n_accepted, n_components (14 / 39 / 1) and the
# exact component boundary strings.
#
# What moves is last-bit arithmetic noise in continuous estimates, and the ledger
# already tolerates that: RTOL is 1e-12 and absorbs all but EIGHT column-instances,
# which land between 1.2e-12 and 3.3e-12 — one to three parts in a trillion, just
# over a threshold chosen for CSV round-tripping rather than for cross-interpreter
# arithmetic. Those eight are declared here individually.
#
# THE DECLARATION IS DELIBERATELY THIS SMALL. A ('*',) whole-file licence would
# have been easier to write and would have licensed the two artefacts that carry
# every H3 conclusion in the thesis, permanently, on the strength of a rounding
# difference. Each column below is named because each one, measurably, moved.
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

# RETIRED the same day it was declared, which is correct rather than hasty: D10
# licensed a difference between two FROZEN states, and the moment the 3.12.13
# artefacts became the baseline that difference stopped existing. Left in the file
# so the migration stays readable -- this is the only record that the canonical
# SQ2 numbers once came from a different interpreter, and what exactly that cost.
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
# D-B — regime-size floor replaces the quantile trim (commit 1b, 2026-08-20)
# ---------------------------------------------------------------
# docs/decisions_sq2.md, entry D-B. TRIM_FRACTION is deleted and MIN_REGIME_FRAC
# goes 0.10 -> 0.05, so the threshold GRID changes and every quantity estimated
# AT tau_hat moves with it. That is the single declared numeric change of 1b.
#
# WHAT DID NOT MOVE, and why the entries are column-level rather than ("*",):
# the SAMPLE is untouched. n_tracts, n_counties, sample_definition,
# n_before_completeness_filter, n_full_exit_retained, the outcome labels, the
# weighting/dependence/heteroskedasticity strings and every D-A column from 1a
# are all absent from the lists below, because they are identical to the
# baseline. Naming the moved columns is what makes that visible; a whole-file
# licence would assert nothing.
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
#      (D-C / D-D / D-E / D-F, 2026-08-20)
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

# THE LIVE LEDGER. This assignment is the authoritative one -- every LEDGER
# binding above it is superseded here, so a declaration that is not named below
# licenses nothing however it was grouped earlier in the file.
# [2026-09-15: superseded in turn by the post-re-freeze LEDGER assignment after
#  _REFREEZE_2026_09; the note below is the record of 2026-08-20.]
#
# Live: _DA_NO_MULTIPLICITY (commit 1a) and _DB_REGIME_FLOOR (commit 1b), both
# 2026-08-20, each defined above with a column-level entry per artefact wherever
# the comparison allows one. Everything else is retired and licenses nothing; the
# next UNDECLARED change to any SQ2 artefact is meant to fail this suite.
#
# threshold_h2_year_change.csv is NOT in _DB_REGIME_FLOOR, deliberately: H2 does
# not estimate a threshold, so the grid change cannot reach it, and it is
# bit-identical to the 1a run. Its 1a entry stays live for the Holm columns.
# ---------------------------------------------------------------
# Per-cell intermediates — every cell writes, every consumer selects
# (2026-08-21)
# ---------------------------------------------------------------
_CELL_INTERMEDIATES: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/threshold_h3_summary.csv",
        # ONLY the added column is declared. test_ledger_entries_are_live checks
        # each named column against diff_artefact's changed set, and a column
        # that is GONE never appears there -- naming `wrote_intermediates` here
        # reads as a stale declaration and fails liveness. The drop is recorded
        # in the reason below, which is where it is legible anyway.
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
# Part C — the HLS grid-bootstrap set replaces Stage 2b (2026-08-23)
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
# THE ONE RE-FREEZE (2026-09-14) — STEP 1: DECLARED, NOT YET LIVE
#   (STEP 2 EXECUTED 2026-09-15, tranche C4-R: see the retirement below the block.
#    The paragraph that follows is the STEP-1 record, left as it was written.)
# ===============================================================
# These are PREDICTIONS derived from source, exactly as the pending blocks of
# 2026-08-10 were: the changes are committed in the CODE (pre-freeze-prep,
# 1657ca7) but no artefact on disk carries them yet, because the author has not
# re-run the chain. Declaring them LIVE now would fail
# test_ledger_entries_are_live for the right reason — the declared change has
# not happened — so this block is deliberately NOT added to LEDGER below.
#
# STEP 2, at the re-freeze: add _REFREEZE_2026_09 to LEDGER, let
# test_ledger_entries_are_live verify each declared change against the author's
# fresh artefacts, and only then re-capture the baseline. Re-capturing first
# would make the transition invisible and the entries stale in one step.
#
# WHAT IS DECLARED, AND WHAT IS NOT. Only the two INTENTIONAL schema deltas of
# pre-freeze-prep. The re-pull's own value movements are NOT ledgered: a ledger
# entry licenses a named column, and the 2026-08-25 OpenFEMA v2 re-pull moves
# essentially every number in every artefact, which is a baseline REPLACEMENT
# and not a licensable transition. That replacement is what the re-freeze is.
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

# STEP 2, EXECUTED 2026-09-15 (tranche C4-R). _REFREEZE_2026_09 was added to the
# live ledger beside every entry already in it, and liveness was measured BEFORE
# anything was retired, in a throwaway worktree at 05ce105 — run B's final
# artefacts against the baseline as it stood before 811796a re-captured it — with
# this file as it is now minus the retirement below:
#
#   git worktree add --detach C:\wt_verify 05ce105
#   python -m pytest -o addopts="" -p no:cacheprovider \
#       tests/test_sq2_regression.py::test_ledger_entries_are_live         PASSED
#
# and entry by entry with the test's own branch logic: 11 of 11 declared changes
# LIVE (D-A 2, D-B 2, C2 2, cell intermediates 1, Part C 1, re-freeze 3 — the
# re-freeze summary entry includes eta_bandwidth, which is live as an ADDED column
# although its values are structurally null, X-020), and the 2 C2 new_file entries
# skipped as new files. At the re-freeze tip (1d99e59) the same 11 are identical to
# the re-captured baseline: every one is spent, and is retired here together.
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
# CL-1 B5 (2026-09-16) — STEP 1: DECLARED, NOT YET LIVE
# ===============================================================
# Two intentional schema changes, committed in the CODE with this block but not
# yet on disk: the author's final run (10 -> 10b -> 10e) realises them. Adding
# them to LEDGER now would fail test_ledger_entries_are_live for the right
# reason -- the declared change has not happened -- so the block is staged
# here and NOT in LEDGER, the re-freeze form.
#
# STEP 2, after that run: add _B5_2026_09 to LEDGER; test_ledger_entries_are_live
# must report both LIVE; add threshold_h3_hls_set.csv to ARTEFACTS in
# tests/capture_sq2_baseline.py (B5a); re-capture the baseline; retire both
# entries; re-measure the threshold_h3_summary.csv pin in
# tests/test_pass_invariance.py (n_columns 103 -> 102).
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

# THE LIVE LEDGER after the re-freeze: only the two C2 new_file entries. Neither
# artefact is in the SQ2 baseline artefact set, so neither was ever spent, and
# whether they are captured depends on whether the thesis cites them —
# pending citation decision (appendix), 2026-09-15. Kept, not retired, and not
# added to any baseline in this tranche. Every other change to an SQ2 artefact is
# undeclared drift again and is meant to fail this suite.
# CL-1 B5 STEP 2 (2026-09-16). Part 1 (commit A) put _B5_2026_09 in LEDGER and
# measured both entries LIVE against the pre-capture baseline (the register
# entry "CL-1 B5 step 2, part 1" holds the verbatim output). Part 2 (this
# commit) re-captured the baseline from the same 725a930 artefacts, so both
# entries are spent and retire together; LEDGER is back to the two C2 files.
RETIRED = RETIRED + _retire(
    _B5_2026_09,
    on="2026-09-16",
    reason=("spent: verified LIVE in the threshold-cleanup worktree at 725a930 "
            "against the pre-capture baseline by test_ledger_entries_are_live "
            "(CL-1 B5 step 2 part 1), then realised in the SQ2 baseline "
            "re-captured from the same artefacts in this commit"),
)
LEDGER = tuple(e for e in _C2_SPECIFICATION if e.change == "new_file")

# ===============================================================
# D2 (2026-10-01) — STEP 1: DECLARED, NOT YET LIVE
# ===============================================================
# Text only: the labels and constant sentences of 10_SQ2_threshold / 10b now come
# from src/labels.py. No number, row or column moves. Staged here and NOT in
# LEDGER (the B5 form): until the author re-runs 10 -> 10b the artefacts still
# match the baseline, and test_ledger_entries_are_live would rightly call these
# entries dead.
#
# STEP 2, after that run: add _D2_2026_10 to LEDGER; test_ledger_entries_are_live
# must report all three LIVE; scripts/d2_label_diff.py must report no numeric
# difference; re-capture the SQ2 baseline; retire the three entries.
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
# CH-1 (2026-10-06) - the full-chain confirmation run, RETIRED
# ===============================================================
# The run re-wrote the 07b panel that 10_SQ2_indicators reads. The file record
# moved in three keys, licensed one by one: the sha256 in both input lists, and
# size_bytes (20669954 -> 20669962, +8 bytes), which the provenance list carries
# too. Index [7] is the panel's position in both lists; nothing else in the
# manifest moved.
#
# The reason below is corrected from the one committed with the live entry
# (837ace3), which read "parquet bytes not stable across writes". F-134,
# measured 2026-10-06: the panel on disk, read back and re-written three times
# with 07b's own call (df.to_parquet(path, index=False)) into a scratch
# directory, reproduced its sha256 5e85290b... and its 20669962 bytes each
# time. The writer is byte-deterministic; the bytes moved because 07b built a
# different frame. The old file is not recoverable (only its sha256, size and
# mtime are frozen), so WHICH bytes differ cannot be shown. Post hand-in fix: a
# content digest of the table next to the file sha256 in the manifests'
# input records, so a byte move with identical content does not move them.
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

# STEP 3 (2026-10-06). Step 1 (837ace3) put the entry in LEDGER and measured it
# LIVE against the pre-capture baseline; the author re-captured the SQ2 baseline
# from the same run in c0f9b30. With the entry still live there,
# test_ledger_entries_are_live reports all three keys "did not change": spent.
# LEDGER is back to the two C2 new_file entries.
RETIRED = RETIRED + _retire(
    _CHAIN_2026_10,
    on="2026-10-06",
    reason=("spent: verified LIVE at 837ace3 by test_ledger_entries_are_live "
            "against the pre-capture baseline (CH-1 step 1), then realised in the "
            "SQ2 baseline re-captured by the author in c0f9b30"),
)

# ===============================================================
# D4.2 (2026-10-06) - the content digests realised; RETIRED 2026-10-08
# ===============================================================
# D4.1 (f537a7b, F-134/F-135) records a content digest beside the byte digest
# of every untracked intermediate a stage reads (core_io.content_digest_eligible:
# data/processed/*.parquet|csv). No stage has run since, so the frozen manifests
# below carry no content_sha256 yet; the author's next chain run adds the key to
# each eligible input record, in both input lists, and that is the ONLY change
# these entries license. Every manifest named here holds at least one eligible
# record in /inputs and in /provenance/inputs (counted on the frozen copies).
#
# The switch, not a PENDING tuple: an entry in LEDGER that did not happen fails
# test_ledger_entries_are_live, so the entries wait until the run has made them
# true. The author's procedure (CH-1):
#   1. run the chain;
#   2. set D42_CONTENT_DIGEST_LIVE = True and run this module: it proves the run
#      added the key and changed nothing else (cannot be done after step 3);
#   3. re-capture the baseline;
#   4. retire: move the tuple into RETIRED with _retire(), dated, naming the
#      capture, and set the switch back to False.
#
# D4.2f (2026-10-08). The night run moved more than content_sha256; every
# extra key is licensed below by name, measured in the author's tree:
# - data/processed CSV inputs (fiar_sample_counts_*, fiar_unmatched_tracts_*,
#   both bases): sha256 and size_bytes. 07 rewrote them with the D4.1 LF
#   writers; sha256 of each file with LF turned back into CRLF equals the
#   frozen sha256, so the content is unchanged.
# - the SQ1 primary / robustness tables pinned by hash in 09b's
#   depends_on_primary and 09d's input_hashes: renormalised to LF by the
#   renormalise commit (F-49); the same CRLF check reproduces every frozen hash.
# - data/processed/unit_panel_2023_2024.parquet (09c, 10_SQ2_indicators):
#   sha256 and size_bytes (+39 bytes). 07b now writes its aggregates ORDER BY
#   unit_id (D4.1, F-134); the new file is sorted by unit_id, the old one is
#   not recoverable, and every table that reads the panel was byte-identical
#   in the night run.
# modified_utc is not licensed: it is volatile (regression_compare), never a
# change. The top-level /inputs of the 09 / 09b / 09e manifests carry no
# content_sha256 (those stages hash their inputs themselves), so only the
# /provenance list is licensed there (the live check of 9b6fcbb failed on it).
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
# RETIRED 2026-10-08: verified LIVE with the switch on against the pre-capture
# baseline, then realised in the re-capture f300218. The switch is gone;
# LEDGER is back to the two C2 new_file entries.
RETIRED = RETIRED + _retire(
    _D42_CONTENT_DIGEST,
    on="2026-10-08",
    reason=("spent: verified LIVE by test_ledger_entries_are_live against the "
            "pre-capture baseline (D4 night run, 9b6fcbb+), then realised in "
            "the SQ2 baseline re-captured by the author in f300218"),
)

# ===============================================================
# D4.8 (2026-10-09) - 10 and 10b record every input they read; RETIRED 2026-10-09
# ===============================================================
# D4.6-2 / D4.6-4: 10_SQ2_threshold's stage_inputs now declares 07b's two unit
# files (read by build_base_panel) and sq2_hls's mandatory points (read by
# Stage 2b), and its manifest hashes the whole declaration instead of a
# hand-typed dict of three files (so the two declared Census files are hashed
# too). 10b takes 10's declaration (tr.stage_inputs), so its lists grow the
# same way. Each list changes length and order, so every index shifts: the
# entries licence the three input subtrees, and nothing else in either manifest.
# Procedure (CH-1): run 10 -> 10b (run_d48); set the switch on and run this
# module (both entries LIVE, nothing else moved); re-capture; retire.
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
# RETIRED 2026-10-09: verified LIVE with the switch on against the pre-capture
# baseline, then realised in the re-capture 8be98bc. The switch is gone;
# LEDGER is back to the two C2 new_file entries.
RETIRED = RETIRED + _retire(
    _D48_DECLARED_READS,
    on="2026-10-09",
    reason=("spent: verified LIVE by test_ledger_entries_are_live against the "
            "pre-capture baseline (run_d48), then realised in the SQ2 "
            "baseline re-captured by the author in 8be98bc"),
)

# ---------------------------------------------------------------
# SQ2-DED (run_sq2ded) - the DII is the building deductible; RETIRED 2026-10-17
# ---------------------------------------------------------------
# SQ2-DED (author ruling 2026-10-17): the DII of H2 and H3 is the BUILDING
# deductible; the combined deductible becomes 10b's combined_deductible variant
# (DII only) and an H2 row with role "robustness". The entries below were
# measured on the worktree dry run of 2026-10-17 (sq2_hls -> 10 -> 10b -> 10d ->
# 10e -> sq2_segmented -> the DII diagnostics -> 13), staged in d3899e5 (as
# 8e3985a on sq-analysis) and realised by the author's run_sq2ded
# (76186db..0c1ab4a, every declared table on its dry-run sha256).
# Every CER and CDI row is byte-identical in the dry run; the column licences
# below are what the four DII rows of each table move.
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
# RETIRED 2026-10-17: put in LEDGER and verified LIVE against the pre-capture
# baseline on the author's run_sq2ded artefacts at 0c1ab4a (each entry covers
# exactly its artefact's changes, none dead, nothing undeclared), then realised
# in the SQ2 baseline re-captured from the same artefacts (commit 0c1ab4a, clean
# tree). LEDGER is back to the two C2 new_file entries.
RETIRED = RETIRED + _retire(
    _SQ2DED_2026_10,
    on="2026-10-17",
    reason=("spent: verified LIVE by test_ledger_entries_are_live against the "
            "pre-capture baseline (run_sq2ded, 0c1ab4a), then realised in the "
            "SQ2 baseline re-captured from the same artefacts at 0c1ab4a"),
)

# ===============================================================
# CL-5.11 (2026-10-28) - four SQ2 tables the thesis does not cite
# ===============================================================
# 10 no longer writes threshold_h3_candidate_comparison.csv,
# threshold_h3_poverty_missing_profile.csv and threshold_h3_hbs.csv; 10b no
# longer writes threshold_h3_hls_set_b999.csv. The two C2 new_file entries that
# made up LEDGER since the 2026-09 re-freeze named the first two: their artefacts
# are gone, so they are retired. threshold_h3_hbs.csv left ARTEFACTS, MANIFEST.json
# and the frozen copies with them. What remains to license is the two frozen
# manifests' list of written files.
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
LEDGER = _CL511_2026_10 + _CL513_2026_10


def ledger_for(artefact: str) -> list[LedgerEntry]:
    """Every ledger entry covering *artefact*."""
    return helpers.ledger_for(LEDGER, artefact)


def licensed_columns(artefact: str) -> set[str]:
    """The union of columns any ledger entry licenses for *artefact*."""
    return helpers.licensed_columns(LEDGER, artefact)


# =============================================================
# BASELINE ACCESS
# =============================================================

def read_baseline() -> dict[str, dict]:
    """{project-relative path: frozen record} for every artefact in MANIFEST.json."""
    with open(MANIFEST_PATH, encoding="utf-8") as fh:
        return json.load(fh)["artefacts"]


BASELINE: dict[str, dict] = read_baseline() if BASELINE_PRESENT else {}

# Parametrisation comes from the capture script's static list, not from the
# baseline, so the pending state still names every artefact it is waiting for.
ALL_ARTEFACTS: tuple[str, ...] = tuple(path for path, _ in ARTEFACTS)


def _pair(artefact: str) -> tuple[str, str]:
    """(frozen path, current path) for one byte-copied artefact."""
    return (os.path.join(ARTEFACT_DIR, artefact),
            os.path.join(REPO_ROOT, artefact))


# =============================================================
# COMPARISON PRIMITIVES
# =============================================================


def diff_artefact(artefact: str) -> set[str]:
    """Every changed column (CSV) or JSON key path, for one byte-copied artefact."""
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
    """Every frozen artefact still exists. A regression baseline cannot be
    satisfied by deleting the artefact it describes."""
    current = os.path.join(REPO_ROOT, artefact)
    assert os.path.exists(current), (
        f"{artefact} is in the baseline but absent from the working tree. "
        "Run the SQ2 chain, or declare its removal in the ledger.")


@pytest.mark.parametrize("artefact", COPY_ARTEFACTS)
def test_only_declared_changes(artefact: str) -> None:
    """The core assertion for byte-copied artefacts: nothing changed that the
    ledger did not license."""
    current = os.path.join(REPO_ROOT, artefact)
    if not os.path.exists(current):
        pytest.skip("covered by test_artefact_present")

    licensed = licensed_columns(artefact)
    if "*" in licensed:
        # The whole file is licensed, so the column-level diff cannot change
        # the outcome — and for a MOVED artefact it cannot even be computed,
        # because the frozen copy still sits under the old path. Skipped for
        # the same reason test_hash_and_shape_unchanged skips a whole-file
        # licence.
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
    """The core assertion for artefacts frozen as SHA-256 + shape.

    The digest is the assertion; the shape is reported alongside it so that a
    failure says WHAT moved — rows, columns, or values within an unchanged
    shape — rather than only that the bytes differ.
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
    """Every ledger entry describes a change that actually happened.

    Without this, a stale entry would sit in the ledger licensing a column that
    no longer moves — and would silently excuse a future, unrelated change to
    that same column.
    """
    dead: list[str] = []
    for entry in LEDGER:
        current = os.path.join(REPO_ROOT, entry.artefact)
        if entry.artefact not in BASELINE:
            # A new_file has no baseline entry yet by definition; a moved one
            # has its entry under the OLD path, which this baseline still
            # holds. Neither is a stale declaration.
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
    """Every entry names a task and a reason, names an artefact this baseline
    actually covers, and a whole-file licence explains itself. A ledger without
    reasons is a list of exemptions."""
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
        # would name columns this suite never inspects — it would read as a
        # precise declaration while licensing nothing at all.
        if STRATEGY.get(entry.artefact) == HASH_SHAPE:
            assert entry.columns == ("*",), (
                f"{entry.artefact} is frozen as SHA-256 + shape, which cannot be "
                f"compared column by column, so it can only be declared with the "
                f"whole-file licence (\"*\",) — not {entry.columns!r}.")


def test_baseline_covers_every_listed_artefact() -> None:
    """The frozen manifest describes exactly the artefact set this suite checks.

    Guards the failure mode the capture script's `verify_present` is designed to
    prevent, from the other side: a baseline captured against an older artefact
    list would leave the difference unchecked and unreported.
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

# One class for both regression modules (D4.4); this module's pinned manifests.
TestEmptyContainersAreLeaves = helpers.empty_container_footprint_class(
    [a for a in COPY_ARTEFACTS if a.endswith(".json")])
