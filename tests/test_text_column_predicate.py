"""Tests for core_io.is_text_column, the one text-column predicate.

The prohibited-wording sweeps choose the columns they read by dtype. Under
pandas 3 with future.infer_string, a prose column has dtype "str", not
object, so a guard that checks for object alone screens no prose column
and still passes. The test pins this pandas fact and checks that
core_io.is_text_column and sq1_core.find_prohibited_wording catch such a
column; it fails when the environment stops inferring "str".

Notes
-----
Synthetic data only.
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

import core_io  # noqa: E402  - path set above
import sq1_core  # noqa: E402

# =============================================================
# THE PANDAS-3 FACT, PINNED
# =============================================================

def test_string_dtype_prose_is_a_text_column_and_object_alone_would_miss_it():
    """Check that a "str" prose column is selected and screened.

    The dtype comparison with object uses operator.ne so that this file
    does not itself carry the form an object-only guard would use.
    """
    phrase = sq1_core.PROHIBITED_ALWAYS[0]
    df = pd.DataFrame({
        "prose":  [f"the text says {phrase} here", "clean"],
        "number": [1.0, 2.0],
        "flag":   [True, None],          # bool with a missing value: object dtype
    })
    assert pd.api.types.is_string_dtype(df["prose"])
    assert operator.ne(df["prose"].dtype, object), "the environment no longer infers str"
    assert core_io.is_text_column(df["prose"])
    assert not core_io.is_text_column(df["number"])
    assert core_io.is_text_column(df["flag"])
    caught = [c for c in df.columns if core_io.is_text_column(df[c])
              for v in df[c].dropna() if isinstance(v, str)
              and sq1_core.find_prohibited_wording(v)]
    assert caught == ["prose"]
