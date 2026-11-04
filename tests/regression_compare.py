"""Comparison primitives shared by the SQ1 and SQ2 change ledgers.

tests/test_sq1_regression.py and tests/test_sq2_regression.py compare
frozen baselines with the working tree, and a ledger licenses the changes
they find. This module decides once what counts as a change: a JSON
manifest is compared leaf by leaf outside the volatile keys, a CSV or
parquet table column by column within RTOL, and a ledger entry licenses a
key, a column or a JSON subtree.

Notes
-----
The module chooses no ledger, baseline or path; each suite keeps its own.
The leaf, column and licence functions are pure, and the diff functions
read only the two files they are given.
"""

from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

# Relative tolerance for numeric comparison. Float round-tripping through CSV
# text is exact well below this, so a larger difference is a real change.
RTOL: float = 1e-12

# =============================================================
# THE IGNORE LIST
# =============================================================
# Manifest keys, as slash-joined paths, that are not compared. A key belongs
# here for one of two reasons; every other key is compared. An entry may carry
# "[*]" where a list index stands (see _volatile_entry_matches).
#
# 1. Run-time stamps: the key differs between two runs of identical code on
#    identical inputs, so it says nothing about behaviour (/executed_utc,
#    /runtime_seconds, the input mtimes).
# 2. Blocks checked elsewhere: a ledger entry for them would be a standing
#    licence that hides drift. tests/test_environment_agreement.py checks
#    /environment of every manifest under output/ against the running
#    interpreter, and the clean-tree guard (core_io.require_clean_working_tree)
#    checks /git; the baseline and the working tree also sit at different
#    commits.
VOLATILE_MANIFEST_KEYS: tuple[str, ...] = (
    "/executed_utc",        # wall-clock time of the run
    "/runtime_seconds",     # wall-clock duration of the run
    "/git",                 # commit, branch and working-tree state
    "/environment",         # interpreter, platform and package versions
    "/provenance/inputs[*]/modified_utc",
                            # file mtime at read time: a byte-identical rewrite
                            # changes it; path, sha256 and size_bytes stay
                            # compared, and core_io.assert_producer_inputs_current
                            # re-hashes the recorded inputs
)


# =============================================================
# LICENCES
# =============================================================

def is_licensed(name: str, licensed: set[str]) -> bool:
    """Check whether a ledger entry covers one changed column or JSON key.

    Parameters
    ----------
    name : str
        Changed column name or slash-path of a JSON key.
    licensed : set of str
        Ledger entries.

    Returns
    -------
    bool
        True when an entry names `name` or a subtree containing it.

    Raises
    ------
    ValueError
        If an entry carries both "[*]" and a trailing "/*".

    Notes
    -----
    An entry ending in `/*` licenses a whole JSON subtree. A key such as
    `/outputs[7]` is a list position, and when the list changes length
    every later index differs; `/outputs/*` declares the real change (a
    different set of files) and stays scoped to that one key. An entry
    with "[*]" where a list index stands ("/inputs[*]/content_sha256")
    licenses that key at every index, and its subtree. The two forms do
    not combine: an entry such as "/inputs[*]/*" raises, because
    "/inputs[*]" already licenses that subtree.
    """
    for entry in licensed:
        if "[*]" in entry and entry.endswith("/*"):
            raise ValueError(
                f"ledger entry {entry!r} combines '[*]' with a trailing '/*', which "
                f"licenses nothing; write {entry[:-2]!r}, which licenses the subtree")
    if name in licensed:
        return True
    for entry in licensed:
        if "[*]" in entry:
            # Any list index at the [*] position, matched like the volatile
            # list.
            if _volatile_entry_matches(entry, name):
                return True
            continue
        if not entry.endswith("/*"):
            continue
        stem = entry[:-2]                       # "/outputs/*" -> "/outputs"
        # A child is reached either by a key ("/x/y") or by a list index
        # ("/x[3]"); both belong to the subtree the entry names.
        if name == stem or name.startswith(stem + "/") or name.startswith(stem + "["):
            return True
    return False


# =============================================================
# COMPARISON PRIMITIVES
# =============================================================

