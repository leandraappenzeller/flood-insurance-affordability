"""Tests that adding a pass cannot move a frozen 2023/2024 number.

Each test compares a current primary-tree artefact (NFIP samples, tract
aggregates, ACS frames, SQ2 indicator panels and the SQ1 and SQ2 summary
tables) with a pin the author measured on the frozen artefacts and pasted
into PINS. A pin holds values, not file bytes, so the check fails on a
changed number and not on a rewritten file. One test also checks that the
ACS vintage registry covers every configured year.

Notes
-----
Reads data/processed and output/tables; a comparison skips with its reason
when the artefact or its pin is absent.
test_the_baseline_directory_is_declared never skips and says so when no
pin is armed. The pins live in this file rather than as
byte copies in tests/baseline/pass_invariance/, because two artefacts are
NFIP parquets of about 270 MB and 330 MB.

The value digest sums hash(row key | value) per column as an exact
HUGEINT, so it is order-independent, catches swapped values and, unlike
the bit_xor of compare_values.column_digest, a duplicated row. DuckDB's
hash() and its DOUBLE->VARCHAR cast are version-specific, so a different
DuckDB version fails with a request to re-measure. The tract-unit
treatment (07b) moved the national income-group table and the SQ2
threshold summary, whose pins were re-measured; the level artefacts must
not move.
"""

from __future__ import annotations

import hashlib
import os
import sys
from dataclasses import dataclass

import duckdb
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import core_io  # noqa: E402

#: Tracked directory with a README only; it explains where the pins live.
BASELINE_DIR = os.path.join(REPO_ROOT, "tests", "baseline", "pass_invariance")


@dataclass(frozen=True)
class _Pin:
    """Measured fingerprint of one artefact.

    Attributes
    ----------
    key : tuple of str
        Row-key columns the pin was measured on.
    n_rows : int
        Row count.
    n_keys : int
        Distinct row-key count.
    n_columns : int
        Column count.
    columns_sha256 : str
        SHA-256 over the sorted "name:TYPE" lines.
    values_sha256 : str
        SHA-256 over the sorted per-column value sums.
    file_sha256_at_capture : str
        SHA-256 of the file at capture; provenance only, never asserted.
    mtime_at_capture : str
        Modification time of the file at capture; provenance only.
    """

    key: tuple[str, ...]
    n_rows: int
    n_keys: int
    n_columns: int
    columns_sha256: str
    values_sha256: str
    file_sha256_at_capture: str
    mtime_at_capture: str


