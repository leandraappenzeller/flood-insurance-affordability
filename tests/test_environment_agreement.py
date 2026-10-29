"""Tests that every run manifest was produced in the running environment.

Every manifest records the interpreter and package versions of its run;
the tests compare them with the environment running the tests. A failure
does not mean a number is wrong: it means no artefact on disk can be
attributed to an environment one can inspect. tests/test_sq1_regression.py
ignores /environment, because an environment difference is not a result
difference, so this file checks it instead.

Notes
-----
Reads the manifests under output/ and data/, where several stages file
theirs; smoke mirrors are excluded. Runs no stage and writes nothing. The
fix for a failure is to re-run the stage, never to relax the comparison or
add an exemption list. A manifest no script in src/ writes any more is an
orphan that no re-run can refresh; it belongs outside both trees.
"""

from __future__ import annotations

import json
import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")

# data/ is searched too, because several stages file their manifest with the
# intermediates.
SEARCH_DIRS: tuple[str, ...] = (os.path.join(REPO_ROOT, "output"),
                                os.path.join(REPO_ROOT, "data"))

sys.path.insert(0, SRC_DIR)
import core_io  # noqa: E402

# Smoke runs mirror the output layout under data/processed/smoke/ and write
# manifests too. They are excluded: the check asks whether a citable artefact
# came from the running environment, and a smoke run is a wiring check, not
# valid for inference, run by whichever environment happened to run it.
SMOKE_MARKER: str = os.path.join("data", "processed", "smoke") + os.sep


def is_smoke_manifest(path: str) -> bool:
    """Return whether a path sits inside a smoke mirror tree.

    Parameters
    ----------
    path : str
        Manifest path.

    Returns
    -------
    bool
        True when the path contains the data/processed/smoke/ segment.
    """
    return SMOKE_MARKER in os.path.normpath(path) + os.sep


def _manifest_paths() -> list[str]:
    """Return every citable *manifest*.json under the searched trees, sorted.

    The manifests are discovered rather than listed, so a stage that starts
    writing one is covered at once. Smoke mirrors are skipped.

    Returns
    -------
    list of str
        Absolute manifest paths.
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
    """Return the script in src/ that writes a manifest.

    The answer changes the fix: a manifest a stage still writes is fixed by
    re-running that stage, while an orphan cannot be refreshed.

    Parameters
    ----------
    manifest_path : str
        Manifest path; its file name is searched for in the sources.

    Returns
    -------
    str or None
        File name of the first script whose source names the manifest, or
        None when none does.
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
    """Return the fix instruction for a mismatched manifest.

    Parameters
    ----------
    manifest_path : str
        Manifest path.

    Returns
    -------
    str
        Re-run the producing script, or a note that the manifest is an
        orphan.
    """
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
    """Return the environment block in either shape a manifest can carry.

    Stages nest it under `environment`; a manifest may also carry
    python_version, platform and packages flat at the top level.

    Parameters
    ----------
    manifest : dict
        Parsed manifest.

    Returns
    -------
    dict or None
        The environment block, or None when the manifest records none.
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
@pytest.mark.parametrize("path", MANIFESTS, ids=os.path.basename)
def test_manifest_records_the_running_interpreter(path: str) -> None:
    """The artefact's interpreter is the one running these tests."""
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
@pytest.mark.parametrize("path", MANIFESTS, ids=os.path.basename)
def test_manifest_records_the_running_package_versions(path: str) -> None:
    """Every package version the artefact recorded is the one installed.

    Only packages the manifest names are checked, and "not installed" is
    skipped on both sides: a stage that never imported scipy recorded its
    absence truthfully.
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
    """The regression suite ignores /environment as a whole, and this file checks it.

    Without this test, deleting either half of the split would leave
    environment drift unchecked.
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
# SMOKE-MIRROR EXCLUSION
# =============================================================

class TestSmokeManifestsAreExcluded:
    """A smoke manifest cannot fail this check (see SMOKE_MARKER)."""

    def test_a_planted_smoke_manifest_is_not_discovered(self, tmp_path) -> None:
        planted = (tmp_path / "data" / "processed" / "smoke" / "output"
                   / "tables" / "sq2")
        planted.mkdir(parents=True)
        target = planted / "sq2_indicators_manifest.json"
        target.write_text('{"environment": {"python_version": "0.0.0"}}',
                          encoding="utf-8")
        assert is_smoke_manifest(str(target))

    def test_the_same_manifest_outside_a_smoke_tree_is_discovered(self, tmp_path) -> None:
        """The exclusion keys on the smoke path, not on the file name."""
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
