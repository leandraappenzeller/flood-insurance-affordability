"""Test that the test suite writes nothing under data/ or output/.

The regression tests compare artefacts on disk with a frozen baseline, so
a test that wrote there could make its own comparison pass. The module
fingerprints every file under output/ and data/ and fails if a file was
created, deleted or changed during the session.

Notes
-----
Reads data/ and output/ (fingerprints only). Hashing all of data/ (about
6.4 GB) twice per session would take minutes, so every file contributes
(size, mtime_ns) and only files up to FULL_HASH_MAX_BYTES also contribute
a SHA-256.

conftest.py takes the baseline at session start and repeats the
comparison at session finish. Run alone, the test compares the tree with
itself and passes trivially; it is meaningful only in a full-session run.
"""

from __future__ import annotations

import hashlib
import os

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARDED_TREES: tuple[str, ...] = ("output", "data")

# 8 MB covers every CSV, JSON, log and manifest in the repository by
# content; larger parquets are covered by (size, mtime_ns) only.
FULL_HASH_MAX_BYTES: int = 8 * 1024 * 1024


def _fingerprint_tree() -> dict[str, tuple[int, int, str]]:
    """Fingerprint every file under the guarded trees.

    Returns
    -------
    dict
        Repository-relative path mapped to (size, mtime_ns, digest). The
        digest is a SHA-256 hex string for files up to
        FULL_HASH_MAX_BYTES, "unreadable" if reading failed, and "" for
        larger files.
    """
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
                                                   # comparison reports it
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
    """List the differences between two fingerprints.

    Parameters
    ----------
    before : dict
        Fingerprint at session start, as from `_fingerprint_tree`.
    after : dict
        Fingerprint now, in the same form.

    Returns
    -------
    list of str
        One line per created, deleted, modified or touched file, in that
        order; empty when nothing changed.
    """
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
    """Compare the guarded trees with their state at session start.

    The baseline comes from conftest.pytest_sessionstart, which runs before
    any test module is collected. Tests that run after this one are covered
    by conftest.pytest_sessionfinish.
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