# ---- author-measured, pasted verbatim ---------------------------------------
# The author measured these pins with fingerprint() on the frozen artefacts
# (DuckDB 1.5.4). Do not edit them by hand; re-measure instead.
DUCKDB_AT_CAPTURE = "1.5.4"
PINS: dict[str, _Pin] = {
    "data/processed/nfip_sfh_analysis.parquet": _Pin(
        key=('id',), n_rows=7699152, n_keys=7699152, n_columns=30,
        columns_sha256="e88ca43d0f4db038d7ee104bf3bba94487f974c93f1feb1eb63ac434d5e56d28",
        values_sha256="fb9dda1d2df8e028c4a2c59c626b4393a22b06f0fe7d763c563651eac0826e5e",
        file_sha256_at_capture="13b2d97dee75cacfd119f2cbe725273ef538d6cc0b0065a35b2f407f9522c28a",
        mtime_at_capture="2026-09-14 17:24:56"),
    "data/processed/nfip_sfh_primary.parquet": _Pin(
        key=('id',), n_rows=9302133, n_keys=9302133, n_columns=30,
        columns_sha256="e88ca43d0f4db038d7ee104bf3bba94487f974c93f1feb1eb63ac434d5e56d28",
        values_sha256="6304ccff19689ba9aace1b980aafc1730adb5a8d3eb4e4ecded4cd7d7b577a1c",
        file_sha256_at_capture="fcb94ebb17f1d6b245969c58d46ba5f0a8a05abcea8747d879e7fc1ab574647e",
        mtime_at_capture="2026-09-14 17:18:56"),
    "data/processed/matched_tract_B19013_2023.parquet": _Pin(
        key=('fips11',), n_rows=25501, n_keys=25501, n_columns=35,
        columns_sha256="0bf96da4edb237cf48a6bdcd2f84bda4b76875124f2c7ad73774f442b2ccf646",
        values_sha256="271827f66372e601ef12a3d58be4e9ae2114cafbf6ea6a3b07bf1d0cbdb370b0",
        file_sha256_at_capture="92e06ce88063d1e5f40b11bc9bda7729e002abd1cf5613bfc55d64cf96161a4a",
        mtime_at_capture="2026-09-14 19:20:57"),
    "data/processed/matched_tract_B19013_2024.parquet": _Pin(
        key=('fips11',), n_rows=25483, n_keys=25483, n_columns=35,
        columns_sha256="0bf96da4edb237cf48a6bdcd2f84bda4b76875124f2c7ad73774f442b2ccf646",
        values_sha256="7364e14324581025debfc9ff3d5488e0cf4a9274b34496d07b28c746bf458926",
        file_sha256_at_capture="444846dfc35bf7b86faac23f03295054a384af41c7e2c0c8e52b9592f2dcaecb",
        mtime_at_capture="2026-09-14 19:21:07"),
    "data/processed/fiar_tract_B19013_2023.parquet": _Pin(
        key=('fips11',), n_rows=25501, n_keys=25501, n_columns=53,
        columns_sha256="ae036799704156243a48e5208bfdc91d115e5d738d7eadac7f55e8eaa8023052",
        values_sha256="61a15255d5b520b424e7a21c2c209f97f81e4d96d9037499ecbe66d5d6f887e2",
        file_sha256_at_capture="918119dcc1a79131e25b5c11422b726e02fd1d29f58a6145d51f47d45acf5d11",
        mtime_at_capture="2026-09-14 19:23:51"),
    "data/processed/fiar_tract_B19013_2024.parquet": _Pin(
        key=('fips11',), n_rows=25483, n_keys=25483, n_columns=53,
        columns_sha256="ae036799704156243a48e5208bfdc91d115e5d738d7eadac7f55e8eaa8023052",
        values_sha256="350c9ac2a674f21d6576683dc6b7b504336ceddcb2a05a7e0016c1999956ca52",
        file_sha256_at_capture="76f3840a734ace74d50ac2e3c175393b8f15a55285c7103b460ef229acca37ba",
        mtime_at_capture="2026-09-14 19:23:51"),
    "data/processed/acs_analysis_2023.parquet": _Pin(
        key=('fips11',), n_rows=82917, n_keys=82917, n_columns=142,
        columns_sha256="855a292f305d618c5999ed3f9600449790f0e72773dc4bd2c648412cfac5d7a1",
        values_sha256="256b69bf8f268e9da87a3c7c79f7d1910220abe75f14d8cf1e8a4e010bfcc50c",
        file_sha256_at_capture="0fff6da759613d7988243df8b313dc89d6ef39a8e27fc0aa10007825e07ab2c5",
        mtime_at_capture="2026-09-14 19:20:31"),
    "data/processed/acs_analysis_2024.parquet": _Pin(
        key=('fips11',), n_rows=82913, n_keys=82913, n_columns=142,
        columns_sha256="855a292f305d618c5999ed3f9600449790f0e72773dc4bd2c648412cfac5d7a1",
        values_sha256="bca9302456469ac32075b4f20cc57f13e945d9716a40ce5b157f00f3577f12ca",
        file_sha256_at_capture="e3c47711d3bdb50b5bc97a3b599027ba4d053404c0cefd94b8d5ba37f349c1b3",
        mtime_at_capture="2026-09-14 19:20:33"),
    "data/processed/dyn_panel_tract.parquet": _Pin(
        key=('fips11_2020',), n_rows=66597, n_keys=66597, n_columns=28,
        columns_sha256="7f4915458fbcd19f657cb6ffd34002e619121034398f3ccef35c8ddc4c8a466b",
        values_sha256="7a1793e4d252e03bc12b1f138e98e77f3b72b7f7723a85410dd71e5dbb30d939",
        file_sha256_at_capture="c6ed9751da065fed9fdeb2dfe4d1928b257f881720b7451f80d210a5772ca161",
        mtime_at_capture="2026-09-14 20:02:26"),
    # Re-measured after the tract-unit treatment.
    "data/processed/dyn_income_group_national.csv": _Pin(
        key=('indicator', 'group'), n_rows=24, n_keys=24, n_columns=14,
        columns_sha256="f4ab03a72b29728047d9d6bd3b449eac68c0f23118507597b4f7635c6f969833",
        values_sha256="dc6dac9f1e5208beed2fea5dd96afab78a21918a85479dca1dc3908d3e5ade99",
        file_sha256_at_capture="e18857ca185ca29095f5b767576b694b7d87a74428788c46dd81e031d9d95478",
        mtime_at_capture="2026-09-30 10:20:45"),
    # The unit x zone panel replaces dyn_panel_tract_zone.
    "data/processed/dyn_panel_unit_zone.parquet": _Pin(
        key=('unit_id', 'zone'), n_rows=82598, n_keys=82598, n_columns=31,
        columns_sha256="79293a900e8a32e57f6f5144acb940458f6585eeb63fc48a2bc5f9fa61419358",
        values_sha256="ef7161d00e36cf5acdfd7291f8534da15d29171aa8d67cff2ace7653673b5c7c",
        file_sha256_at_capture="c185c1e4a39fb8c7e75212b57a59b2651d0d5baf6a2be67e988a52b64fbe9abf",
        mtime_at_capture="2026-09-30 10:20:45"),
    "output/tables/sq1/primary/04_h1_summary_2024.csv": _Pin(
        key=('research_question',), n_rows=1, n_keys=1, n_columns=20,
        columns_sha256="91bfbd84b1142d74f0717f27f31aea5cb03febbc4e0d6b9b1a67618fc5c655cf",
        values_sha256="610026c5e64b6f8b26d12b6d64136145efed490fe9d165513a040b0a33d7c81e",
        file_sha256_at_capture="58230d6e0f3107300aa8e98191101c7bd19d1cee7d2ce17d8a86c05677c71000",
        mtime_at_capture="2026-10-01 10:47:18"),
    "output/tables/sq2/primary/threshold_h3_summary.csv": _Pin(
        key=('threshold_variable', 'outcome', 'specification'), n_rows=12, n_keys=12, n_columns=102,
        columns_sha256="670ac215a741cc4cea656e9c55efa1145af55601325bfacd9b8468f0d599b65f",
        values_sha256="66064a096f64765c1edd8defc29e8396702c4102107cdd63fc26084ec6676a46",
        file_sha256_at_capture="e0e116eeaf73213d4ebd49e6d56294f6a28073a5df5c3dd6012c08e4d46e34e1",
        mtime_at_capture="2026-10-28 16:36:23"),
}
# ------------------------------------------------------------------------------


