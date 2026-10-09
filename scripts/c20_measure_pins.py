"""c20_measure_pins.py - measure the pins C20 legitimately moved

PURPOSE   Prints the paste-ready FROZEN block of test_sq2_tract_inputs_frozen
          and the PINS entries of test_pass_invariance that C20 moved, measured
          with those modules' own functions.
INPUTS    the final-mode H3 panels;
          data/processed/dyn_income_group_national.csv,
          dyn_panel_unit_zone.parquet;
          output/tables/sq2/primary/threshold_h3_summary.csv
OUTPUTS   none (prints)
RUN       python scripts/c20_measure_pins.py - author's tree, after a C20
          re-run; the DuckDB version must equal DUCKDB_AT_CAPTURE
REGISTER  C20; CL-4.7

READ-ONLY. Writes nothing; prints two paste-ready blocks (CL-4.7):

  1. the FROZEN block of tests/test_sq2_tract_inputs_frozen.py, measured with
     that file's own _panel_path, _load and _digest (imported, not copied), on
     the final-mode H3 panels keyed unit_id;
  2. the PINS entries of tests/test_pass_invariance.py that C20 moved or
     created, measured with that file's own fingerprint() (imported, not
     copied): dyn_income_group_national.csv, threshold_h3_summary.csv and the
     unit x zone panel dyn_panel_unit_zone.parquet.

Importing the test modules is deliberate: the numbers pasted back are then the
numbers the tests compute, by construction. The DuckDB version must equal the
tests' DUCKDB_AT_CAPTURE (hash() and the float cast are version-specific); a
different version stops the run.

RUN (author's tree, python_course)
  python scripts/c20_measure_pins.py
"""
from __future__ import annotations

import datetime as _dt
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "tests"))
sys.path.insert(0, os.path.join(REPO_ROOT, "src"))
sys.path.insert(0, REPO_ROOT)

import duckdb  # noqa: E402
import test_pass_invariance as tpi  # noqa: E402
import test_sq2_tract_inputs_frozen as tfz  # noqa: E402

#: (project-relative path, row key) of every pass-invariance pin C20 moved or created.
PASS_INVARIANCE_TARGETS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("data/processed/dyn_income_group_national.csv", ("indicator", "group")),
    ("output/tables/sq2/primary/threshold_h3_summary.csv",
     ("threshold_variable", "outcome", "specification")),
    ("data/processed/dyn_panel_unit_zone.parquet", ("unit_id", "zone")),
)


def _head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _sha256(path: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def frozen_block() -> list[str]:
    """The paste-ready FROZEN block, measured on the final-mode H3 panels."""
    lines = ["FROZEN: dict[str, _Frozen] = {"]
    prov = []
    for outcome in sorted(tfz.FROZEN):
        path = tfz._panel_path(outcome)
        if not os.path.exists(path):
            raise SystemExit(f"STOP: {path} absent - run 10_SQ2_threshold.py --mode final")
        df = tfz._load(outcome)
        if len(df) != df["unit_id"].nunique():
            raise SystemExit(f"STOP: {outcome} panel has duplicated unit_id")
        prov.append(f"#   {outcome} {os.path.basename(path)}  {_sha256(path)}")
        lines += [
            f'    "{outcome}": _Frozen(',
            f"        n_units={len(df)},",
            f'        sha256="{tfz._digest(df)}",',
            f"        fiar_sum={float(df['fiar'].sum())!r}, "
            f"outcome_sum={float(df['outcome_value'].sum())!r},",
            f"        fiar_min={float(df['fiar'].min())!r}, "
            f"fiar_max={float(df['fiar'].max())!r},",
            f"        outcome_min={float(df['outcome_value'].min())!r}, "
            f"outcome_max={float(df['outcome_value'].max())!r}),",
        ]
    lines.append("}")
    return ["# panels (provenance only):", *prov, *lines]


def pins_block() -> list[str]:
    """The paste-ready PINS entries of the tables C20 moved."""
    lines = ["# PINS entries (tests/test_pass_invariance.py):"]
    for rel, key in PASS_INVARIANCE_TARGETS:
        path = os.path.join(REPO_ROOT, rel.replace("/", os.sep))
        if not os.path.exists(path):
            raise SystemExit(f"STOP: {rel} absent")
        got = tpi.fingerprint(path, key)
        mtime = _dt.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M:%S")
        lines += [
            f'    "{rel}": _Pin(',
            f"        key={key!r}, n_rows={got['n_rows']}, n_keys={got['n_keys']}, "
            f"n_columns={got['n_columns']},",
            f'        columns_sha256="{got["columns_sha256"]}",',
            f'        values_sha256="{got["values_sha256"]}",',
            f'        file_sha256_at_capture="{_sha256(path)}",',
            f'        mtime_at_capture="{mtime}"),',
        ]
    return lines


def main() -> None:
    """Check the DuckDB version, then print both blocks under a stamped header."""
    if duckdb.__version__ != tpi.DUCKDB_AT_CAPTURE:
        raise SystemExit(f"STOP: DuckDB {duckdb.__version__} != {tpi.DUCKDB_AT_CAPTURE}, "
                         "the version the pass-invariance pins are defined under")
    stamp = _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = [f"# c20_measure_pins.py - C20 re-pin (CL-4.7); HEAD {_head()}; "
           f"duckdb {duckdb.__version__}; python {sys.version.split()[0]}; {stamp}",
           *frozen_block(), "", *pins_block()]
    print("\n".join(out))


if __name__ == "__main__":
    main()
