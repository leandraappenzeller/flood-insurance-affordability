"""Tests for the manifest comparison primitives of tests/regression_compare.py.

The two change ledgers rely on these properties without asserting them
literally: the boundary of a subtree licence, the float tolerance, NaN as
a value equal to itself, the two empty containers as distinct leaves, and
what a stem, an index wildcard and a "/*" spelling each match in the
volatile list. Each test names one property and fails on its opposite.

Notes
-----
Synthetic data only: manifests in tmp_path; some tests monkeypatch
VOLATILE_MANIFEST_KEYS.
"""

from __future__ import annotations

import json
import math
import os

import regression_compare as rc
from regression_compare import _flatten, _leaves_equal, diff_json, is_licensed


def test_a_subtree_licence_stops_at_the_key_boundary() -> None:
    """'/k/*' licenses the key, its children and its list elements only.

    A key whose name merely begins with the same letters stays unlicensed.
    """
    assert is_licensed("/k", {"/k/*"})
    assert is_licensed("/k/a", {"/k/*"})
    assert is_licensed("/k[0]/x", {"/k/*"})
    assert not is_licensed("/kx", {"/k/*"})
    assert not is_licensed("/kx/a", {"/k/*"})


def test_floats_within_rtol_are_equal_and_beyond_it_are_not() -> None:
    """Floats closer than RTOL are the same leaf; a real difference is not."""
    assert _leaves_equal(1.0, 1.0 + 1e-15)
    assert not _leaves_equal(1.0, 1.1)
    assert not _leaves_equal(1.0, 1.0 + 1e-9)


def test_nan_equals_nan_in_leaves_and_in_diff_json(tmp_path) -> None:
    """Two NaN leaves are equal, because NaN is a legitimate stored value.

    A manifest that carries one is therefore unchanged against itself.
    """
    assert _leaves_equal(float("nan"), float("nan"))
    assert not _leaves_equal(float("nan"), 1.0)
    paths = []
    for name in ("a.json", "b.json"):
        path = os.path.join(str(tmp_path), name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"v": float("nan"), "w": 1.0}, fh)
        paths.append(path)
    assert diff_json(paths[0], paths[1]) == set()
    with open(paths[0], encoding="utf-8") as fh:
        assert math.isnan(json.load(fh)["v"])


def test_a_null_leaf_differs_from_an_absent_key(tmp_path) -> None:
    """A null value and a missing key are different leaves.

    diff_json fills the missing side with a sentinel that no JSON value
    equals, so the difference shows whichever side lacks the key; a
    sentinel of None would read both sides as None and hide it.
    """
    null = _write_json(tmp_path, "null.json", {"k": None, "same": 1})
    absent = _write_json(tmp_path, "absent.json", {"same": 1})
    assert diff_json(null, absent) == {"/k"}
    assert diff_json(absent, null) == {"/k"}


def test_an_empty_list_and_an_empty_dict_are_different_leaves() -> None:
    """Both empty containers are leaves, each equal to itself and to nothing else."""
    assert _leaves_equal([], [])
    assert _leaves_equal({}, {})
    assert not _leaves_equal([], {})
    assert not _leaves_equal({}, [])


def test_an_index_wildcard_entry_matches_that_leaf_at_any_index() -> None:
    """'[*]' in a volatile entry stands for any list index.

    The input-mtime entry therefore covers every input record alike.
    """
    assert "/provenance/inputs[*]/modified_utc" in rc.VOLATILE_MANIFEST_KEYS
    assert rc._is_volatile("/provenance/inputs[0]/modified_utc")
    assert rc._is_volatile("/provenance/inputs[11]/modified_utc")
    assert rc._is_volatile("/provenance/inputs[1234]/modified_utc")


def test_the_input_mtime_entry_leaves_the_other_input_fields_compared() -> None:
    """Only the stamp is exempt, not the record's other fields.

    Path, digest, size and status stay compared, and so does the top-level
    /inputs digest.
    """
    for field in ("sha256", "path", "size_bytes", "status"):
        assert not rc._is_volatile(f"/provenance/inputs[0]/{field}"), field
    assert not rc._is_volatile("/inputs[0]/sha256")


