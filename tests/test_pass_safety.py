"""test_pass_safety.py - the pass mechanism cannot damage the primary run

COVERS    04_acs_data_load; 07_acs_nfip_match; 09_SQ1_national.main;
          09c_FIAR_response_link; 10_SQ2_threshold;
          core_io.{assert_not_primary_tree, git_state, primary_input,
          primary_reads_extra, primary_years, repo_root} +4 more;
          nfip_universes.{explore_filter_clauses, failure_flag_sql}
PINS      source text of src/ (text pins); monkeypatched PAIR_YEARS,
          _resolve_run_dirs, validate_inputs; runs git
FIXTURES  _clean_env
DATA      synthetic only
REGISTER  CL-4.1; D-H; D-J; F-23; F-30; PASS-1; X-025

PURPOSE
-------
`core_io.run_context()` moves where a run writes. Everything frozen in this
project — the SQ1 and SQ2 baselines, the ledger, the tracked SQ3 artefacts —
lives in the primary tree, so the mechanism has exactly two ways to be wrong,
and both are silent:

  1. it changes something when NOTHING is configured, so the primary run stops
     reproducing its own frozen values;
  2. it fails to change something when a pass IS configured, so a pass writes
     its numbers over the primary tree.

The tests here are the standing proof against both. `test_context_unset_is_identity`
and `test_no_base_dir_left_in_a_rerooted_path` are the two the author named as
the acceptance criterion for the A3 split.

WHY THE GREP TEST IS A TEST AND NOT A ONE-OFF CHECK
---------------------------------------------------
The split is only as good as its completeness: one `os.path.join(BASE_DIR,
"output", "tables", ...)` left behind is one artefact a pass writes into the
primary tree. A check run once during the refactor proves the state on that day;
a test proves it on every day after, including the day someone adds a stage by
copying an old one.
"""

from __future__ import annotations

import glob
import importlib.util
import os
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import core_io  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Every test states its own configuration; none inherits the caller's."""
    monkeypatch.delenv(core_io.FIA_PAIR_ENV, raising=False)
    monkeypatch.delenv(core_io.FIA_UNIVERSE_ENV, raising=False)


# =============================================================
# 1. UNSET IS IDENTITY  — the acceptance criterion
# =============================================================

class TestUnsetIsIdentity:

    def test_run_root_equals_repo_root(self):
        assert core_io.run_root() == core_io.repo_root()

    def test_context_unset_is_identity(self):
        """Every path the context resolves is the pre-split path, enumerated."""
        ctx = core_io.run_context()
        root = core_io.repo_root()
        assert ctx.pair == "primary"
        assert ctx.universe == "owner_sfh"
        assert ctx.pass_role == "primary"
        assert ctx.is_primary is True
        assert ctx.run_root == root
        assert ctx.processed_dir == os.path.join(root, "data", "processed")
        assert ctx.tables_dir == os.path.join(root, "output", "tables")
        assert ctx.logs_dir == os.path.join(root, "output", "logs")

    def test_every_module_resolves_run_root_to_the_repo_root(self):
        """No module may hold a RUN_ROOT that differs from the checkout."""
        root = core_io.repo_root()
        checked = 0
        for path in sorted(glob.glob(os.path.join(SRC, "*.py"))):
            text = Path(path).read_text(encoding="utf-8")
            if "RUN_ROOT" not in text:
                continue
            # read the declaration statically: importing 47 stages here would
            # execute them, which is what load_sibling's caveat warns about
            assert re.search(r"^RUN_ROOT(?:: str)? = (core_io\.run_root\(\)|C\.RUN_ROOT)$",
                             text, re.M), f"{os.path.basename(path)}: RUN_ROOT is not the context's"
            checked += 1
        assert checked >= 30, f"only {checked} modules declare RUN_ROOT"
        assert root == core_io.run_root()

    def test_an_empty_variable_is_the_same_as_unset(self, monkeypatch):
        """`set FIA_PAIR=` on Windows leaves an empty string, not an absence."""
        monkeypatch.setenv(core_io.FIA_PAIR_ENV, "")
        monkeypatch.setenv(core_io.FIA_UNIVERSE_ENV, "   ")
        assert core_io.run_context().is_primary is True
        assert core_io.run_root() == core_io.repo_root()


# =============================================================
# 2. NO BASE_DIR LEFT IN A RE-ROOTED PATH  — the grep, as a test
# =============================================================

REROOTED = r'(?:"data",\s*"processed"|"output",\s*"tables"|"output",\s*"logs"|PROCESSED_DATA_DIR)'


def test_no_base_dir_left_in_a_rerooted_path():
    """A module-level root must never build a re-rooted path.

    `base_dir` as a FUNCTION PARAMETER is deliberately excluded: those are
    dependency-injection seams the tests use to point a stage at a tmp_path, and
    the caller is what decides which root to pass. The module-level constants
    are what this guards.
    """
    offenders = []
    pat = re.compile(r'os\.path\.join\(\s*(?:\n\s*)?BASE_DIR\s*,\s*(?:\n\s*)?' + REROOTED)
    for path in sorted(glob.glob(os.path.join(SRC, "*.py"))):
        if os.path.basename(path) == "core_io.py":
            continue                       # defines the mechanism
        text = Path(path).read_text(encoding="utf-8")
        for m in pat.finditer(text):
            line = text[:m.start()].count("\n") + 1
            offenders.append(f"{os.path.basename(path)}:{line}")
    assert offenders == [], (
        "these sites still build a re-rooted path from BASE_DIR, so a pass would "
        "write into the primary tree:\n  " + "\n  ".join(offenders))


