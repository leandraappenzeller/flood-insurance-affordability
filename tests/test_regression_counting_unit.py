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

# Frozen artefacts whose CHECK was corrected after the freeze, so the frozen
# version records a construction that no longer exists and cannot be
# reconstructed from the new one. The byte comparison that once excluded them is
# retired (docs/decisions_sq1.md D-CU); what reads this list now is
# test_superseded_tables_have_their_corrected_structure, which asserts each one has
# the structure the correction produces, so a superseded table is still checked,
# against the corrected contract rather than against a superseded artefact.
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
        which guarded that rerun's isolation.

        Neither method is in this file any more, and neither is the machinery
        only they used: the
        xfail/exemption registries (CT_RESTORATION_*, VINTAGE_REPAIR_*,
        REGENERATED_TEXT, ADDED_COLUMNS, ADDED_ROWS, RESTRUCTURED_TABLES,
        CORRECTED_LITERATURE_CONSTANTS, WITHDRAWN_COMPARISONS, SCRIPT_RENAMES)
        and the comparison helpers (assert_frames_identical,
        to_frozen_attrition_schema, apply_script_renames,
        produced_parquet_name). All of it was removed by author decision
        (docs/decisions_sq1.md, entry "CL-2 B4", section 4) and is
        recoverable from git history: the last commit that carries it is
        2b91667. SUPERSEDED_TABLES stays — it drives the structure check below —
        and so do tests/baseline/tables and tests/baseline/data, which
        TestBaselineCrossCheck and TestSnapshotModeDirection still read.
        """
        pytest.skip("retired 2026-09-15 with window mode (D-CU): the window-mode "
                    "reproduction of the pre-correction baseline is history")

    def test_corrected_benchmark_constants_are_the_core_constants(self) -> None:
        """The benchmark columns must carry sq1_core's constants.

        They were EXEMPTED from the window-mode reproduction check, which is
        retired (docs/decisions_sq1.md D-CU); its exemption registry left this
        file with the rest of that machinery, as the docstring of
        test_window_mode_reproduction_is_retired records, and
        exempting a column from a reproduction check is only safe if something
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
