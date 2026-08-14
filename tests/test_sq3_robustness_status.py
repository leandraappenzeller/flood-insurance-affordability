"""
tests/test_sq4_robustness_status.py
===================================
The 2026-08-13 reporting cleanup of src/11b_SQ3_robustness.py, held in place.

WHAT WENT WRONG, AND WHAT THESE TESTS PIN
-----------------------------------------
Since D1 was committed, R1-R9 iterate a METRICS list that contains NO current
primary SQ3 outcome. The console did not say so: R8 announced "Tested model (the
primary adjusted specification, per metric)" and R1 announced "primary tables use
county-cluster", so a reader of the transcript could take tract-total coverage,
the three tract-total deductibles and the legacy policy-count model for active
primary estimands. The block classification was correct in the module header and
nowhere else.

The cleanup is REPORTING ONLY. Every test below is therefore one of two kinds:

  1. the wording is right now, and the old wording is gone from the console;
  2. nothing that decides a number moved — asserted by comparing the parse tree
     against git HEAD with print statements and the two new metadata keys
     removed, so a coefficient could not change without failing here.

Type 2 is the important half. A "status labels only" claim is exactly the kind
that is easy to make and easy to break, and this environment cannot always run
the batteries (they need LAPACK), so the guard is structural rather than a
re-run.

RUN
---
  python -m pytest tests/test_sq4_robustness_status.py -v
"""

from __future__ import annotations

import ast
import importlib.util
import inspect
import io
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_RB_FILE = "11b_SQ3_robustness.py"


def _load(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, filename))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


rb = _load(_RB_FILE, "sq4_robustness_status")

with open(os.path.join(_SRC, _RB_FILE), encoding="utf-8") as _fh:
    _RB_SRC = _fh.read()
_RB_TREE = ast.parse(_RB_SRC)


# =============================================================
# Helpers
# =============================================================

def _console_strings(fnname: str) -> list[str]:
    """Every literal string this function PRINTS.

    Only print() arguments, deliberately: the module's own explanatory comments
    quote the old wording — that is how the fix documents itself — and a raw
    source scan would flag the documentation as the defect.
    """
    fn = next(n for n in ast.walk(_RB_TREE)
              if isinstance(n, ast.FunctionDef) and n.name == fnname)
    out: list[str] = []
    for node in ast.walk(fn):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "print"):
            continue
        for a in node.args:
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                out.append(a.value)
            elif isinstance(a, ast.JoinedStr):
                out.append("".join(v.value if isinstance(v, ast.Constant)
                                   else "{}" for v in a.values))
            elif isinstance(a, ast.BinOp):
                out.append(ast.unparse(a))
    return out


def _all_console() -> str:
    return "\n".join(s for fn in (n.name for n in ast.walk(_RB_TREE)
                                  if isinstance(n, ast.FunctionDef))
                     for s in _console_strings(fn))


_REPORTING_NAMES = {"metric_architecture_status", "architecture_tag",
                    "print_architecture_status_map", "_ARCH_TAG",
                    "_spec_label", "_arch"}
_REPORTING_KEYS = {"architecture_status", "architecture_note"}


class _StripReporting(ast.NodeTransformer):
    """Erase everything this task was allowed to change, at the parse tree.

    Working on the tree rather than on text matters here: crude string surgery
    left `{..., }` behind on one side and `{...}` on the other, and dropping a
    `log.warning` LINE out of an else-branch produced code that no longer
    parsed. What survives this transformer is the part that decides a number.
    """

    def visit_Expr(self, node):
        v = node.value
        if isinstance(v, ast.Call):
            f = v.func
            if isinstance(f, ast.Name) and f.id in ({"print"} | _REPORTING_NAMES):
                return None
            # log.info(...) / log.warning(...) — human text
            if (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                    and f.value.id == "log"):
                return None
        return self.generic_visit(node)

    def visit_Assign(self, node):
        # `_arch = metric_architecture_status(...)`, `_spec_label = {...}`
        if (len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in _REPORTING_NAMES):
            return None
        return self.generic_visit(node)

    def visit_Assert(self, node):
        # the MESSAGE is prose; the condition is the check
        return ast.Assert(test=self.visit(node.test), msg=None)

    def visit_Dict(self, node):
        keys, values = [], []
        for k, v in zip(node.keys, node.values):
            if k is None:                       # a ** expansion
                src = ast.unparse(v)
                if any(nm in src for nm in _REPORTING_NAMES):
                    continue
            elif (isinstance(k, ast.Constant) and k.value in _REPORTING_KEYS):
                continue
            keys.append(None if k is None else self.visit(k))
            values.append(self.visit(v))
        return ast.Dict(keys=keys, values=values)

    def visit_List(self, node):
        elts = [e for e in node.elts
                if not (isinstance(e, ast.Constant) and e.value in _REPORTING_KEYS)]
        return ast.List(elts=[self.visit(e) for e in elts], ctx=node.ctx)


