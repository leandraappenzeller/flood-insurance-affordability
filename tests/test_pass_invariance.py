"""
TEST_PASS_INVARIANCE.PY — adding a pass cannot move a frozen 2023/2024 number
============================================================================
PURPOSE
-------
The guarantee this file makes enforceable, in the words of
`output/tables/diagnostics/equity_2022_extension_audit/
53_required_future_regression_tests.md`:

    **adding 2022 cannot move a frozen 2023/2024 number.**

The audit executed every one of these once against its shadow. Here they become
permanent, as properties of artefacts, so they fail on a run rather than on a
reading.

ARMED BY THE RE-FREEZE, NOT BY THIS COMMIT
------------------------------------------
Every test below compares a CURRENT artefact against a FROZEN baseline copy. The
re-pull of 2026-08-25 replaced the NFIP extract, so the artefacts in the tree
have not yet been re-materialised and no baseline for them exists: the author's
single full run (block A) produces them, and the re-freeze captures them.

Until then each test **SKIPS WITH ITS REASON**. That is deliberate and it is the
only honest state:

  * a red test here would report "the baseline has not been captured yet",
    which is not a defect and which trains a reader to ignore the file;
  * a green test would be a lie — nothing was compared;
  * a skip with a reason says exactly what is true, and turns into a real test
    the moment `tests/baseline/` holds the frozen copies.

`test_the_baseline_directory_is_declared` never skips: if the whole file is
skipping, that one still says so, so a run cannot be read as having proved
invariance when it proved nothing.

WHAT IS COMPARED, AND WHAT IS NOT
---------------------------------
Values, via `tests/compare_values.py` — row counts, column sets, key sets,
per-column order-independent digests, numeric aggregates at 1e-9. Never a
parquet file hash and never a log line (§7 of the same document): both fail for
reasons unrelated to any number.
"""

from __future__ import annotations

import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import compare_values                                          # noqa: E402
import core_io                                                 # noqa: E402

#: Where the frozen copies live once the author's re-freeze has captured them.
BASELINE_DIR = os.path.join(REPO_ROOT, "tests", "baseline", "pass_invariance")

PROC = os.path.join(REPO_ROOT, "data", "processed")
TABLES = os.path.join(REPO_ROOT, "output", "tables")


def _pair(relpath: str) -> tuple[str, str]:
    """(current artefact, frozen baseline) for a repo-relative path."""
    return (os.path.join(REPO_ROOT, relpath),
            os.path.join(BASELINE_DIR, relpath.replace("/", os.sep)))


def _require(relpath: str, key: str, ignore_cols: tuple[str, ...] = ()) -> None:
    """Compare one artefact against its frozen copy, or skip with the reason."""
    current, frozen = _pair(relpath)
    if not os.path.exists(frozen):
        pytest.skip(
            f"no frozen baseline for {relpath}: the 2026-08-25 re-pull replaced "
            f"the NFIP extract, so the artefacts have not been re-materialised "
            f"and {os.path.relpath(BASELINE_DIR, REPO_ROOT)} is not populated. "
            f"This test arms itself at the author's re-freeze.")
    if not os.path.exists(current):
        pytest.skip(f"{relpath} has not been produced by a run yet")
    problems = compare_values.compare_frames(current, frozen, key,
                                             ignore_cols=ignore_cols)
    assert problems == [], (
        f"{relpath} no longer reproduces its frozen values:\n  "
        + "\n  ".join(problems))


# =============================================================
# 0. THE FILE MUST SAY WHEN IT IS PROVING NOTHING
# =============================================================

def test_the_baseline_directory_is_declared():
    """Never skips. If every other test here skipped, this is what a reader
    sees to know that the run proved nothing about invariance."""
    assert BASELINE_DIR.startswith(REPO_ROOT)
    # README.md DOES NOT ARM ANYTHING (X-006, 2026-09-14). The directory is
    # tracked and git cannot track an empty one, so it carries a README from the
    # moment it exists. Counting that as content would silence the warning below
    # while every comparison still skipped — the exact misreading this test
    # exists to prevent. Only a real frozen artefact arms the suite.
    armed = os.path.isdir(BASELINE_DIR) and any(
        entry.name != "README.md" for entry in os.scandir(BASELINE_DIR))
    if not armed:
        print(f"\n  PASS-INVARIANCE TESTS ARE NOT ARMED: "
              f"{os.path.relpath(BASELINE_DIR, REPO_ROOT)} holds no frozen "
              f"artefact (README.md aside). "
              f"Every comparison below skipped; this run proves nothing about "
              f"invariance. The author's re-freeze arms them.")
    assert isinstance(armed, bool)


