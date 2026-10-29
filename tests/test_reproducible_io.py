"""Tests for the reproducibility helpers of core_io.

The content digest ignores row order, column order, int-versus-float dtype,
compression and line endings, but sees a changed value or a renamed column.
The digest caches are keyed by the byte digest, and
FIA_CONTENT_DIGEST_CACHE=off (set by conftest) stops the sidecar from being
written. The tests also pin that manifests and input records carry
content_sha256 for intermediates only, that write_csv and write_table write
LF, and the behaviour of figure_hashes, utf8_console, environment_info and
the attrition report.

Notes
-----
Synthetic data only; every file lives in tmp_path.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402


def _frame(n: int = 200) -> pd.DataFrame:
    """Build a seeded synthetic frame with mixed column types.

    Parameters
    ----------
    n : int, default 200
        Number of rows.

    Returns
    -------
    pandas.DataFrame
        String, integer, float, boolean and nullable-string columns.
    """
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
        assert Path(a).read_bytes() != Path(b).read_bytes()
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

    def test_session_cache_and_memo_spare_the_recomputation(self, tmp_path, monkeypatch):
        # Equal bytes at another path (a stage subprocess's isolated root)
        # come from the session cache; nothing is written beside either file.
        a, b = tmp_path / "a" / "x.parquet", tmp_path / "b" / "x.parquet"
        a.parent.mkdir()
        b.parent.mkdir()
        _frame().to_parquet(a, index=False)
        b.write_bytes(a.read_bytes())
        session = tmp_path / "session.json"
        monkeypatch.setenv(core_io.CONTENT_DIGEST_CACHE_ENV, "off")
        monkeypatch.setenv(core_io.CONTENT_DIGEST_SESSION_CACHE_ENV, str(session))
        monkeypatch.setattr(core_io, "_CONTENT_DIGEST_MEMO", {})
        d = core_io.cached_content_digest(str(a), "sha-1")
        assert json.loads(session.read_text()) == {".parquet:sha-1": d}

        def _no_compute(path, batch_rows=500_000):
            raise AssertionError("recomputed")
        monkeypatch.setattr(core_io, "table_content_digest", _no_compute)
        assert core_io.cached_content_digest(str(a), "sha-1") == d       # memo
        monkeypatch.setattr(core_io, "_CONTENT_DIGEST_MEMO", {})
        assert core_io.cached_content_digest(str(b), "sha-1") == d       # session
        assert not (a.parent / core_io.CONTENT_DIGEST_CACHE).exists()
        assert not (b.parent / core_io.CONTENT_DIGEST_CACHE).exists()
        # another byte digest is not served from either cache
        with pytest.raises(AssertionError, match="recomputed"):
            core_io.cached_content_digest(str(b), "sha-2")

    def test_the_session_is_seeded_from_a_sidecar_that_is_only_read(self, tmp_path,
                                                                    monkeypatch):
        proc = tmp_path / "processed"
        proc.mkdir()
        p = proc / "x.parquet"
        _frame().to_parquet(p, index=False)
        d = core_io.table_content_digest(str(p))
        sidecar = proc / core_io.CONTENT_DIGEST_CACHE
        sidecar.write_text(json.dumps({
            "x.parquet": {"sha256": "sha-1", "content_sha256": d},
            "old.parquet": {"sha256": "sha-0", "content_sha256": "md5:not-content-v1"}}))
        before = sidecar.read_bytes()
        session = tmp_path / "session.json"
        assert core_io.seed_content_digest_session(
            str(session), [str(sidecar), str(tmp_path / "missing.json")]) == 1
        assert sidecar.read_bytes() == before
        # another directory, same bytes: served from the seeded session
        other = tmp_path / "root" / "x.parquet"
        other.parent.mkdir()
        other.write_bytes(p.read_bytes())
        monkeypatch.setenv(core_io.CONTENT_DIGEST_CACHE_ENV, "off")
        monkeypatch.setenv(core_io.CONTENT_DIGEST_SESSION_CACHE_ENV, str(session))
        monkeypatch.setattr(core_io, "_CONTENT_DIGEST_MEMO", {})
        monkeypatch.setattr(core_io, "table_content_digest",
                            lambda *a, **k: pytest.fail("recomputed"))
        assert core_io.cached_content_digest(str(other), "sha-1") == d

    def test_conftest_points_the_session_cache_outside_the_tree(self):
        path = os.path.abspath(os.environ[core_io.CONTENT_DIGEST_SESSION_CACHE_ENV])
        repo = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
        try:
            inside = os.path.commonpath([path, repo]) == repo
        except ValueError:          # different drives: outside by construction
            inside = False
        assert not inside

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
# 2  LINE ENDINGS, FIGURE HASHES, CONSOLE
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
    assert "→".encode() in buf.getvalue()


def test_utf8_console_leaves_an_unconfigurable_stream_alone(monkeypatch):
    class Plain:
        def write(self, s):
            """Discard the text.

            Parameters
            ----------
            s : str
                Text to write.

            Returns
            -------
            int
                Length of `s`.
            """
            return len(s)

        def flush(self):
            """Do nothing."""
            pass
    monkeypatch.setattr(sys, "stdout", Plain())
    monkeypatch.setattr(sys, "stderr", Plain())
    core_io.utf8_console()          # must not raise


def test_environment_info_records_an_absent_package_and_raises_on_a_bug(monkeypatch):
    """Check that environment_info catches ImportError and AttributeError only."""
    import builtins
    real = builtins.__import__

    def fake(name, *args, **kwargs):
        if name == "scipy":
            raise ImportError("no scipy here")
        return real(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", fake)
    assert core_io.environment_info()["packages"]["scipy"] == "not installed"

    def broken(name, *args, **kwargs):
        if name == "scipy":
            raise RuntimeError("a bug")
        return real(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", broken)
    with pytest.raises(RuntimeError, match="a bug"):
        core_io.environment_info()


def test_attrition_report_formats_and_a_zero_start(capsys):
    """Check core_io's attrition pair, used by 03, 06, 07 and 10_SQ2_threshold.

    The formatting choices are parameters of print_attrition_report.
    """
    import pandas as pd
    log: list = []
    df = core_io.apply_filter(pd.DataFrame({"x": range(10)}),
                              pd.Series([True] * 7 + [False] * 3), "1", "keep seven", log)
    assert len(df) == 7 and log == [("1", "keep seven", 3, 7)]
    log.append(("C", "rescue adds rows", -2, 9))
    capsys.readouterr()
    core_io.print_attrition_report(log, unit="records")
    plain = capsys.readouterr().out
    assert "Starting sample: 10 records" in plain and "30.0000%" in plain
    core_io.print_attrition_report(log, removed_pct_decimals=2, signed_removed=True)
    signed = capsys.readouterr().out
    assert "30.00%" in signed and "-2" in signed and "+" not in plain.split("rescue")[1][:20]
    core_io.print_attrition_report([("1", "empty", 0, 0)], n_start=0, n_final=0)
    assert "0.00%" in capsys.readouterr().out          # no ZeroDivisionError


def test_input_record_adds_the_content_digest_for_intermediates_only(tmp_path):
    """Check that input_record digests data/processed tables, not raw files.

    09, 09b and 09e build their input records with it, and _input_record
    returns the same record.
    """
    proc, raw = tmp_path / "data" / "processed", tmp_path / "data" / "raw"
    proc.mkdir(parents=True)
    raw.mkdir(parents=True)
    _frame().to_parquet(proc / "x.parquet", index=False)
    _frame().to_parquet(raw / "r.parquet", index=False)
    rec = core_io.input_record("data/processed/x.parquet",
                               core_io.sha256_file(str(proc / "x.parquet")), str(tmp_path))
    assert rec["content_sha256"].startswith(core_io.CONTENT_DIGEST_VERSION + ":")
    assert rec == core_io._input_record(str(proc / "x.parquet"), str(tmp_path))
    raw_rec = core_io.input_record("data/raw/r.parquet", "abc", str(tmp_path))
    assert raw_rec == {"path": "data/raw/r.parquet", "sha256": "abc"}
