"""
TEST_SQ2_ROBUSTNESS_REPORTING.PY — 10b's reporting path actually executes
=========================================================================
THE FAILURE THIS EXISTS TO CATCH

`10b_SQ2_robustness._print_robustness()` raised

    NameError: name 'CONTROL_VARIANTS' is not defined

on the FIRST final run after the control-conditioning variants were removed
(author decision, 2026-08-10). The reference sat in a block that could only ever
be dead — with no control variants, its `nc` frame is always empty — but Python
resolves a global at CALL time, so the name error waited until the function ran.

Nothing caught it, and the reason is precise: every other SQ2 test IMPORTS
10b_SQ2_robustness (to read `ROB_N_BOOT_DEFAULT`, to check a variant list, to
scan its source) and none of them CALLS its reporting functions. An import
proves a module parses. It does not prove a function body can run.

That cost a failed 26-minute final-run cycle, so the fix is not "grep harder
next time" — it is a test that executes the path.

WHAT THIS DOES AND DOES NOT DO
------------------------------
It calls the console-reporting functions on a synthetic frame with the schema
10b actually writes, and asserts they complete. It asserts NOTHING about any
number: no threshold, no p-value, no verdict, no variant behaviour. A reporting
test that checked statistics would fail for reasons that have nothing to do with
reporting, and would be re-frozen every time a result legitimately moved.

RUN
---
  python -m pytest tests/test_sq2_robustness_reporting.py -v
"""

from __future__ import annotations

import importlib.util
import inspect
import os
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)


def _load(name: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, name))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


rob = _load("10b_SQ2_robustness.py", "_rob_reporting_test")


def _code_only(src: str) -> str:
    """Source with comments AND docstrings stripped.

    Both are needed: this module explains in prose WHY the control variants were
    removed, so a naive substring scan matches the sentence recording the removal
    and reports the very thing it is checking is gone."""
    import ast
    import io
    import tokenize
    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
            if t.type != tokenize.COMMENT]
    tree = ast.parse(tokenize.untokenize(
        [(t.type, t.string, t.start, t.end, t.line) for t in toks]))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                             ast.Module)) and ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)

# The seven author-approved variants, in the order 10b runs them.
# D-B (2026-08-20) retired trim_0.10 / trim_0.20 with the quantile-trim rule
# they varied, and added the two regime-floor rungs plus the labelled legacy
# row that reproduces the pre-D-B primary.
_VARIANTS = ("primary", "choi_fiar", "regime_floor_0.025", "regime_floor_0.10",
             "trim_0.15_legacy", "imposed_cer_tau", "building_only")
_OUTCOMES = ("CER", "CDI", "DII")


def _frame() -> pd.DataFrame:
    """A synthetic robustness frame with the columns 10b's reporter reads.

    Values are arbitrary and deliberately so — this file tests that the path
    RUNS, never what it computes."""
    rows = []
    for v in _VARIANTS:
        for i, o in enumerate(_OUTCOMES):
            rows.append({
                "variant": v, "outcome": o,
                "tau_hat": 0.010 + i * 1e-4,
                "tau_hat_pct": 1.0 + i * 0.01,
                "n_tracts": 25_000 - i * 100,
                "existence_p_raw": 0.03 + i * 0.01,
                "existence_p_holm": 0.06 + i * 0.01,
                "slope_p_one_sided": 0.10 + i * 0.05,
                "slope_p_one_sided_holm": 0.20 + i * 0.05,
                "weak_identification_flag": (i == 2),
                "weak_identification_hard": (i == 2),
                "weak_identification_reason": "objective profile is flat" if i == 2 else "",
                "threshold_support_inherited_from": ("CER" if v == "imposed_cer_tau" else ""),
                "verdict": "H3 supported" if (v, o) == ("primary", "CDI") else "H3 not supported",
                "primary_verdict": "H3 supported" if o == "CDI" else "H3 not supported",
                "verdict_changed_vs_primary": (v != "primary" and o == "CDI"),
            })
    return pd.DataFrame(rows)


class TestTheReportingPathExecutes:
    """The regression guard proper: CALL the function, do not merely import it."""

    def test_print_robustness_runs_without_raising(self, capsys):
        rob._print_robustness(_frame())
        out = capsys.readouterr().out
        assert out.strip(), "the reporter produced no output at all"

    def test_it_runs_when_no_verdict_changes(self, capsys):
        """The all-stable branch: `weak_rows` empty and nothing flagged."""
        df = _frame()
        df["verdict_changed_vs_primary"] = False
        df["weak_identification_hard"] = False
        df["weak_identification_flag"] = False
        rob._print_robustness(df)
        assert capsys.readouterr().out.strip()

    def test_it_runs_on_the_primary_variant_alone(self, capsys):
        """Degenerate frame: a single variant. Guards the `len(frame) - 3`
        arithmetic in the closing summary line against a negative count."""
        df = _frame()
        rob._print_robustness(df[df["variant"] == "primary"].reset_index(drop=True))
        assert capsys.readouterr().out.strip()

    def test_every_public_reporting_helper_can_be_called(self, capsys):
        """Sweep: any other zero-or-frame-argument reporter in the module must
        also survive being run, so a second stale global cannot hide in one."""
        df = _frame()
        called = 0
        for name, fn in vars(rob).items():
            if not (name.startswith("_print") and callable(fn)):
                continue
            params = list(inspect.signature(fn).parameters)
            if len(params) != 1:
                continue
            try:
                fn(df)
            except (KeyError, IndexError, ValueError, TypeError):
                # A missing column in this synthetic frame is this test's
                # problem, not the module's. A NameError is NOT excused.
                pass
            called += 1
        assert called >= 1, "no single-argument reporter was exercised"


