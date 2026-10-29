"""Tests for the snapshot counting unit and 07's in-force predicate.

The tests answer three questions. Do the canonical SQ1 artefacts state the
snapshot counting unit they were built under (docs/decisions_sq1.md,
D-CU)? Does 07_acs_nfip_match.in_force_predicate generate the SQL it
claims to, and does each variant select the measured record counts? And
does a snapshot-mode run of 07 -> 09 move in the expected direction? The
last group asserts directions only, because pinning snapshot-mode SQ1
values would turn a finding into a fixture.

Notes
-----
Nothing is written into output/ or data/. The pipeline runs in a temporary
project root with a copy of src/, a config.py with the counting-unit
settings overridden and hard links to the read-only inputs; the scripts
derive their base directory from their own __file__. No network access.
The session-scoped run takes several minutes. Tests that need
data/processed, the canonical artefacts or tests/baseline/ are skipped
without them.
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
    """Import sq1_core, which anchors the literature constants.

    Returns
    -------
    module
        The sq1_core module.
    """
    if SRC_DIR not in sys.path:
        sys.path.insert(0, SRC_DIR)
    import sq1_core
    return sq1_core


core = _load_core()


def core_vintage_categories() -> tuple[str, ...]:
    """Return the unmatched-tract categories ROB4 audits, read from 09b.

    Reading them from 09b keeps the test from disagreeing with the code
    about what a vintage classification is.

    Returns
    -------
    tuple of str
        09b's VINTAGE_CATEGORIES.
    """
    spec = importlib.util.spec_from_file_location(
        "sq1_rob_regression", os.path.join(SRC_DIR, "09b_SQ1_robustness.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)                                # type: ignore[union-attr]
    return tuple(mod.VINTAGE_CATEGORIES)

NFIP_ANALYSIS = os.path.join(REPO_ROOT, "data", "processed", "nfip_sfh_analysis.parquet")

# Read-only inputs the 07 -> 09 -> 09b chain needs, hard-linked into the
# temporary project root.
INPUT_FILES: tuple[str, ...] = (
    "data/processed/nfip_sfh_analysis.parquet",
    "data/processed/acs_analysis_2023.parquet",
    "data/processed/acs_analysis_2024.parquet",
    "data/raw/acs_B19013_2023.parquet",
    "data/raw/acs_B19013_2024.parquet",
    # 07 runs Step D once per income basis, and each basis reads its own raw
    # pre-filter parquet to tell a suppressed median from a tract-vintage
    # mismatch. 07 exits non-zero if any basis cannot run, so B25119 is needed
    # although only B19013 artefacts are compared.
    "data/raw/acs_B25119_2023.parquet",
    "data/raw/acs_B25119_2024.parquet",
    "data/raw/tab20_tract20_tract10_natl.txt",
    # The Census 2022 Connecticut relationship file: the second half of the CT
    # legacy-county -> planning-region tract rename (core_geo). 07 refuses to
    # start without it, because a skipped geography fix would leave every CT
    # tract unmatched.
    "data/raw/acs22_cousub22_tract22_st09.txt",
    "data/reference/acs_income_reference.csv",
    # The CPI-U annual averages. 09 and 09b read them through
    # core_io.load_cpi_u() and refuse to start without them; there is no
    # fallback.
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

# The frozen files keep the names they were frozen under. 07 and 09 write one
# set per income basis (matched_tract_{basis}_{year}, fiar_tract_{basis}_{year}),
# so a frozen name maps to the primary basis's name. B19013 is that basis: the
# frozen artefacts were built on it.
REGRESSION_INCOME_BASIS: str = "B19013"

# Frozen artefacts whose check was corrected after the freeze, so the frozen
# version records a construction that cannot be rebuilt. Each entry says which
# defect made the frozen version obsolete.
# test_superseded_tables_have_their_corrected_structure checks each one against
# the corrected structure instead.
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
# value is a measurement of the project's own input data (the extract pulled
# 2026-08-25), not an expectation about a result.
EXPECTED_RECORDS: dict[tuple[str, str, bool], int] = {
    # (mode, date, exclude_cancelled) -> records selected
    ("snapshot", "2023-12-31", False): 2_542_947,
    ("snapshot", "2023-12-31", True):  2_498_628,
    ("snapshot", "2024-12-31", False): 2_506_504,
    ("snapshot", "2024-12-31", True):  2_463_842,
    ("snapshot", "2024-06-30", False): 2_512_141,
    ("snapshot", "2024-08-31", False): 2_499_769,
}

# Window mode is retired (docs/decisions_sq1.md, D-CU). Its last measured record
# counts on the same extract serve one directional check only, the raw
# window/snapshot ratio in TestSnapshotModeDirection.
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
    """Import 07_acs_nfip_match.py fresh with the counting-unit settings overridden.

    07 reads the three settings from config at import time, so a fresh
    execution under patched values makes both modes testable in one
    process. config is changed in memory only and restored afterwards.

    Parameters
    ----------
    mode : str
        Value of config.IN_FORCE_MODE, "snapshot" or "window".
    month_day : str, default "12-31"
        Value of config.IN_FORCE_SNAPSHOT_MONTH_DAY.
    exclude_cancelled : bool, default True
        Value of config.EXCLUDE_CANCELLED_AT_SNAPSHOT.

    Returns
    -------
    types.ModuleType
        The freshly executed 07 module.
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
    """Hard-link a file, falling back to a copy across volumes.

    The linked files are inputs only; the pipeline writes to none of them,
    so the shared inode cannot change through the temporary root.

    Parameters
    ----------
    src : str
        Existing file.
    dst : str
        New path; its directory is created.
    """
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
    """Create a self-contained project root for one pipeline run.

    The root holds a copy of src/, a config.py with the counting-unit
    settings overridden and hard links to the read-only inputs.

    Parameters
    ----------
    root : str
        Directory of the new root.
    mode : str
        IN_FORCE_MODE written into config.py.
    month_day : str, default "12-31"
        IN_FORCE_SNAPSHOT_MONTH_DAY written into config.py.
    exclude_cancelled : bool, default True
        EXCLUDE_CANCELLED_AT_SNAPSHOT written into config.py.

    Returns
    -------
    str
        `root`.
    """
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
    """Run pipeline scripts inside a temporary root.

    Parameters
    ----------
    root : str
        Project root built by `build_isolated_root`.
    scripts : tuple of str
        Script file names under src/, run in order.

    Raises
    ------
    AssertionError
        If a script exits non-zero, with the tails of its output.
    """
    env = dict(os.environ)
    # 07 prints a U+2713 in its vintage-orphan diagnostic; on Windows a piped
    # stdout defaults to cp1252 and the run dies on the encode, not on the data.
    env["PYTHONIOENCODING"] = "utf-8"
    for script in scripts:
        # --allow-dirty goes to every script that accepts it: the temporary
        # root is not a git checkout, and the run produces no thesis artefact.
        cmd = [sys.executable, os.path.join("src", script)]
        if script.startswith(("09_", "09b_", "09c_", "09d_", "09e_")):
            cmd.append("--allow-dirty")
        proc = subprocess.run(
            cmd, cwd=root, env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            check=False)
        if proc.returncode != 0:
            raise AssertionError(
                f"{script} failed in {root} (exit {proc.returncode}).\n"
                f"--- stdout tail ---\n{proc.stdout[-3000:]}\n"
                f"--- stderr tail ---\n{proc.stderr[-3000:]}")


