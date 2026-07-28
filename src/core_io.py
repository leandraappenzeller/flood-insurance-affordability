"""
CORE_IO.PY — the neutral provenance and I/O layer
============================================================================
Everything a stage needs to make its run REPRODUCIBLE, and nothing about what
any stage computes.

This module knows about files, hashes, git, the interpreter and the console. It
does not know what a FIAR is, what CBO published, what a burden threshold is, or
what any hypothesis says. That is the whole point of it: SQ2, SQ3 and SQ4 need a
manifest exactly as much as SQ1 does, and before this module existed the only
manifest machinery in the project sat inside the SQ1 helper library, so reaching
it meant importing SQ1.

LAYERING RULE
-------------
    stages 00-13 may import core_io and core_stats.
    ONLY SQ1 stages (09, 09b, 09c, 09d, 09e) may import sq1_core.

An SQ2/SQ3/SQ4 stage that imports sq1_core is asserting that SQ2 knows about
SQ1's benchmarks and verdicts, which is false and would make the SQ1 constants
reachable — and therefore changeable — from four more places.

There is no exception. The one that existed — 11_SQ3_statecomparison.py
importing sq1_core for weighted_quantiles — was closed on 2026-07-28 by moving
that function to core_stats.py, which is the neutral NUMERICAL layer as this file
is the neutral PROVENANCE layer. The fix was to move the function, not to excuse
the import.

IMPORT CONTRACT
---------------
Importing this module MUST NOT print anything, read or write any file, run a
subprocess or mutate global state. Every helper here touches the filesystem, git
or the console only when CALLED.

WHAT LIVES HERE AND WHY IT IS NOT IN sq1_core
---------------------------------------------
  sha256_file, project_relative        identify a file and name it portably
  git_state, require_clean_working_tree tie an artefact to a commit
  environment_info                     record the interpreter that produced it
  file_provenance, provenance_block    what was read, and what is not known
  Tee                                  duplicate the console into a run log
  StageInput, validate_inputs          fail early, naming the producing script
  assert_inputs_not_stale              refuse to run on superseded intermediates
  stage_manifest, write_manifest       the generic manifest scaffolding

None of these mentions an SQ1 concept, so none of them belonged in an SQ1 module.

What does NOT live here is anything that computes a statistic. core_stats.py is
the other neutral module: this one is about files, that one is about numbers, and
a stage that needs both imports both. Splitting them keeps "how do I record what
I did" separable from "how do I compute it".
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone

# =============================================================
# FILE IDENTITY
# =============================================================

def sha256_file(path: str, chunk: int = 1 << 20) -> str:
    """SHA-256 of a file, streamed so the multi-hundred-MB NFIP parquet does not
    have to be held in memory."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def project_relative(path: str, base_dir: str) -> str:
    """Path relative to the project root, with forward slashes. Thesis-facing
    outputs must never embed an absolute user path."""
    try:
        rel = os.path.relpath(os.path.abspath(path), os.path.abspath(base_dir))
    except ValueError:                      # different drive on Windows
        return os.path.basename(path)
    return rel.replace(os.sep, "/")


# =============================================================
# GIT STATE
# =============================================================

def git_state(base_dir: str) -> dict[str, object]:
    """Current commit and working-tree cleanliness, for the run manifest.
    Returns {'commit': None, ...} rather than raising when git is unavailable."""
    def _run(*args: str) -> str | None:
        try:
            out = subprocess.run(
                ["git", *args], cwd=base_dir, capture_output=True,
                text=True, timeout=20, check=False)
            return out.stdout.strip() if out.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None

    commit = _run("rev-parse", "HEAD")
    status = _run("status", "--porcelain")
    branch = _run("rev-parse", "--abbrev-ref", "HEAD")
    return {
        "commit": commit,
        "branch": branch,
        "working_tree_dirty": None if status is None else bool(status.strip()),
    }


