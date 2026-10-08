"""test_manifest_eol.py - manifests are written with LF on every platform

COVERS    core_io.write_manifest
PINS      -
FIXTURES  tmp_path
DATA      synthetic only
REGISTER  D4.2e

The D4 night run stopped on files whose content had not changed: on Windows a
text-mode write produces CRLF, the index holds LF, and git status reports the
difference. Every CSV has been written with LF since D4.1 (F-49); since D4.2e
the JSON manifests are too.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "src"))

import core_io  # noqa: E402


def test_write_manifest_writes_lf_on_every_platform(tmp_path):
    """A manifest is written with LF, like every CSV (F-49), so a run on
    Windows does not leave it differing from its LF index blob."""
    path = tmp_path / "out" / "m_manifest.json"
    core_io.write_manifest(str(path), {"a": 1, "b": [1, 2]}, str(tmp_path))
    raw = path.read_bytes()
    assert b"\n" in raw and b"\r\n" not in raw
