"""
TEST_ENVIRONMENT_AGREEMENT.PY — were these artefacts produced HERE?
============================================================================
PURPOSE
-------
Every manifest this project writes records the interpreter and the package
versions of the run that produced it. This file asserts that those match the
interpreter and packages currently running the tests. It looks under `output/`
and under `data/`, because several stages still file their manifest with the
intermediates.

A failure means an artefact on disk was produced by a different environment than
the one you are testing in. It does NOT mean a number is wrong — it means
nothing on disk can be attributed to the environment you can actually inspect,
so any reproducibility claim about it rests on an environment nobody recorded
having.

WHY THIS IS A SEPARATE FILE FROM THE REGRESSION SUITE
-----------------------------------------------------
tests/test_sq1_regression.py answers "did the code move a number?". It compares
artefacts to a frozen baseline and ignores `/environment`, because two runs of
identical code in different environments differ there while agreeing about every
result — an environment difference is not a result difference, and letting it
fail the regression suite makes that suite mean two things at once.

But it IS a real defect, so it needs a test of its own rather than a ledger
entry. Ledgering `python_version` would have licensed the field to change
forever, leaving nothing watching it.

THE FAILURE THIS FILE FOUND, AND HOW IT WAS RESOLVED
-----------------------------------------------------
On first run every SQ1 manifest under `output/` agreed — all six recorded Python
3.14.6 — and one manifest did not: `data/processed/threshold_h4_manifest.json`
recorded 3.12.13 and had been written on 24 July by an H4 analysis that no longer
exists in `src/`. Nothing re-ran it, so no re-run could refresh it.

It was resolved on 2026-07-28 by MOVING the orphan, with its ten companions, to
`archive/2026-07-24_threshold_h4/` — outside both searched trees. See
`archive/README.md`. The check itself is unchanged, and that is the point: an
orphan is removed from the searched trees, never exempted inside them.

WHAT THIS FILE MAY NEVER DO
---------------------------
  * run an analysis script;
  * write anything into output/ or data/;
  * be "fixed" by relaxing the comparison or by adding an exception list — the
    fix is to re-run the stage, or, for a manifest no stage writes any more, to
    move the orphan out of `data/` and `output/` entirely.

RUN
---
  python -m pytest tests/test_environment_agreement.py -v
"""

from __future__ import annotations

import json
import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")

# output/ is where the brief asks this check to look. data/processed/ is included
# because several stages still file their manifest with the intermediates (see
# docs/provenance_inventory.md, table 4.4) — a manifest is a manifest wherever it
# was written, and restricting the check to one directory would have missed the
# only real disagreement in the repository.
SEARCH_DIRS: tuple[str, ...] = (os.path.join(REPO_ROOT, "output"),
                                os.path.join(REPO_ROOT, "data"))

sys.path.insert(0, SRC_DIR)
import core_io                                            # noqa: E402


# Smoke runs mirror the whole output layout under data/processed/smoke/, so they
# write manifests too. Those are EXCLUDED from this check, for the reason the
# check exists: it asks whether a CITABLE artefact was produced by the
# environment now running the tests. A smoke manifest describes a wiring check
# that is explicitly not valid for inference, and is routinely produced by
# whichever environment happened to run the smoke — so including them reports
# an environment "disagreement" about a file no claim rests on. Two such ghost
# failures appeared on 2026-07-31 for exactly this reason.
SMOKE_MARKER: str = os.path.join("data", "processed", "smoke") + os.sep


def is_smoke_manifest(path: str) -> bool:
    """Whether *path* sits inside a smoke mirror tree."""
    return SMOKE_MARKER in os.path.normpath(path) + os.sep


def _manifest_paths() -> list[str]:
    """Every CITABLE *manifest*.json under the searched trees, sorted.

    Discovered rather than listed: a stage that starts writing a manifest must be
    covered by this check the moment it does, without anyone remembering to add
    it here. Smoke mirrors are skipped — see SMOKE_MARKER above.
    """
    found: list[str] = []
    for root in SEARCH_DIRS:
        for dirpath, _dirnames, filenames in os.walk(root):
            for name in filenames:
                if name.endswith(".json") and "manifest" in name.lower():
                    full = os.path.join(dirpath, name)
                    if not is_smoke_manifest(full):
                        found.append(full)
    return sorted(found)


def _producing_script(manifest_path: str) -> str | None:
    """Which script writes this manifest, or None if nothing does any more.

    The distinction changes the instruction: a manifest a stage still writes is
    fixed by re-running that stage, while a manifest nothing writes is an ORPHAN
    left by a deleted analysis, and re-running cannot fix it.
    """
    name = os.path.basename(manifest_path)
    for entry in sorted(os.listdir(SRC_DIR)):
        if not entry.endswith(".py"):
            continue
        try:
            with open(os.path.join(SRC_DIR, entry), encoding="utf-8") as fh:
                if name in fh.read():
                    return entry
        except OSError:
            continue
    return None


def _fix_instruction(manifest_path: str) -> str:
    producer = _producing_script(manifest_path)
    name = os.path.basename(manifest_path)
    if producer:
        return (f"Fix: re-run `python src/{producer}` in this environment. "
                f"Do NOT relax this comparison.")
    return (f"Fix: NO script in src/ writes {name} any more — it is an orphan "
            f"left by an analysis that was removed, and re-running cannot "
            f"refresh it. Deleting it is an author decision, not this test's. "
            f"Do NOT relax this comparison.")