def _flatten(obj: object, prefix: str = "") -> dict[str, object]:
    """Flatten a JSON tree to a mapping of slash-paths to leaf values.

    Notes
    -----
    An empty dict or list is itself a leaf. Without that, a key that is
    empty, absent, filling or emptying would compare as unchanged. A
    non-empty container adds no leaf of its own; its children do.
    """
    out: dict[str, object] = {}
    if isinstance(obj, dict):
        if not obj:
            out[prefix] = {}
        for k, v in obj.items():
            out.update(_flatten(v, f"{prefix}/{k}"))
    elif isinstance(obj, list):
        if not obj:
            out[prefix] = []
        for i, v in enumerate(obj):
            out.update(_flatten(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = obj
    return out


def _is_volatile(key: str) -> bool:
    """Check whether a leaf path falls under VOLATILE_MANIFEST_KEYS."""
    return any(_volatile_entry_matches(v, key) for v in VOLATILE_MANIFEST_KEYS)


def _volatile_entry_matches(entry: str, key: str) -> bool:
    """Match one volatile-key entry against one leaf path.

    Notes
    -----
    A child is reached by a key ("/x/y") or a list index ("/x[3]"). "[*]"
    matches any "[<digits>]" at its position. No other wildcard exists:
    `_flatten` never writes a literal "*", so an entry with "/*" matches
    nothing.
    """
    if "[*]" not in entry:
        return key == entry or key.startswith(entry + "/") or key.startswith(entry + "[")
    stem = "".join(r"\[\d+\]" if part == "[*]" else re.escape(part)
                   for part in re.split(r"(\[\*\])", entry))
    return re.match(stem + r"(?:$|/|\[)", key) is not None


def _leaves_equal(a: object, b: object) -> bool:
    """Check whether two JSON leaves are equal, counting NaN as equal to NaN.

    A manifest stores NaN where a quantity does not exist, and plain `!=`
    would flag every such field as changed on every run.
    """
    if isinstance(a, float) and isinstance(b, float):
        if np.isnan(a) and np.isnan(b):
            return True
        return bool(np.isclose(a, b, rtol=RTOL, atol=0.0, equal_nan=False))
    return a == b


#: The two input lists a stage manifest carries (core_io.stage_manifest).
_INPUT_LISTS: tuple[tuple[str, ...], ...] = (("inputs",), ("provenance", "inputs"))
#: The byte-level fields of an input record that a content-identical rewrite of
#: the file is free to change.
_BYTE_FIELDS: tuple[str, ...] = ("sha256", "size_bytes")


def _drop_byte_fields_where_content_equal(old: dict, new: dict) -> None:
    """Remove byte fields from input records whose content digest agrees.

    An input record with the same content_sha256 on both sides is compared
    by content: its sha256 and size_bytes are removed from both trees.
    Only untracked intermediates carry content_sha256
    (core_io.content_digest_eligible), so a raw extract or a tracked table
    is still compared byte for byte.

    Notes
    -----
    Records are paired by path, not by position.
    """
    for keys in _INPUT_LISTS:
        lo, ln = old, new
        for k in keys:
            lo = lo.get(k) if isinstance(lo, dict) else None
            ln = ln.get(k) if isinstance(ln, dict) else None
        if not isinstance(lo, list) or not isinstance(ln, list):
            continue
        by_path = {r.get("path"): r for r in ln if isinstance(r, dict)}
        for ro in lo:
            if not isinstance(ro, dict):
                continue
            rn = by_path.get(ro.get("path"))
            if rn is None or "content_sha256" not in ro or "content_sha256" not in rn:
                continue
            if ro["content_sha256"] == rn["content_sha256"]:
                for f in _BYTE_FIELDS:
                    ro.pop(f, None)
                    rn.pop(f, None)


#: An input whose path ends like this is itself a manifest.
_MANIFEST_SUFFIX: str = "manifest.json"


def _drop_byte_fields_of_manifest_inputs(tree: dict) -> None:
    """Remove the byte fields of input records that are themselves manifests.

    A manifest records its run's time and git state, so its bytes change at
    every run even when nothing it describes moved. Read as an input of
    another manifest, it would flag that manifest after every run. Where a
    manifest is a baseline artefact it is compared key by key in its own
    right, so its digest adds nothing here.
    """
    for keys in _INPUT_LISTS:
        node = tree
        for k in keys:
            node = node.get(k) if isinstance(node, dict) else None
        if not isinstance(node, list):
            continue
        for rec in node:
            if isinstance(rec, dict) and str(rec.get("path", "")).endswith(_MANIFEST_SUFFIX):
                for field in (*_BYTE_FIELDS, "content_sha256"):
                    rec.pop(field, None)


def diff_json(old_path: str, new_path: str) -> set[str]:
    """Return the non-volatile key paths that differ between two JSON files.

    Parameters
    ----------
    old_path : str
        Baseline JSON file.
    new_path : str
        Working-tree JSON file.

    Returns
    -------
    set of str
        Slash-paths of the changed leaves. An input record with equal
        content digests is compared by content only, and an input that is
        itself a manifest by its path only.
    """
    with open(old_path, encoding="utf-8") as fh:
        old_tree = json.load(fh)
    with open(new_path, encoding="utf-8") as fh:
        new_tree = json.load(fh)
    if isinstance(old_tree, dict) and isinstance(new_tree, dict):
        _drop_byte_fields_where_content_equal(old_tree, new_tree)
        _drop_byte_fields_of_manifest_inputs(old_tree)
        _drop_byte_fields_of_manifest_inputs(new_tree)
    old = _flatten(old_tree)
    new = _flatten(new_tree)
    keys = (set(old) | set(new)) - {k for k in set(old) | set(new) if _is_volatile(k)}
    return {k for k in keys
            if not _leaves_equal(old.get(k, "<absent>"), new.get(k, "<absent>"))}


def _columns_equal(a: pd.Series, b: pd.Series) -> bool:
    """Check whether a column is unchanged."""
    if len(a) != len(b):
        return False
    if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
        av, bv = a.to_numpy(dtype=float), b.to_numpy(dtype=float)
        both_nan = np.isnan(av) & np.isnan(bv)
        close = np.isclose(av, bv, rtol=RTOL, atol=0.0, equal_nan=False)
        return bool(np.all(both_nan | close))
    av, bv = a.astype("object"), b.astype("object")
    return bool(((av == bv) | (av.isna() & bv.isna())).all())


def diff_csv(old_path: str, new_path: str, comment: str | None = None) -> set[str]:
    """Return the column names that differ between two CSV files.

    Parameters
    ----------
    old_path : str
        Baseline CSV file.
    new_path : str
        Working-tree CSV file.
    comment : str or None, optional
        Comment character passed to pandas; '#' skips a leading comment
        header, None reads every line as data.

    Returns
    -------
    set of str
        Changed, added or removed columns, or "*" when the row count
        changed.

    Notes
    -----
    A changed row count cannot be attributed to one column, so it is
    reported as the pseudo-column "*", which only a ("*",) ledger entry
    licenses: a table that gained or lost rows must be declared as a
    structural change.
    """
    old = pd.read_csv(old_path, comment=comment)
    new = pd.read_csv(new_path, comment=comment)
    changed = (set(old.columns) ^ set(new.columns))
    if len(old) != len(new):
        changed.add("*")
        return changed
    for col in set(old.columns) & set(new.columns):
        if not _columns_equal(old[col], new[col]):
            changed.add(col)
    return changed


def diff_parquet(old_path: str, new_path: str) -> set[str]:
    """Return the column names that differ between two parquet files.

    Parameters
    ----------
    old_path : str
        Baseline parquet file.
    new_path : str
        Working-tree parquet file.

    Returns
    -------
    set of str
        Changed, added or removed columns, or "*" when the row count
        changed.
    """
    old = pd.read_parquet(old_path)
    new = pd.read_parquet(new_path)
    changed = (set(old.columns) ^ set(new.columns))
    if len(old) != len(new):
        changed.add("*")
        return changed
    for col in set(old.columns) & set(new.columns):
        if not _columns_equal(old[col], new[col]):
            changed.add(col)
    return changed