def require_clean_working_tree(
    base_dir: str,
    allow_dirty: bool,
    script_label: str,
) -> dict[str, object]:
    """
    Refuse to start when the git working tree is dirty, unless *allow_dirty*.

    A run whose outputs correspond to no commit cannot support a reproducibility
    claim: the manifest records a commit hash, but the code that actually ran was
    the commit PLUS an unknown set of edits, and nothing in the artefact says so.
    Printing a warning was not enough — the artefact outlives the console.

    Returns the git state (extended with the flag and a human-readable status) so
    the caller can record in its manifest both whether the tree was dirty and
    whether the run was explicitly permitted to proceed anyway.
    """
    state = dict(git_state(base_dir))
    dirty = state.get("working_tree_dirty")
    state["allow_dirty_flag"] = bool(allow_dirty)

    if dirty is None:
        state["reproducibility_status"] = (
            "UNKNOWN: git is unavailable, so the working tree could not be checked "
            "and the outputs cannot be tied to a commit")
        return state

    if not dirty:
        state["reproducibility_status"] = (
            "clean working tree: the outputs correspond exactly to the recorded commit")
        return state

    if allow_dirty:
        state["reproducibility_status"] = (
            "DIRTY working tree, permitted by --allow-dirty: the outputs correspond "
            "to the recorded commit PLUS uncommitted changes and must not be cited "
            "as reproducible from that commit")
        return state

    raise RuntimeError(
        f"[{script_label}] refusing to run: the git working tree is dirty.\n"
        f"    Outputs produced now would correspond to commit "
        f"{state.get('commit') or 'unknown'} plus uncommitted changes, and nothing "
        f"in the artefact would say so.\n"
        f"    Commit or stash the changes, or pass --allow-dirty to proceed "
        f"deliberately (the manifest will record that the tree was dirty).")


# =============================================================
# ENVIRONMENT
# =============================================================

ENVIRONMENT_FILES: tuple[str, ...] = ("environment.yml", "requirements.lock.txt")
PROVENANCE_FILE: str = os.path.join("data", "provenance.json")


def environment_info() -> dict[str, object]:
    """Python / package / OS versions for the run manifest."""
    versions: dict[str, str] = {}
    for name in ("numpy", "pandas", "duckdb", "pyarrow", "scipy", "matplotlib"):
        try:
            versions[name] = __import__(name).__version__
        except Exception:                   # not installed — record the absence
            versions[name] = "not installed"
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": versions,
    }


# =============================================================
# PROVENANCE
# =============================================================

def file_provenance(path: str, base_dir: str) -> dict[str, object]:
    """Everything recordable about one input file WITHOUT reading its contents
    twice: project-relative path, SHA-256, size and modification time.

    Size and mtime are not redundant beside the digest. A digest says two files
    are the same; a size and an mtime say WHICH file was on disk at run time, so
    a reader chasing a changed digest can tell a re-downloaded input apart from a
    re-derived one.
    """
    rel = project_relative(path, base_dir)
    if not os.path.exists(path):
        return {"path": rel, "status": "absent"}
    st = os.stat(path)
    return {
        "path": rel,
        "sha256": sha256_file(path),
        "size_bytes": int(st.st_size),
        "modified_utc": datetime.fromtimestamp(
            st.st_mtime, tz=timezone.utc).isoformat(timespec="seconds"),
        "status": "read",
    }