def _recorded_environment(manifest: dict) -> dict | None:
    """The environment block, in either shape this repository has used.

    SQ1 stages, and every stage since core_io, nest it under `environment`.
    10_SQ2_threshold used to record `python_version` / `platform` / `packages`
    flat at the top level; a manifest written before 2026-07-28 still has that
    shape, and reading it correctly is the difference between reporting a real
    disagreement and reporting "no environment recorded".
    """
    env = manifest.get("environment")
    if isinstance(env, dict):
        return env
    if "python_version" in manifest:
        return {"python_version": manifest["python_version"],
                "platform": manifest.get("platform"),
                "packages": manifest.get("packages", {})}
    return None


MANIFESTS = _manifest_paths()
RUNNING = core_io.environment_info()


@pytest.mark.skipif(not MANIFESTS, reason="no manifests under output/ yet")
@pytest.mark.parametrize("path", MANIFESTS, ids=lambda p: os.path.basename(p))
def test_manifest_records_the_running_interpreter(path: str) -> None:
    """The artefact's interpreter must be the one running these tests."""
    with open(path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    env = _recorded_environment(manifest)
    rel = core_io.project_relative(path, REPO_ROOT)

    assert env is not None, (
        f"{rel} records no environment at all, so nothing on disk says which "
        f"interpreter produced it. Re-run the stage that writes it.")

    recorded = str(env.get("python_version", "")).split()[0]
    running = str(RUNNING["python_version"])
    assert recorded == running, (
        f"ENVIRONMENT MISMATCH\n"
        f"    artefact : {rel}\n"
        f"    produced by Python {recorded}\n"
        f"    tests run on Python {running}\n"
        f"  The artefact was produced by a different environment than the one "
        f"testing it, so it cannot be attributed to this environment.\n"
        f"  {_fix_instruction(path)}")


@pytest.mark.skipif(not MANIFESTS, reason="no manifests under output/ yet")
@pytest.mark.parametrize("path", MANIFESTS, ids=lambda p: os.path.basename(p))
def test_manifest_records_the_running_package_versions(path: str) -> None:
    """Every package version the artefact recorded must be the one installed.

    Only packages the manifest actually names are checked, and "not installed" is
    skipped on both sides: a stage that never imported scipy recorded its absence
    truthfully, and that absence says nothing about whether the numbers move.
    """
    with open(path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    env = _recorded_environment(manifest)
    if env is None:
        pytest.skip("no environment block — covered by the interpreter test")

    rel = core_io.project_relative(path, REPO_ROOT)
    running_pkgs = dict(RUNNING["packages"])                # type: ignore[arg-type]
    mismatched: list[str] = []
    for pkg, recorded in dict(env.get("packages") or {}).items():
        running = running_pkgs.get(pkg)
        if running is None:
            continue                                       # not a package we track
        if recorded in ("not installed", "unknown") or running == "not installed":
            continue
        if str(recorded) != str(running):
            mismatched.append(f"{pkg}: artefact {recorded} vs installed {running}")

    assert not mismatched, (
        f"ENVIRONMENT MISMATCH\n"
        f"    artefact : {rel}\n"
        + "".join(f"    {m}\n" for m in mismatched)
        + f"  Fix: re-run the stage that writes {os.path.basename(rel)} in this "
          f"environment. Do NOT relax this comparison.")


def test_the_ignore_list_covers_environment_exactly_once() -> None:
    """The regression suite must ignore /environment, and this file must be the
    thing that checks it instead.

    Without this, someone could delete either half of the split and the pair
    would silently stop covering environment drift: the regression suite would
    ignore the block, and nothing would look at it.
    """
    from test_sq1_regression import VOLATILE_MANIFEST_KEYS
    assert "/environment" in VOLATILE_MANIFEST_KEYS, (
        "test_sq1_regression stopped ignoring /environment. Either it is now "
        "comparing environments (which conflates provenance with results), or "
        "the ignore list moved. One place, one entry.")
    assert "/environment/python_version" not in VOLATILE_MANIFEST_KEYS, (
        "python_version must not be listed on its own — the whole /environment "
        "block is ignored by the regression suite and checked here.")


# =============================================================
# SMOKE-MIRROR EXCLUSION  (cleanup brief, Tranche E task 3)
# =============================================================

class TestSmokeManifestsAreExcluded:
    """A smoke manifest must not be able to fail this check.

    The check asks whether a CITABLE artefact came from the environment running
    the tests. A smoke run is a wiring check, explicitly not valid for inference,
    and is produced by whichever environment happened to run it — so a smoke
    manifest can only ever contribute a false alarm.
    """

    def test_a_planted_smoke_manifest_is_not_discovered(self, tmp_path) -> None:
        planted = (tmp_path / "data" / "processed" / "smoke" / "output"
                   / "tables" / "sq2")
        planted.mkdir(parents=True)
        target = planted / "sq2_indicators_manifest.json"
        target.write_text('{"environment": {"python_version": "0.0.0"}}',
                          encoding="utf-8")
        assert is_smoke_manifest(str(target))

    def test_the_same_manifest_outside_a_smoke_tree_is_discovered(self, tmp_path) -> None:
        """The exclusion must key on the smoke PATH, not on the filename."""
        real = tmp_path / "output" / "tables" / "sq2"
        real.mkdir(parents=True)
        target = real / "sq2_indicators_manifest.json"
        target.write_text('{"environment": {"python_version": "0.0.0"}}',
                          encoding="utf-8")
        assert not is_smoke_manifest(str(target))

    def test_no_discovered_manifest_lives_in_a_smoke_tree(self) -> None:
        assert not [p for p in MANIFESTS if is_smoke_manifest(p)]

    def test_the_marker_is_a_path_segment_not_a_substring(self) -> None:
        """'smoke' inside a filename must not exclude a citable manifest."""
        assert not is_smoke_manifest(
            os.path.join(REPO_ROOT, "output", "tables", "smoke_manifest.json"))