# ---- verbatim from d3c_measure_pass_invariance.py -----------------------------
# The pins were measured with this code; any change makes them incomparable.
def fingerprint(path: str, key: tuple[str, ...]) -> dict[str, object]:
    """Return the shape and a SHA-256 over the values of one artefact.

    Parameters
    ----------
    path : str
        Path of a parquet or CSV file; a CSV is read with every column as
        text.
    key : tuple of str
        Row-key columns.

    Returns
    -------
    dict
        Keys n_rows, n_keys, n_columns, columns_sha256, values_sha256 and
        per_column (column name to its value sum as text).

    Raises
    ------
    KeyError
        If a key column is absent from the file.
    """
    p = path.replace("\\", "/")
    src = (f"read_parquet('{p}')" if p.endswith(".parquet")
           else f"read_csv('{p}', header=true, all_varchar=true)")
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='4GB'")
        described = con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()
        types = {r[0]: r[1] for r in described}
        missing = [k for k in key if k not in types]
        if missing:
            raise KeyError(f"key column(s) {missing} absent from {path}")
        key_sql = " || '|' || ".join(
            f"COALESCE(CAST(\"{k}\" AS VARCHAR), '<NULL>')" for k in key)
        n_rows, n_keys = con.execute(
            f"SELECT COUNT(*), COUNT(DISTINCT {key_sql}) FROM {src}").fetchone()
        names = sorted(types)
        sums = con.execute("SELECT " + ", ".join(
            f"CAST(SUM(CAST(hash({key_sql} || '|' || "
            f"COALESCE(CAST(\"{c}\" AS VARCHAR), '<NULL>')) AS HUGEINT)) AS VARCHAR)"
            for c in names) + f" FROM {src}").fetchone()
    finally:
        con.close()
    per_column = dict(zip(names, sums, strict=True))
    return {
        "n_rows": int(n_rows),
        "n_keys": int(n_keys),
        "n_columns": len(names),
        "columns_sha256": hashlib.sha256(
            "\n".join(f"{c}:{types[c]}" for c in names).encode()).hexdigest(),
        "values_sha256": hashlib.sha256(
            "\n".join(f"{c}={per_column[c]}" for c in names).encode()).hexdigest(),
        "per_column": per_column,
    }
# ---- end verbatim -------------------------------------------------------------