class TestNoStaleControlVariantReference:
    """The specific defect, pinned so it cannot come back."""

    def test_the_removed_globals_are_not_referenced_in_executable_code(self):
        src = open(os.path.join(_SRC, "10b_SQ2_robustness.py"), encoding="utf-8").read()
        code = "\n".join(ln.split("#")[0] for ln in src.splitlines())
        for gone in ("CONTROL_VARIANTS", "CONTROL_VARIANT_CAVEAT"):
            assert gone not in code, (
                f"{gone} is referenced in executable code; it was removed with the "
                f"control-conditioning variants and resolving it will raise at run time")

    def test_the_module_defines_neither_global(self):
        for gone in ("CONTROL_VARIANTS", "CONTROL_VARIANT_CAVEAT"):
            assert not hasattr(rob, gone), (
                f"{gone} was reintroduced. The fix for the NameError is to delete the "
                f"dead reference, never to restore the global so the code runs.")

    def test_the_six_approved_variants_are_the_live_set(self):
        """Anti-drift: the removal must not have taken a real variant with it,
        and no control variant may return."""
        src = inspect.getsource(rob)
        for keep in _VARIANTS:
            assert f'"{keep}"' in src, f"approved variant {keep} is missing"
        for gone in ("with_controls", "risk_controls_only"):
            code = "\n".join(ln.split("#")[0] for ln in src.splitlines())
            assert f'("{gone}"' not in code, f"{gone} was reintroduced as a variant"


class TestNoDanglingNamesAnywhereInTheModule:
    """The general form of the defect, so cycle three cannot happen.

    Two dangling references survived the control-variant cleanup and each cost a
    failed final run: CONTROL_VARIANTS in _print_robustness, then collin_path in
    main()'s manifest outputs. Both were invisible to import and to every
    source-grep, because a grep for a name you have already deleted finds only
    the comments recording that you deleted it.

    This walks every function and reports any name LOADED without being bound as
    a parameter, a local, an import, a module-level definition or a builtin. It
    is a static approximation -- nested-scope closures can read an enclosing
    function's locals, which is why those are collected too -- and it is allowed
    to be approximate in the safe direction: a false positive is a line to read,
    a false negative is another 26-minute run.
    """

    def test_every_loaded_name_resolves(self):
        import ast
        import builtins

        path = os.path.join(_SRC, "10b_SQ2_robustness.py")
        tree = ast.parse(open(path, encoding="utf-8").read())

        module_names = set(dir(builtins))
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    module_names.add((a.asname or a.name).split(".")[0])
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                module_names.add(n.name)
            elif isinstance(n, ast.Assign):
                for t in ast.walk(n):
                    if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store):
                        module_names.add(t.id)
            elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                module_names.add(n.target.id)

        def _bound(fn) -> set[str]:
            """Every name this function body binds, including nested defs."""
            b = {a.arg for a in fn.args.args + fn.args.kwonlyargs + fn.args.posonlyargs}
            if fn.args.vararg:
                b.add(fn.args.vararg.arg)
            if fn.args.kwarg:
                b.add(fn.args.kwarg.arg)
            for n in ast.walk(fn):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    b.add(n.id)
                elif isinstance(n, (ast.Import, ast.ImportFrom)):
                    for a in n.names:
                        b.add((a.asname or a.name).split(".")[0])
                elif isinstance(n, ast.ExceptHandler) and n.name:
                    b.add(n.name)
                elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    b.add(n.name)
                    # a nested def's parameters are bound inside it
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        b |= {a.arg for a in
                              n.args.args + n.args.kwonlyargs + n.args.posonlyargs}
            return b

        dangling: list[str] = []
        for fn in [x for x in ast.walk(tree)
                   if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            local = _bound(fn)
            for n in ast.walk(fn):
                if (isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
                        and n.id not in local and n.id not in module_names):
                    dangling.append(f"{fn.name}() line {n.lineno}: {n.id}")

        assert not dangling, (
            "names loaded but never bound — these raise NameError at call time, "
            "not at import, so nothing else in the suite would catch them:\n"
            + "\n".join(f"    {d}" for d in dict.fromkeys(dangling)))
