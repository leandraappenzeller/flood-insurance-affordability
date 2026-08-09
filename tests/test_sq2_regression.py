"""
TEST_SQ2_REGRESSION.PY — the SQ2 change ledger
============================================================================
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

import numpy as np
import pandas as pd
import pytest

# The artefact list, the strategies and the two file primitives come from the
# capture script rather than being restated here. One source: a list that
# disagreed with the script that wrote the baseline would be a ledger with a
# blind spot, and nothing would report it.
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from capture_sq2_baseline import (        # noqa: E402 — path set immediately above
    ARTEFACTS,
    ARTEFACT_DIR,
    COPY,
    COPY_ARTEFACTS,
    HASH_SHAPE,
    HASH_SHAPE_ARTEFACTS,
    MANIFEST_PATH,
    REPO_ROOT,
    STRATEGY,
    parquet_shape,
    sha256_file,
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

# Relative tolerance for numeric CSV comparison, identical to the SQ1 suite's.
# Float round-tripping through CSV text is exact well below this, so a
# difference above this threshold is a real change, never formatting noise.
RTOL: float = 1e-12

# =============================================================
# THE IGNORE LIST
# =============================================================
# Manifest keys that CANNOT be identical between two runs of identical code, and
# whose difference therefore says nothing about BEHAVIOUR. Compared as
# slash-joined paths into the JSON tree. Anything not listed here IS compared.
#
# Identical to the SQ1 suite's list, for the same reasons — in particular
# /environment: an interpreter difference is a fact about provenance, not about
# whether the code moved a number, and ledgering it would blind this suite to
# environment drift permanently. That question is asked directly, of every
# manifest under output/, by tests/test_environment_agreement.py.
VOLATILE_MANIFEST_KEYS: tuple[str, ...] = (
    "/executed_utc",        # wall-clock time of the run
    "/runtime_seconds",     # wall-clock duration of the run
    "/git",                 # commit, branch and working-tree state
    "/environment",         # interpreter, platform and package versions
)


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
        artefact="output/tables/sq2/sq2_indicators_manifest.json",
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
        artefact="output/tables/sq2/threshold_h3_summary.csv",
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
        artefact="output/tables/sq2/threshold_h3_hbs.csv",
        columns=("*",),
        change="moved",
        task="D-RULE / P1 (cleanup brief Tranche B) — boundary-rule path move",
        reason=(
            "path move per D-RULE, contents unchanged: moved from "
            "data/processed/threshold_h3_hbs.csv, SHA-256 identical before and "
            "after. Same whole-file reasoning as the summary table above."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/threshold_h3_robustness.csv",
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

LEDGER: tuple[LedgerEntry, ...] = _STAGE07_GEOGRAPHY_UPSTREAM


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
        artefact="output/tables/sq2/threshold_h3_summary.csv",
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
        artefact="output/tables/sq2/threshold_h3_robustness.csv",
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
        artefact="output/tables/sq2/threshold_h3_hbs.csv",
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
        artefact="output/tables/sq2/threshold_h2_year_change.csv",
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
        artefact="output/tables/sq2/sq2_robustness_manifest.json",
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
        artefact="output/tables/sq2/threshold_h3_summary.csv",
        columns=(
            # renamed by side: two-sided out, one-sided in (Family 2)
            "slope_change_p_raw_two_sided", "slope_change_p_holm_two_sided",
            "slope_change_p_centered_two_sided", "slope_change_p_centered_holm_two_sided",
            "slope_change_p_raw_one_sided", "slope_change_p_holm_one_sided",
            "slope_change_p_centered_one_sided", "slope_change_p_centered_holm_one_sided",
            # new: the null in words, and the exploratory mirror (Family 2E)
            "slope_hypothesis", "slope_hypothesis_mirror",
            "slope_decrease_p_raw_one_sided", "slope_decrease_p_holm_one_sided",
            "slope_decrease_p_centered_one_sided", "slope_decrease_p_centered_holm_one_sided",
            "slope_decrease_methods_agree", "slope_change_contradicted",
        ),
        change="restructured",
        task="D3 — one-sided confirmatory slope test (2026-08-07)",
        reason=(
            "the four two-sided slope p-value columns are GONE and their one-sided "
            "replacements take their place, because the confirmatory null is now "
            "H0: delta_beta <= 0 and a column named _two_sided would misstate which "
            "test reached the verdict. Eight columns are ADDED: slope_hypothesis and "
            "slope_hypothesis_mirror write the two nulls out in words so the side is "
            "readable off the row, and the six slope_decrease_* / "
            "slope_change_contradicted columns carry the EXPLORATORY mirror family "
            "(H0: delta_beta >= 0), which exists so a clearly downward shift can still "
            "be reported as contradicting H3 and which never counts as support. "
            "Nothing else in the file may move: the two-sided p is recoverable as "
            "min(1, 2*min(raw_one_sided, decrease_raw_one_sided)), so this is a change "
            "of which tail is read, not of what was estimated."),
    ),
    LedgerEntry(
        artefact="output/tables/sq2/threshold_h3_robustness.csv",
        columns=(
            "slope_change_p_raw_two_sided", "slope_change_p_holm_two_sided",
            "slope_change_p_raw_one_sided", "slope_change_p_holm_one_sided",
            "slope_hypothesis",
            "slope_decrease_p_raw_one_sided", "slope_decrease_p_holm_one_sided",
            "slope_change_contradicted",
        ),
        change="restructured",
        task="D3 — one-sided confirmatory slope test (2026-08-07)",
        reason=(
            "the battery runs the SAME confirmatory test as the primary, so its two "
            "slope p-value columns are renamed by side for the same reason, and it "
            "gains the mirror family's two Holm-corrected columns plus "
            "slope_change_contradicted and slope_hypothesis. The battery does not "
            "carry the centered co-primary p, so it gains four columns where the "
            "summary gains eight. The variant set, the row count, every tau_hat and "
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
PENDING_UNTIL_AUTHOR_FINAL_RUN: tuple[LedgerEntry, ...] = _D3_ONE_SIDED_SLOPE

# STEP 2 OF THE PROCEDURE ABOVE: after the two final runs, uncomment the next
# line. It has to sit HERE and not at the LEDGER assignment further up, because
# _D3_ONE_SIDED_SLOPE is not defined yet at that point.
# LEDGER = LEDGER + _D3_ONE_SIDED_SLOPE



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
        if name == stem or name.startswith(stem + "/") or name.startswith(stem + "["):
            return True
    return False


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

    A manifest legitimately stores NaN where a quantity does not exist, and
    plain `!=` reports NaN != NaN, which would flag every such field as changed
    on every run.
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


def diff_artefact(artefact: str) -> set[str]:
    """Every changed column (CSV) or JSON key path, for one byte-copied artefact."""
    old_path, new_path = _pair(artefact)
    if artefact.endswith(".json"):
        return diff_json(old_path, new_path)
    if artefact.endswith(".csv"):
        return diff_csv(old_path, new_path)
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