# =============================================================
# 3. A PASS CANNOT REACH THE PRIMARY TREE
# =============================================================

class TestPassCannotWritePrimaryTree:

    @pytest.mark.parametrize("tree", [("data", "processed"),
                                      ("output", "tables"),
                                      ("output", "logs")])
    def test_pass_cannot_write_primary_tree(self, monkeypatch, tree):
        monkeypatch.setenv(core_io.FIA_PAIR_ENV, "2024_2025")
        primary = os.path.join(core_io.repo_root(), *tree, "x.csv")
        with pytest.raises(RuntimeError, match="primary tree"):
            core_io.assert_not_primary_tree(primary)

    def test_a_pass_may_write_its_own_tree(self, monkeypatch):
        monkeypatch.setenv(core_io.FIA_PAIR_ENV, "2024_2025")
        ctx = core_io.run_context()
        own = os.path.join(ctx.tables_dir, "sq3", "x.csv")
        assert core_io.assert_not_primary_tree(own) == own

    def test_the_primary_run_is_not_restricted(self):
        primary = os.path.join(core_io.repo_root(), "output", "tables", "x.csv")
        assert core_io.assert_not_primary_tree(primary) == primary

    def test_the_three_trees_move_together(self, monkeypatch):
        monkeypatch.setenv(core_io.FIA_PAIR_ENV, "2024_2025")
        ctx = core_io.run_context()
        for d in (ctx.processed_dir, ctx.tables_dir, ctx.logs_dir):
            assert os.path.join("pairs", "2024_2025") in d

    def test_shared_trees_do_not_move(self, monkeypatch):
        """data/raw, data/reference and output/figures are shared, not re-rooted."""
        monkeypatch.setenv(core_io.FIA_PAIR_ENV, "2024_2025")
        assert core_io.repo_root() == os.path.dirname(
            os.path.dirname(os.path.abspath(core_io.__file__)))
        for tree in (("data", "raw"), ("data", "reference"),
                     ("output", "figures")):
            assert tree not in core_io.REROOTED_TREES


# =============================================================
# 4. THE CONFIGURATION IS VALIDATED, NOT TRUSTED
# =============================================================

class TestConfiguration:

    @pytest.mark.parametrize("pair", ["2021_2022", "primary_2", "2022-2023", "all",
                                      "2022_2023"])
    def test_an_unknown_pair_raises(self, monkeypatch, pair):
        monkeypatch.setenv(core_io.FIA_PAIR_ENV, pair)
        with pytest.raises(ValueError, match="not a configured pair"):
            core_io.run_context()

    def test_a_set_universe_variable_is_refused(self, monkeypatch):
        """CL-4.1 removed the universe passes. A shell that still sets the
        variable must not run silently as the primary pass."""
        monkeypatch.setenv(core_io.FIA_UNIVERSE_ENV, "mobile_home")
        with pytest.raises(ValueError, match="universe passes were removed"):
            core_io.run_context()

    def test_no_three_year_years_configuration(self, monkeypatch):
        """The 60 min/max(YEARS) sites are not refactored; three years is refused."""
        monkeypatch.setattr(core_io, "PAIR_YEARS",
                            dict(core_io.PAIR_YEARS, primary=(2022, 2023, 2024)))
        with pytest.raises(ValueError, match="exactly two"):
            _ = core_io.run_context().years

    @pytest.mark.parametrize("pair,expected", [("2024_2025", (2024, 2025))])
    def test_a_pass_carries_its_own_years(self, monkeypatch, pair, expected):
        """A pass must not change when config.YEARS changes."""
        monkeypatch.setenv(core_io.FIA_PAIR_ENV, pair)
        assert core_io.run_context().years == expected

    def test_every_pair_and_universe_has_a_pass_role(self):
        for pair in core_io.PAIR_YEARS:
            assert pair in core_io.PASS_ROLE_BY_PAIR

    def test_stage_manifest_emits_the_pass_block_on_the_production_path(
            self, monkeypatch, tmp_path):
        """X-004a: the PRODUCTION path, not just the helper. Every manifest a
        stage writes must say which pass produced it, so an artefact found on
        disk can be attributed without its directory."""
        monkeypatch.delenv(core_io.FIA_PAIR_ENV, raising=False)
        monkeypatch.delenv(core_io.FIA_UNIVERSE_ENV, raising=False)
        ctx = core_io.run_context()
        m = core_io.stage_manifest(
            analysis="t", script="t.py", base_dir=str(tmp_path),
            input_paths=[], outputs=[], runtime_seconds=0.0, git={})
        for key in ("pair", "universe", "pass_role"):
            assert key in m, f"stage_manifest dropped {key}"
            assert m[key] == getattr(ctx, key)

    def test_stage_manifest_needs_no_config_for_the_pass_block(
            self, monkeypatch, tmp_path):
        """The reason `years` is NOT in the pass block: config.py is gitignored,
        so a fresh clone has none. A manifest must still be buildable there."""
        monkeypatch.delenv(core_io.FIA_PAIR_ENV, raising=False)
        monkeypatch.delenv(core_io.FIA_UNIVERSE_ENV, raising=False)
        monkeypatch.setitem(sys.modules, "config", None)   # import config -> raises
        m = core_io.stage_manifest(
            analysis="t", script="t.py", base_dir=str(tmp_path),
            input_paths=[], outputs=[], runtime_seconds=0.0, git={})
        assert m["pass_role"] == "primary"
        assert "years" not in m


