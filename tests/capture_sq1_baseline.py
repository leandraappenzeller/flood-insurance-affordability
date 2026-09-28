"""
CAPTURE_SQ1_BASELINE.PY — freeze the current SQ1 artefacts as the regression baseline
============================================================================
PURPOSE
-------
Copy every artefact the SQ1 script family produces into
`tests/baseline/sq1_current/` and record a SHA-256 for each in
`tests/baseline/sq1_current/MANIFEST.sha256`, so that
`tests/test_sq1_regression.py` can prove which artefacts a later change did and
did not move.

WHY NOT `tests/baseline/` DIRECTLY
----------------------------------
`tests/baseline/tables/sq1/` and `tests/baseline/data/` are ALREADY OCCUPIED by
a different, older fixture: the pre-correction annual-window artefacts that
`tests/test_regression_counting_unit.py` reproduces under
`config.IN_FORCE_MODE = "window"`. Those files are a frozen historical record of
a superseded counting unit and must not be overwritten by a snapshot-mode run;
doing so would silently destroy the evidence that the counting-unit refactor
changed nothing but the definition. The SQ1 change-ledger baseline therefore
lives in its own subdirectory beside it.

WHAT IS CAPTURED
----------------
Everything the SQ1 chain (07 -> 09 -> 09b -> 09c -> 09d -> 09e) writes, for BOTH income
bases: the primary/robustness/appendix/illustrative/diagnostic tables, the run
manifests, and the shared analytical parquet files in data/processed/.

Run logs are deliberately NOT captured: they embed wall-clock runtimes, so they
can never be byte-identical between two runs and would make the ledger useless.

RUN
---
  python tests/capture_sq1_baseline.py            [--check]

  (no flag)  re-freeze: overwrite the baseline with the current artefacts
  --check    verify the current artefacts against the frozen baseline and exit
             non-zero on any difference, without writing anything

THIS FILE MAY NEVER
-------------------
  * run any analysis script itself (the caller decides what has been run);
  * capture a file it did not find on disk (a missing artefact is an error,
    never a silently smaller baseline).
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import os
import shutil
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE_DIR = os.path.join(REPO_ROOT, "tests", "baseline", "sq1_current")
ARTEFACT_DIR = os.path.join(BASELINE_DIR, "artefacts")
MANIFEST_PATH = os.path.join(BASELINE_DIR, "MANIFEST.sha256")

# Glob patterns, project-relative, that define the SQ1 artefact set. Ordered so
# the manifest reads primary-first. Every pattern MUST match at least one file;
# a pattern that matches nothing means the chain did not run to completion and
# is reported as an error rather than quietly shrinking the baseline.
ARTEFACT_PATTERNS: tuple[str, ...] = (
    "output/tables/sq1/primary/*.csv",
    "output/tables/sq1/robustness/*.csv",
    "output/tables/sq1/appendix/*.csv",
    "output/tables/sq1/appendix/illustrative/*.csv",
    "output/tables/sq1/diagnostics/*.csv",
    "output/tables/sq1/primary/*.json",
    "output/tables/sq1/robustness/*.json",
    "output/tables/sq1/diagnostics/*.json",
    "output/tables/sq1/primary/response/sq1_response_link_manifest.json",
    "output/tables/sq1/appendix/*.json",
    "output/tables/sq1/owner_income_B25119/primary/*.csv",
    "output/tables/sq1/owner_income_B25119/robustness/*.csv",
    "output/tables/sq1/owner_income_B25119/appendix/illustrative/*.csv",
    "output/tables/sq1/owner_income_B25119/diagnostics/*.csv",
    "output/tables/sq1/owner_income_B25119/primary/*.json",
    "output/tables/sq1/owner_income_B25119/robustness/*.json",
    "data/processed/fiar_tract_*.parquet",
    "data/processed/matched_tract_*.parquet",
    "data/processed/fiar_sample_counts_*.csv",
    "data/processed/fiar_unmatched_tracts_*.csv",
    # 09c's two result tables live in output/tables/sq1/primary/response/.
    "output/tables/sq1/primary/response/fiar_response_gradient.csv",
    "output/tables/sq1/primary/response/fiar_response_association.csv",
    # 09c's third tracked result table, the W6 slope diagnostics (one row per
    # reported slope). Named explicitly, NOT as response/*.csv: the two
    # *_flazil.csv in that directory are 14_casestudies.py's, not the SQ1
    # chain's. The per-observation residual parquet is ignored by git and is
    # deliberately not captured.
    "output/tables/sq1/primary/response/fiar_response_slope_diagnostics.csv",
)


def sha256_file(path: str, chunk: int = 1 << 20) -> str:
    """SHA-256 of a file, streamed so a large parquet is not held in memory."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def discover() -> list[str]:
    """Every artefact path, project-relative with forward slashes, sorted.

    Raises if a pattern matches nothing: the baseline must describe a COMPLETE
    run, and a pattern that silently matches zero files would freeze a partial
    one as if it were the whole thing.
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
    """The frozen {project-relative path: sha256} mapping."""
    if not os.path.exists(MANIFEST_PATH):
        raise FileNotFoundError(
            f"No baseline manifest at {MANIFEST_PATH}. "
            "Run `python tests/capture_sq1_baseline.py` to create one.")
    out: dict[str, str] = {}
    with open(MANIFEST_PATH, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            digest, path = line.split("  ", 1)
            out[path] = digest
    return out


def capture() -> int:
    """Copy every artefact into the baseline tree and write the manifest."""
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
    """Compare the current artefacts against the frozen manifest."""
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
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--check", action="store_true",
                        help="verify against the frozen baseline instead of re-freezing")
    args = parser.parse_args()
    sys.exit(check() if args.check else capture())
