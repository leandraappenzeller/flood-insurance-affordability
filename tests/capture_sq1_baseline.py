"""Freeze the SQ1 artefacts as the regression baseline, or check them.

The script copies every artefact of the SQ1 chain (07, 09, 09b, 09d,
09e) for both income bases into tests/baseline/sq1_current/ and records
a SHA-256 for each in MANIFEST.sha256 there. tests/test_sq1_regression.py
uses the baseline to show which artefacts a later change moved.

Notes
-----
Run::

    python tests/capture_sq1_baseline.py [--check]

Without a flag the script overwrites the baseline; with --check it
compares the current artefacts with the baseline, writes nothing and
exits non-zero on any difference. It runs no analysis script, and a
pattern that matches no file is an error, so a partial run cannot be
frozen as a complete one.

The baseline has its own subdirectory because tests/baseline/tables/sq1/
and tests/baseline/data/ hold the annual-window artefacts that
tests/test_regression_counting_unit.py reproduces under
config.IN_FORCE_MODE = "window"; a snapshot-mode capture must not
overwrite them. Run logs are not captured, because they embed wall-clock
runtimes and are never byte-identical between runs.
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# core_io lives in src/lib since the restructure (fc692f2); this script runs
# outside pytest, so pytest.ini's pythonpath does not reach it.
_SRC = os.path.join(REPO_ROOT, "src", "lib")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from core_io import sha256_file  # noqa: E402 - one copy of the file digest

BASELINE_DIR = os.path.join(REPO_ROOT, "tests", "baseline", "sq1_current")
ARTEFACT_DIR = os.path.join(BASELINE_DIR, "artefacts")
MANIFEST_PATH = os.path.join(BASELINE_DIR, "MANIFEST.sha256")

# Project-relative glob patterns that define the SQ1 artefact set. Every
# pattern must match at least one file (see discover).
ARTEFACT_PATTERNS: tuple[str, ...] = (
    "output/tables/sq1/primary/*.csv",
    "output/tables/sq1/robustness/*.csv",
    "output/tables/sq1/appendix/*.csv",
    "output/tables/sq1/diagnostics/*.csv",
    "output/tables/sq1/primary/*.json",
    "output/tables/sq1/robustness/*.json",
    "output/tables/sq1/diagnostics/*.json",
    "output/tables/sq1/appendix/*.json",
    "output/tables/sq1/owner_income_B25119/primary/*.csv",
    "output/tables/sq1/owner_income_B25119/robustness/*.csv",
    "output/tables/sq1/owner_income_B25119/diagnostics/*.csv",
    "output/tables/sq1/owner_income_B25119/primary/*.json",
    "output/tables/sq1/owner_income_B25119/robustness/*.json",
    "data/processed/fiar_tract_*.parquet",
    "data/processed/matched_tract_*.parquet",
    "data/processed/fiar_sample_counts_*.csv",
    "data/processed/fiar_unmatched_tracts_*.csv",
)


def discover() -> list[str]:
    """Return every artefact path that the patterns match.

    Returns
    -------
    list of str
        Project-relative paths with forward slashes, sorted and unique.

    Raises
    ------
    FileNotFoundError
        If a pattern matches no file, which means the chain did not run to
        completion.
    """
    found: list[str] = []
    empty: list[str] = []
    for pattern in ARTEFACT_PATTERNS:
        hits = sorted(glob.glob(os.path.join(REPO_ROOT, pattern)))
        if not hits:
            empty.append(pattern)
            continue
        for h in hits:
            found.append(os.path.relpath(h, REPO_ROOT).replace(os.sep, "/"))
    if empty:
        raise FileNotFoundError(
            "No file matched these artefact pattern(s): "
            + ", ".join(empty)
            + ". Run the full SQ1 chain before capturing a baseline.")
    return sorted(set(found))


def read_manifest() -> dict[str, str]:
    """Read the frozen manifest.

    Returns
    -------
    dict
        Project-relative path mapped to its SHA-256 hex digest.

    Raises
    ------
    FileNotFoundError
        If no manifest exists.
    """
    if not os.path.exists(MANIFEST_PATH):
        raise FileNotFoundError(
            f"No baseline manifest at {MANIFEST_PATH}. "
            "Run `python tests/capture_sq1_baseline.py` to create one.")
    out: dict[str, str] = {}
    with open(MANIFEST_PATH, encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            digest, path = line.split("  ", 1)
            out[path] = digest
    return out


def capture() -> int:
    """Copy every artefact into the baseline tree and write the manifest.

    Returns
    -------
    int
        Exit code 0.
    """
    paths = discover()
    if os.path.exists(ARTEFACT_DIR):
        shutil.rmtree(ARTEFACT_DIR)
    lines: list[str] = []
    for rel in paths:
        src = os.path.join(REPO_ROOT, rel)
        dst = os.path.join(ARTEFACT_DIR, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        lines.append(f"{sha256_file(src)}  {rel}")

    os.makedirs(BASELINE_DIR, exist_ok=True)
    with open(MANIFEST_PATH, "w", encoding="utf-8") as fh:
        fh.write("# SQ1 regression baseline — SHA-256 of every frozen artefact.\n")
        fh.write("# Regenerate with: python tests/capture_sq1_baseline.py\n")
        fh.write("\n".join(lines) + "\n")
    print(f"Captured {len(lines)} artefact(s) to "
          f"{os.path.relpath(BASELINE_DIR, REPO_ROOT).replace(os.sep, '/')}")
    return 0


def check() -> int:
    """Compare the current artefacts with the frozen manifest.

    Returns
    -------
    int
        Exit code: 0 if every artefact is byte-identical, 1 if any is
        missing, added or changed.
    """
    frozen = read_manifest()
    current = {rel: sha256_file(os.path.join(REPO_ROOT, rel)) for rel in discover()}

    missing = sorted(set(frozen) - set(current))
    added = sorted(set(current) - set(frozen))
    changed = sorted(p for p in set(frozen) & set(current) if frozen[p] != current[p])

    for label, items in (("MISSING", missing), ("ADDED", added), ("CHANGED", changed)):
        for p in items:
            print(f"  {label:8s} {p}")
    if missing or added or changed:
        print(f"\n{len(missing)} missing, {len(added)} added, {len(changed)} changed.")
        return 1
    print(f"All {len(frozen)} artefact(s) byte-identical to the baseline.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true",
                        help="verify against the frozen baseline instead of re-freezing")
    args = parser.parse_args()
    sys.exit(check() if args.check else capture())
