"""test_reproducible_io.py - the D4.1 reproducibility helpers of core_io

COVERS    core_io.{table_content_digest, cached_content_digest,
          content_digest_eligible, stage_manifest, file_provenance,
          duckdb_connect, write_csv, write_table, figure_hashes, utf8_console}
PINS      -
FIXTURES  tmp_path for every file
DATA      synthetic only
REGISTER  D4.1 (F-134, F-135, F-48, F-49, F-50)

What each helper promises, each test failing on the opposite:

  * the content digest is blind to row order, column order, dtype (int vs
    float of the same value), compression and line endings, and sees a moved
    value or a renamed column;
  * the digest cache is keyed by the byte digest, and FIA_CONTENT_DIGEST_CACHE
    =off (set by conftest for the whole session) stops it from being written;
  * a manifest records content_sha256 for untracked intermediates only;
  * duckdb_connect runs single-threaded, so an aggregate over doubles gives
    the same bits every time;
  * write_csv / write_table write LF on every platform; figure_hashes hashes
    what exists; utf8_console makes a cp1252 stream print the glossary arrow.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402


def _frame(n: int = 200) -> pd.DataFrame:
    rng = np.random.default_rng(4)
    return pd.DataFrame({
        "unit_id": [f"{i:011d}" for i in range(n)],
        "n_policies": rng.integers(0, 50, n),
        "cov_sum": rng.normal(1e6, 1e5, n),
        "is_merged": rng.integers(0, 2, n).astype(bool),
        "county": pd.array([None if i % 17 == 0 else f"c{i % 9}" for i in range(n)],
                           dtype="string"),
    })


# =============================================================
# 1  THE CONTENT DIGEST
# =============================================================
class TestContentDigest:
    def test_blind_to_layout(self, tmp_path):
        df = _frame()
        a, b = tmp_path / "a.parquet", tmp_path / "b.parquet"
        df.to_parquet(a, index=False)
        shuffled = df.sample(frac=1.0, random_state=1)[list(reversed(df.columns))]
        shuffled = shuffled.assign(n_policies=shuffled["n_policies"].astype(float))
        shuffled.to_parquet(b, index=False, compression="gzip")
        assert open(a, "rb").read() != open(b, "rb").read()
        assert core_io.table_content_digest(str(a)) == core_io.table_content_digest(str(b))

    def test_sees_a_moved_value_and_a_renamed_column(self, tmp_path):
        df = _frame()
        a, b, c = (tmp_path / f"{x}.parquet" for x in "abc")
        df.to_parquet(a, index=False)
        df.assign(cov_sum=df["cov_sum"].where(df.index != 3, df["cov_sum"] + 1e-9)).to_parquet(
            b, index=False)
        df.rename(columns={"cov_sum": "cov_total"}).to_parquet(c, index=False)
        d = core_io.table_content_digest(str(a))
        assert d.startswith(core_io.CONTENT_DIGEST_VERSION + ":")
        assert core_io.table_content_digest(str(b)) != d
        assert core_io.table_content_digest(str(c)) != d

    def test_csv_line_endings_are_not_content(self, tmp_path):
        a, b = tmp_path / "a.csv", tmp_path / "b.csv"
        _frame().to_csv(a, index=False, lineterminator="\n")
        _frame().to_csv(b, index=False, lineterminator="\r\n")
        assert core_io.table_content_digest(str(a)) == core_io.table_content_digest(str(b))

    def test_binary_columns_are_digested(self, tmp_path):
        p = tmp_path / "b.parquet"
        pd.DataFrame({"id": [b"\xcd\x01", b"\x00\xff"], "x": [1.0, 2.0]}).to_parquet(p)
        assert core_io.table_content_digest(str(p)).startswith("content-v1:")

    def test_cache_is_keyed_by_the_byte_digest_and_can_be_switched_off(self, tmp_path,
                                                                      monkeypatch):
        p = tmp_path / "x.parquet"
        _frame().to_parquet(p, index=False)
        cache = tmp_path / core_io.CONTENT_DIGEST_CACHE
        monkeypatch.setenv(core_io.CONTENT_DIGEST_CACHE_ENV, "off")
        d = core_io.cached_content_digest(str(p), "sha-1")
        assert not cache.exists()
        monkeypatch.setenv(core_io.CONTENT_DIGEST_CACHE_ENV, "on")
        assert core_io.cached_content_digest(str(p), "sha-1") == d
        assert json.loads(cache.read_text())["x.parquet"]["sha256"] == "sha-1"
        # a stale entry (another byte digest) is recomputed, not trusted
        cache.write_text(json.dumps({"x.parquet": {"sha256": "sha-0",
                                                    "content_sha256": "content-v1:bogus"}}))
        assert core_io.cached_content_digest(str(p), "sha-1") == d

    @pytest.mark.parametrize("rel,eligible", [
        ("data/processed/unit_panel_2023_2024.parquet", True),
        ("data/processed/dyn_income_group_national.csv", True),
        ("pairs/2024_2025/data/processed/unit_panel_2024_2025.parquet", True),
        ("data/raw/FimaNfipPoliciesV2.parquet", False),
        ("data/reference/cpi_u_reference.csv", False),
        ("output/tables/sq2/primary/threshold_h3_summary.csv", False),
        ("data/processed/sq2_note.txt", False),
    ])
    def test_eligibility(self, rel, eligible):
        assert core_io.content_digest_eligible(rel) is eligible

    def test_the_manifest_records_content_for_intermediates_only(self, tmp_path):
        proc, raw = tmp_path / "data" / "processed", tmp_path / "data" / "raw"
        proc.mkdir(parents=True)
        raw.mkdir(parents=True)
        _frame().to_parquet(proc / "x.parquet", index=False)
        _frame().to_parquet(raw / "r.parquet", index=False)
        m = core_io.stage_manifest(
            analysis="t", script="src/t.py", base_dir=str(tmp_path),
            input_paths=[str(proc / "x.parquet"), str(raw / "r.parquet")],
            outputs=[], runtime_seconds=0.0, git={})
        by = {r["path"]: r for r in m["inputs"]}
        assert by["data/processed/x.parquet"]["content_sha256"].startswith("content-v1:")
        assert "content_sha256" not in by["data/raw/r.parquet"]
        prov = {r["path"]: r for r in m["provenance"]["inputs"]}
        assert prov["data/processed/x.parquet"]["content_sha256"] == \
            by["data/processed/x.parquet"]["content_sha256"]
        assert "content_sha256" not in prov["data/raw/r.parquet"]


# =============================================================
# 2  DETERMINISTIC DUCKDB
# =============================================================
def test_duckdb_connect_is_single_threaded_and_repeatable(tmp_path):
    rng = np.random.default_rng(9)
    n = 200_000
    p = tmp_path / "v.parquet"
    pd.DataFrame({"g": rng.integers(0, 50, n), "v": rng.normal(0, 1e6, n)}).to_parquet(p)
    q = (f"SELECT g, SUM(v) AS s, AVG(v) AS a FROM read_parquet('{p.as_posix()}') "
         "GROUP BY g ORDER BY g")
    runs = []
    for _ in range(3):
        con = core_io.duckdb_connect()
        try:
            assert con.execute("SELECT current_setting('threads')").fetchone()[0] == 1
            runs.append(con.execute(q).df())
        finally:
            con.close()
    for r in runs[1:]:
        assert r["s"].to_numpy().tobytes() == runs[0]["s"].to_numpy().tobytes()
        assert r["a"].to_numpy().tobytes() == runs[0]["a"].to_numpy().tobytes()


# =============================================================
# 3  LINE ENDINGS, FIGURE HASHES, CONSOLE
# =============================================================
def test_write_csv_and_write_table_write_lf(tmp_path):
    df = _frame(5)
    core_io.write_csv(df, str(tmp_path / "a.csv"))
    written: list[str] = []
    core_io.write_table(df, str(tmp_path / "t"), "b.csv", written, str(tmp_path))
    for f in (tmp_path / "a.csv", tmp_path / "t" / "b.csv"):
        data = f.read_bytes()
        assert b"\r\n" not in data and data.count(b"\n") == 6
    assert written == ["t/b.csv"]


def test_figure_hashes_hashes_what_exists(tmp_path):
    f = tmp_path / "output" / "figures" / "x.png"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"png")
    got = core_io.figure_hashes([str(f), str(tmp_path / "missing.png")], str(tmp_path))
    assert got == {"output/figures/x.png": hashlib.sha256(b"png").hexdigest()}


def test_utf8_console_makes_a_cp1252_stream_print_the_arrow(monkeypatch):
    buf = io.BytesIO()
    stream = io.TextIOWrapper(buf, encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", stream)
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(io.BytesIO(), encoding="cp1252"))
    core_io.utf8_console()
    print("tau-hat τ → done")
    stream.flush()
    assert "→".encode("utf-8") in buf.getvalue()


def test_utf8_console_leaves_an_unconfigurable_stream_alone(monkeypatch):
    class Plain:
        def write(self, s):
            return len(s)

        def flush(self):
            pass
    monkeypatch.setattr(sys, "stdout", Plain())
    monkeypatch.setattr(sys, "stderr", Plain())
    core_io.utf8_console()          # must not raise
