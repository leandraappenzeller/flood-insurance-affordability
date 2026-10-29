"""Tests that core_io.write_manifest writes LF on every platform.

On Windows a text-mode write produces CRLF while the git index holds LF,
so git status would report an unchanged manifest as modified.

Notes
-----
Synthetic data only.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "src"))

import core_io  # noqa: E402


def test_write_manifest_writes_lf_on_every_platform(tmp_path):
    """Check that a manifest is written with LF line endings, like every CSV.

    On Linux and macOS a text-mode write already gives LF, so the test can
    fail only when it runs on Windows.
    """
    path = tmp_path / "out" / "m_manifest.json"
    core_io.write_manifest(str(path), {"a": 1, "b": [1, 2]}, str(tmp_path))
    raw = path.read_bytes()
    assert b"\n" in raw and b"\r\n" not in raw
