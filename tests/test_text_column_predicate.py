"""
TEST_TEXT_COLUMN_PREDICATE.PY - one definition of "text column" for the wording guards
=====================================================================================
PURPOSE
-------
The prohibited-wording sweeps decide which columns to read by dtype. Under pandas 3
with future.infer_string enabled, a column of prose has dtype "str" (StringDtype),
not object, so a guard written against object alone reads NO prose column and
screens nothing while passing. That defect is X-026 / finding C1 of the CL-2
closing entry in docs/decisions_sq1.md.

The repository now has ONE predicate for the question, core_io.is_text_column, and
this file keeps it that way:

  1. a SOURCE lock: no dtype-based text filter may be written anywhere else, in
     any of the forms that have been or could be used for it;
  2. a LIVENESS check on the lock's allow-list, so an exemption cannot outlive
     the code it exempts;
  3. a BEHAVIOURAL pin of the pandas-3 fact the helper exists for, so the day
     the environment makes the two predicates agree again is noticed rather
     than silently absorbed.

THE ALLOW-LIST
--------------
Entries are files, each with the reason it is exempt. No line numbers: an entry
names a file and a finding, and test 2 fails when the file no longer carries
the form, which is when the entry must go.
"""

from __future__ import annotations

import ast
import glob
import io
import operator
import os
import re
import sys
import tokenize

import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import core_io      # noqa: E402  - path set above
import sq1_core     # noqa: E402

# Every way a dtype comparison has been, or could be, used to pick "the text
# columns". The lock matches these on source with comments and docstrings removed.
BLIND_FORMS: tuple[tuple[str, str], ...] = (
    ("dtype compared with object",
     r"dtype\s*(?:==|!=|\bis\s+not\b|\bis\b)\s*(?:object\b|np\.object_?\b|[\"']O[\"']|[\"']object[\"'])"),
    ("dtype.kind compared with O",
     r"\.kind\s*(?:==|!=)\s*[\"']O[\"']"),
    ("select_dtypes used as a text filter",
     r"select_dtypes\s*\("),
    ("is_object_dtype outside the helper",
     r"is_object_dtype\s*\("),
)

# The ONE definition. Its own body is the only place is_object_dtype may appear.
HELPER_FILE = os.path.join("src", "core_io.py")
HELPER_NAME = "is_text_column"

#: file -> reason. Test 2 requires every entry to still match a form.
ALLOW_LIST: dict[str, str] = {
    os.path.join("scripts", "nri_eal_equity_audit.py"): (
        "C16: a comparison of the dtype with object decides whether to_numeric may "
        "coerce a column. "
        "Blind in the other direction under pandas 3 - a numeric column read back "
        "as str is never coerced. Recorded as finding C16; the fix is C16's, not "
        "this lock's."),
    os.path.join("src", "sq3_equity_core.py"): (
        "CARRIED to CL-3: the SQ3 wording guard spells the same predicate inline "
        "(is_object_dtype or is_string_dtype). It switches to core_io.is_text_column "
        "in CL-3; until then it is a second copy, correct but duplicated."),
}


def _scanned_files() -> list[str]:
    pats = (os.path.join(SRC, "*.py"),
            os.path.join(REPO_ROOT, "tests", "*.py"),
            os.path.join(REPO_ROOT, "scripts", "**", "*.py"))
    out: list[str] = []
    for p in pats:
        out.extend(glob.glob(p, recursive=True))
    return sorted(set(out))


def _code_only(source: str) -> str:
    """*source* with comments and docstring-position strings blanked, positions kept.

    A guard cannot live in a comment or a docstring, and this file's own docstring
    names the forbidden forms, so the scan must not read prose. Blanking rather than
    deleting keeps line numbers meaningful in the failure message.
    """
    lines = source.split("\n")
    prev_significant = None
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, SyntaxError):
        return source
    for t in toks:
        drop = False
        if t.type == tokenize.COMMENT:
            drop = True
        elif t.type == tokenize.STRING and prev_significant in (
                None, tokenize.INDENT, tokenize.DEDENT, tokenize.NEWLINE):
            drop = True              # a string in statement position: a docstring
        if t.type not in (tokenize.NL, tokenize.COMMENT):
            prev_significant = t.type
        if drop:
            (r0, c0), (r1, c1) = t.start, t.end
            for r in range(r0, r1 + 1):
                line = lines[r - 1]
                a = c0 if r == r0 else 0
                b = c1 if r == r1 else len(line)
                lines[r - 1] = line[:a] + " " * (b - a) + line[b:]
    return "\n".join(lines)