def _numeric_body(text: str, fnname: str) -> str:
    """A function's body with every reporting-only construct removed."""
    fn = next(n for n in ast.walk(ast.parse(text))
              if isinstance(n, ast.FunctionDef) and n.name == fnname)
    body = fn.body
    if (body and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)):
        body = body[1:]
    mod = ast.Module(body=[ast.parse(ast.unparse(st)) for st in body],
                     type_ignores=[])
    flat = ast.Module(body=[st for m in mod.body for st in m.body],
                      type_ignores=[])
    cleaned = _fill_empty_blocks(
        ast.fix_missing_locations(_StripReporting().visit(flat)))
    # a second parse/unparse round trip normalises trailing commas and spacing
    return ast.unparse(ast.parse(ast.unparse(cleaned)))


def _fill_empty_blocks(tree):
    """Put `pass` where removing prints emptied a block.

    Some loops and branches exist ONLY to print — the R7 floor table and the R12
    conclusion loop, for instance. Deleting their bodies leaves `for ...:` with
    nothing under it, which no longer parses, so the emptied block is marked
    rather than dropped: the control flow is still compared, its printing is not.
    """
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            block = getattr(node, field, None)
            if isinstance(block, list) and not block and hasattr(node, "lineno"):
                setattr(node, field, [ast.Pass()])
    return ast.fix_missing_locations(tree)


