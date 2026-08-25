"""
COMPARE_VALUES.PY — value-level comparison primitives for the invariance tests
============================================================================
PROVENANCE
----------
Moved into `tests/` on 2026-08-25 from
`scripts/equity_2022_audit/a03_compare.py`, where they were written for the
2022 extension audit's positive control. The behaviour is unchanged; only the
home and the docstrings are new. The audit's own copy stays where it is — it is
part of a dated diagnostic whose outputs are cited, and rewriting it now would
edit the record of a run that already happened.

`53_required_future_regression_tests.md` §0 asks for exactly this move: the
primitives were demonstrated once against the shadow, and become permanent by
living beside the tests that use them.

WHY A FILE HASH IS NOT THE TEST
-------------------------------
Parquet row order, row-group boundaries, compression and writer metadata all
move while every value stays the same, so two identical analyses routinely
produce two different digests. Everything here compares VALUES:

  * row counts and column sets — the coarsest checks, and the ones that
    localise the rest;
  * key sets, with duplicate and multiplicity counts, because a 1:1 join that
    silently became 1:many is what a row count alone hides;
  * a per-column ORDER-INDEPENDENT digest: `bit_xor` over a per-row hash. The
    hash is keyed on the ROW KEY, so two rows swapping values are not hidden by
    the xor's own symmetry;
  * numeric aggregates at an explicit tolerance, because a digest can only say
    "different", never "different by 1e-12".

`53_…md` §7 is the other half of the contract: never assert a parquet file hash,
and never assert on a printed log line. Both fail for reasons unrelated to any
number, which teaches the reader to ignore them.
"""

from __future__ import annotations

import os
from typing import Iterable

import duckdb
import pandas as pd

#: Relative tolerance for aggregate comparisons. Explicit, because "identical"
#: for a float is a decision, not an observation.
FLOAT_TOL: float = 1e-9


def _q(path: str) -> str:
    return f"read_parquet('{path.replace(chr(92), '/')}')"


def columns_of(con: duckdb.DuckDBPyConnection, path: str) -> list[str]:
    return [r[0] for r in
            con.execute(f"DESCRIBE SELECT * FROM {_q(path)}").fetchall()]


def types_of(con: duckdb.DuckDBPyConnection, path: str) -> dict[str, str]:
    return {r[0]: r[1] for r in
            con.execute(f"DESCRIBE SELECT * FROM {_q(path)}").fetchall()}


def n_rows(con: duckdb.DuckDBPyConnection, path: str) -> int:
    return int(con.execute(f"SELECT COUNT(*) FROM {_q(path)}").fetchone()[0])


def key_set_diff(con: duckdb.DuckDBPyConnection, left: str, right: str,
                 key: str) -> dict[str, int]:
    """left-only / right-only / shared counts on *key*, plus duplicate counts."""
    row = con.execute(f"""
        WITH l AS (SELECT {key} AS k FROM {_q(left)}),
             r AS (SELECT {key} AS k FROM {_q(right)}),
             ld AS (SELECT k, COUNT(*) n FROM l GROUP BY 1),
             rd AS (SELECT k, COUNT(*) n FROM r GROUP BY 1)
        SELECT
            (SELECT COUNT(*) FROM ld WHERE k NOT IN (SELECT k FROM rd)),
            (SELECT COUNT(*) FROM rd WHERE k NOT IN (SELECT k FROM ld)),
            (SELECT COUNT(*) FROM ld JOIN rd USING (k)),
            (SELECT COUNT(*) FROM ld WHERE n > 1),
            (SELECT COUNT(*) FROM rd WHERE n > 1),
            (SELECT COUNT(*) FROM ld JOIN rd USING (k) WHERE ld.n <> rd.n)
    """).fetchone()
    return {"keys_left_only": int(row[0]), "keys_right_only": int(row[1]),
            "keys_shared": int(row[2]), "dup_keys_left": int(row[3]),
            "dup_keys_right": int(row[4]),
            "keys_with_different_multiplicity": int(row[5])}


def column_digest(con: duckdb.DuckDBPyConnection, path: str, key: str,
                  cols: Iterable[str]) -> dict[str, int | None]:
    """Order-independent digest per column: bit_xor of hash(key, value).

    Keying the hash on the row key means two rows that swap values are NOT
    hidden by the xor's own symmetry.
    """
    cols = list(cols)
    sel = ",\n        ".join(
        f'bit_xor(hash(CAST({key} AS VARCHAR) || \'|\' || '
        f'COALESCE(CAST("{c}" AS VARCHAR), \'<NULL>\'))) AS "{c}"' for c in cols)
    df = con.execute(f"SELECT {sel} FROM {_q(path)}").df()
    return {c: (None if pd.isna(df.iloc[0][c]) else int(df.iloc[0][c]))
            for c in cols}


