"""regression_compare.py - the comparison primitives of the two change ledgers

COVERS    -
PINS      -
FIXTURES  -
DATA      -
REGISTER  -

tests/test_sq1_regression.py and tests/test_sq2_regression.py compare frozen
baselines with the working tree and let a ledger license the changes they find.
The primitives that decide WHAT COUNTS AS A CHANGE live here, once:

  * a JSON manifest is flattened to slash-paths and compared leaf by leaf
    (_flatten, _leaves_equal, diff_json), outside the keys that cannot be
    identical between two runs (VOLATILE_MANIFEST_KEYS, _is_volatile);
  * a CSV or parquet table is compared column by column within RTOL
    (_columns_equal, diff_csv, diff_parquet), a changed row count being the
    pseudo-column "*";
  * a changed key or column is licensed by a ledger entry that names it, or
    a whole JSON subtree of it (is_licensed).

Nothing here chooses a ledger, a baseline or a path. The leaf, column and
licence primitives are pure functions of their arguments and of the two
constants below; the three diff functions read the two files they are handed,
and nothing else. Each suite keeps its own ledger, baseline, artefact list and
the dispatch by artefact kind.
"""

from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

# Relative tolerance for numeric comparison. Float round-tripping through CSV
# text is exact well below this, so a difference above it is a real change,
# never formatting noise.
RTOL: float = 1e-12

# =============================================================
# THE IGNORE LIST
# =============================================================
# Manifest keys that CANNOT be identical between two runs of identical code, and
# whose difference therefore says nothing about BEHAVIOUR. Compared as
# slash-joined paths into the JSON tree. Anything not listed here IS compared.
# An entry may carry "[*]" where a list index stands; see _volatile_entry_matches.
#
# /environment is here because an interpreter difference is a fact about
# provenance, not about whether the code moved a number; a ledger entry for it
# would be a standing licence and would blind both suites to environment drift.
# The concern is SPLIT instead: the ledgers do not ask it, and
# tests/test_environment_agreement.py asks it directly, of every manifest under
# output/, against the interpreter actually running.
#
# The rule for adding to this list: a key belongs here only if two runs of
# IDENTICAL code on IDENTICAL inputs must differ in it. Anything that can be
# identical across such runs is a result and must be compared.
VOLATILE_MANIFEST_KEYS: tuple[str, ...] = (
    "/executed_utc",        # wall-clock time of the run
    "/runtime_seconds",     # wall-clock duration of the run
    "/git",                 # commit, branch and working-tree state
    "/environment",         # interpreter, platform and package versions —
                            # checked by test_environment_agreement.py instead
    "/provenance/inputs[*]/modified_utc",
                            # the modification time each input file carried
                            # on disk when the stage read it. A byte-identical
                            # rewrite of an input gives it a new stamp and
                            # changes nothing the stage computes; the record's
                            # path, sha256 and size_bytes stay compared, and
                            # core_io.assert_producer_inputs_current re-hashes
                            # the inputs a producer recorded, so the stamp is
                            # provenance, not content
)


# =============================================================
# LICENCES
# =============================================================

def is_licensed(name: str, licensed: set[str]) -> bool:
    """Whether one changed column / JSON key is covered by the ledger.

    An entry ending in `/*` licenses a whole JSON SUBTREE. That exists for one
    honest reason: a manifest key like `/outputs[7]` is a position in a list, and
    when the list changes length every later index differs. Declaring forty
    shifted indices would describe the shift rather than the change. `/outputs/*`
    says what actually happened — this run writes a different set of files — and
    is still scoped to that one key, never to the manifest as a whole.

    An entry may also carry "[*]" where a list index stands
    ("/inputs[*]/content_sha256"); it then licenses that key at every index,
    and the key's own subtree, nothing else.
    """
    if name in licensed:
        return True
    for entry in licensed:
        if "[*]" in entry and not entry.endswith("/*"):
            # "/inputs[*]/content_sha256": any list index at the [*] position,
            # the same matcher the volatile list uses (D4.1).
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
    """A JSON tree as {slash-path: leaf value}.

    An EMPTY dict or list is itself a leaf, valued by the empty container: a
    container with no children would otherwise yield no key path at all, and a
    key that is present and empty, absent, filling from empty or emptying would
    compare as unchanged. A non-empty container still contributes no leaf of its
    own; its children do."""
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
    return any(_volatile_entry_matches(v, key) for v in VOLATILE_MANIFEST_KEYS)


def _volatile_entry_matches(entry: str, key: str) -> bool:
    """One entry of VOLATILE_MANIFEST_KEYS against one leaf path.

    An entry is a subtree stem: it covers the key itself, a child reached by a
    key ("/x/y") and a child reached by a list index ("/x[3]"). An entry may
    carry "[*]" where a list index stands; it then matches any "[<digits>]" at
    that position and is otherwise the same stem. No other wildcard exists:
    _flatten writes an index as "[<digits>]" and never a literal "*", so an
    entry spelled with "/*" matches nothing.
    """
    if "[*]" not in entry:
        return key == entry or key.startswith(entry + "/") or key.startswith(entry + "[")
    stem = "".join(r"\[\d+\]" if part == "[*]" else re.escape(part)
                   for part in re.split(r"(\[\*\])", entry))
    return re.match(stem + r"(?:$|/|\[)", key) is not None


def _leaves_equal(a: object, b: object) -> bool:
    """Whether two JSON leaves are equal, counting NaN as equal to NaN.

    A manifest legitimately stores NaN where a quantity does not exist, and
    plain `!=` reports NaN != NaN, which would flag every such field as changed
    on every run.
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
    """F-135 (D4.1, 2026-10-06): an input record that carries content_sha256 on
    BOTH sides, with the same value, is compared by content: its sha256 and
    size_bytes are removed from both trees before flattening. Only untracked
    intermediates carry content_sha256 (core_io.content_digest_eligible), so a
    raw extract or a tracked table is still compared byte for byte, and a
    record whose content moved still shows its byte fields as changed.
    Records are paired by path, not by position. Mutates both trees."""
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


def diff_json(old_path: str, new_path: str) -> set[str]:
    """The set of non-volatile JSON key paths that differ. An input record whose
    content digest is equal on both sides is compared by content only
    (_drop_byte_fields_where_content_equal)."""
    with open(old_path, encoding="utf-8") as fh:
        old_tree = json.load(fh)
    with open(new_path, encoding="utf-8") as fh:
        new_tree = json.load(fh)
    if isinstance(old_tree, dict) and isinstance(new_tree, dict):
        _drop_byte_fields_where_content_equal(old_tree, new_tree)
    old = _flatten(old_tree)
    new = _flatten(new_tree)
    keys = (set(old) | set(new)) - {k for k in set(old) | set(new) if _is_volatile(k)}
    return {k for k in keys
            if not _leaves_equal(old.get(k, "<absent>"), new.get(k, "<absent>"))}


def _columns_equal(a: pd.Series, b: pd.Series) -> bool:
    """Whether one column is unchanged: numerics within RTOL, everything else
    exactly, with NaN counted as equal to NaN in both cases."""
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
    """The set of column names that differ between two CSVs.

    A changed ROW COUNT cannot be attributed to any single column, so it is
    reported as the pseudo-column "*", which only a ("*",) ledger entry can
    license. That is deliberate: a table that gained or lost rows is a
    structural change and must be declared as one.

    *comment* is handed to pandas: a suite whose baselined CSVs carry a leading
    '#' comment header reads them with comment='#'; None reads every line as
    data.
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
    """The set of column names that differ between two parquet files."""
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
