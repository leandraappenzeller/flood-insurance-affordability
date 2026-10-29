"""Freeze the SQ2 artefacts as the regression baseline, or check them.

The script freezes the SQ2 final artefacts (threshold tables, run
manifests, dynamic-indicator panels and national CSVs, 07b's tract-unit
manifest and the B19013 tract files) into tests/baseline/sq2_current/ and
records in MANIFEST.json what was frozen and how.
tests/test_sq2_regression.py uses the baseline to show which artefacts a
later change moved.

Notes
-----
Run::

    python tests/capture_sq2_baseline.py [--check]

Without a flag the script overwrites the baseline; with --check it
compares the current artefacts with the baseline, writes nothing and
exits non-zero on any difference. It runs no analysis script, writes
only under tests/baseline/sq2_current/, and stops if a listed artefact is
missing.

Each artefact has a strategy. `copy` byte-copies the file, so the
regression suite can compare it column by column. `hash_shape` records
only the SHA-256, the row count and the columns of the large parquet
files, which would otherwise be committed at every re-freeze; such a file
can only be compared as a whole, so a ledger entry for it can only cover
the whole file. Run logs are not captured, because they embed wall-clock
runtimes.

The baseline has its own directory because tests/baseline/tables/ and
tests/baseline/data/ hold the annual-window fixture of
tests/test_regression_counting_unit.py and sq1_current/ holds the SQ1
baseline. A citable baseline is captured in the author's environment
(Python 3.12.13, conda-forge win-64; docs/decisions_sq1.md); the manifest
records the interpreter so that another capture is recognisable.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(REPO_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from core_io import sha256_file  # noqa: E402 - one copy of the file digest

BASELINE_DIR = os.path.join(REPO_ROOT, "tests", "baseline", "sq2_current")
ARTEFACT_DIR = os.path.join(BASELINE_DIR, "artefacts")
MANIFEST_PATH = os.path.join(BASELINE_DIR, "MANIFEST.json")

# Strategy names. test_sq2_regression.py imports them and branches on them,
# so a typo cannot route an artefact into the wrong comparison.
COPY = "copy"
HASH_SHAPE = "hash_shape"

# The SQ2 artefact set, project-relative, tables first. A missing entry is an
# error, because a baseline that describes eleven of twelve artefacts would
# let the twelfth drift unnoticed.
ARTEFACTS: tuple[tuple[str, str], ...] = (
    ("output/tables/sq2/robustness/threshold_h2_year_change.csv", COPY),
    ("output/tables/sq2/primary/sq2_indicators_manifest.json", COPY),
    ("output/tables/sq2/robustness/sq2_robustness_manifest.json", COPY),
    ("output/tables/sq2/primary/threshold_h3_summary.csv", COPY),
    ("output/tables/sq2/robustness/threshold_h3_robustness.csv", COPY),
    # The primary Stage-2b confidence set (HLS grid bootstrap).
    ("output/tables/sq2/primary/threshold_h3_hls_set.csv", COPY),
    # 10_SQ2_threshold's manifest, so the inputs, digests and settings behind
    # the threshold tables are compared too.
    ("output/tables/sq2/primary/threshold_h3_manifest.json", COPY),
    ("data/processed/dyn_income_group_national.csv", COPY),
    ("data/processed/dyn_income_levels_national.csv", COPY),
    ("data/processed/dyn_decomposition_tercile_national.csv", COPY),
    ("data/processed/dyn_zone_contrast_national.csv", COPY),
    ("data/processed/dyn_panel_tract.parquet", HASH_SHAPE),
    # The CHANGE outcomes run on 07b's tract units; dyn_panel_tract.parquet
    # above is the LEVEL input. 07b's manifest records the unit rule's counts
    # (n units, merged, sizes, cross-state).
    ("data/processed/dyn_panel_unit.parquet", HASH_SHAPE),
    ("data/processed/dyn_panel_unit_zone.parquet", HASH_SHAPE),
    ("output/tables/provenance/tract_units_manifest.json", COPY),
    ("data/processed/fiar_tract_B19013_2023.parquet", HASH_SHAPE),
    ("data/processed/fiar_tract_B19013_2024.parquet", HASH_SHAPE),
)

STRATEGY: dict[str, str] = {path: how for path, how in ARTEFACTS}
COPY_ARTEFACTS: tuple[str, ...] = tuple(p for p, how in ARTEFACTS if how == COPY)
HASH_SHAPE_ARTEFACTS: tuple[str, ...] = tuple(p for p, how in ARTEFACTS if how == HASH_SHAPE)


def parquet_shape(path: str) -> tuple[int, list[str]]:
    """Return the row count and column names of a parquet file.

    The function reads only the footer metadata, so a large `hash_shape`
    file is described without loading it.

    Parameters
    ----------
    path : str
        Path of the parquet file.

    Returns
    -------
    n_rows : int
        Row count.
    columns : list of str
        Column names in schema order.
    """
    import pyarrow.parquet as pq
    handle = pq.ParquetFile(path)
    return int(handle.metadata.num_rows), [field.name for field in handle.schema_arrow]


def environment_info() -> tuple[dict[str, object], str]:
    """Describe the Python environment of the capture.

    The function uses core_io.environment_info, which every run manifest
    under output/ uses, so the baseline's environment block is comparable
    with a run's. This module already imports core_io at load time, so the
    sys/platform fallback is not reached in practice.

    Returns
    -------
    env : dict
        Environment description.
    source : str
        Where the description came from.
    """
    src = os.path.join(REPO_ROOT, "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    try:
        import core_io
        return core_io.environment_info(), "core_io.environment_info"
    except (ImportError, AttributeError) as exc:  # an unimportable core_io only
        return ({"python_version": sys.version.split()[0],
                 "platform": platform.platform()},
                f"sys+platform fallback ({type(exc).__name__})")


def git_info() -> dict[str, object]:
    """Record the commit of the capture and whether the tree was clean.

    A baseline from a dirty tree corresponds to no commit, so the state is
    recorded. The baseline directory is excluded from the dirty check: it is
    this script's output, and counting it would make `working_tree_dirty`
    always true.

    Returns
    -------
    dict
        Commit, branch, `working_tree_dirty` and the dirty entries; commit,
        branch and the flag are None, with an error message, if git fails.
    """
    def _run(*args: str) -> str:
        return subprocess.run(("git",) + args, cwd=REPO_ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    baseline_rel = os.path.relpath(BASELINE_DIR, REPO_ROOT).replace(os.sep, "/")
    try:
        status = _run("status", "--porcelain")
        entries = [line for line in status.splitlines()
                   if baseline_rel not in line.replace("\\", "/")]
        return {
            "commit": _run("rev-parse", "HEAD"),
            "branch": _run("rev-parse", "--abbrev-ref", "HEAD"),
            "working_tree_dirty": bool(entries),
            "dirty_entries": entries,
            "excluded_from_dirty_check": baseline_rel,
        }
    except (OSError, subprocess.CalledProcessError) as exc:   # git absent or failing
        return {"commit": None, "branch": None, "working_tree_dirty": None,
                "error": f"{type(exc).__name__}: {exc}"}


def verify_present() -> None:
    """Check that every listed artefact exists.

    Raises
    ------
    FileNotFoundError
        If any artefact is missing; the message lists all missing ones, not
        only the first.
    """
    missing = [path for path, _ in ARTEFACTS
               if not os.path.isfile(os.path.join(REPO_ROOT, path))]
    if missing:
        raise FileNotFoundError(
            "The SQ2 baseline cannot be captured — these artefact(s) are absent:\n"
            + "\n".join(f"    {m}" for m in missing)
            + "\nRun the SQ2 chain (10_SQ2_indicators, 10_SQ2_threshold, "
              "10b_SQ2_robustness) before capturing a baseline.")


def describe(path: str) -> dict[str, object]:
    """Build the manifest record of one artefact according to its strategy.

    Parameters
    ----------
    path : str
        Project-relative path, a key of STRATEGY.

    Returns
    -------
    dict
        Strategy and SHA-256, plus the byte size for `copy` or the row
        count and columns for `hash_shape`.
    """
    absolute = os.path.join(REPO_ROOT, path)
    how = STRATEGY[path]
    record: dict[str, object] = {"strategy": how, "sha256": sha256_file(absolute)}
    if how == COPY:
        record["bytes"] = os.path.getsize(absolute)
    else:
        rows, columns = parquet_shape(absolute)
        record["n_rows"] = rows
        record["n_columns"] = len(columns)
        record["columns"] = columns
    return record


def clear_artefact_dir() -> None:
    """Delete every file under `artefacts/`, tolerating undeletable folders.

    The repository lives in a OneDrive folder whose sync client holds
    transient handles on directories. shutil.rmtree would remove the files
    and then fail on os.rmdir, leaving a half-deleted baseline that looks
    complete. Only the files must go: an empty leftover directory carries
    no stale artefact, and `capture` writes into it. The function retries
    each file briefly and ignores directories it cannot remove.

    Raises
    ------
    PermissionError
        If a file survives every attempt, because the next capture would
        then mix two runs.
    """
    if not os.path.exists(ARTEFACT_DIR):
        return
    stubborn: list[str] = []
    for root, dirs, files in os.walk(ARTEFACT_DIR, topdown=False):
        for name in files:
            target = os.path.join(root, name)
            for attempt in range(4):
                try:
                    os.chmod(target, 0o666)      # a read-only flag is the other cause
                    os.remove(target)
                    break
                except PermissionError:
                    if attempt == 3:
                        stubborn.append(target)
                    else:
                        time.sleep(0.25)
        for name in dirs:
            with contextlib.suppress(OSError):   # empty and harmless
                os.rmdir(os.path.join(root, name))
    with contextlib.suppress(OSError):
        os.rmdir(ARTEFACT_DIR)
    if stubborn:
        raise PermissionError(
            "Could not delete these frozen artefact file(s), so the baseline would "
            "end up a mixture of two runs:\n"
            + "\n".join(f"    {os.path.relpath(f, REPO_ROOT)}" for f in stubborn)
            + "\nClose anything holding them (OneDrive sync, an editor, "
              "Explorer) and re-run. Nothing has been written.")


def capture() -> int:
    """Freeze the baseline and write its manifest.

    Returns
    -------
    int
        Exit code 0.
    """
    verify_present()
    # Read the git state before writing anything, so it describes the tree
    # the artefacts came from.
    git = git_info()
    clear_artefact_dir()

    records: dict[str, object] = {}
    for path, how in ARTEFACTS:
        records[path] = describe(path)
        if how == COPY:
            destination = os.path.join(ARTEFACT_DIR, path)
            os.makedirs(os.path.dirname(destination), exist_ok=True)
            shutil.copy2(os.path.join(REPO_ROOT, path), destination)

    env, env_source = environment_info()
    manifest = {
        "baseline": "sq2_current",
        "purpose": ("frozen SQ2 final artefacts; the change ledger that reads them "
                    "is tests/test_sq2_regression.py"),
        "captured_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "git": git,
        "environment": env,
        "environment_source": env_source,
        "strategies": {
            COPY: "byte-copied into artefacts/; compared column by column",
            HASH_SHAPE: ("not copied; compared by SHA-256 and (rows, columns). A "
                         "ledger entry for one of these can only be a whole-file "
                         "licence."),
        },
        "artefacts": records,
    }
    os.makedirs(BASELINE_DIR, exist_ok=True)
    with open(MANIFEST_PATH, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, sort_keys=False)
        fh.write("\n")

    copied = sum(1 for _, how in ARTEFACTS if how == COPY)
    hashed = len(ARTEFACTS) - copied
    print(f"Captured {len(ARTEFACTS)} artefact(s) to "
          f"{os.path.relpath(BASELINE_DIR, REPO_ROOT).replace(os.sep, '/')}")
    print(f"  {copied} byte-copied, {hashed} recorded as SHA-256 + shape")
    print(f"  python {env.get('python_version')} via {env_source}")
    print(f"  commit {git.get('commit')}")
    return 0


def check() -> int:
    """Compare the current artefacts with the frozen manifest.

    Returns
    -------
    int
        Exit code: 0 if every artefact matches, 1 otherwise.

    Raises
    ------
    FileNotFoundError
        If no manifest exists.
    """
    if not os.path.exists(MANIFEST_PATH):
        raise FileNotFoundError(
            f"No baseline manifest at {MANIFEST_PATH}. "
            "Run `python tests/capture_sq2_baseline.py` to create one.")
    with open(MANIFEST_PATH, encoding="utf-8") as fh:
        frozen = json.load(fh)["artefacts"]

    problems: list[str] = []
    for path, _ in ARTEFACTS:
        absolute = os.path.join(REPO_ROOT, path)
        if not os.path.isfile(absolute):
            problems.append(f"  MISSING  {path}")
            continue
        if path not in frozen:
            problems.append(f"  ADDED    {path} (not in the frozen manifest)")
            continue
        current = describe(path)
        for key in ("sha256", "n_rows", "n_columns", "columns", "bytes"):
            if key in frozen[path] and frozen[path][key] != current.get(key):
                problems.append(f"  CHANGED  {path} :: {key}")
    for path in frozen:
        if path not in STRATEGY:
            problems.append(f"  DROPPED  {path} (frozen but no longer listed)")

    for line in problems:
        print(line)
    if problems:
        print(f"\n{len(problems)} difference(s) against the frozen baseline.")
        return 1
    print(f"All {len(ARTEFACTS)} artefact(s) match the frozen baseline.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true",
                        help="verify against the frozen baseline instead of re-freezing")
    args = parser.parse_args()
    sys.exit(check() if args.check else capture())
