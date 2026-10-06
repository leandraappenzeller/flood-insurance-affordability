"""test_regression_compare.py - the shared comparison primitives

COVERS    regression_compare (the tests/ module)
PINS      monkeypatched: VOLATILE_MANIFEST_KEYS; runs git (git history /
          working-tree state)
FIXTURES  -
DATA      synthetic only (manifests in tmp_path)
REGISTER  -

The properties of tests/regression_compare.py that the two change ledgers rely
on without asserting them literally: the boundary of a subtree licence, the
float tolerance, NaN as a value equal to itself, the two empty containers as
distinct leaves, and the shape of the volatile list's entries - what a stem, an
index wildcard and a "/*" spelling each match, and what the input-mtime entry
buys the ledgers. Each test names one property and fails on its opposite.
"""

from __future__ import annotations

import json
import math
import os

import regression_compare as rc
from regression_compare import _flatten, _leaves_equal, diff_json, is_licensed


def test_a_subtree_licence_stops_at_the_key_boundary() -> None:
    """'/k/*' licenses the key, its children and its list elements, and nothing
    whose name merely begins with the same letters."""
    assert is_licensed("/k", {"/k/*"})
    assert is_licensed("/k/a", {"/k/*"})
    assert is_licensed("/k[0]/x", {"/k/*"})
    assert not is_licensed("/kx", {"/k/*"})
    assert not is_licensed("/kx/a", {"/k/*"})


def test_floats_within_rtol_are_equal_and_beyond_it_are_not() -> None:
    """A float that differs from another by less than RTOL is the same leaf; a
    real difference is not."""
    assert _leaves_equal(1.0, 1.0 + 1e-15)
    assert not _leaves_equal(1.0, 1.1)
    assert not _leaves_equal(1.0, 1.0 + 1e-9)


def test_nan_equals_nan_in_leaves_and_in_diff_json(tmp_path) -> None:
    """NaN is a legitimate stored value, so two NaN leaves are equal and a
    manifest that carries one is unchanged against itself."""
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
    """A key whose value is null and a key that is not there are different
    leaves. diff_json fills the missing side with a sentinel that no JSON value
    equals, so the difference is reported whichever side lacks the key; a
    sentinel of None would read both sides as None and hide it."""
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
    """'[*]' in a volatile entry stands for any list index, so the input-mtime
    entry covers the first input record and the last one alike."""
    assert "/provenance/inputs[*]/modified_utc" in rc.VOLATILE_MANIFEST_KEYS
    assert rc._is_volatile("/provenance/inputs[0]/modified_utc")
    assert rc._is_volatile("/provenance/inputs[11]/modified_utc")
    assert rc._is_volatile("/provenance/inputs[1234]/modified_utc")


def test_the_input_mtime_entry_leaves_the_other_input_fields_compared() -> None:
    """Only the stamp is exempt: the same record's path, digest, size and status
    stay in the comparison, and so does the top-level /inputs digest."""
    for field in ("sha256", "path", "size_bytes", "status"):
        assert not rc._is_volatile(f"/provenance/inputs[0]/{field}"), field
    assert not rc._is_volatile("/inputs[0]/sha256")


def test_the_input_mtime_entry_is_anchored_to_provenance_inputs() -> None:
    """The anchor is load-bearing: a modified_utc under another block, or at the
    top of the tree, is not exempt."""
    assert not rc._is_volatile("/provenance/environment_files[0]/modified_utc")
    assert not rc._is_volatile("/modified_utc")
    assert not rc._is_volatile("/other/inputs[0]/modified_utc")


def test_an_entry_spelled_with_slash_star_matches_nothing(monkeypatch) -> None:
    """'/*' is the ledger's licence syntax, not the volatile list's: _flatten
    never emits a literal '*', so such an entry exempts no real leaf. The stem
    spelling of the same key is the control."""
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
    """The index wildcard is additive: the four stem entries alone, and the full
    list, give the same booleans on the same constructed paths."""
    stems = tuple(v for v in rc.VOLATILE_MANIFEST_KEYS if "[*]" not in v)
    assert stems == ("/executed_utc", "/runtime_seconds", "/git", "/environment")
    with_wildcard = {k: rc._is_volatile(k) for k in _STEM_TABLE}
    monkeypatch.setattr(rc, "VOLATILE_MANIFEST_KEYS", stems)
    stems_alone = {k: rc._is_volatile(k) for k in _STEM_TABLE}
    assert with_wildcard == _STEM_TABLE
    assert stems_alone == _STEM_TABLE