# =============================================================
# 5. THE SCOPE LOCK
# =============================================================

class TestPrimaryOnlyStages:
    """A stage whose paths merely RESOLVE under a pass is not a stage whose
    design has been specified for that pass. These eleven abort instead.

    PASS-1 (author rulings 2026-09-30, R3): 09c and 13 are in the pass chain
    and come off the list; 09 and 09b (X-025, now enforced) and 11b and 11c
    (outside the pass) go on."""

    def test_the_list_matches_the_authors_enumeration(self):
        expected = {
            "03b_counting_unit_diagnostic", "03c_rate_generation_cohorts",
            "09_SQ1_national", "09b_SQ1_robustness",
            "09d_benchmark_appendix", "09e_income_basis_comparison",
            # SQ1-2020 (2026-10-15): the 2020 benchmark, primary-only by design (D2)
            "09f_SQ1_benchmark_2020",
            "11b_SQ3_coverage_gaps", "11c_SQ3_group_means", "14_casestudies",
            "14b_casestudies_robustness", "15_nfip_long_run_policy_count",
        }
        assert set(core_io.PRIMARY_ONLY_STAGES) == expected

    def test_every_listed_stage_exists(self):
        for name in core_io.PRIMARY_ONLY_STAGES:
            assert os.path.exists(os.path.join(SRC, f"{name}.py")), name

    def test_every_listed_stage_calls_the_guard(self):
        """The guard is only worth anything if the stage actually calls it."""
        missing = []
        for name in core_io.PRIMARY_ONLY_STAGES:
            text = Path(os.path.join(SRC, f"{name}.py")).read_text(encoding="utf-8")
            if f'core_io.require_primary_run("{name}")' not in text:
                missing.append(name)
        assert missing == [], f"stages not calling the guard: {missing}"

    @pytest.mark.parametrize("name", core_io.PRIMARY_ONLY_STAGES)
    @pytest.mark.parametrize("var,value", [("FIA_PAIR", "2024_2025")])
    def test_the_guard_aborts_with_the_specified_message(self, monkeypatch,
                                                         name, var, value):
        monkeypatch.setenv(var, value)
        with pytest.raises(SystemExit) as exc:
            core_io.require_primary_run(name)
        msg = str(exc.value)
        assert msg == (
            f"stage {name} is not defined for pass {value}; see "
            f"PASS-1 in docs/decisions_sq1.md")

    @pytest.mark.parametrize("name", core_io.PRIMARY_ONLY_STAGES)
    def test_the_guard_is_silent_on_the_primary_run(self, name):
        assert core_io.require_primary_run(name) is None


# =============================================================
# 6. THE CLEAN-TREE GUARD MUST NOT MAKE A PASS UNRUNNABLE
# =============================================================

class TestArtefactTrees:
    """A pass writes its whole tree under `pairs/`.

    If the clean-tree guard did not excuse untracked files there, the FIRST
    stage of a pass would leave the tree dirty and the SECOND would refuse to
    start — the guard would make a pass unrunnable. Excusing them is therefore
    necessary; excusing anything MORE would be a hole, so both directions are
    pinned here.
    """

    def test_the_pass_roots_are_excused(self):
        assert "pairs/" in core_io.ARTEFACT_TREES

    def test_the_original_two_are_still_excused(self):
        assert "output/" in core_io.ARTEFACT_TREES
        assert "data/" in core_io.ARTEFACT_TREES

    def test_nothing_else_is_excused(self):
        assert set(core_io.ARTEFACT_TREES) == {"output/", "data/", "pairs/"}

    @staticmethod
    def _repo(tmp_path):
        import subprocess
        for cmd in (["init", "-q"],
                    ["config", "user.email", "t@example.invalid"],
                    ["config", "user.name", "t"]):
            subprocess.run(["git", *cmd], cwd=tmp_path, check=True,
                           capture_output=True)
        (tmp_path / "seed.txt").write_text("seed\n", encoding="utf-8")
        subprocess.run(["git", "add", "seed.txt"], cwd=tmp_path, check=True,
                       capture_output=True)
        subprocess.run(["git", "commit", "-qm", "seed"], cwd=tmp_path,
                       check=True, capture_output=True)
        return tmp_path

    @pytest.mark.parametrize("rel", [
        "pairs/2024_2025/output/tables/sq3/result.csv",
        "pairs/2024_2025/data/processed/x.parquet",
        "output/tables/sq1/primary/x.csv",
        "data/processed/y.parquet",
    ])
    def test_an_untracked_artefact_is_excused(self, tmp_path, rel):
        repo = self._repo(tmp_path)
        f = repo / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x\n", encoding="utf-8")
        state = core_io.git_state(str(repo))
        assert state["working_tree_dirty"] is False, state["dirty_entries"]
        assert state["untracked_artefacts_ignored"] == 1

    @pytest.mark.parametrize("rel", [
        "src/new_stage.py",
        "tests/test_new.py",
        "docs/note.md",
        "pairs.py",                     # a file merely NAMED like the tree
        "notpairs/output/tables/x.csv",
    ])
    def test_an_untracked_file_elsewhere_is_still_dirty(self, tmp_path, rel):
        repo = self._repo(tmp_path)
        f = repo / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x\n", encoding="utf-8")
        state = core_io.git_state(str(repo))
        assert state["working_tree_dirty"] is True
        assert state["untracked_artefacts_ignored"] == 0

    def test_a_modified_tracked_file_counts_even_under_a_pass_root(self,
                                                                  tmp_path):
        """Only UNTRACKED files are excused. A tracked artefact that CHANGED is
        exactly what the guard exists to catch."""
        import subprocess
        repo = self._repo(tmp_path)
        f = repo / "pairs" / "2024_2025" / "output" / "tables" / "r.csv"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("a\n", encoding="utf-8")
        subprocess.run(["git", "add", "-f", str(f)], cwd=repo, check=True,
                       capture_output=True)
        subprocess.run(["git", "commit", "-qm", "add"], cwd=repo, check=True,
                       capture_output=True)
        f.write_text("b\n", encoding="utf-8")
        state = core_io.git_state(str(repo))
        assert state["working_tree_dirty"] is True


