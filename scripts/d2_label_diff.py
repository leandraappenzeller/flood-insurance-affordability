"""d2_label_diff.py - a text-only re-capture moved no number

PURPOSE   Compares every modified result CSV with its committed version and
          says, per file, whether anything other than text moved.
INPUTS    the CSVs under output/tables/ (and pairs/<pair>/output/tables/) that
          git reports as modified; their HEAD versions
OUTPUTS   none (prints; exit 0 = text only)
RUN       python scripts/d2_label_diff.py [--max-text N] [--quiet] - after a
          text-only stage re-run, before the re-capture
REGISTER  D2

PURPOSE
-------
D2 (2026-10-01) moved the labels, footnotes and CSV text of the stages onto
src/labels.py. The rule of that batch is TEXT ONLY: no number, row, column or
file structure may change. After the author re-runs the touched stages, this
script compares every modified result table with its committed version and
says, per file, whether anything other than text moved.

WHAT IT COMPARES
----------------
Every *.csv under output/tables/ and pairs/<pair>/output/tables/ that
`git diff --name-only HEAD` reports as modified. For each file it reads the
committed bytes (`git show HEAD:<path>`) and the working copy, splits off the
'#' comment lines (compared as text) and parses the rest with the csv module:

  rows      same number of data rows
  columns   same column names in the same order; a name may differ only if
            the pair is listed in RENAMES below (printed on every run; empty
            for D2)
  numbers   every cell that parses as a float in BOTH versions must be EXACTLY
            equal after parsing (NaN equals NaN); a cell that parses in one
            version and not in the other is a numeric difference (a type flip)
  text      every other cell that differs is listed with its row key (the
            first column), its column, and the old and new value

Exit status 1 on any numeric difference, row-count change or column change not
covered by RENAMES; 0 otherwise. Text differences alone never fail - they are
what a D2 re-capture is supposed to produce.

NOT COVERED: JSON manifests (for example 15's provenance.json, 09d's appendix
manifest), parquet files and figures. Untracked files are not compared.

READ-ONLY. It runs git read commands only, writes nothing and imports no project
module. Non-ASCII text (the glossary's tau-hat and arrow) is printed escaped, so
a cp1252 console cannot stop it.

RUN   python scripts/d2_label_diff.py [--max-text N] [--quiet]
"""

from __future__ import annotations

import argparse
import csv
import io
import math
import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: (path, old column name) -> new column name. A rename is allowed only if it
#: is listed here; D2 renames nothing.
RENAMES: dict[tuple[str, str], str] = {}

TABLE_PATH = re.compile(r"^(output/tables/|pairs/[^/]+/output/tables/).*\.csv$")


def git(*args: str) -> bytes:
    """Run git in the repository and return its stdout."""
    return subprocess.run(["git", "-C", REPO_ROOT, *args], check=True,
                          capture_output=True).stdout


def modified_tables() -> list[str]:
    """The result tables git reports as modified against HEAD."""
    names = git("diff", "--name-only", "HEAD").decode("utf-8").splitlines()
    return sorted(n for n in names if TABLE_PATH.match(n)
                  and os.path.exists(os.path.join(REPO_ROOT, n)))


def split(raw: bytes) -> tuple[list[str], list[list[str]]]:
    """('#' comment lines, parsed csv rows) of one file."""
    text = raw.decode("utf-8-sig")
    lines = text.splitlines()
    comments = [ln for ln in lines if ln.startswith("#")]
    body = "\n".join(ln for ln in lines if not ln.startswith("#"))
    return comments, list(csv.reader(io.StringIO(body)))


def as_float(cell: str) -> float | None:
    """The cell as a float, or None when it is not a number."""
    try:
        return float(cell)
    except ValueError:
        return None


def same_number(a: float, b: float) -> bool:
    """Equal, counting two NaNs as equal."""
    return (math.isnan(a) and math.isnan(b)) or a == b


def show(value: str, width: int = 140) -> str:
    """The value as ascii(), cut to *width* characters."""
    out = ascii(value)
    return out if len(out) <= width else out[:width - 3] + "..."