def provenance_block(input_paths: Sequence[str], base_dir: str) -> dict[str, object]:
    """The `provenance` block every manifest carries.

    Three things, and the third is the honest one:

      inputs       one record per input file ACTUALLY read by this run
      environment  the pinned environment files and their digests, so a manifest
                   identifies the package versions its numbers were produced with
      upstream     data/provenance.json if it exists, embedded verbatim

    UPSTREAM ACQUISITION FACTS ARE NOT RECORDED ANYWHERE YET. The OpenFEMA
    download date and dataset version, the ACS API call date, and the Census
    crosswalk file date are established by 00 and 04, neither of which writes
    them down. This block says so explicitly rather than leaving the absence to
    be inferred, because a provenance block that is silent about what it does not
    know reads as though it knows everything.
    """
    env: list[dict[str, object]] = []
    for name in ENVIRONMENT_FILES:
        rec = file_provenance(os.path.join(base_dir, name), base_dir)
        if rec.get("status") == "absent":
            rec["note"] = ("not captured; see the environment section of README.md "
                           "for the two commands that produce these files, so the "
                           "manifest can identify the package versions used")
        env.append(rec)

    upstream_path = os.path.join(base_dir, PROVENANCE_FILE)
    if os.path.exists(upstream_path):
        with open(upstream_path, encoding="utf-8") as fh:
            upstream: object = json.load(fh)
    else:
        upstream = {
            "status": "absent",
            "path": PROVENANCE_FILE.replace(os.sep, "/"),
            "unrecorded_acquisition_facts": [
                "the OpenFEMA NFIP download date and dataset version (established "
                "by 00_nfip_data_load.py, not written down)",
                "the ACS API call date (established by 04_acs_data_load.py, not "
                "written down)",
                "the Census 2020<->2010 tract relationship file's date and download "
                "source (a manual download)",
            ],
            "note": ("capturing these is a change to 00 and 04, which are outside "
                     "the scope of the SQ1 pass that added this block. Until then "
                     "this manifest can identify the FILES its numbers came from, "
                     "by digest, but not WHEN those files were obtained."),
        }

    return {
        "inputs": [file_provenance(p, base_dir) for p in input_paths],
        "environment_files": env,
        "upstream_acquisition": upstream,
    }


# =============================================================
# CONSOLE LOGGING
# =============================================================

class Tee:
    """Duplicate stdout to a run log.

    Reporting stays plain print() at the call sites; the transcript is captured
    here so the full detail always reaches the stage's log file even when the
    console is in summary mode.

    The log is opened in WRITE mode, so a re-run REPLACES its stage's log rather
    than leaving a second file behind. output/logs/ accumulated four naming
    conventions for the same stages precisely because each run was free to
    invent a new filename; one fixed path per stage makes "the log of the last
    run of stage X" a question with one answer.
    """

    def __init__(self, stream, path: str) -> None:
        self._stream = stream
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self._fh = open(path, "w", encoding="utf-8")

    def write(self, data: str) -> int:
        self._stream.write(data)
        self._fh.write(data)
        return len(data)

    def flush(self) -> None:
        self._stream.flush()
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


# =============================================================
# INPUT DECLARATION, VALIDATION AND STALENESS
# =============================================================

@dataclass(frozen=True)
class StageInput:
    """One file a stage declares it reads.

    path         absolute path on disk
    produced_by  the script a reader must run to create it. A FileNotFoundError
                 that names the producing script is actionable; one that names
                 only the missing path sends the reader to grep.
    depends_on   absolute paths this input is DERIVED FROM. If any of them is
                 newer than *path*, the input is superseded and the stage would
                 silently run on stale data. Empty for a raw or hand-curated
                 input, which is derived from nothing inside the repository.
    optional     a missing optional input is recorded, not raised.
    """

    path: str
    produced_by: str
    depends_on: tuple[str, ...] = field(default_factory=tuple)
    optional: bool = False


def validate_inputs(inputs: Sequence[StageInput], base_dir: str) -> list[dict[str, object]]:
    """Every declared non-optional input must exist. Fails naming the producer.

    Returns one record per input so the manifest can state which optional inputs
    were absent, rather than leaving their absence to be inferred from a missing
    output.
    """
    missing = [i for i in inputs if not i.optional and not os.path.exists(i.path)]
    if missing:
        lines = [f"    {project_relative(i.path, base_dir)}"
                 f"  <- run `python src/{i.produced_by}`" for i in missing]
        raise FileNotFoundError(
            "Missing required input(s):\n" + "\n".join(lines))

    return [{"path": project_relative(i.path, base_dir),
             "produced_by": i.produced_by,
             "status": "present" if os.path.exists(i.path) else "absent (optional)"}
            for i in inputs]