def _head_source() -> str:
    """src/11b_SQ3_robustness.py as of HEAD — the PRE-CLEANUP version.

    Skips rather than fails once the cleanup is committed. At that point HEAD IS
    the cleaned file, the comparison compares it with itself, and a green result
    would mean nothing. The wording tests above are the permanent guard; this
    one exists to prove the cleanup moved no number AT THE TIME IT WAS MADE, and
    it retires itself honestly instead of silently passing.
    """
    try:
        out = subprocess.run(["git", "show", f"HEAD:src/{_RB_FILE}"], cwd=_ROOT,
                             capture_output=True, text=True, encoding="utf-8",
                             check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git unavailable; the invariance check needs HEAD")
    if "def run_assumption_tests" not in out:
        pytest.skip("HEAD does not carry the pre-cleanup file")
    if "def metric_architecture_status" in out:
        pytest.skip("the reporting cleanup is committed: HEAD is the cleaned "
                    "file, so a HEAD comparison is vacuous")
    return out


# =============================================================
# 1-2  The misleading wording is gone from the console
# =============================================================

class TestMisleadingWordingRemoved:

    def test_r8_no_longer_calls_its_fits_the_primary_adjusted_specification(self):
        console = "\n".join(_console_strings("run_assumption_tests"))
        assert "primary adjusted specification, per metric" not in console
        assert "R8  LEGACY / PENDING DIAGNOSTICS" in console

    def test_r1_no_longer_says_primary_tables_use_county_cluster(self):
        console = "\n".join(_console_strings("main"))
        assert "primary tables use county-cluster" not in console
        assert "R1  LEGACY / PENDING SE COMPARISON" in console

    def test_the_phrase_is_gone_from_every_console_string_in_the_file(self):
        console = _all_console()
        for banned in ("primary adjusted specification, per metric",
                       "primary tables use county-cluster",
                       "Consistency check vs primary CSV"):
            assert banned not in console, banned

    def test_r2_r6_no_longer_calls_itself_robustness_of_a_primary_model(self):
        console = "\n".join(_console_strings("run_robustness"))
        assert "R2-R6  ROBUSTNESS" not in console
        assert "R2-R6  LEGACY / PENDING SPECIFICATION DIAGNOSTICS" in console

    def test_the_word_baseline_is_qualified_in_visible_text(self):
        console = "\n".join(_console_strings("run_robustness"))
        assert "historical baseline" in console
        # the bare identifier may still appear as a machine value, never as the
        # human description of the model
        assert "    baseline       transform(metric)" not in console

    def test_r9_says_what_family_it_is_about(self):
        console = "\n".join(_console_strings("summarize_influence"))
        assert "LEGACY / PENDING" in console
        assert "historical Section-1.4 metric family" in console

    def test_the_compatibility_check_disclaims_primary_status(self):
        console = "\n".join(_console_strings("main"))
        assert "Compatibility consistency check vs the retained Section-1.4 CSV" in console
        assert "does NOT confer primary" in console.replace("\n", " ")

    def test_the_analysis_name_reflects_the_mixed_role(self):
        assert "R1-R15 alternative specifications" not in rb.ANALYSIS_NAME
        assert "legacy/pending" in rb.ANALYSIS_NAME
        assert "current-primary robustness" in rb.ANALYSIS_NAME


# =============================================================
# 3-10  The status mapping itself
# =============================================================

class TestStatusMapping:

    @pytest.mark.parametrize("metric,expected", [
        ("n_policies", "legacy"),
        ("total_coverage", "superseded"),
        ("building_ded", "superseded"),
        ("contents_ded", "superseded"),
        ("combined_ded", "superseded"),
        # No longer PENDING since the 2026-08-13 approval: the OUTCOME is
        # current (the Contents coverage share in 12), while THIS Section-1.4
        # OLS of it, on the legacy control set, is a superseded diagnostic.
        ("contents_takeup", "superseded_diagnostic"),
    ])
    def test_metric_status(self, metric, expected):
        assert rb.metric_architecture_status(metric)["architecture_status"] == expected

    def test_every_metric_the_batteries_iterate_is_mapped(self):
        for name, _c, _k, _l in rb.METRICS:
            st = rb.metric_architecture_status(name)
            assert st["architecture_status"] in (
                rb.ARCH_LEGACY, rb.ARCH_SUPERSEDED, rb.ARCH_PENDING,
                rb.ARCH_SUPERSEDED_DIAGNOSTIC)
            assert st["architecture_note"].strip()

    def test_r5_extensive_lpm_is_superseded_and_points_at_r18(self):
        st = rb.metric_architecture_status("any_nfip_policy", "extensive_lpm")
        assert st["architecture_status"] == "superseded"
        assert "R18" in st["architecture_note"]
        assert "D1 Part 1" in st["architecture_note"]

    def test_r6_frac_logit_is_a_superseded_historical_candidate(self):
        """The FAMILY was approved on 2026-08-13; R6's FIT of it was not.

        R6 runs the identical estimator function on the LEGACY control set, so
        it is a historical candidate rather than the approved model — and
        crucially not a dropped outcome either. The note has to say both.
        """
        st = rb.metric_architecture_status("contents_takeup", "frac_logit")
        assert st["architecture_status"] == "superseded_diagnostic"
        note = st["architecture_note"]
        assert "R6" in note
        assert "approved" in note.lower()
        assert "LEGACY control set" in note
        assert "NOT the approved model" in note

    def test_the_spec_overrides_beat_the_metric_default(self):
        """any_nfip_policy has no metric-level entry at all: without the
        (metric, spec) override it would fall back, so the override is doing
        real work."""
        assert rb.metric_architecture_status(
            "any_nfip_policy", "extensive_lpm")["architecture_status"] == "superseded"
        assert "R18" not in rb.metric_architecture_status(
            "any_nfip_policy")["architecture_note"]

    def test_the_helper_is_total_and_deterministic(self):
        a = rb.metric_architecture_status("something_unmapped")
        b = rb.metric_architecture_status("something_unmapped")
        assert a == b
        assert a["architecture_status"] in (
            rb.ARCH_LEGACY, rb.ARCH_SUPERSEDED, rb.ARCH_PENDING,
            rb.ARCH_SUPERSEDED_DIAGNOSTIC)

    def test_there_is_exactly_one_status_mapping(self):
        """The brief's rule: no large status map duplicated at call sites."""
        assert _RB_SRC.count("_METRIC_ARCHITECTURE: dict") == 1
        assert _RB_SRC.count("_SPEC_ARCHITECTURE: dict") == 1
        for site in ("run_assumption_tests", "run_robustness",
                     "summarize_influence", "main"):
            body = inspect.getsource(getattr(rb, site))
            assert "total_coverage" not in body or site == "run_robustness", (
                f"{site} appears to carry its own status literals")

    def test_the_tags_are_the_compact_console_labels(self):
        assert rb.architecture_tag("n_policies") == "[LEGACY]"
        assert rb.architecture_tag("total_coverage") == "[SUPERSEDED]"
        assert rb.architecture_tag("contents_takeup") == "[SUPERSEDED DIAG]"


# =============================================================
# The status columns reach the saved tables
# =============================================================

class TestStatusColumnsAreSaved:

    def test_r9_influence_frame_carries_the_columns(self):
        """Executed for real — summarize_influence touches no linear algebra."""
        rng = np.random.default_rng(0)
        frames = [pd.DataFrame({"metric": m, "n_obs": 1000, "k_params": 50,
                                "cooks_d": rng.uniform(0, 0.01, 20),
                                "leverage": rng.uniform(0.04, 0.06, 20)})
                  for m, _c, _k, _l in rb.METRICS]
        out = rb.summarize_influence(pd.concat(frames, ignore_index=True))
        assert list(out.columns)[:5] == ["metric", "max_cooks_d", "mean_leverage",
                                         "n_cooks_gt_4_over_n", "k_over_n"]
        assert list(out.columns)[5:] == ["architecture_status", "architecture_note"]
        assert out.set_index("metric").loc["total_coverage",
                                           "architecture_status"] == "superseded"

    def test_r8_rows_append_the_columns_after_every_numeric_one(self):
        fn = next(n for n in ast.walk(_RB_TREE)
                  if isinstance(n, ast.FunctionDef) and n.name == "run_assumption_tests")
        appends = [ast.unparse(c) for c in ast.walk(fn)
                   if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                   and c.func.attr == "append"]
        assert len(appends) == 1
        assert appends[0].rstrip().endswith("**_arch})")

    def test_r2_r6_rows_carry_the_columns(self):
        fn = next(n for n in ast.walk(_RB_TREE)
                  if isinstance(n, ast.FunctionDef) and n.name == "run_robustness")
        assert "metric_architecture_status(metric, spec)" in ast.unparse(fn)

    def test_r01_csv_subset_carries_the_columns(self):
        main_src = inspect.getsource(rb.main)
        block = main_src[main_src.index("se_cmp = tests[["):]
        block = block[:block.index("]].copy()")]
        assert "architecture_status" in block and "architecture_note" in block
        # and every numeric column it always had is still selected
        for col in ("poverty_coef", "se_hc1", "t_hc1", "p_hc1",
                    "se_cluster_county", "t_cluster", "p_cluster"):
            assert col in block, col

    def test_the_compatibility_parquet_schema_was_not_widened(self):
        """13_figures reads equity_diagnostics_{YEAR}.parquet; the brief says
        leave it alone if there is any risk, and there is."""
        src = inspect.getsource(rb.collect_diagnostics)
        assert "architecture_status" not in src
        assert "metric_architecture_status" not in src


# =============================================================
# 11-18  Nothing numerical moved
# =============================================================

class TestNumericalInvariance:
    """Parse-tree comparison against HEAD with print statements, the metadata
    keys and log/assert message text removed. If any coefficient, SE, sample,
    control, transform or estimator had moved, one of these would fail."""

    _ALLOWED_TO_DIFFER = {
        # the previous task's H6c move, already reviewed and reported
        "build_family_a_designs", "run_new_primary_se_comparison",
    }

    def test_no_function_body_changed_beyond_reporting(self):
        head = _head_source()          # skips once the cleanup is committed
        old = {n.name for n in ast.walk(ast.parse(head))
               if isinstance(n, ast.FunctionDef)}
        new = {n.name for n in ast.walk(_RB_TREE) if isinstance(n, ast.FunctionDef)}
        assert not (old - new), f"functions disappeared: {sorted(old - new)}"
        assert new - old == {"metric_architecture_status", "architecture_tag",
                             "print_architecture_status_map"}, sorted(new - old)
        changed = []
        for name in sorted(old & new):
            if name in self._ALLOWED_TO_DIFFER:
                continue
            if _numeric_body(head, name) != _numeric_body(_RB_SRC, name):
                changed.append(name)
        assert not changed, (
            "these function bodies changed beyond print/metadata: "
            f"{changed}")

    @pytest.mark.parametrize("fnname", [
        "run_extreme_threshold_sensitivity",     # R7
        "print_pooled_detail",                   # R10
        "run_legacy_count_ols",                  # R11
        "fit_nb2_count_model",                   # R12/R13
        "run_count_model_robustness",            # R12/R13/R15
        "run_d1_part1_lpm",                      # R18
        "_battery_for_model", "assemble_battery", "run_family_a_battery",  # R17/W6
        "collect_diagnostics", "collect_combined_diagnostics",
        "reset_test", "breusch_pagan", "_vif", "_influence_arrays",
        "_cluster_slope", "_demean_by_group", "_frac_logit",
    ])
    def test_untouched_block_is_source_identical(self, fnname):
        head = _head_source()
        assert _numeric_body(head, fnname) == _numeric_body(_RB_SRC, fnname), (
            f"{fnname} is in the do-not-touch list and its body changed")

    def test_the_r12_divergence_warning_is_untouched(self):
        head = _head_source()
        a = _console_strings_of(head, "run_count_model_robustness")
        b = _console_strings("run_count_model_robustness")
        assert a == b, "R12's console, including its divergence warning, changed"

    def test_r16_is_still_h8b_only(self):
        src = inspect.getsource(rb.run_new_primary_se_comparison)
        assert '"family": "H8b (M-4)"' in src
        assert '"family": "H6 (M-1)"' not in src

    def test_w6_family_a_is_still_six_models(self):
        src = inspect.getsource(rb.build_family_a_designs)
        for fam in ('"H7b (M-3)"', '"H8b (M-4)"', '"H9 (M-5)"'):
            assert fam in src, fam
        assert '"H6 (M-1)"' not in src

    def test_no_output_filename_changed(self):
        head = _head_source()
        assert _saved_filenames(head) == _saved_filenames(_RB_SRC)

    def test_no_estimator_import_or_alias_changed(self):
        """Every borrowed symbol must still be bound to the SAME thing.

        Additions are allowed and one was made — `_wrap = _EQ._wrap`, 12's
        console wrapper, so the status map can wrap its notes instead of this
        module growing a second copy. What may never happen is an existing alias
        being rebound to a different definition.
        """
        head, now = _module_aliases(_head_source()), _module_aliases(_RB_SRC)
        # (_head_source skips once the cleanup is committed)
        for name, target in head.items():
            assert name in now, f"alias {name} disappeared"
            assert now[name] == target, (
                f"alias {name} was rebound: {target} -> {now[name]}")
        assert set(now) - set(head) == {"_wrap"}, sorted(set(now) - set(head))
        assert now["_wrap"] == "_EQ._wrap"

    def test_no_primary_module_symbol_was_redefined_here(self):
        """12b must keep borrowing 12's estimators rather than growing its own."""
        for banned in ("def ols(", "def _design(", "def _fit_ols(",
                       "def _cov_sandwich("):
            assert banned not in _RB_SRC, banned


def _console_strings_of(text: str, fnname: str) -> list[str]:
    tree = ast.parse(text)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == fnname)
    out: list[str] = []
    for node in ast.walk(fn):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "print"):
            continue
        for a in node.args:
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                out.append(a.value)
            elif isinstance(a, ast.JoinedStr):
                out.append("".join(v.value if isinstance(v, ast.Constant)
                                   else "{}" for v in a.values))
            elif isinstance(a, ast.BinOp):
                out.append(ast.unparse(a))
    return out


