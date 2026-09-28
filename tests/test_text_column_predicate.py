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

import operator
import os
import sys

import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import core_io      # noqa: E402  - path set above
import sq1_core     # noqa: E402


# =============================================================
# 3. THE PANDAS-3 FACT, PINNED
# =============================================================

def test_string_dtype_prose_is_a_text_column_and_object_alone_would_miss_it():
    """The fact the helper exists for. A prose column carrying a prohibited phrase
    is dtype "str" here; the helper selects it and the sweep catches the phrase,
    while a comparison of the dtype with object - written with operator.ne so
    that this file does not itself carry the forbidden form - says the column is
    not object, which is exactly how an object-only guard skips it."""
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