def test_the_input_mtime_entry_is_anchored_to_provenance_inputs() -> None:
    """A modified_utc under another block or at the top is not exempt."""
    assert not rc._is_volatile("/provenance/environment_files[0]/modified_utc")
    assert not rc._is_volatile("/modified_utc")
    assert not rc._is_volatile("/other/inputs[0]/modified_utc")


def test_an_entry_spelled_with_slash_star_matches_nothing(monkeypatch) -> None:
    """A volatile entry ending in '/*' exempts no real leaf.

    '/*' is the ledgers' licence syntax, and _flatten never emits a literal
    '*'. The stem spelling of the same key is the control.
    """
    monkeypatch.setattr(rc, "VOLATILE_MANIFEST_KEYS", ("/k/*",))
    for key in ("/k", "/k/a", "/k[0]/x", "/kx"):
        assert not rc._is_volatile(key), key
    monkeypatch.setattr(rc, "VOLATILE_MANIFEST_KEYS", ("/k",))
    for key in ("/k", "/k/a", "/k[0]/x"):
        assert rc._is_volatile(key), key
    assert not rc._is_volatile("/kx")


_STEM_TABLE = {
    "/executed_utc": True, "/executed_utc/x": True,
    "/runtime_seconds": True, "/runtime_seconds_total": False,
    "/git": True, "/git/commit": True, "/git[0]": True, "/gitx": False, "/gitx/a": False,
    "/environment": True, "/environment/python_version": True, "/environments": False,
    "/provenance": False, "/provenance/inputs": False, "/provenance/inputs[0]/sha256": False,
    "/inputs[0]/sha256": False, "/seed": False, "/outputs[7]": False,
}


def test_the_stem_entries_match_exactly_what_they_matched_without_the_wildcard(monkeypatch) -> None:
    """The index wildcard leaves the stem entries' matches unchanged.

    The four stem entries alone and the full list give the same booleans on
    the same constructed paths.
    """
    stems = tuple(v for v in rc.VOLATILE_MANIFEST_KEYS if "[*]" not in v)
    assert stems == ("/executed_utc", "/runtime_seconds", "/git", "/environment")
    with_wildcard = {k: rc._is_volatile(k) for k in _STEM_TABLE}
    monkeypatch.setattr(rc, "VOLATILE_MANIFEST_KEYS", stems)
    stems_alone = {k: rc._is_volatile(k) for k in _STEM_TABLE}
    assert with_wildcard == _STEM_TABLE
    assert stems_alone == _STEM_TABLE