# =============================================================
# 7. REUSE MUST NEVER BECOME THE DEFAULT
# =============================================================
# `acs_vintage_for(year, allow_reuse=True)` returns the PREVIOUS vintage for a
# year that has none of its own (2025 -> 2024). That is admissible for the
# denominator of a CHANGE outcome and for nothing else. The flag defaults to
# False so the safe answer is the one a caller gets without thinking; this pins
# the other half — that no call site turns it on outside the pass path.
#
# It is a grep, deliberately, for the same reason
# `test_no_base_dir_left_in_a_rerooted_path` is: the property is about the
# SOURCE — which sites ask for reuse — and a runtime test would only see the
# branches that happen to execute.

#: Files permitted to request a reused vintage, mapped to the reason. A new
#: entry is an author decision about where a non-contemporaneous income
#: denominator may be used, so the list is short and each line says why.
ALLOW_REUSE_CALL_SITES: dict[str, str] = {
    # (empty) — the [2024, 2025] change models take their denominator from the
    # 2024 frame stage 06 already wrote, so nothing needs to ask for reuse at
    # the call site. If that changes, add the file here with its reason.
}


def _load_acs_registry():
    spec = importlib.util.spec_from_file_location(
        "_acs_registry_for_test", os.path.join(SRC, "04_acs_data_load.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_acs_registry_for_test"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_no_call_site_requests_a_reused_vintage_outside_the_pass_path():
    offenders = []
    pat = re.compile(r"allow_reuse\s*=\s*True")
    for path in sorted(glob.glob(os.path.join(SRC, "*.py"))):
        name = os.path.basename(path)
        if name == "04_acs_data_load.py":
            continue          # the definition's own signature and docstring
        if name in ALLOW_REUSE_CALL_SITES:
            continue
        text = Path(path).read_text(encoding="utf-8")
        for m in pat.finditer(text):
            offenders.append(f"{name}:{text[:m.start()].count(chr(10)) + 1}")
    assert offenders == [], (
        "these call sites request a REUSED ACS vintage but are not on the "
        "permitted list, so a non-contemporaneous income denominator could "
        "reach a level statistic: " + ", ".join(offenders)
        + " — add the file to ALLOW_REUSE_CALL_SITES with a reason, or take the "
          "denominator from the frame stage 06 already wrote.")


def test_the_reuse_flag_defaults_to_false_and_is_keyword_only():
    """The safe answer must be the one a caller gets by not thinking about it,
    and `acs_vintage_for(2025, True)` must not be spellable by accident."""
    import inspect
    sig = inspect.signature(_load_acs_registry().acs_vintage_for)
    assert sig.parameters["allow_reuse"].default is False
    assert sig.parameters["allow_reuse"].kind is inspect.Parameter.KEYWORD_ONLY


def test_a_reuse_year_has_no_valid_level():
    acs = _load_acs_registry()
    assert acs.ACS_DENOMINATOR_REUSE, "the registry is empty; this test is vacuous"
    for year in acs.ACS_DENOMINATOR_REUSE:
        assert acs.acs_level_is_valid(year) is False
        assert year not in acs.ACS_VINTAGE
        with pytest.raises(ValueError, match="no ACS vintage of its own"):
            acs.acs_vintage_for(year)
        assert acs.acs_vintage_for(year, allow_reuse=True) == \
            acs.ACS_DENOMINATOR_REUSE[year]


def test_the_two_registries_do_not_overlap():
    """A year cannot both have a vintage and borrow one."""
    acs = _load_acs_registry()
    assert set(acs.ACS_VINTAGE) & set(acs.ACS_DENOMINATOR_REUSE) == set()


def test_an_unregistered_year_raises_rather_than_defaulting():
    acs = _load_acs_registry()
    for year in (2019, 2021, 2026, 2030):
        with pytest.raises(ValueError, match="not registered"):
            acs.acs_vintage_for(year)
        with pytest.raises(ValueError, match="not registered"):
            acs.acs_vintage_for(year, allow_reuse=True)


def test_stage_04_does_not_download_a_reuse_year():
    acs = _load_acs_registry()
    assert acs.acs_download_years([2024, 2025]) == [2024]


# =============================================================
# 8. NATIONAL-PRIMARY TERCILE CUTS, AND THE D-H DELTA TABLE
# =============================================================

def _load_threshold():
    spec = importlib.util.spec_from_file_location(
        "_threshold_for_test", os.path.join(SRC, "10_SQ2_threshold.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_threshold_for_test"] = mod
    spec.loader.exec_module(mod)
    return mod


class TestTercileCutsAreNationalPrimary:
    """A tract's income band must not depend on which pass looked at it.

    The two intervals are reported side by side (D-J item 3). If each pass cut
    its own terciles, the same tract could be "low" in one block and "medium" in
    another purely because the cut points moved — and side-by-side bands that do
    not mean the same thing are worse than no bands at all.
    """

    def test_the_primary_run_reads_its_own_baseline(self):
        tr = _load_threshold()
        proc = os.path.join(core_io.repo_root(), "data", "processed")
        path, rec = tr.tercile_cut_source(proc)
        assert path.startswith(proc)
        assert str(tr.BASELINE_YEAR) in os.path.basename(path)
        assert rec["income_tercile_cuts_scope"] == "national-primary"
        assert rec["pass_role"] == "primary"

    @pytest.mark.parametrize("var,value,role", [
        ("FIA_PAIR", "2024_2025", "replication_2024_2025"),
    ])
    def test_a_pass_reads_the_primary_trees_cuts(self, monkeypatch, var,
                                                 value, role):
        monkeypatch.setenv(var, value)
        tr = _load_threshold()
        ctx = core_io.run_context()
        proc = os.path.join(ctx.run_root, "data", "processed")
        path, rec = tr.tercile_cut_source(proc)
        primary_base = min(core_io.primary_years())
        # the PRIMARY tree, and the PRIMARY baseline year — not this run's
        assert path.startswith(os.path.join(ctx.repo_root, "data", "processed"))
        assert not path.startswith(proc) or ctx.is_primary
        assert f"_{primary_base}." in os.path.basename(path)
        assert rec["pass_role"] == role
        assert "does not depend on which pass" in rec["income_tercile_cuts_note"]

    def test_the_pass_baseline_is_not_what_is_read(self, monkeypatch):
        """The point of the rule, stated as its own test: the [2024, 2025] pass
        has BASELINE_YEAR 2024 and still cuts on 2023."""
        monkeypatch.setenv("FIA_PAIR", "2024_2025")
        tr = _load_threshold()
        assert tr.BASELINE_YEAR == 2024
        path, _ = tr.tercile_cut_source(
            os.path.join(core_io.run_context().run_root, "data", "processed"))
        assert "_2023." in os.path.basename(path)
        assert "_2024." not in os.path.basename(path)

    def test_the_manifest_block_records_the_file_not_a_claim(self):
        tr = _load_threshold()
        _, rec = tr.tercile_cut_source(
            os.path.join(core_io.repo_root(), "data", "processed"))
        assert set(rec) == {"income_tercile_cuts_source",
                            "income_tercile_cuts_scope",
                            "income_tercile_cuts_note", "pass_role"}
        assert rec["income_tercile_cuts_source"].startswith("data/processed/")


class TestPairEligibilityDelta:
    """PASS-1 R2 (was D-H): pass-specific eligibility, and this table sizes it
    on unit_id, nationally and per state."""

    def test_the_primary_run_writes_nothing(self):
        tr = _load_threshold()
        dirs = tr.resolve_out_dirs("final", core_io.repo_root())
        assert tr.write_pair_eligibility_delta(
            dirs["proc_dir"], dirs["results_dir"]) is None

    def test_a_pass_writes_into_its_own_tree(self, monkeypatch, tmp_path):
        monkeypatch.setenv("FIA_PAIR", "2024_2025")
        tr = _load_threshold()
        ctx = core_io.run_context()
        results = tmp_path / "sq2"
        path = tr.write_pair_eligibility_delta(
            os.path.join(ctx.run_root, "data", "processed"), str(results))
        assert path is not None
        assert os.path.basename(path) == tr.PAIR_ELIGIBILITY_DELTA_FILENAME
        text = Path(path).read_text(encoding="utf-8")
        assert "replication_2024_2025" in text
        assert "pass_specific" in text
        assert "RULED (PASS-1 R2" in text

    def test_primary_reads_are_recorded_only_in_a_pass(self, monkeypatch):
        """PASS-1 ruling 2: the primary manifest gains nothing; a pass records
        every input outside its own root, and none under it."""
        shared = core_io.primary_input("data/processed/fiar_tract_B19013_2024.parquet")
        assert core_io.primary_reads_extra([shared]) == {}
        monkeypatch.setenv("FIA_PAIR", "2024_2025")
        own = os.path.join(core_io.run_root(), "data", "processed", "unit_panel_2024_2025.parquet")
        rec = core_io.primary_reads_extra([shared, own])
        assert [r["path"] for r in rec["primary_tree_reads"]] == [
            "data/processed/fiar_tract_B19013_2024.parquet"]

    def test_synthetic_panels_on_unit_id(self, monkeypatch, tmp_path):
        """Two hand-made unit panels: eligibility is in_fiar_panel; units are
        matched on unit_id; the national row and one row per state count
        both / one-only; the policy columns count 2024, the shared year, from
        n_policies_y1 of the primary pair and n_policies_y0 of the pass."""
        import pandas as pd
        monkeypatch.setenv("FIA_PAIR", "2024_2025")
        tr = _load_threshold()
        proc = tmp_path / "proc"
        proc.mkdir()
        cols = ["unit_id", "state_fips", "is_merged", "in_fiar_panel",
                "n_policies_y0", "n_policies_y1"]
        primary = pd.DataFrame([
            ("A", "12", False, True, 99, 10),     # both
            ("B", "12", True, True, 99, 20),      # primary only
            ("C", "48", False, True, 99, 30),     # both
            ("X", "48", False, False, 99, 5),     # not eligible: not counted
        ], columns=cols)
        pass_ = pd.DataFrame([
            ("A", "12", False, True, 11, 0),
            ("C", "48", False, True, 31, 0),
            ("D", "48", True, True, 40, 0),       # pass only
            ("X", "48", False, True, 6, 12),      # eligible in the pass only
        ], columns=cols)
        primary_path = tmp_path / "unit_panel_2023_2024.parquet"
        primary.to_parquet(primary_path, index=False)
        pass_.to_parquet(proc / "unit_panel_2024_2025.parquet", index=False)

        path = tr.write_pair_eligibility_delta(str(proc), str(tmp_path / "out"),
                                               primary_panel=str(primary_path))
        out = pd.read_csv(path, dtype={"state_fips": str}).fillna({"state_fips": ""})
        assert set(out["compared_on"]) == {"unit_id"}
        nat = out[out["scope"] == "national"].iloc[0]
        assert nat["status"] == "COMPARED"
        assert (nat["n_primary"], nat["n_pass"], nat["n_both"],
                nat["n_primary_only"], nat["n_pass_only"]) == (3, 4, 2, 1, 2)
        assert (nat["n_merged_primary"], nat["n_merged_pass"]) == (1, 1)
        assert str(nat["shared_year"]) == "2024"
        assert (nat["policies_primary"], nat["policies_pass"]) == (60, 88)
        assert (nat["policies_primary_only"], nat["policies_pass_only"]) == (20, 46)
        by_state = out[out["scope"] == "state"].set_index("state_fips")
        assert list(by_state.index) == ["12", "48"]
        assert (by_state.loc["12", "n_both"], by_state.loc["12", "n_primary_only"],
                by_state.loc["12", "n_pass_only"]) == (1, 1, 0)
        assert (by_state.loc["48", "n_both"], by_state.loc["48", "n_primary_only"],
                by_state.loc["48", "n_pass_only"]) == (1, 0, 2)

    def test_a_missing_file_is_reported_not_skipped(self, monkeypatch, tmp_path):
        """No run has happened yet, so the pass has no tract file. That is a
        row saying so, not an absent row."""
        monkeypatch.setenv("FIA_PAIR", "2024_2025")
        tr = _load_threshold()
        path = tr.write_pair_eligibility_delta(
            str(tmp_path / "nonexistent_proc"), str(tmp_path))
        text = Path(path).read_text(encoding="utf-8")
        assert "NOT COMPARABLE" in text
        assert "has no such file" in text

    def test_it_refuses_to_write_into_the_primary_tree(self, monkeypatch):
        monkeypatch.setenv("FIA_PAIR", "2024_2025")
        tr = _load_threshold()
        primary_results = os.path.join(core_io.repo_root(), "output",
                                       "tables", "sq2", "primary")
        with pytest.raises(RuntimeError, match="primary tree"):
            tr.write_pair_eligibility_delta(
                os.path.join(core_io.repo_root(), "data", "processed"),
                primary_results)


# =============================================================
# 9. THE REMAINING §6 PAIR-SAFETY TESTS
# =============================================================
# The 2022 extension audit's list of future regression tests (removed in
# CL-4.1), §6, named four tests as NEW. One is above (three-year
# configuration); these are the rest.


class TestSq1PrimaryYearIsPinned:
    """§6: "once `09_SQ1_national.PRIMARY_YEAR` stops being `max(YEARS)`,
    assert it equals 2024 regardless of configuration, so a pass cannot
    re-point the frozen H1 benchmark"."""

    @staticmethod
    def _primary_year(path: str) -> int:
        src = Path(os.path.join(SRC, path)).read_text(encoding="utf-8")
        m = re.search(r"^PRIMARY_YEAR: int = (\d+)$", src, re.M)
        assert m, f"{path}: PRIMARY_YEAR is not a pinned literal"
        return int(m.group(1))

    @pytest.mark.parametrize("stage", ["09_SQ1_national.py",
                                       "09b_SQ1_robustness.py",
                                       "09d_benchmark_appendix.py"])
    def test_it_is_a_literal_not_max_years(self, stage):
        src = Path(os.path.join(SRC, stage)).read_text(encoding="utf-8")
        assert "PRIMARY_YEAR: int = max(YEARS)" not in src, (
            f"{stage} still derives PRIMARY_YEAR from YEARS; a [2024, 2025] "
            f"pass would re-point H1 to 2025 — a different hypothesis under the "
            f"same name")
        assert self._primary_year(stage) == 2024

    @pytest.mark.parametrize("stage", ["09_SQ1_national.py",
                                       "09b_SQ1_robustness.py",
                                       "09d_benchmark_appendix.py"])
    def test_all_three_agree(self, stage):
        assert self._primary_year(stage) == \
            self._primary_year("09_SQ1_national.py")

    def test_the_pin_is_checked_against_the_primary_pair(self):
        """The stages assert the pin is in YEARS under the primary run, so a
        config change makes a sentence rather than a silent mismatch."""
        src = Path(os.path.join(SRC, "09_SQ1_national.py")).read_text(encoding="utf-8")
        assert "_ctx.is_primary and PRIMARY_YEAR not in YEARS" in src

    def test_2024_is_in_the_primary_pair(self):
        assert 2024 in core_io.primary_years()


class TestStage03AttritionReconciles:
    """§6: "the per-filter 13-26 breakdown's final count equals the applied
    conjunction's, for EVERY configured pair. This is the test that would have
    caught EQ22-004"."""

    def test_the_reconciliation_assertion_exists_in_the_stage(self):
        src = Path(os.path.join(SRC, "03_nfip_filters_applied.py")).read_text(encoding="utf-8")
        assert "does not reconcile with the applied filter" in src
        assert "raise AssertionError" in src

    @pytest.mark.parametrize("universe", ["owner_sfh"])
    def test_the_flags_reconcile_with_the_conjunction(self, universe):
        """The property itself, on a synthetic table with NULLs in every
        filtered column — the case in which a flag and the conjunction
        can disagree."""
        duckdb = pytest.importorskip("duckdb")
        sys.path.insert(0, SRC)
        import nfip_universes as U  # noqa: PLC0415

        clauses = U.explore_filter_clauses(universe, alias="r")
        cols = sorted({m for _, c in clauses
                       for m in re.findall(r"\br\.(\w+)", c)})
        con = duckdb.connect()
        # three rows per column: true-ish, false-ish and NULL, so every clause
        # meets a NULL somewhere
        decls = ", ".join(f'"{c}" VARCHAR' for c in cols)
        con.execute(f"CREATE TABLE raw(id INTEGER, {decls})")
        vals = {
            "agricultureStructureIndicator": ["false", "true", None],
            "condominiumCoverageTypeCode": ["N", "A", None],
            "construction": ["false", "true", None],
            "houseOfWorshipIndicator": ["false", "true", None],
            "nonProfitIndicator": ["false", "true", None],
            "numberOfFloorsInInsuredBuilding": ["1", "5", None],
            "policyTermIndicator": ["1", "2", None],
            "primaryResidenceIndicator": ["true", "false", None],
            "regularEmergencyProgramIndicator": ["R", "E", None],
            "smallBusinessIndicatorBuilding": ["false", "true", None],
            "buildingDescriptionCode": ["1", "8", None],
            "rentalPropertyIndicator": ["false", "true", None],
            "tenantIndicator": ["false", "true", None],
            "stateOwnedIndicator": ["false", "true", None],
        }
        for i in range(3):
            row = [str(i)] + [
                "NULL" if vals[c][i] is None else f"'{vals[c][i]}'" for c in cols]
            con.execute(f"INSERT INTO raw VALUES ({', '.join(row)})")

        # cast the VARCHARs the way the real columns are typed
        cast = {c: (f'TRY_CAST("{c}" AS BOOLEAN)' if vals[c][0] in ("false", "true")
                    else f'TRY_CAST("{c}" AS INTEGER)' if vals[c][0].isdigit()
                    else f'"{c}"') for c in cols}
        proj = ", ".join(f'{expr} AS "{c}"' for c, expr in cast.items())
        con.execute(f"CREATE VIEW r AS SELECT id, {proj} FROM raw")

        where = " AND ".join(c.replace("r.", "") for _, c in clauses)
        kept = con.execute(f"SELECT COUNT(*) FROM r WHERE {where}").fetchone()[0]

        surviving = con.execute("SELECT id FROM r").df()
        for _, clause in clauses:
            flag = U.failure_flag_sql(clause.replace("r.", ""))
            removed = {x[0] for x in
                       con.execute(f"SELECT id FROM r WHERE {flag}").fetchall()}
            surviving = surviving[~surviving["id"].isin(removed)]
        con.close()

        assert len(surviving) == kept, (
            f"{universe}: the per-filter flags keep {len(surviving)} rows, the "
            f"conjunction keeps {kept} — EQ22-004 has reopened")


class TestSq1RefusesAnInvalidLevelYear:
    """§3 of the brief: a year whose denominator is a reused vintage has no
    valid level statistic, and every table stage 09 writes is a level."""

    def test_the_refusal_is_in_the_loader(self):
        src = Path(os.path.join(SRC, "09_SQ1_national.py")).read_text(encoding="utf-8")
        assert "fiar_level_valid" in src
        assert "refusing to compute a LEVEL statistic" in src

    def test_it_reads_the_flag_from_the_data_not_a_registry(self):
        """09's module-hygiene contract pins the siblings it may load by path to
        07 alone; the flag therefore travels in the file."""
        src = Path(os.path.join(SRC, "09_SQ1_national.py")).read_text(encoding="utf-8")
        assert "load_sibling(\"04_acs_data_load.py\"" not in src
        assert 'df["fiar_level_valid"]' in src

    def test_stage_07_writes_the_flag_that_09_reads(self):
        src = Path(os.path.join(SRC, "07_acs_nfip_match.py")).read_text(encoding="utf-8")
        assert 'df_matched["fiar_level_valid"]' in src
        assert '"fiar_level_valid": _acs.acs_level_is_valid(year)' in src


# =============================================================
# PASS-1 (a) - the 2024->2025 change chain writes under RUN_ROOT
# =============================================================
# Author rulings 2026-09-30 (R3): 07b -> 09c -> 10_SQ2_indicators -> sq2_hls ->
# 10_SQ2_threshold -> 10b -> 10d -> 10e -> sq2_segmented -> 11 (H5) -> 13 run
# in the pass. Each root below was a site the PASS-1 census found building a
# pass output (or a pass read) from the repository root. Text-level, like the
# grep in section 2: the failure is a path spelled from the wrong root.

def _src(name: str) -> str:
    return open(os.path.join(SRC, name), encoding="utf-8").read()


class TestPassChainRoots:

    @pytest.mark.parametrize("name", ["07b_tract_units.py", "11_SQ3_equity.py"])
    def test_the_stage_declares_the_contexts_run_root(self, name):
        assert re.search(r"^RUN_ROOT(?:: str)? = core_io\.run_root\(\)$", _src(name), re.M)

    @pytest.mark.parametrize("name", ["10_SQ2_threshold.py", "10b_SQ2_robustness.py",
                                      "10d_SQ2_regime_coefficients.py",
                                      "10e_SQ2_slopes.py"])
    def test_outputs_resolve_under_run_root(self, name):
        text = _src(name)
        assert "resolve_out_dirs(mode, RUN_ROOT)" in text or \
            'resolve_out_dirs("final", RUN_ROOT)' in text
        assert not re.search(r"resolve_out_dirs\([^)]*(BASE_DIR|base_dir)\)", text), (
            f"{name} still resolves an output directory from the repository root")

    def test_sq2_hls_reads_and_writes_on_run_root(self):
        """F-30: the points are written where 10 reads them, and the Part B
        diagnostic is a declared file under the run's logs, not in %TEMP%."""
        text = _src("sq2_hls.py")
        assert 'resolve_out_dirs("final", run_root)' in text
        assert 'os.environ.get("TEMP"' not in text
        assert "HLS_PART_B_DIAG_RELPATH" in text
        assert "load_mandatory_points(\n            RUN_ROOT," in _src("10_SQ2_threshold.py")

    def test_11_writes_under_run_root(self):
        """F-23: tables, figures and the log under RUN_ROOT."""
        text = _src("11_SQ3_equity.py")
        assert "tables_dir = os.path.join(run_root, OUT_TABLES)" in text
        assert "figures_dir = os.path.join(run_root, OUT_FIGURES)" in text
        assert "core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, OUT_LOG))" in text

    def test_the_indicators_manifest_and_09c_results_are_under_run_root(self):
        assert "path = os.path.join(RUN_ROOT, OUT_MANIFEST)" in _src("10_SQ2_indicators.py")
        text = _src("09c_FIAR_response_link.py")
        assert "res_dir = _response_results_dir(RUN_ROOT)" in text
        assert "run_root=RUN_ROOT" in text

    def test_sq2_segmented_figure_is_under_run_root(self):
        assert "figure_path = os.path.join(RUN_ROOT, FIGURE_REL)" in _src("sq2_segmented.py")

    def test_13_checks_git_at_the_repository_root(self):
        assert "require_clean_working_tree(BASE_DIR, allow_dirty, SCRIPT)" in _src("13_figures.py")


class TestX025StageNineRefusesAPass:
    """X-025, enforced (PASS-1): 09 raises when FIA_PAIR is set, before it reads
    anything - the input validation is the first file access in main()."""

    def test_09_raises_before_reading(self, monkeypatch):
        monkeypatch.setenv("FIA_PAIR", "2024_2025")
        spec = importlib.util.spec_from_file_location(
            "_sq1_national_x025", os.path.join(SRC, "09_SQ1_national.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["_sq1_national_x025"] = mod
        spec.loader.exec_module(mod)

        def _no_read(*_a, **_k):
            raise AssertionError("09 read an input under a pass")
        monkeypatch.setattr(mod.core_io, "validate_inputs", _no_read)
        monkeypatch.setattr(mod, "_resolve_run_dirs", _no_read)
        with pytest.raises(SystemExit, match="not defined for pass 2024_2025"):
            mod.main()

    def test_the_guard_also_precedes_the_log(self):
        """The __main__ block opens the primary log in write mode; the guard
        comes first there too."""
        for name, stage in (("09_SQ1_national.py", "09_SQ1_national"),
                            ("09b_SQ1_robustness.py", "09b_SQ1_robustness")):
            text = _src(name)
            main_block = text[text.index('if __name__ == "__main__":'):]
            assert main_block.index(f'core_io.require_primary_run("{stage}")') < \
                main_block.index("_tee = ")