def test_the_comparison_is_on_values_not_hashes():
    """§7: a parquet file hash is never the test."""
    source = open(os.path.join(REPO_ROOT, "tests", "compare_values.py"),
                  encoding="utf-8").read()
    assert "sha256" not in source.lower()
    assert "column_digest" in source and "numeric_aggregates" in source


# =============================================================
# 1. NFIP SNAPSHOTS  (§1)
# =============================================================
# "assert the ids, not the count. Two different sets of the same size would
# pass a count test." — the key-set check in compare_values does exactly that.

class TestNfipSnapshots:

    def test_the_analysis_sample_is_unchanged(self):
        _require("data/processed/nfip_sfh_analysis.parquet", key="id")

    def test_the_prefiltered_sample_is_unchanged(self):
        _require("data/processed/nfip_sfh_primary.parquet", key="id")


# =============================================================
# 2. TRACT AGGREGATES  (§2)
# =============================================================

class TestTractAggregates:

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_matched_tract_is_unchanged(self, year):
        _require(f"data/processed/matched_tract_B19013_{year}.parquet",
                 key="fips11")

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_fiar_tract_is_unchanged(self, year):
        # `fiar_level_valid` was added on 2026-08-25 and is a new column, not a
        # changed value; it is ignored so the check is about the numbers.
        _require(f"data/processed/fiar_tract_B19013_{year}.parquet",
                 key="fips11", ignore_cols=("fiar_level_valid",))


# =============================================================
# 3. ACS  (§3)
# =============================================================

class TestAcs:

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_acs_analysis_is_unchanged(self, year):
        # the three vintage-provenance columns are additions of 2026-08-25
        _require(f"data/processed/acs_analysis_{year}.parquet", key="fips11",
                 ignore_cols=("acs_vintage_reused", "acs_vintage_source",
                              "fiar_level_valid"))

    def test_the_vintage_registry_covers_every_configured_year(self):
        """§3, and it does NOT need a baseline: a missing year must raise,
        never default. This one is armed today."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_acs_for_invariance", os.path.join(SRC, "04_acs_data_load.py"))
        acs = importlib.util.module_from_spec(spec)
        sys.modules["_acs_for_invariance"] = acs
        spec.loader.exec_module(acs)
        for year in core_io.primary_years():
            assert acs.acs_vintage_for(year) == year
        for pair in core_io.PAIR_YEARS.values():
            for year in (pair or ()):
                if year in acs.ACS_DENOMINATOR_REUSE:
                    with pytest.raises(ValueError):
                        acs.acs_vintage_for(year)
                else:
                    assert acs.acs_vintage_for(year)


# =============================================================
# 4. INDICATORS  (§4)
# =============================================================

class TestIndicators:

    def test_the_dynamic_panel_is_unchanged(self):
        _require("data/processed/dyn_panel_tract.parquet", key="fips11")

    def test_the_zone_panel_is_unchanged(self):
        _require("data/processed/dyn_panel_tract_zone.parquet", key="fips11")

    def test_the_national_income_groups_are_unchanged(self):
        """The tercile cut points: if these move, every band in the thesis
        moves with them."""
        _require("data/processed/dyn_income_group_national.csv", key="fips11")


# =============================================================
# 5. FROZEN MODEL BLOCKS  (§5)
# =============================================================

class TestFrozenModelBlocks:

    def test_h6a_primary_margins_are_unchanged(self):
        _require("output/tables/sq3/levels/01_h6a_primary_margins_2024.csv",
                 key="margin")

    def test_h6b_primary_margins_are_unchanged(self):
        _require("output/tables/sq3/changes/"
                 "01_h6b_primary_margins_2023_2024.csv", key="margin")

    def test_the_sq1_h1_summary_is_unchanged(self):
        _require("output/tables/sq1/primary/04_h1_summary_2024.csv",
                 key="statistic")

    def test_the_sq2_threshold_summary_is_unchanged(self):
        _require("output/tables/sq2/threshold_h3_summary.csv", key="indicator")