def numeric_aggregates(con: duckdb.DuckDBPyConnection, path: str,
                       cols: Iterable[str]) -> pd.DataFrame:
    parts = []
    for c in cols:
        parts.append(
            f'SELECT \'{c}\' AS column, COUNT("{c}") AS n_nonnull, '
            f'SUM(CAST("{c}" AS DOUBLE)) AS sum, '
            f'MIN(CAST("{c}" AS DOUBLE)) AS min, '
            f'MAX(CAST("{c}" AS DOUBLE)) AS max, '
            f'AVG(CAST("{c}" AS DOUBLE)) AS mean '
            f"FROM {_q(path)}")
    return con.execute(" UNION ALL ".join(parts)).df()


def close(a, b, tol: float = FLOAT_TOL) -> bool:
    """Relative closeness with an absolute floor of 1, so a sum near zero does
    not demand absurd precision."""
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if pd.isna(a) and pd.isna(b):
        return True
    if pd.isna(a) or pd.isna(b):
        return False
    scale = max(abs(float(a)), abs(float(b)), 1.0)
    return abs(float(a) - float(b)) <= tol * scale


def compare_frames(left: str, right: str, key: str,
                   ignore_cols: Iterable[str] = ()) -> list[str]:
    """Compare two parquet files on values. Returns a list of FAILURES.

    An empty list means the two are value-identical on every check. Returning
    the differences rather than asserting keeps the primitive usable from a test
    that wants to report all of them at once, which is what makes a failure
    diagnosable instead of merely red.
    """
    problems: list[str] = []
    if not os.path.exists(left):
        return [f"missing: {left}"]
    if not os.path.exists(right):
        return [f"missing: {right}"]

    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='4GB'")
        con.execute("SET threads=4")

        lc, rc = columns_of(con, left), columns_of(con, right)
        if set(lc) != set(rc):
            problems.append(
                f"column set differs: left-only={sorted(set(lc) - set(rc))}, "
                f"right-only={sorted(set(rc) - set(lc))}")

        lt, rt = types_of(con, left), types_of(con, right)
        tdiff = {c: (lt[c], rt[c]) for c in set(lc) & set(rc) if lt[c] != rt[c]}
        if tdiff:
            problems.append(f"column types differ: {tdiff}")

        nl, nr = n_rows(con, left), n_rows(con, right)
        if nl != nr:
            problems.append(f"row count differs: {nl:,} vs {nr:,}")

        shared = [c for c in lc if c in rc and c not in set(ignore_cols)]
        if key not in shared:
            problems.append(f"key {key!r} absent from both sides")
            return problems

        ks = key_set_diff(con, left, right, key)
        if ks["keys_left_only"] or ks["keys_right_only"]:
            problems.append(
                f"key set on {key} differs: {ks['keys_left_only']} left-only, "
                f"{ks['keys_right_only']} right-only "
                f"(shared {ks['keys_shared']:,})")
        if ks["keys_with_different_multiplicity"]:
            problems.append(
                f"{ks['keys_with_different_multiplicity']} keys appear a "
                f"different number of times on the two sides")

        dl = column_digest(con, left, key, shared)
        dr = column_digest(con, right, key, shared)
        differing = [c for c in shared if dl[c] != dr[c]]
        if differing:
            problems.append(
                f"{len(differing)} column(s) differ by value digest: "
                + ", ".join(differing[:25]))

        numeric = [c for c in shared
                   if any(t in lt[c].upper() for t in
                          ("INT", "DOUBLE", "FLOAT", "DECIMAL", "BIGINT"))]
        if numeric:
            al = numeric_aggregates(con, left, numeric).set_index("column")
            ar = numeric_aggregates(con, right, numeric).set_index("column")
            bad = [c for c in numeric
                   if not all(close(al.loc[c, k], ar.loc[c, k])
                              for k in ("n_nonnull", "sum", "min", "max",
                                        "mean"))]
            if bad:
                problems.append(
                    f"{len(bad)} numeric column(s) differ beyond {FLOAT_TOL:g} "
                    f"relative tolerance: " + ", ".join(bad[:25]))
    finally:
        con.close()
    return problems