def _saved_filenames(text: str) -> set[str]:
    """Every f-string or literal that looks like an output filename."""
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.JoinedStr):
            s = "".join(v.value if isinstance(v, ast.Constant) else "{}"
                        for v in node.values)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            s = node.value
        else:
            continue
        if s.endswith((".csv", ".parquet", ".json", ".log")):
            names.add(s)
    return names


def _module_aliases(text: str) -> dict[str, str]:
    """Module-level `name = _EQ.something` bindings — the borrowed estimators."""
    out = {}
    for n in ast.parse(text).body:
        if (isinstance(n, ast.Assign) and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name)
                and isinstance(n.value, ast.Attribute)):
            out[n.targets[0].id] = ast.unparse(n.value)
    return out


# =============================================================
# The classification the header documents is the one the code uses
# =============================================================

class TestHeaderAndCodeAgree:

    def test_the_block_classification_survives(self):
        head = _RB_SRC[:_RB_SRC.index('"""', 3)]
        for token in ("[PRIMARY ROBUSTNESS]", "[PENDING DIAGNOSTIC]",
                      "[LEGACY / SUPERSEDED]", "BLOCK CLASSIFICATION"):
            assert token in head, token

    def test_the_header_records_the_cleanup(self):
        head = _RB_SRC[:_RB_SRC.index('"""', 3)]
        assert "architecture_status" in head
        assert "metric_architecture_status()" in head
        assert "2026-08-13" in head

    def test_r5_and_r6_keep_their_header_labels(self):
        head = _RB_SRC[:_RB_SRC.index('"""', 3)]
        assert "R5   [SUPERSEDED]" in head
        assert "R6   [PENDING DIAGNOSTIC]" in head
        assert "R18  [PRIMARY ROBUSTNESS]" in head
