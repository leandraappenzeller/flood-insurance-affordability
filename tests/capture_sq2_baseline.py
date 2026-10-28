"""capture_sq2_baseline.py - freezes the SQ2 regression baseline

COVERS    core_io.sha256_file, core_io.environment_info
PINS      writes tests/baseline/sq2_current (MANIFEST.json, artefacts/); runs
          git (commit and clean state)
FIXTURES  -
DATA      reads the SQ2 artefacts in output/ and data/processed (author-run
          script, not collected)
REGISTER  C20; CL-1; CL-4.7; D-RULE; D9; X-019; D3.5 (A-2)

D3.5 (2026-10-05, A-2): diagnostics/sq2_collinearity_by_regime.csv left the
artefact set, the frozen baseline and git tracking; no stage has written it
since 2026-08-10. sha256_file is core_io's. The text below is kept as written.

PURPOSE
-------
Freeze every artefact the SQ2 script family produces into
`tests/baseline/sq2_current/` and record what was frozen, and how, in
`tests/baseline/sq2_current/MANIFEST.json`, so that
`tests/test_sq2_regression.py` can prove which artefacts a later change did and
did not move.

WHY `sq2_current/` AND NOT `tests/baseline/` DIRECTLY
----------------------------------------------------
`tests/baseline/tables/` and `tests/baseline/data/` are ALREADY OCCUPIED by the
pre-correction annual-window fixture that `tests/test_regression_counting_unit.py`
reproduces under `config.IN_FORCE_MODE = "window"`, and `tests/baseline/sq1_current/`
is the SQ1 change-ledger baseline. Neither is touched here. The SQ2 baseline gets
its own directory beside them, on the same reasoning that produced `sq1_current/`:
a baseline that shares a directory with a different fixture cannot be re-frozen
without destroying the other one.

TWO STRATEGIES, DECLARED PER ARTEFACT
-------------------------------------
`copy`        the file is byte-copied into `artefacts/` and its SHA-256 recorded.
              The regression suite then compares it column by column, so a change
              is attributable to named columns and can be declared in the ledger
              at column granularity.

`hash_shape`  only the SHA-256, the row count and the column list are recorded —
              the file itself is NOT copied. Used for the large parquet files
              (~16 MB across the three), which would otherwise be committed into
              the repository at every re-freeze. The cost is real and is stated
              here rather than discovered later: a `hash_shape` artefact can only
              be compared as "identical / not identical" plus a shape delta, so a
              ledger entry covering one can only be a whole-file licence. Column-
              level declaration is impossible for these three by construction.

WHAT IS CAPTURED
----------------
The SQ2 final artefacts named in the Phase-2 brief: the H2 year-change table, the
two SQ2 run manifests and (D4.2) 10_SQ2_threshold's own manifest, the
collinearity diagnostic, the three threshold tables,
the dynamic-indicator panel and its two national CSVs, and the two B19013 tract
files the SQ2 stages read.

C20 (CL-4.7, after 95b925a). The CHANGE outcomes run on 07b's tract units, so
the set follows them: dyn_panel_tract_zone.parquet is gone (10_SQ2_indicators no
longer writes it), dyn_panel_unit.parquet and dyn_panel_unit_zone.parquet are
frozen as hash_shape like the tract panel, and 07b's tract_units_manifest.json is
copied so the unit rule's counts are part of the frozen record.
dyn_panel_tract.parquet stays: it is the unchanged LEVEL input.

Run logs are deliberately NOT captured: they embed wall-clock runtimes, so they
can never be byte-identical between two runs and would make the ledger useless.

RUN
---
  python tests/capture_sq2_baseline.py            [--check]

  (no flag)  re-freeze: overwrite the baseline with the current artefacts
  --check    verify the current artefacts against the frozen baseline and exit
             non-zero on any difference, without writing anything

WHOSE CAPTURE COUNTS
--------------------
The AUTHOR's. A baseline is a citable-state record, so it is produced in the
author's environment (Python 3.12.13, conda-forge win-64) — `docs/decisions_sq1.md`,
D9. An agent-produced capture is a wiring proof and is deleted again; the
MANIFEST records the interpreter precisely so the two cannot be confused.

THIS FILE MAY NEVER
-------------------
  * run any analysis script itself (the caller decides what has been run);
  * capture a file it did not find on disk (a missing artefact is an error,
    never a silently smaller baseline);
  * write anywhere outside `tests/baseline/sq2_current/`.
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

# Strategy names. Kept as constants because `test_sq2_regression.py` imports
# them and branches on them; a string typo would otherwise silently route an
# artefact into the wrong comparison.
COPY = "copy"
HASH_SHAPE = "hash_shape"

# The SQ2 artefact set, project-relative, ordered so the manifest reads
# tables-first. Every entry MUST exist; a missing one is an error, because a
# baseline that quietly describes eleven of twelve artefacts would licence the
# twelfth to drift unnoticed.
ARTEFACTS: tuple[tuple[str, str], ...] = (
    ("output/tables/sq2/robustness/threshold_h2_year_change.csv", COPY),
    ("output/tables/sq2/primary/sq2_indicators_manifest.json", COPY),
    ("output/tables/sq2/robustness/sq2_robustness_manifest.json", COPY),
    # D-RULE move (2026-08-02): the three citable threshold tables left
    # data/processed/ for output/tables/sq2/. Contents unchanged — the move
    # was verified by SHA-256 before and after — so re-freezing is a path
    # update, not a numbers update. (The third, threshold_h3_hbs.csv, was
    # removed with its producer code in CL-5.11.)
    ("output/tables/sq2/primary/threshold_h3_summary.csv", COPY),
    ("output/tables/sq2/robustness/threshold_h3_robustness.csv", COPY),
    # CL-1 B5a (2026-09-16): the PRIMARY Stage-2b confidence set (HLS grid
    # bootstrap, primary since 2026-08-22) joins the frozen set, captured with
    # the X-019 column mandatory_points_coincident.
    ("output/tables/sq2/primary/threshold_h3_hls_set.csv", COPY),
    # D4.2 (2026-10-06): 10_SQ2_threshold's own manifest joins the frozen set,
    # so the inputs, digests and settings behind the three threshold tables
    # are compared too, not only the tables.
    ("output/tables/sq2/primary/threshold_h3_manifest.json", COPY),
    ("data/processed/dyn_income_group_national.csv", COPY),
    ("data/processed/dyn_income_levels_national.csv", COPY),
    ("data/processed/dyn_decomposition_tercile_national.csv", COPY),
    ("data/processed/dyn_zone_contrast_national.csv", COPY),
    ("data/processed/dyn_panel_tract.parquet", HASH_SHAPE),
    # C20 treatment A (95b925a, CL-4.7): the change side is on tract units.
    # dyn_panel_tract_zone.parquet is no longer written; its successor is the
    # unit x zone panel. The unit panel joins it, and 07b's manifest records the
    # unit rule's own numbers (n units, merged, sizes, cross-state).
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
    """(row count, column names) of a parquet file, from its FOOTER only.

    Read from the metadata rather than by loading the frame: the point of the
    `hash_shape` strategy is to describe a large file without paying to
    materialise it, and the footer carries both quantities exactly.
    """
    import pyarrow.parquet as pq
    handle = pq.ParquetFile(path)
    return int(handle.metadata.num_rows), [field.name for field in handle.schema_arrow]


def environment_info() -> tuple[dict[str, object], str]:
    """(environment description, where it came from).

    `core_io.environment_info()` is the project's own recorder and is what every
    run manifest under `output/` uses, so reusing it makes the baseline's
    environment block directly comparable with a run's. It lives in `src/`, which
    this module puts on the path when it loads, where it also imports
    core_io.sha256_file (D3.5): core_io is therefore always importable here, a
    missing core_io fails the import of this module, and the fallback branch
    below is never taken (F-121). The source is recorded in the block either way.
    """
    src = os.path.join(REPO_ROOT, "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    try:
        import core_io
        return core_io.environment_info(), "core_io.environment_info"
    except (ImportError, AttributeError) as exc:  # D4.4: an unimportable core_io only
        return ({"python_version": sys.version.split()[0],
                 "platform": platform.platform()},
                f"sys+platform fallback ({type(exc).__name__})")


def git_info() -> dict[str, object]:
    """The commit the baseline was captured at, and whether the tree was clean.

    A baseline captured from a dirty tree does not correspond to any commit, so
    the fact is recorded rather than assumed away.

    The baseline directory itself is EXCLUDED from that judgement. It is an
    output of this script, not part of the source tree whose cleanliness is in
    question, and counting it would make `working_tree_dirty` unconditionally
    true — on the first capture because the directory is new and untracked, and
    on every re-capture because the previous one is still there. A flag that is
    always true cannot do the one job it exists for.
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
    """Every listed artefact exists, or the capture stops.

    Reported as ONE list of everything missing rather than aborting on the first
    gap, so a caller who has not run part of the chain learns the whole story in
    one go.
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
    """The manifest record for one artefact, according to its strategy."""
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
    """Empty `artefacts/` of FILES, tolerating a directory Windows will not unlink.

    WHY THIS IS NOT `shutil.rmtree`. This repository lives inside a OneDrive
    folder, and the sync client holds transient handles on DIRECTORIES. rmtree
    deletes the files first and only then calls os.rmdir, so when that handle is
    held it raises PermissionError [WinError 5] having ALREADY removed the
    contents -- leaving the baseline HALF DELETED. That is a worse state than a
    stale baseline: the artefacts still present look authoritative, and nothing
    on disk says the rest were lost. It happened twice on 2026-08-07 and was
    recovered from git both times; this function is the fix.

    What actually has to go is the FILES. A leftover empty directory carries no
    stale artefact, git does not track one, and `capture()` writes straight into
    it. So: unlink every file, retrying briefly because the handle is transient,
    then try to remove the directories and shrug if one refuses.

    Raises only if a FILE survives every attempt -- that, and only that, would
    make the next capture describe a mixture of two runs.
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
            with contextlib.suppress(OSError):   # empty and harmless -- see the docstring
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
    """Freeze the baseline: copy what is copied, describe what is hashed."""
    verify_present()
    # Read the git state BEFORE writing anything, so the recorded commit and
    # dirtiness describe the tree the artefacts came from rather than the tree
    # as this function has just left it.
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
    """Compare the current artefacts against the frozen manifest."""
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
