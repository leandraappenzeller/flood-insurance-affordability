"""
A03_COMPARE — value-level comparison primitives for the positive control.

A FILE HASH IS NOT THE TEST. Parquet row order, row-group boundaries, compression
and writer metadata can all move while every value stays the same, and two
identical analyses can therefore produce two different digests. Everything here
compares VALUES:

  * row counts,
  * column sets,
  * key sets (left-only / right-only / shared),
  * a per-column ORDER-INDEPENDENT digest — bit_xor over a per-row hash, which
    is invariant to row order but changes if any value changes,
  * for numeric columns, aggregates with an explicit float tolerance, because a
    digest can only say "different", never "different by 1e-12".

Used by a04_positive_control.py and by the pair-invariance gate.
"""
from __future__ import annotations

import os
from typing import Iterable

import duckdb
import pandas as pd

FLOAT_TOL = 1e-9        # relative tolerance for aggregate comparisons


def _q(path: str) -> str:
    return f"read_parquet('{path.replace(chr(92), '/')}')"


def columns_of(con: duckdb.DuckDBPyConnection, path: str) -> list[str]:
    return [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {_q(path)}").fetchall()]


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
            "dup_keys_right": int(row[4]), "keys_with_different_multiplicity": int(row[5])}


def column_digest(con: duckdb.DuckDBPyConnection, path: str, key: str,
                  cols: Iterable[str]) -> dict[str, int]:
    """Order-independent digest per column: bit_xor of hash(key, value).

    Keying the hash on the row key means two rows that swap values are NOT
    hidden by the xor's own symmetry.
    """
    sel = ",\n        ".join(
        f'bit_xor(hash(CAST({key} AS VARCHAR) || \'|\' || '
        f'COALESCE(CAST("{c}" AS VARCHAR), \'<NULL>\'))) AS "{c}"' for c in cols)
    df = con.execute(f"SELECT {sel} FROM {_q(path)}").df()
    return {c: (None if pd.isna(df.iloc[0][c]) else int(df.iloc[0][c])) for c in cols}


def numeric_aggregates(con: duckdb.DuckDBPyConnection, path: str,
                       cols: Iterable[str]) -> pd.DataFrame:
    parts = []
    for c in cols:
        parts.append(
            f'SELECT \'{c}\' AS column, COUNT("{c}") AS n_nonnull, '
            f'SUM(CAST("{c}" AS DOUBLE)) AS sum, MIN(CAST("{c}" AS DOUBLE)) AS min, '
            f'MAX(CAST("{c}" AS DOUBLE)) AS max, AVG(CAST("{c}" AS DOUBLE)) AS mean '
            f"FROM {_q(path)}")
    return con.execute(" UNION ALL ".join(parts)).df()


def _close(a, b, tol: float = FLOAT_TOL) -> bool:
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


def compare_parquet(left: str, right: str, key: str, label: str,
                    con: "duckdb.DuckDBPyConnection | None" = None,
                    ignore_cols: Iterable[str] = ()) -> pd.DataFrame:
    """One comparison, returned as rows ready for the positive-control table."""
    own = con is None
    con = con or duckdb.connect()
    if own:
        con.execute("SET memory_limit='6GB'")
        con.execute("SET threads=4")
    rows: list[dict] = []

    def add(check: str, expected: object, observed: object, verdict: str,
            note: str = "") -> None:
        rows.append({"comparison": label, "check": check,
                     "expected_production": str(expected),
                     "observed_shadow": str(observed),
                     "verdict": verdict, "note": note})

    if not os.path.exists(left) or not os.path.exists(right):
        add("both files exist", os.path.exists(left), os.path.exists(right),
            "FAIL", "a missing side cannot be compared")
        return pd.DataFrame(rows)

    lc, rc = columns_of(con, left), columns_of(con, right)
    add("column set", f"{len(lc)} cols", f"{len(rc)} cols",
        "PASS" if set(lc) == set(rc) else "FAIL",
        "" if set(lc) == set(rc) else
        f"prod-only={sorted(set(lc) - set(rc))}; shadow-only={sorted(set(rc) - set(lc))}")

    lt, rt = types_of(con, left), types_of(con, right)
    tdiff = {c: (lt[c], rt[c]) for c in set(lc) & set(rc) if lt[c] != rt[c]}
    add("column types", "identical", f"{len(tdiff)} differ",
        "PASS" if not tdiff else "REVIEW", str(tdiff)[:400])

    nl, nr = n_rows(con, left), n_rows(con, right)
    add("row count", f"{nl:,}", f"{nr:,}", "PASS" if nl == nr else "FAIL")

    shared = [c for c in lc if c in rc and c not in set(ignore_cols)]
    if key in shared:
        ks = key_set_diff(con, left, right, key)
        add(f"key set on {key}", "0 left-only, 0 right-only",
            f"{ks['keys_left_only']} left-only, {ks['keys_right_only']} right-only",
            "PASS" if ks["keys_left_only"] == 0 and ks["keys_right_only"] == 0 else "FAIL",
            f"shared={ks['keys_shared']:,}; dup_prod={ks['dup_keys_left']}; "
            f"dup_shadow={ks['dup_keys_right']}; "
            f"multiplicity_diff={ks['keys_with_different_multiplicity']}")

        dl = column_digest(con, left, key, shared)
        dr = column_digest(con, right, key, shared)
        differing = [c for c in shared if dl[c] != dr[c]]
        add("per-column order-independent value digest",
            f"{len(shared)} columns identical",
            f"{len(differing)} columns differ",
            "PASS" if not differing else "FAIL",
            "" if not differing else "differing: " + ", ".join(differing[:25]))

        numeric = [c for c in shared
                   if any(t in lt[c].upper() for t in
                          ("INT", "DOUBLE", "FLOAT", "DECIMAL", "BIGINT"))]
        if numeric:
            al = numeric_aggregates(con, left, numeric).set_index("column")
            ar = numeric_aggregates(con, right, numeric).set_index("column")
            bad = [c for c in numeric
                   if not all(_close(al.loc[c, k], ar.loc[c, k])
                              for k in ("n_nonnull", "sum", "min", "max", "mean"))]
            add("numeric aggregates within 1e-9 relative tolerance",
                f"{len(numeric)} numeric columns agree",
                f"{len(bad)} disagree", "PASS" if not bad else "FAIL",
                "" if not bad else "disagreeing: " + ", ".join(bad[:25]))
    else:
        add(f"key column {key} present", "present", "absent", "REVIEW",
            "value comparison fell back to row count and column set only")

    if own:
        con.close()
    return pd.DataFrame(rows)