def compare(path: str, max_text: int, quiet: bool) -> bool:
    """Print the report of one file; True when no numeric/shape difference."""
    old_c, old = split(git("show", f"HEAD:{path}"))
    with open(os.path.join(REPO_ROOT, path), "rb") as fh:
        new_c, new = split(fh.read())
    ok = True
    problems: list[str] = []
    text_diffs: list[str] = []

    if old_c != new_c:
        text_diffs.append(f"    '#' comment block differs ({len(old_c)} -> {len(new_c)} lines)")
    if not old or not new:
        problems.append("empty file on one side")
        ok = False
    else:
        h_old, h_new = old[0], new[0]
        mapped = [RENAMES.get((path, c), c) for c in h_old]
        cols_equal = mapped == h_new
        if not cols_equal:
            problems.append(f"columns differ: {len(h_old)} -> {len(h_new)}; "
                            f"first difference at "
                            f"{next((i for i, (a, b) in enumerate(zip(mapped, h_new, strict=False))
                                     if a != b), min(len(h_old), len(h_new)))}")
            ok = False
        rows_equal = len(old) == len(new)
        if not rows_equal:
            problems.append(f"rows differ: {len(old) - 1} -> {len(new) - 1}")
            ok = False
        n_num = 0
        if cols_equal and rows_equal:
            for r, (ro, rn) in enumerate(zip(old[1:], new[1:], strict=True), start=1):
                if len(ro) != len(rn):
                    problems.append(f"row {r}: {len(ro)} -> {len(rn)} cells")
                    ok = False
                    continue
                key = ro[0] if ro else ""
                for c, (a, b) in enumerate(zip(ro, rn, strict=True)):
                    if a == b:
                        continue
                    fa, fb = as_float(a), as_float(b)
                    if fa is not None and fb is not None:
                        if not same_number(fa, fb):
                            n_num += 1
                            ok = False
                            if n_num <= 20:
                                problems.append(f"NUMBER row {r} ({show(key, 40)}) "
                                                f"{h_new[c]}: {a} -> {b}")
                        continue
                    if (fa is None) != (fb is None) and (a.strip() or b.strip()):
                        n_num += 1
                        ok = False
                        if n_num <= 20:
                            problems.append(f"TYPE FLIP row {r} ({show(key, 40)}) "
                                            f"{h_new[c]}: {show(a, 60)} -> {show(b, 60)}")
                        continue
                    text_diffs.append(f"    row {r} ({show(key, 40)}) {h_new[c]}:\n"
                                      f"      old {show(a)}\n      new {show(b)}")
            if n_num > 20:
                problems.append(f"... {n_num - 20} further numeric difference(s)")
        numbers = ((n_num == 0) if cols_equal and rows_equal
                   else "not compared (shape differs)")
        print(f"\n{path}\n  rows equal: {rows_equal}   columns equal: {cols_equal}   "
              f"numeric cells equal: {numbers}   text cells differing: "
              f"{sum(1 for t in text_diffs if t.startswith('    row'))}")
    for p in problems:
        print(f"  !! {p}")
    if not quiet:
        for t in text_diffs[:max_text]:
            print(t)
        if len(text_diffs) > max_text:
            print(f"    ... {len(text_diffs) - max_text} further text difference(s)")
    return ok


def main() -> int:
    """Compare every modified table with HEAD: numbers must not move."""
    parser = argparse.ArgumentParser(description="D2: numbers unchanged, text may move.")
    parser.add_argument("--max-text", type=int, default=50,
                        help="text differences listed per file (default 50)")
    parser.add_argument("--quiet", action="store_true",
                        help="per-file summary and problems only, no text listing")
    args = parser.parse_args()
    print(f"RENAMES ({len(RENAMES)}): "
          + (", ".join(f"{p}:{o}->{n}" for (p, o), n in RENAMES.items()) or "none"))
    paths = modified_tables()
    print(f"modified tables under output/tables and pairs/*/output/tables: {len(paths)}")
    failed = [p for p in paths if not compare(p, args.max_text, args.quiet)]
    print(f"\n{len(paths) - len(failed)} of {len(paths)} file(s) numerically identical.")
    if failed:
        print("NUMERIC OR SHAPE DIFFERENCE in:")
        for p in failed:
            print(f"  {p}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
