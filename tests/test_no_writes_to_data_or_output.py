"""test_no_writes_to_data_or_output.py - the suite writes nothing there

COVERS    -
PINS      fingerprints every file under data/ and output/
FIXTURES  -
DATA      reads data/ and output/ (fingerprints only)
REGISTER  -

PURPOSE
-------
Fingerprint every file under `output/` and `data/` at the start of the pytest
session and again at the end, and fail if any of them changed.

WHY THIS EXISTS
---------------
The regression suite compares artefacts on disk against a frozen baseline. If a
test could write into `output/` or `data/`, it could make its own comparison
pass — and nothing else in the suite would notice. That is not a hypothetical
failure mode; it is the ordinary way a fixture that "just needs a temp file"
gets pointed at the processed-data directory.

This is a SAFEGUARD, not a bug fix. The existing tests were checked and none of
them writes there. The point is that the next one cannot.

HOW THE FINGERPRINT WORKS
-------------------------
`data/` alone is about 6.4 GB, so hashing every byte twice per session would
cost minutes. Instead:

  * every file contributes (size, mtime_ns) — any write updates both, and NTFS
    mtime resolution is 100 ns, so an in-place rewrite that preserves the exact
    nanosecond is not something a test can produce by accident;
  * files under FULL_HASH_MAX_BYTES also contribute a SHA-256, so every CSV,
    JSON and manifest — the artefacts the regression suite actually compares —
    is checked by content, not only by metadata.

A file that APPEARS or DISAPPEARS is also a failure: creating a stray artefact
under output/ is exactly as bad as modifying one, because the next audit will
read it as a product of the pipeline.

RUN
---
  python -m pytest tests/test_no_writes_to_data_or_output.py -v

The check is meaningful only in a full-session run; on its own it compares the
tree against itself and passes trivially.
"""

from __future__ import annotations

import hashlib
import os

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARDED_TREES: tuple[str, ...] = ("output", "data")

# Files at or below this size are hashed by content as well as by metadata.
# 8 MB covers every CSV, JSON, log and manifest in the repository; the parquets
# above it are covered by (size, mtime_ns).
FULL_HASH_MAX_BYTES: int = 8 * 1024 * 1024


def _fingerprint_tree() -> dict[str, tuple[int, int, str]]:
    """One entry per file under the guarded trees: (size, mtime_ns, digest)."""
    out: dict[str, tuple[int, int, str]] = {}
    for tree in GUARDED_TREES:
        root = os.path.join(REPO_ROOT, tree)
        if not os.path.isdir(root):
            continue
        for dirpath, _dirnames, filenames in os.walk(root):
            for name in filenames:
                path = os.path.join(dirpath, name)
                try:
                    st = os.stat(path)
                except OSError:
                    continue                       # vanished mid-walk; the
                                                   # comparison below reports it
                digest = ""
                if st.st_size <= FULL_HASH_MAX_BYTES:
                    h = hashlib.sha256()
                    try:
                        with open(path, "rb") as fh:
                            for block in iter(lambda: fh.read(1 << 20), b""):
                                h.update(block)
                        digest = h.hexdigest()
                    except OSError:
                        digest = "unreadable"
                rel = os.path.relpath(path, REPO_ROOT).replace(os.sep, "/")
                out[rel] = (int(st.st_size), int(st.st_mtime_ns), digest)
    return out


def _describe(before: dict, after: dict) -> list[str]:
    """Human-readable differences, most actionable first."""
    problems: list[str] = []
    for rel in sorted(set(after) - set(before)):
        problems.append(f"CREATED  {rel}")
    for rel in sorted(set(before) - set(after)):
        problems.append(f"DELETED  {rel}")
    for rel in sorted(set(before) & set(after)):
        b, a = before[rel], after[rel]
        if b == a:
            continue
        if b[2] and a[2] and b[2] != a[2]:
            problems.append(f"MODIFIED {rel}  (content digest changed)")
        elif b[0] != a[0]:
            problems.append(f"MODIFIED {rel}  (size {b[0]} -> {a[0]} bytes)")
        else:
            problems.append(f"TOUCHED  {rel}  (mtime changed, content unchanged)")
    return problems


def test_the_suite_did_not_write_into_output_or_data() -> None:
    """
    Compare the guarded trees against their state at TRUE session start.

    The baseline comes from conftest.pytest_sessionstart, which runs before any
    test module is collected, so this covers every test that ran before this one
    however the files were ordered. Tests that run AFTER it are covered by
    conftest.pytest_sessionfinish, which repeats the comparison at the very end
    and fails the session.
    """
    from conftest import _TREE_AT_SESSION_START

    if not _TREE_AT_SESSION_START:
        pytest.skip("no session-start fingerprint — conftest hook did not run")

    after = _fingerprint_tree()
    problems = _describe(_TREE_AT_SESSION_START, after)
    assert not problems, (
        "The test suite modified files it must only read:\n"
        + "\n".join(f"    {p}" for p in problems)
        + "\n  Tests compare artefacts against a frozen baseline; a test that "
          "can write into output/ or data/ can make its own comparison pass. "
          "Point the offending fixture at tmp_path instead.")