# Caveat: the child processes inherit os.environ, and a PYTHONPATH naming the
# repository comes before the temporary root on sys.path, so a child can import
# the repository's config.py instead of the overridden copy. It does not show
# here because the repository's config is in snapshot mode.


@pytest.fixture(scope="session")
def snapshot_run(tmp_path_factory) -> str:
    """Run 07 -> 09 in snapshot mode at 31 December in a temporary root.

    09b is not run: the directional tests need only the primary artefacts,
    and the robustness battery would double the runtime.

    Parameters
    ----------
    tmp_path_factory : pytest.TempPathFactory
        The pytest fixture.

    Returns
    -------
    str
        The temporary project root.
    """
    root = build_isolated_root(str(tmp_path_factory.mktemp("snapshot_mode")), "snapshot")
    run_pipeline(root, ("07_acs_nfip_match.py", "09_SQ1_national.py"))
    return root


# =============================================================
# COMPARISON HELPERS
# =============================================================

def read_audit(root: str) -> pd.DataFrame:
    """Read SQ1 table 01 under a project root.

    Parameters
    ----------
    root : str
        Project root.

    Returns
    -------
    pandas.DataFrame
        The sample and RR 2.0 audit table.
    """
    return pd.read_csv(os.path.join(
        root, "output", "tables", "sq1", "primary", "01_sample_and_rr2_audit.csv"))


