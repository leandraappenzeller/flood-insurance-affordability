"""Tests for the provenance standard on stages 00-08, 04b and 07b.

These stages carry the SQ1 provenance standard: a manifest where a stage
writes an artefact, a clean-tree guard, a staleness guard and a
fixed-path log. Without running a stage, the tests check that each stage
declares the right shape (inputs, manifest path, log path, CLI escapes)
and that the guards and the manifest writer of core_io behave correctly
on planted fixtures. 01, 02 and 05 write no artefact and so have no
manifest.

Notes
-----
Synthetic fixtures in tmp_path, including a throwaway git repository;
the tests run git.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import helpers  # noqa: E402

_TESTS = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_TESTS)
_SRC = os.path.join(_REPO, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402 — path set above


def _load(filename: str, alias: str):
    """Import a numbered stage module by path and register it."""
    spec = importlib.util.spec_from_file_location(alias, helpers.src_file(filename))
    assert spec is not None and spec.loader is not None
    m = importlib.util.module_from_spec(spec)
    sys.modules[alias] = m
    spec.loader.exec_module(m)
    return m


# (filename, has_manifest). 01/02/05 are console-only: they write no artefact,
# so a manifest would carry an empty outputs list and record nothing.
STAGES: tuple[tuple[str, bool], ...] = (
    ("00_nfip_data_load.py", True),
    ("01_nfip_explore.py", False),
    ("02_nfip_quality_check.py", False),
    ("03_nfip_filters_applied.py", True),
    ("04_acs_data_load.py", True),
    ("04b_acs_race_load.py", True),
    ("05_acs_quality_check.py", False),
    ("06_acs_filters_applied.py", True),
    ("07_acs_nfip_match.py", True),
    ("07b_tract_units.py", True),
    ("08_NRI.py", True),
)
WITH_MANIFEST = tuple(f for f, has in STAGES if has)
ALL_STAGES = tuple(f for f, _ in STAGES)
# 04 and 04b download from the Census API and declare no file input.
DOWNLOAD_STAGES: tuple[str, ...] = ("04_acs_data_load.py", "04b_acs_race_load.py")


# =============================================================
# DECLARATIONS
# =============================================================

class TestEveryStageDeclaresTheStandard:

    @pytest.mark.parametrize("filename", ALL_STAGES)
    def test_stage_has_a_fixed_path_log_under_output_logs(self, filename) -> None:
        m = _load(filename, f"prov_{filename}")
        assert hasattr(m, "LOG_PATH"), f"{filename} has no LOG_PATH"
        assert m.LOG_PATH.startswith(os.path.join("output", "logs")), m.LOG_PATH
        assert m.LOG_PATH.endswith(".log")


    @pytest.mark.parametrize("filename", WITH_MANIFEST)
    def test_manifest_writing_stages_declare_a_manifest_path(self, filename) -> None:
        m = _load(filename, f"prov_{filename}")
        assert hasattr(m, "OUT_MANIFEST"), f"{filename} has no OUT_MANIFEST"
        assert m.OUT_MANIFEST.endswith(".json")
        assert m.OUT_MANIFEST.startswith(os.path.join("output", "tables"))


    @pytest.mark.parametrize(
        "filename",
        [f for f in ALL_STAGES if f != "01_nfip_explore.py" and f not in DOWNLOAD_STAGES])
    def test_stages_declare_their_inputs(self, filename) -> None:
        """Every stage that reads a repository artefact declares it.

        01 reads only the raw extract and 04 and 04b download from an API, so
        none of them has a repository input whose digest or age means
        anything. 07b's inputs depend on the year pair of the run.
        """
        m = _load(filename, f"prov_{filename}")
        args = ((tuple(sorted(core_io.run_context().years)),)
                if filename == "07b_tract_units.py" else ())
        inputs = m.stage_inputs(_REPO, *args)
        assert inputs, f"{filename} declares no inputs"
        for i in inputs:
            assert isinstance(i, core_io.StageInput)
            assert i.produced_by, f"{filename}: an input names no producer"

    @pytest.mark.parametrize("filename", DOWNLOAD_STAGES)
    def test_the_download_stages_declare_no_file_inputs(self, filename) -> None:
        """04 and 04b take an API endpoint and a key, neither of them a hashable file."""
        m = _load(filename, f"prov_inputs_{filename}")
        assert m.stage_inputs(_REPO) == []

    def test_the_download_stage_force_goes_through_the_guard(self) -> None:
        """04's --force reaches core_io.assert_inputs_not_stale like every stage's.

        With no declared inputs the guard returns [] either way.
        """
        src = Path(os.path.join(_REPO, "src", "preprocessing", "04_acs_data_load.py")).read_text(
            encoding="utf-8")
        assert "core_io.assert_inputs_not_stale(_inputs, _base, force," in src
        assert "_stale: list = []" not in src
        for force in (False, True):
            assert core_io.assert_inputs_not_stale([], _REPO, force, "04") == []


# =============================================================
# THE GUARDS, ON FIXTURES
# =============================================================

def _git(repo, *args):
    """Run a git command in a repository without checking its exit code."""
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True,
                          check=False)


@pytest.fixture
def fixture_repo(tmp_path):
    """Create a throwaway git repository with one committed file.

    Parameters
    ----------
    tmp_path : pathlib.Path
        The pytest fixture.

    Returns
    -------
    str
        The repository directory.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    (repo / "tracked.txt").write_text("one\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial")
    return str(repo)