def _manifest_with_one_input(tmp_path, name, digest, stamp):
    """Write a manifest with one input, in the shape stage_manifest writes."""
    record = {"path": "data/processed/x.parquet", "sha256": digest,
              "size_bytes": 7, "modified_utc": stamp, "status": "read"}
    doc = {"inputs": [{"path": record["path"], "sha256": digest}],
           "provenance": {"inputs": [record]}, "seed": 42}
    path = os.path.join(str(tmp_path), name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    return path


def test_diff_json_ignores_an_input_restamp_and_reports_an_input_digest(tmp_path) -> None:
    """A restamped input is no change; a new digest is reported twice.

    An input rewritten byte for byte has a new stamp and the same digest. A
    new digest is reported in both places the manifest records it.
    """
    old = _manifest_with_one_input(tmp_path, "old.json", "a" * 64, "2000-01-01T00:00:00+00:00")
    restamped = _manifest_with_one_input(tmp_path, "restamped.json", "a" * 64,
                                         "2000-01-02T00:00:00+00:00")
    rewritten = _manifest_with_one_input(tmp_path, "rewritten.json", "b" * 64,
                                         "2000-01-02T00:00:00+00:00")
    assert diff_json(old, restamped) == set()
    assert diff_json(old, rewritten) == {"/inputs[0]/sha256", "/provenance/inputs[0]/sha256"}


def _write_json(directory, name: str, obj) -> str:
    """Write an object as JSON."""
    path = os.path.join(str(directory), name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
    return path


class TestEmptyContainersAreLeaves:
    """An empty dict or list is a leaf of its own.

    A key that is present and empty, absent, filling from empty or emptying
    is therefore reported under the container's own path. The licence
    "/k/*" covers the container and its elements; a bare "/k" covers the
    container only.
    """

    def test_an_empty_container_is_a_leaf_and_a_filled_one_is_not(self):
        flat = _flatten({"a": [], "b": {}, "c": [1], "d": {"x": {}}, "e": 0})
        assert flat == {"/a": [], "/b": {}, "/c[0]": 1, "/d/x": {}, "/e": 0}
        assert _leaves_equal([], []) and _leaves_equal({}, {})
        assert not _leaves_equal([], "<absent>") and not _leaves_equal({}, "<absent>")

    def test_present_and_empty_differs_from_absent(self, tmp_path):
        empty = _write_json(tmp_path, "empty.json", {"k": [], "same": 1})
        absent = _write_json(tmp_path, "absent.json", {"same": 1})
        assert diff_json(empty, absent) == {"/k"}
        assert diff_json(absent, empty) == {"/k"}

    def test_filling_from_empty_reports_the_container_and_its_elements(self, tmp_path):
        old = _write_json(tmp_path, "old.json", {"k": []})
        new = _write_json(tmp_path, "new.json", {"k": [{"x": 1, "y": 2}]})
        changed = diff_json(old, new)
        assert changed == {"/k", "/k[0]/x", "/k[0]/y"}
        assert all(is_licensed(c, {"/k/*"}) for c in changed)
        assert {c for c in changed if not is_licensed(c, {"/k"})} == {"/k[0]/x", "/k[0]/y"}

    def test_emptying_reports_the_container_and_its_former_elements(self, tmp_path):
        old = _write_json(tmp_path, "old.json", {"k": {"a": 1}, "m": [3]})
        new = _write_json(tmp_path, "new.json", {"k": {}, "m": []})
        changed = diff_json(old, new)
        assert changed == {"/k", "/k/a", "/m", "/m[0]"}
        assert all(is_licensed(c, {"/k/*", "/m/*"}) for c in changed)
        assert {c for c in changed if not is_licensed(c, {"/k", "/m"})} == {"/k/a", "/m[0]"}

    def test_equal_empties_are_not_a_change(self, tmp_path):
        a = _write_json(tmp_path, "a.json", {"k": [], "d": {}, "n": {"v": []}})
        b = _write_json(tmp_path, "b.json", {"k": [], "d": {}, "n": {"v": []}})
        assert diff_json(a, b) == set()

    def test_an_empty_container_under_a_volatile_key_stays_excluded(self, tmp_path):
        old = _write_json(tmp_path, "old.json", {"git": {"dirty_entries": []}, "seed": 42})
        new = _write_json(tmp_path, "new.json", {"git": {"dirty_entries": [" M x"]}, "seed": 43})
        assert diff_json(old, new) == {"/seed"}
        gone = _write_json(tmp_path, "gone.json", {"git": {}, "seed": 42})
        assert diff_json(old, gone) == set()


# =============================================================
# CONTENT DIGESTS OF UNTRACKED INPUTS
# =============================================================

def _manifest_with_content(tmp_path, name, sha, size, content):
    """Write a manifest with one input record that may carry a content digest."""
    rec = {"path": "data/processed/x.parquet", "sha256": sha}
    prov = {"path": "data/processed/x.parquet", "sha256": sha, "size_bytes": size,
            "modified_utc": "2026-10-06T00:00:00+00:00", "status": "read"}
    if content is not None:
        rec["content_sha256"] = prov["content_sha256"] = content
    return _write_json(tmp_path, name, {"inputs": [rec], "provenance": {"inputs": [prov]}})


def test_equal_content_hides_a_byte_only_rewrite(tmp_path) -> None:
    """Same content with new bytes and size reports nothing."""
    a = _manifest_with_content(tmp_path, "a.json", "844e", 20669954, "content-v1:aa")
    b = _manifest_with_content(tmp_path, "b.json", "5e85", 20669962, "content-v1:aa")
    assert diff_json(a, b) == set()


def test_changed_content_reports_content_and_bytes(tmp_path) -> None:
    a = _manifest_with_content(tmp_path, "a.json", "844e", 1, "content-v1:aa")
    b = _manifest_with_content(tmp_path, "b.json", "5e85", 2, "content-v1:bb")
    assert diff_json(a, b) == {
        "/inputs[0]/sha256", "/inputs[0]/content_sha256",
        "/provenance/inputs[0]/sha256", "/provenance/inputs[0]/size_bytes",
        "/provenance/inputs[0]/content_sha256"}


def test_a_record_without_content_on_one_side_is_compared_by_bytes(tmp_path) -> None:
    """A record without a content digest is compared by its bytes.

    The new key is reported as added, a transition a ledger entry has to
    license once.
    """
    a = _manifest_with_content(tmp_path, "a.json", "844e", 1, None)
    b = _manifest_with_content(tmp_path, "b.json", "5e85", 1, "content-v1:aa")
    assert diff_json(a, b) == {
        "/inputs[0]/sha256", "/inputs[0]/content_sha256",
        "/provenance/inputs[0]/sha256", "/provenance/inputs[0]/content_sha256"}


def test_records_are_paired_by_path_not_position(tmp_path) -> None:
    """Swapped records with equal content report only their positional keys.

    Pairing by path matches x with x2 and y with y, so no sha256 is
    reported. Pairing by position would compare x with y and report
    [0]/sha256 and [1]/sha256 as well.
    """
    x = {"path": "data/processed/x.parquet", "sha256": "1", "content_sha256": "content-v1:x"}
    y = {"path": "data/processed/y.parquet", "sha256": "2", "content_sha256": "content-v1:y"}
    x2 = dict(x, sha256="9")
    a = _write_json(tmp_path, "a.json", {"inputs": [x, y]})
    b = _write_json(tmp_path, "b.json", {"inputs": [y, x2]})
    assert diff_json(a, b) == {
        "/inputs[0]/path", "/inputs[0]/content_sha256",
        "/inputs[1]/path", "/inputs[1]/content_sha256"}


def test_a_manifest_read_as_an_input_is_compared_by_path_only(tmp_path) -> None:
    """New bytes of a manifest input report nothing; a data input's still do."""
    m_old = {"path": "output/tables/sq1/primary/sq1_primary_manifest.json",
             "sha256": "a", "size_bytes": 1}
    m_new = dict(m_old, sha256="b", size_bytes=2)
    d_old = {"path": "data/raw/x.csv", "sha256": "c", "size_bytes": 3}
    d_new = dict(d_old, sha256="d")
    a = _write_json(tmp_path, "a.json",
                    {"inputs": [m_old, d_old], "provenance": {"inputs": [m_old, d_old]}})
    b = _write_json(tmp_path, "b.json",
                    {"inputs": [m_new, d_new], "provenance": {"inputs": [m_new, d_new]}})
    assert diff_json(a, b) == {"/inputs[1]/sha256", "/provenance/inputs[1]/sha256"}


def test_an_index_wildcard_licence_covers_that_key_at_every_index() -> None:
    lic = {"/inputs[*]/content_sha256"}
    assert is_licensed("/inputs[0]/content_sha256", lic)
    assert is_licensed("/inputs[12]/content_sha256", lic)
    assert not is_licensed("/inputs[0]/sha256", lic)
    assert not is_licensed("/provenance/inputs[0]/content_sha256", lic)