def _without_helper_body(path: str, source: str) -> str:
    """For the helper's own file, blank the helper's body so its predicate is not a hit."""
    if os.path.relpath(path, REPO_ROOT) != HELPER_FILE:
        return source
    tree = ast.parse(source)
    lines = source.split("\n")
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == HELPER_NAME:
            for r in range(node.lineno, node.end_lineno + 1):
                lines[r - 1] = ""
    return "\n".join(lines)


def _hits() -> dict[str, list[tuple[int, str, str]]]:
    """{relative path: [(line, form, text)]} for every file with at least one hit."""
    found: dict[str, list[tuple[int, str, str]]] = {}
    for path in _scanned_files():
        try:
            source = open(path, encoding="utf-8").read()
        except UnicodeDecodeError:
            continue
        code = _without_helper_body(path, _code_only(source))
        for i, line in enumerate(code.split("\n"), start=1):
            for label, pat in BLIND_FORMS:
                if re.search(pat, line):
                    rel = os.path.relpath(path, REPO_ROOT)
                    found.setdefault(rel, []).append((i, label, line.strip()))
    return found


# =============================================================
# 1. THE SOURCE LOCK
# =============================================================

def test_no_dtype_text_filter_outside_core_io():
    """Every dtype-based text filter in src, tests and scripts is either
    core_io.is_text_column or an allow-listed, named exemption."""
    offenders = {rel: hits for rel, hits in _hits().items() if rel not in ALLOW_LIST}
    lines = [f"  {rel}:{n}  [{label}]  {text}"
             for rel, hits in sorted(offenders.items()) for n, label, text in hits]
    assert not offenders, (
        "dtype-based text filters outside core_io.is_text_column (use the helper):\n"
        + "\n".join(lines))


# =============================================================
# 2. THE ALLOW-LIST STAYS LIVE
# =============================================================

def test_every_allow_list_entry_still_matches():
    """An exemption that no longer matches anything is a stale record; remove it."""
    hits = _hits()
    stale = [rel for rel in ALLOW_LIST if rel not in hits]
    assert not stale, f"allow-list entries with nothing left to exempt: {stale}"
    missing = [rel for rel in ALLOW_LIST if not os.path.exists(os.path.join(REPO_ROOT, rel))]
    assert not missing, f"allow-list names files that do not exist: {missing}"


# =============================================================
# 3. THE PANDAS-3 FACT, PINNED
# =============================================================

def test_string_dtype_prose_is_a_text_column_and_object_alone_would_miss_it():
    """The fact the helper exists for. A prose column carrying a prohibited phrase
    is dtype "str" here; the helper selects it and the sweep catches the phrase,
    while a comparison of the dtype with object - written with operator.ne so
    that this file does not itself carry the forbidden form - says the column is
    not object, which is exactly how the old guards skipped it."""
    phrase = sq1_core.PROHIBITED_ALWAYS[0]
    df = pd.DataFrame({
        "prose":  [f"the text says {phrase} here", "clean"],
        "number": [1.0, 2.0],
        "flag":   [True, None],          # bool with a missing value: object dtype
    })
    assert pd.api.types.is_string_dtype(df["prose"])
    assert operator.ne(df["prose"].dtype, object), "the environment no longer infers str"
    # The helper reads it; the number column stays out; the object column is in.
    assert core_io.is_text_column(df["prose"])
    assert not core_io.is_text_column(df["number"])
    assert core_io.is_text_column(df["flag"])
    assert core_io.text_columns(df) == ["prose", "flag"]
    # And the sweep, iterating the helper's selection, catches the phrase.
    caught = [c for c in core_io.text_columns(df)
              for v in df[c].dropna() if isinstance(v, str)
              and sq1_core.find_prohibited_wording(v)]
    assert caught == ["prose"]