def read_fiar_tract(root: str, year: int) -> pd.DataFrame:
    """Read the B19013 fiar_tract file of one year under a project root.

    Parameters
    ----------
    root : str
        Project root.
    year : int
        Analysis year.

    Returns
    -------
    pandas.DataFrame
        The tract file.
    """
    return pd.read_parquet(os.path.join(
        root, "data", "processed",
        f"fiar_tract_{REGRESSION_INCOME_BASIS}_{year}.parquet"))


# =============================================================
# BASELINE CROSS-CHECK  (no pipeline run; fast)
# =============================================================

@requires_baseline
class TestBaselineCrossCheck:
    """The frozen baseline matches the values the author recorded independently.

    A mismatch means the baseline was produced on different input data; it
    is then no baseline, and the expectations here must not be adjusted to
    fit it.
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
# THE PREDICATE ITSELF
# =============================================================

class TestPredicateSQL:
    """The generated SQL as a string, in both modes, flags and alias forms."""

    def test_window_mode_is_the_pre_correction_condition(self) -> None:
        sql = load_match_module("window").in_force_predicate(2024)
        assert sql == ("policyEffectiveDate  <= '2024-12-31'\n"
                       "      AND policyTerminationDate >= '2024-01-01'")

    def test_window_mode_ignores_the_cancellation_flag(self) -> None:
        """Window mode gives the same SQL under either cancellation setting.

        The window condition has nothing to do with
        EXCLUDE_CANCELLED_AT_SNAPSHOT.
        """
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
    """Each snapshot variant selects the measured counts of EXPECTED_RECORDS."""

    @staticmethod
    def _count(sql_predicate: str) -> int:
        """Count the records of nfip_sfh_analysis.parquet that match a predicate."""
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
        """The table alias does not change which records are selected."""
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
# THE COUNTING UNIT DESCRIBES ITSELF
# =============================================================

def _canonical(*parts: str) -> str:
    """Return the path of a canonical artefact, or skip naming the missing file.

    Nothing is run to produce it: these tests read what the author's run
    wrote.

    Parameters
    ----------
    *parts : str
        Path components below the repository root.

    Returns
    -------
    str
        The absolute path.
    """
    path = os.path.join(REPO_ROOT, *parts)
    if not os.path.exists(path):
        pytest.skip(f"{os.path.relpath(path, REPO_ROOT)} is not on this tree "
                    f"(produced by the author's canonical run)")
    return path


def _snapshot_label(year: int) -> str:
    """Return the canonical counting-unit label of a year, spelled out.

    The label is written here rather than asked of 07, so the file does not
    assert that 07 agrees with itself; TestPredicateSQL pins 07 to the same
    text.

    Parameters
    ----------
    year : int
        Snapshot year.

    Returns
    -------
    str
        The label.
    """
    return (f"policies in force at {year}-12-31, excluding records cancelled on or "
            "before that date")


class TestCountingUnitSelfDescription:
    """Every canonical artefact states the thesis counting unit.

    The unit is a point-in-time snapshot at 31 December, excluding records
    already cancelled on that date (docs/decisions_sq1.md, D-CU).
    """


    def test_corrected_benchmark_constants_are_the_core_constants(self) -> None:
        """The benchmark columns carry sq1_core's constants.

        These literature constants do not depend on the counting unit, so
        sq1_core, not a frozen artefact, anchors them; without an anchor any
        future value would pass.
        """
        bench = pd.read_csv(_canonical(
            "output", "tables", "sq1", "primary", "03_benchmark_comparison_2024.csv"))
        row = bench[bench["benchmark_id"] == "CBO"].iloc[0]
        assert int(row["benchmark_year"]) == core.CBO_BENCHMARK_YEAR == 2016, (
            "benchmark_year must be the DATA year (2016), not the publication year")
        assert str(row["benchmark_data_date"]) == core.CBO_BENCHMARK_DATA_DATE
        assert int(row["benchmark_publication_year"]) == core.CBO_BENCHMARK_PUBLICATION_YEAR
        # A page per fact, not a range: the author recorded the page of each
        # fact, so a range ("pp. 19-21") would hide a known page behind an
        # unknown one.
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
        # The value itself must equal the constant.
        assert float(row["benchmark_value"]) == core.CBO_BENCHMARK

    @pytest.mark.parametrize("rel", sorted(SUPERSEDED_TABLES))
    def test_superseded_tables_have_their_corrected_structure(self, rel: str) -> None:
        """A superseded table is checked against its corrected structure.

        Each branch states what the correction produces. The contract is
        structural and does not depend on the counting unit.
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
            # The audit covers every vintage-classified tract. ROB4 audits the
            # three final vintage outcomes rather than crosswalk presence, and
            # the outcomes must partition the candidate set.
            assert (df["n_vintage_candidates"] > 1).all()
            assert df["share_consistent"].between(0.0, 1.0).all()
            assert df["accounting_balanced"].all(), (
                "the vintage outcomes must partition the candidate set")
            assert (df["n_rescued"] + df["n_requires_allocation"] + df["n_unrescued"]
                    + df["n_unresolved_vintage_label"] == df["n_vintage_candidates"]).all()

        elif rel.endswith("r04_vintage_crosswalk_tract_diagnostic.csv"):
            # The per-tract diagnostic names the outcome in `category` and
            # carries the topology that decided it.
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
        """ROB3/ROB3b state the counting unit both sides were built under."""
        r03 = pd.read_csv(_canonical(
            "output", "tables", "sq1", "robustness", "r03_minimum_policy_floor.csv"))
        assert set(r03["in_force_mode"]) == {"snapshot"}
        assert set(r03["snapshot_date"]) == {"2023-12-31", "2024-12-31"}
        assert set(r03["counting_unit"]) <= {_snapshot_label(2023), _snapshot_label(2024)}
        for date, label in zip(r03["snapshot_date"], r03["counting_unit"], strict=True):
            assert label == _snapshot_label(int(str(date)[:4])), (date, label)

    def test_the_regenerated_year_label_carries_the_measured_share(self) -> None:
        """The 2023 role label follows from its measured RR 2.0 share and shows it.

        The precision follows the branch: sq1_core.rr2_year_description
        writes the share at 4 decimals when the year is fully implemented
        (share >= 09's RR2_FULL_IMPLEMENTATION_THRESHOLD, 0.999) and at 2 in
        a transition year. Under the snapshot 2023 is fully implemented
        (99.9994%), where ".2f" would claim "100.00%".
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
        """Each canonical tract file carries its year's snapshot label only."""
        name = f"fiar_tract_{REGRESSION_INCOME_BASIS}_{year}.parquet"
        actual = pd.read_parquet(_canonical("data", "processed", name))
        assert "counting_unit" in actual.columns
        values = set(actual["counting_unit"].unique())
        assert len(values) == 1, f"{name} carries {len(values)} counting units"
        assert values == {_snapshot_label(year)}

    def test_manifest_records_the_counting_unit(self) -> None:
        """The SQ1 primary manifest records the snapshot counting unit.

        It holds the mode, month-day and cancellation rule, and per year the
        resolved date, label and SQL predicate.
        """
        with open(_canonical("output", "tables", "sq1", "primary", "sq1_primary_manifest.json"),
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
# DIRECTION OF CHANGE
# =============================================================

@requires_nfip
@requires_inputs
@pytest.mark.runs_stage     # snapshot_run starts 07 -> 09
class TestSnapshotModeDirection:
    """Directional expectations that hold whatever the SQ1 estimates are.

    No exact snapshot-mode SQ1 value is asserted, because pinning one would
    turn a finding into an expectation.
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
        """Both years read as effectively fully RR 2.0-rated under the snapshot.

        Legacy-rated terms that expire early in the year are not in the
        stock.
        """
        audit = read_audit(snapshot_run).set_index("year")
        share = float(audit.loc[year, "share_policies_rr2"])
        assert share >= 0.999, f"{year}: share_policies_rr2 = {share:.6f} < 0.999"

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_tract_median_premium_rises(self, snapshot_run: str, year: int) -> None:
        """The paired tract median premium rises from window to snapshot.

        Pairing by tract isolates the definition from a change in which
        tracts are retained.
        """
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
        with open(os.path.join(snapshot_run, "output", "tables", "sq1", "primary",
                               "sq1_primary_manifest.json"), encoding="utf-8") as fh:
            manifest = json.load(fh)
        block = manifest["counting_unit"]
        assert block["in_force_mode"] == "snapshot"
        assert block["exclude_cancelled_at_snapshot"] is True
        assert block["resolved_snapshot_date"]["2024"] == "2024-12-31"
        assert "cancellationDateOfFloodPolicy" in block["sql_predicate"]["2024"]