def assert_inputs_not_stale(
    inputs: Sequence[StageInput],
    base_dir: str,
    force: bool,
    script_label: str,
) -> list[dict[str, object]]:
    """
    Refuse to run on a superseded intermediate, unless *force*.

    An input is STALE when something it was derived from is newer than it is.
    That state is invisible at run time: the file parses, the columns are right,
    the script completes, and the numbers describe a sample that no longer
    exists. output/ currently holds several such artefacts — a regime panel and
    an outcome-change table from 22 July, and state threshold estimates from
    23 June, all predating the counting-unit correction.

    Compares modification times, which is the only signal available: a digest
    proves two files differ, never which came first.

    Returns one record per stale input (empty when nothing is stale) so a
    --force run records in its manifest exactly what it overrode.
    """
    stale: list[dict[str, object]] = []
    for i in inputs:
        if not os.path.exists(i.path):
            continue
        own = os.path.getmtime(i.path)
        for dep in i.depends_on:
            if not os.path.exists(dep):
                continue
            dep_mtime = os.path.getmtime(dep)
            if dep_mtime > own:
                stale.append({
                    "input": project_relative(i.path, base_dir),
                    # Milliseconds, not seconds: two files written moments apart
                    # would otherwise print the same timestamp, and a message
                    # reading "X (12:00:01) is older than Y (12:00:01)" looks
                    # like the guard is wrong when it is right.
                    "input_modified_utc": datetime.fromtimestamp(
                        own, tz=timezone.utc).isoformat(timespec="milliseconds"),
                    "newer_dependency": project_relative(dep, base_dir),
                    "dependency_modified_utc": datetime.fromtimestamp(
                        dep_mtime, tz=timezone.utc).isoformat(timespec="milliseconds"),
                    "produced_by": i.produced_by,
                })

    if stale and not force:
        lines = []
        for s in stale:
            lines.append(
                f"    {s['input']} ({s['input_modified_utc']})\n"
                f"        is older than {s['newer_dependency']} "
                f"({s['dependency_modified_utc']}),\n"
                f"        which it is derived from. Re-run "
                f"`python src/{s['produced_by']}`.")
        raise RuntimeError(
            f"[{script_label}] refusing to run on superseded input(s):\n"
            + "\n".join(lines)
            + "\n    Pass --force to run anyway (the manifest will record that "
              "these inputs were stale).")

    return stale


# =============================================================
# MANIFEST SCAFFOLDING
# =============================================================

def stage_manifest(
    *,
    analysis: str,
    script: str,
    base_dir: str,
    input_paths: Sequence[str],
    outputs: Sequence[str],
    runtime_seconds: float,
    git: dict[str, object],
    seed: int | None = None,
    warnings: Sequence[str] = (),
    stale_inputs: Sequence[dict[str, object]] = (),
    extra: dict[str, object] | None = None,
) -> dict[str, object]:
    """Build the manifest every stage writes.

    The fixed part is what makes two manifests comparable: analysis, script,
    executed_utc, runtime, environment, git, per-input SHA-256, outputs, seed and
    warnings. Stage-specific content goes in *extra*, which is merged at the top
    level so an SQ1 manifest keeps the shape it already has.

    `seed` is recorded as an explicit null when a stage draws no randomness.
    Omitting the key would make "this stage is deterministic" and "nobody wrote
    the seed down" look the same in the file.
    """
    manifest: dict[str, object] = {
        "analysis": analysis,
        "script": script,
        "executed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runtime_seconds": round(float(runtime_seconds), 3),
        "environment": environment_info(),
        "git": git,
        "inputs": [{"path": project_relative(p, base_dir), "sha256": sha256_file(p)}
                   for p in input_paths if os.path.exists(p)],
        "provenance": provenance_block(list(input_paths), base_dir),
        "seed": seed,
        "warnings": list(warnings),
        "stale_inputs_overridden": list(stale_inputs),
        "outputs": list(outputs),
    }
    if extra:
        manifest.update(extra)
    return manifest


def write_manifest(path: str, manifest: dict[str, object], base_dir: str) -> str:
    """Write *manifest* as indented JSON and return its project-relative path,
    which the caller appends to its own output list."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    manifest["manifest_path"] = project_relative(path, base_dir)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, default=str)
    return project_relative(path, base_dir)