def _manifest_with_one_input(tmp_path, name, digest, stamp):
    """A manifest in the shape stage_manifest writes: the digest in the top-level
    /inputs list and again, with size, stamp and status, under /provenance."""
    record = {"path": "data/processed/x.parquet", "sha256": digest,
              "size_bytes": 7, "modified_utc": stamp, "status": "read"}
    doc = {"inputs": [{"path": record["path"], "sha256": digest}],
           "provenance": {"inputs": [record]}, "seed": 42}
    path = os.path.join(str(tmp_path), name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    return path


def test_diff_json_ignores_an_input_restamp_and_reports_an_input_digest(tmp_path) -> None:
    """What the input-mtime entry buys the ledgers: an input rewritten byte for
    byte (new stamp, same digest) is no change; a new digest still is, in both
    places the manifest records it."""
    old = _manifest_with_one_input(tmp_path, "old.json", "a" * 64, "2000-01-01T00:00:00+00:00")
    restamped = _manifest_with_one_input(tmp_path, "restamped.json", "a" * 64,
                                         "2000-01-02T00:00:00+00:00")
    rewritten = _manifest_with_one_input(tmp_path, "rewritten.json", "b" * 64,
                                         "2000-01-02T00:00:00+00:00")
    assert diff_json(old, restamped) == set()
    assert diff_json(old, rewritten) == {"/inputs[0]/sha256", "/provenance/inputs[0]/sha256"}


def _write_json(directory, name: str, obj) -> str:
    path = os.path.join(str(directory), name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
    return path


class TestEmptyContainersAreLeaves:
    """An empty dict or list is a leaf of its own, so a key that is present and
    empty, absent, filling from empty or emptying is reported under the
    container's own path and can be licensed there. The subtree licence "/k/*"
    covers the container and its elements; a bare "/k" covers the container only.
    These tests hold that on synthetic manifests; each ledger module keeps the
    footprint test that measures the rule on its own pinned manifests."""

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
# CONTENT DIGESTS OF UNTRACKED INPUTS (F-135, D4.1)
# =============================================================

def _manifest_with_content(tmp_path, name, sha, size, content):
    rec = {"path": "data/processed/x.parquet", "sha256": sha}
    prov = {"path": "data/processed/x.parquet", "sha256": sha, "size_bytes": size,
            "modified_utc": "2026-10-06T00:00:00+00:00", "status": "read"}
    if content is not None:
        rec["content_sha256"] = prov["content_sha256"] = content
    return _write_json(tmp_path, name, {"inputs": [rec], "provenance": {"inputs": [prov]}})


def test_equal_content_hides_a_byte_only_rewrite(tmp_path) -> None:
    """The CH-1 case: same content, new bytes and size - nothing is reported."""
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
    """A baseline from before content digests existed: the byte fields stay
    compared, and the new key is reported as added - the transition a ledger
    entry has to license once."""
    a = _manifest_with_content(tmp_path, "a.json", "844e", 1, None)
    b = _manifest_with_content(tmp_path, "b.json", "5e85", 1, "content-v1:aa")
    assert diff_json(a, b) == {
        "/inputs[0]/sha256", "/inputs[0]/content_sha256",
        "/provenance/inputs[0]/sha256", "/provenance/inputs[0]/content_sha256"}


def test_records_are_paired_by_path_not_position(tmp_path) -> None:
    x = {"path": "data/processed/x.parquet", "sha256": "1", "content_sha256": "content-v1:x"}
    y = {"path": "data/processed/y.parquet", "sha256": "2", "content_sha256": "content-v1:y"}
    x2 = dict(x, sha256="9")
    a = _write_json(tmp_path, "a.json", {"inputs": [x, y]})
    b = _write_json(tmp_path, "b.json", {"inputs": [x2, y]})
    assert diff_json(a, b) == set()


def test_an_index_wildcard_licence_covers_that_key_at_every_index() -> None:
    lic = {"/inputs[*]/content_sha256"}
    assert is_licensed("/inputs[0]/content_sha256", lic)
    assert is_licensed("/inputs[12]/content_sha256", lic)
    assert not is_licensed("/inputs[0]/sha256", lic)
    assert not is_licensed("/provenance/inputs[0]/content_sha256", lic)