class TestCleanTreeGuard:

    def test_passes_on_a_clean_tree(self, fixture_repo) -> None:
        state = core_io.require_clean_working_tree(fixture_repo, False, "t.py")
        assert state["working_tree_dirty"] is False

    def test_a_dirty_tree_is_recorded_not_refused(self, fixture_repo) -> None:
        # Decision 2026-11-03: the guard warns and records; it never refuses.
        with open(os.path.join(fixture_repo, "tracked.txt"), "a",
                  encoding="utf-8") as fh:
            fh.write("two\n")
        state = core_io.require_clean_working_tree(fixture_repo, False, "t.py")
        assert state["working_tree_dirty"] is True
        assert state["allow_dirty_flag"] is False
        assert state["reproducibility_status"].startswith("DIRTY")
        assert state["dirty_entries"]

    def test_allow_dirty_marks_the_run_and_records_the_fact(self, fixture_repo) -> None:
        """--allow-dirty marks the run and the state records that it was used."""
        with open(os.path.join(fixture_repo, "tracked.txt"), "a",
                  encoding="utf-8") as fh:
            fh.write("two\n")
        state = core_io.require_clean_working_tree(fixture_repo, True, "t.py")
        assert state["working_tree_dirty"] is True
        assert state["allow_dirty_flag"] is True


