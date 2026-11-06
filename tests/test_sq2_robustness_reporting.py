"""Tests that the console reporting of 10b_SQ2_robustness and of H2 runs.

The other SQ2 tests import the stages but never call their reporting
functions, and an import does not prove that a function body can run:
Python resolves a global name only at call time. These tests call 10b's
_print_robustness and any other single-argument reporter of 10b, and the
_print_h2 of 10_SQ2_indicators, on frames with the schemas the stages
write and assert that they complete. They check no threshold, p-value or
verdict, so a legitimate change of results does not break them. A last
test checks, with the builders stubbed, that 10's build_analysis_frame
keeps the weight and cluster columns that H2 reads.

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

import helpers  # noqa: E402

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)


def _load(name: str, alias: str):
    """Import a stage module from src/ by file name under an alias."""
    spec = importlib.util.spec_from_file_location(alias, helpers.src_file(name))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


rob = _load("10b_SQ2_robustness.py", "_rob_reporting_test")
ind = _load("10_SQ2_indicators.py", "_ind_reporting_test")


# The seven variants, in the order 10b runs them.
_VARIANTS = ("primary", "choi_fiar", "regime_floor_0.025", "regime_floor_0.10",
             "trim_0.15_legacy", "imposed_cer_tau", "building_only")
_OUTCOMES = ("CER", "CDI", "DII")


def _frame() -> pd.DataFrame:
    """Build a synthetic frame with the columns 10b's reporter reads.

    The values are arbitrary because the tests check only that the
    reporting runs.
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
                "delta_beta_p_one_sided": 0.10 + i * 0.05,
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


def _h2_frame() -> pd.DataFrame:
    """Build a synthetic frame with the columns the H2 reporter reads.

    Nineteen draws put the resolution floor 2 / (1 + 19) = 0.1 above
    alpha, and valid_for_inference is False, so every branch of _print_h2
    runs.
    """
    rows = []
    for i, o in enumerate(_OUTCOMES):
        rows.append({
            "outcome": o, "role": "confirmatory",
            "n_tracts": 23_000 + i, "n_counties": 1_950 + i,
            "mean_change_x100": 0.1 * i, "ci_low_x100": -0.2, "ci_high_x100": 0.3,
            "p_two_raw": 0.4, "verdict": "H2 not supported",
            "weighting": "policy (w = baseline in-force policies)",
            "weight_variable": "n_policies (baseline in-force policies)",
            "bootstrap_draws": 19, "seed": 1, "alpha": 0.05,
            "run_mode": "smoke", "valid_for_inference": False,
        })
    return pd.DataFrame(rows)


#: The frame each known reporter of 10b takes.
_REPORTER_FRAMES = {"_print_robustness": _frame}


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
        line: with the primary variant alone the count must be zero.
        """
        df = _frame()
        rob._print_robustness(df[df["variant"] == "primary"].reset_index(drop=True))
        assert "0 of 0 non-primary" in capsys.readouterr().out

    def test_print_h2_runs_to_its_last_line(self, capsys):
        """Run the H2 reporter on an H2-shaped frame, without suppression."""
        ind._print_h2(_h2_frame())
        out = capsys.readouterr().out
        assert ind.sq2_core.H2_CAVEAT in out
        assert "%.4f" % (2.0 / (1.0 + 19)) in out, "the resolution floor was not printed"

    def test_every_single_argument_reporter_can_be_called(self, capsys):
        """Run every single-argument _print* reporter in the module.

        The known reporters get their own frame and run without
        suppression, so a stale global name in any of them fails the test.
        """
        called = 0
        for name, fn in vars(rob).items():
            if not (name.startswith("_print") and callable(fn)):
                continue
            params = list(inspect.signature(fn).parameters)
            if len(params) != 1:
                continue
            if name in _REPORTER_FRAMES:
                fn(_REPORTER_FRAMES[name]())
            else:
                # A reporter added later gets the robustness frame; a missing
                # column there is a gap in the test, not in the module, and a
                # NameError is not suppressed.
                with contextlib.suppress(KeyError, IndexError, ValueError, TypeError):
                    fn(_frame())
            called += 1
        assert called >= len(_REPORTER_FRAMES), "a known reporter was not exercised"


def test_the_analysis_frame_carries_the_weight_h2_reads(monkeypatch):
    """Check that 10's analysis frame has the weight and cluster columns.

    The policy-weighted H2 test of 10_SQ2_indicators reads both from the
    frame it gets from build_analysis_frame; the builders are stubbed, so no
    data is needed.
    """
    tr = _load("10_SQ2_threshold.py", "_tr_for_frame_columns")
    panel = pd.DataFrame({"n_policies": [3, 7], "county5": ["01001", "01003"]})
    monkeypatch.setattr(tr, "build_base_panel",
                        lambda proc_dir, universe=None: (panel.copy(), None))
    monkeypatch.setattr(tr, "assemble_outcomes", lambda df, con, nfip: (df, None))
    monkeypatch.setattr(tr, "build_controls", lambda df: df)
    df = tr.build_analysis_frame("proc", "nfip", announce=False)
    assert df["weight"].tolist() == [3.0, 7.0]
    assert df["cluster"].tolist() == ["01001", "01003"]