def _require(relpath: str, key: tuple[str, ...]) -> None:
    """Compare one artefact with its pin, or skip with the reason.

    The test skips when the pin or the artefact is absent and fails when
    the DuckDB version differs from the one at capture.

    Parameters
    ----------
    relpath : str
        Artefact path relative to the repository root, as keyed in PINS.
    key : tuple of str
        Row-key columns; must equal the pin's key.
    """
    pin = PINS.get(relpath)
    if pin is None:
        pytest.skip(
            f"no pin for {relpath}: the author's d3c measurement has not been "
            f"pasted into PINS. This test arms itself when it is.")
    assert pin.key == key, (
        f"{relpath}: the pin was measured on key {pin.key}, the test asks {key}")
    current = os.path.join(REPO_ROOT, relpath.replace("/", os.sep))
    if not os.path.exists(current):
        pytest.skip(f"{relpath} has not been produced by a run yet")
    if duckdb.__version__ != DUCKDB_AT_CAPTURE:
        pytest.fail(
            f"DuckDB {duckdb.__version__} differs from the version the pins were "
            f"measured with ({DUCKDB_AT_CAPTURE}); hash() and the float cast are "
            f"version-specific, so re-measure with d3c rather than read this as drift")
    got = fingerprint(current, key)
    problems = [f"{field}: pinned {getattr(pin, field)!r}, now {got[field]!r}"
                for field in ("n_rows", "n_keys", "n_columns",
                              "columns_sha256", "values_sha256")
                if got[field] != getattr(pin, field)]
    assert problems == [], (
        f"{relpath} no longer reproduces its pinned values:\n  "
        + "\n  ".join(problems)
        + "\n  (re-run d3c for the per-column sums to see which columns moved)")


# =============================================================
# 0. SAY WHEN THE RUN PROVES NOTHING
# =============================================================

def test_the_baseline_directory_is_declared():
    """Report, without skipping, when no comparison is armed."""
    assert BASELINE_DIR.startswith(REPO_ROOT)
    # Only a pin in PINS arms a comparison; nothing in the baseline
    # directory does.
    armed = bool(PINS)
    if not armed:
        print("\n  PASS-INVARIANCE TESTS ARE NOT ARMED: PINS in "
              "tests/test_pass_invariance.py is empty. Every comparison below "
              "skipped; this run proves nothing about invariance.")
    assert isinstance(armed, bool)


# =============================================================
# 1. NFIP SNAPSHOTS
# =============================================================
# The policy id is the row key of every per-column sum, so two different
# sets of the same size do not pass.

class TestNfipSnapshots:

    def test_the_analysis_sample_is_unchanged(self):
        _require("data/processed/nfip_sfh_analysis.parquet", key=("id",))

    def test_the_prefiltered_sample_is_unchanged(self):
        _require("data/processed/nfip_sfh_primary.parquet", key=("id",))


# =============================================================
# 2. TRACT AGGREGATES
# =============================================================

class TestTractAggregates:

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_matched_tract_is_unchanged(self, year):
        _require(f"data/processed/matched_tract_B19013_{year}.parquet",
                 key=("fips11",))

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_fiar_tract_is_unchanged(self, year):
        # The pins were measured on a panel that carries `fiar_level_valid`, so
        # every column is covered.
        _require(f"data/processed/fiar_tract_B19013_{year}.parquet",
                 key=("fips11",))


# =============================================================
# 3. ACS
# =============================================================

class TestAcs:

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_acs_analysis_is_unchanged(self, year):
        # The pins cover the vintage-provenance columns too.
        _require(f"data/processed/acs_analysis_{year}.parquet", key=("fips11",))

    def test_the_vintage_registry_covers_every_configured_year(self):
        """Check that a year without its own vintage raises, never defaults.

        This test needs no pin or data.
        """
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
# 4. INDICATORS
# =============================================================

class TestIndicators:

    # Neither panel has a fips11 column: dyn_panel_tract has one row per
    # fips11_2020, and the zone panel is keyed (unit_id, zone).
    def test_the_dynamic_panel_is_unchanged(self):
        _require("data/processed/dyn_panel_tract.parquet", key=("fips11_2020",))

    def test_the_zone_panel_is_unchanged(self):
        _require("data/processed/dyn_panel_unit_zone.parquet",
                 key=("unit_id", "zone"))

    def test_the_national_income_groups_are_unchanged(self):
        """Check the tercile cut points, on which every income band rests."""
        _require("data/processed/dyn_income_group_national.csv",
                 key=("indicator", "group"))


# =============================================================
# 5. FROZEN MODEL BLOCKS
# =============================================================

class TestFrozenModelBlocks:

    def test_the_sq1_h1_summary_is_unchanged(self):
        _require("output/tables/sq1/primary/04_h1_summary_2024.csv",
                 key=("research_question",))

    def test_the_sq2_threshold_summary_is_unchanged(self):
        _require("output/tables/sq2/primary/threshold_h3_summary.csv",
                 key=("threshold_variable", "outcome", "specification"))