class TestCodeVersusArtefacts:
    """Check that the status rests on the code, not on rewritten artefacts.

    In a chained run every stage rewrites tracked tables and manifests, so
    from the second stage on the tree is dirty while the code matches the
    commit (decision GIT-STATE, 2026-11-03). The tree stays recorded as
    dirty; only the status and code_dirty look at the code alone.
    """

    @staticmethod
    def _commit_file(repo: str, rel: str, text: str) -> str:
        path = os.path.join(repo, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        _git(repo, "add", "-f", rel)
        _git(repo, "commit", "-qm", f"add {rel}")
        return path

    @staticmethod
    def _rewrite(path: str, text: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_a_rewritten_tracked_artefact_leaves_the_code_clean(self, fixture_repo) -> None:
        path = self._commit_file(fixture_repo, "output/tables/x.csv", "a\n")
        self._rewrite(path, "b\n")
        state = core_io.require_clean_working_tree(fixture_repo, False, "t.py")
        assert state["working_tree_dirty"] is True
        assert state["dirty_entries"] == [" M output/tables/x.csv"]
        assert state["code_dirty"] is False
        assert state["artefacts_modified"] == 1
        assert state["reproducibility_status"].startswith("clean code")

    def test_a_changed_code_file_is_dirty(self, fixture_repo) -> None:
        with open(os.path.join(fixture_repo, "tracked.txt"), "a",
                  encoding="utf-8") as fh:
            fh.write("two\n")
        state = core_io.require_clean_working_tree(fixture_repo, False, "t.py")
        assert state["code_dirty"] is True
        assert state["artefacts_modified"] == 0
        assert state["reproducibility_status"].startswith("DIRTY")

    def test_code_and_artefact_changes_together_are_dirty(self, fixture_repo) -> None:
        path = self._commit_file(fixture_repo, "pairs/2024_2025/output/tables/y.csv", "a\n")
        self._rewrite(path, "b\n")
        with open(os.path.join(fixture_repo, "tracked.txt"), "a",
                  encoding="utf-8") as fh:
            fh.write("two\n")
        state = core_io.require_clean_working_tree(fixture_repo, False, "t.py")
        assert state["code_dirty"] is True
        assert state["artefacts_modified"] == 1
        assert state["reproducibility_status"].startswith("DIRTY")

    def test_an_untracked_code_file_is_dirty(self, fixture_repo) -> None:
        with open(os.path.join(fixture_repo, "new_stage.py"), "w",
                  encoding="utf-8") as fh:
            fh.write("x = 1\n")
        state = core_io.require_clean_working_tree(fixture_repo, False, "t.py")
        assert state["code_dirty"] is True
        assert state["reproducibility_status"].startswith("DIRTY")

    def test_an_untracked_artefact_changes_nothing(self, fixture_repo) -> None:
        path = os.path.join(fixture_repo, "output", "tables", "z.csv")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self._rewrite(path, "z\n")
        state = core_io.require_clean_working_tree(fixture_repo, False, "t.py")
        assert state["working_tree_dirty"] is False
        assert state["code_dirty"] is False
        assert state["artefacts_modified"] == 0
        assert state["reproducibility_status"].startswith("clean working tree")


class TestStalenessGuard:

    def _pair(self, tmp_path):
        """Write an upstream file and a file derived from it."""
        dep = tmp_path / "upstream.parquet"
        out = tmp_path / "derived.parquet"
        dep.write_text("dep", encoding="utf-8")
        out.write_text("out", encoding="utf-8")
        return dep, out

    def test_silent_when_the_derived_file_is_newer(self, tmp_path) -> None:
        dep, out = self._pair(tmp_path)
        os.utime(dep, (1_000, 1_000))
        os.utime(out, (2_000, 2_000))
        stale = core_io.assert_inputs_not_stale(
            [core_io.StageInput(path=str(out), produced_by="x.py",
                                depends_on=(str(dep),))],
            str(tmp_path), False, "t.py")
        assert stale == []

    def test_fires_when_a_dependency_is_newer(self, tmp_path) -> None:
        """The guard refuses a derived file older than its dependency.

        Such a file parses and has the right columns, but its numbers describe
        a sample that no longer exists.
        """
        dep, out = self._pair(tmp_path)
        os.utime(out, (1_000, 1_000))
        os.utime(dep, (2_000, 2_000))
        with pytest.raises(RuntimeError, match="superseded input"):
            core_io.assert_inputs_not_stale(
                [core_io.StageInput(path=str(out), produced_by="x.py",
                                    depends_on=(str(dep),))],
                str(tmp_path), False, "t.py")

    def test_force_records_the_override_instead_of_hiding_it(self, tmp_path) -> None:
        dep, out = self._pair(tmp_path)
        os.utime(out, (1_000, 1_000))
        os.utime(dep, (2_000, 2_000))
        stale = core_io.assert_inputs_not_stale(
            [core_io.StageInput(path=str(out), produced_by="x.py",
                                depends_on=(str(dep),))],
            str(tmp_path), True, "t.py")
        assert len(stale) == 1


class TestProducerInputsCurrent:
    """A producer manifest's recorded input digests are compared with the files.

    Equal digests are silent; a changed byte refuses and names the producer
    and the file; a missing or malformed manifest refuses before any file is
    compared.
    """

    def _fixture(self, tmp_path):
        """Write two data files and a producer manifest that records them."""
        data = tmp_path / "data"
        data.mkdir()
        a, b = data / "a.csv", data / "b.csv"
        a.write_bytes(b"alpha\n")
        b.write_bytes(b"beta\n")
        manifest = {
            "script": "producer.py",
            "inputs": [{"path": "data/a.csv", "sha256": core_io.sha256_file(str(a))},
                       {"path": "data/b.csv", "sha256": core_io.sha256_file(str(b))}],
        }
        out = tmp_path / "out"
        out.mkdir()
        path = out / "producer_manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return str(path), a, b

    def _check(self, tmp_path, path, force=False, entries=None):
        """Run assert_producer_inputs_current for producer.py."""
        return core_io.assert_producer_inputs_current(
            path, "producer.py", str(tmp_path), force, "t.py", entries=entries)

    def test_equal_digests_return_nothing_and_print_nothing(self, tmp_path, capsys) -> None:
        path, _, _ = self._fixture(tmp_path)
        assert self._check(tmp_path, path) == []
        assert capsys.readouterr().out == ""

    def test_one_changed_byte_refuses_naming_the_producer_and_the_file(self, tmp_path) -> None:
        path, _, b = self._fixture(tmp_path)
        b.write_bytes(b"betA\n")
        with pytest.raises(RuntimeError) as exc:
            self._check(tmp_path, path)
        msg = str(exc.value)
        assert "producer.py" in msg and "data/b.csv" in msg
        assert "data/a.csv" not in msg

    def test_force_records_the_change_instead_of_refusing(self, tmp_path) -> None:
        path, _, b = self._fixture(tmp_path)
        b.write_bytes(b"betA\n")
        records = self._check(tmp_path, path, force=True)
        assert [r["input"] for r in records] == ["data/b.csv"]
        rec = records[0]
        assert rec["status"] == "changed" and rec["producer_script"] == "producer.py"
        assert rec["producer_manifest"] == "out/producer_manifest.json"
        assert len(rec["recorded_sha256"]) == 64 and len(rec["current_sha256"]) == 64
        assert rec["recorded_sha256"] != rec["current_sha256"]

    def test_an_absent_listed_file_is_recorded_not_raised(self, tmp_path) -> None:
        path, _, b = self._fixture(tmp_path)
        b.unlink()
        records = self._check(tmp_path, path)
        assert [(r["input"], r["status"], r["current_sha256"]) for r in records] == [
            ("data/b.csv", "absent", None)]

    def test_a_missing_manifest_refuses_naming_the_producer_and_the_path(self, tmp_path) -> None:
        with pytest.raises(FileNotFoundError) as exc:
            core_io.assert_producer_inputs_current(
                str(tmp_path / "out" / "producer_manifest.json"), "producer.py",
                str(tmp_path), False, "t.py")
        msg = str(exc.value)
        assert "producer.py" in msg and "out/producer_manifest.json" in msg

    def test_a_manifest_without_inputs_refuses(self, tmp_path) -> None:
        path = tmp_path / "producer_manifest.json"
        path.write_text(json.dumps({"script": "producer.py"}), encoding="utf-8")
        with pytest.raises(RuntimeError, match="/inputs"):
            self._check(tmp_path, str(path))

    def test_a_manifest_without_a_script_refuses(self, tmp_path) -> None:
        path = tmp_path / "producer_manifest.json"
        path.write_text(json.dumps({"inputs": []}), encoding="utf-8")
        with pytest.raises(RuntimeError, match="/script"):
            self._check(tmp_path, str(path))

    def _content_fixture(self, tmp_path):
        """Write a parquet and a producer manifest that records its content."""
        import pandas as pd
        proc = tmp_path / "data" / "processed"
        proc.mkdir(parents=True)
        p = proc / "x.parquet"
        pd.DataFrame({"k": ["a", "b"], "v": [1.0, 2.0]}).to_parquet(p, index=False)
        manifest = {"script": "producer.py",
                    "inputs": [core_io._input_record(str(p), str(tmp_path))]}
        path = tmp_path / "producer_manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return str(path), p

    def test_a_content_equal_rewrite_is_current(self, tmp_path) -> None:
        """New bytes with the same content (rows reversed, gzip) are not stale."""
        import pandas as pd
        path, p = self._content_fixture(tmp_path)
        before = core_io.sha256_file(str(p))
        pd.DataFrame({"k": ["b", "a"], "v": [2.0, 1.0]}).to_parquet(
            p, index=False, compression="gzip")
        assert core_io.sha256_file(str(p)) != before
        assert self._check(tmp_path, path) == []

    def test_a_content_change_still_refuses(self, tmp_path) -> None:
        import pandas as pd
        path, p = self._content_fixture(tmp_path)
        pd.DataFrame({"k": ["a", "b"], "v": [1.0, 2.5]}).to_parquet(p, index=False)
        with pytest.raises(RuntimeError, match="data/processed/x.parquet"):
            self._check(tmp_path, path)

    def test_a_manifest_that_is_not_json_refuses(self, tmp_path) -> None:
        path = tmp_path / "producer_manifest.json"
        path.write_text("not a manifest", encoding="utf-8")
        with pytest.raises(RuntimeError) as exc:
            self._check(tmp_path, str(path))
        assert "producer.py" in str(exc.value) and "producer_manifest.json" in str(exc.value)

    def test_a_custom_entry_reader_extends_what_is_compared(self, tmp_path) -> None:
        path, _, _ = self._fixture(tmp_path)
        c = tmp_path / "data" / "c.csv"
        c.write_bytes(b"gamma\n")
        recorded = core_io.sha256_file(str(c))
        c.write_bytes(b"gammA\n")

        def with_c(manifest, label, produced_by):
            return core_io.recorded_input_hashes(manifest, label, produced_by) + [
                ("data/c.csv", recorded)]

        assert self._check(tmp_path, path) == []
        with pytest.raises(RuntimeError, match="data/c.csv"):
            self._check(tmp_path, path, entries=with_c)


class TestManifestWriter:
    """The manifest carries every key the provenance chain depends on."""

    def _manifest(self, tmp_path):
        """Build a stage manifest over one input file."""
        src = tmp_path / "in.csv"
        src.write_text("a,b\n1,2\n", encoding="utf-8")
        return core_io.stage_manifest(
            analysis="a test analysis, long enough to be a name",
            script="t.py", base_dir=str(tmp_path),
            input_paths=[str(src)], outputs=["out/x.csv"],
            runtime_seconds=1.5, git={"commit": "abc"}, seed=None)

    def test_carries_the_required_keys(self, tmp_path) -> None:
        m = self._manifest(tmp_path)
        for key in ("analysis", "script", "executed_utc", "runtime_seconds",
                    "environment", "git", "inputs", "outputs", "seed",
                    "warnings", "stale_inputs_overridden"):
            assert key in m, key

    def test_hashes_every_input(self, tmp_path) -> None:
        m = self._manifest(tmp_path)
        assert len(m["inputs"]) == 1
        assert len(m["inputs"][0]["sha256"]) == 64

    def test_records_the_environment_it_ran_in(self, tmp_path) -> None:
        m = self._manifest(tmp_path)
        assert m["environment"]["python_version"]
        assert "packages" in m["environment"]

    def test_a_null_seed_is_explicit_not_missing(self, tmp_path) -> None:
        """A null seed is written explicitly, not left out.

        "This stage is deterministic" and "nobody wrote the seed down" must
        not look the same in the file.
        """
        m = self._manifest(tmp_path)
        assert "seed" in m and m["seed"] is None


class TestPorcelainEntriesKeepTheirColumns:
    """dirty_entries keeps git's porcelain lines as printed, first entry included.

    Git reports a modified tracked file as ' M path'.
    """

    def test_the_first_dirty_entry_keeps_its_leading_space(self, fixture_repo) -> None:
        with open(os.path.join(fixture_repo, "tracked.txt"), "a",
                  encoding="utf-8") as fh:
            fh.write("two\n")
        state = core_io.git_state(fixture_repo)
        assert state["dirty_entries"] == [" M tracked.txt"]
