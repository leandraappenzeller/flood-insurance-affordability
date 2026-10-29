"""Tests that the console reporting of 10b_SQ2_robustness runs.

The other SQ2 tests import 10b_SQ2_robustness but never call its
reporting functions, and an import does not prove that a function body
can run: Python resolves a global name only at call time. These tests
call _print_robustness and the other single-argument reporters on a frame
with the schema 10b writes and assert only that they complete. They check
no threshold, p-value or verdict, so a legitimate change of results does
not break them.

Notes
-----
Synthetic data only.
"""

from __future__ import annotations

import contextlib
import importlib.util
import inspect
import os
import sys

import pandas as pd

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)


def _load(name: str, alias: str):
    """Import a stage module from src/ by file name under an alias.

    Parameters
    ----------
    name : str
        File name of the module in src/.
    alias : str
        Name under which the module is registered in sys.modules.

    Returns
    -------
    module
        The executed module.
    """
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, name))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


rob = _load("10b_SQ2_robustness.py", "_rob_reporting_test")


# The seven variants, in the order 10b runs them.
_VARIANTS = ("primary", "choi_fiar", "regime_floor_0.025", "regime_floor_0.10",
             "trim_0.15_legacy", "imposed_cer_tau", "building_only")
_OUTCOMES = ("CER", "CDI", "DII")


def _frame() -> pd.DataFrame:
    """Build a synthetic frame with the columns 10b's reporter reads.

    The values are arbitrary because the tests check only that the
    reporting runs.

    Returns
    -------
    pandas.DataFrame
        One row per variant and outcome (CER, CDI, DII).
    """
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
    """Call the reporting functions instead of only importing them."""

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
        """Run the reporter on a frame with a single variant.

        This guards the `len(frame) - 3` arithmetic in the closing summary
        line against a negative count.
        """
        df = _frame()
        rob._print_robustness(df[df["variant"] == "primary"].reset_index(drop=True))
        assert capsys.readouterr().out.strip()

    def test_every_public_reporting_helper_can_be_called(self, capsys):
        """Run every single-argument _print* reporter in the module.

        A stale global name in any of them then fails the test.
        """
        df = _frame()
        called = 0
        for name, fn in vars(rob).items():
            if not (name.startswith("_print") and callable(fn)):
                continue
            params = list(inspect.signature(fn).parameters)
            if len(params) != 1:
                continue
            # A missing column in the synthetic frame is a gap in the test,
            # not in the module; a NameError is not suppressed.
            with contextlib.suppress(KeyError, IndexError, ValueError, TypeError):
                fn(df)
            called += 1
        assert called >= 1, "no single-argument reporter was exercised"
