"""
tests/test_sq3_appendix_fiar_decomposition.py
=============================================
The 2026-08-13 author decision, held in place by tests:

    the former H6c premium/income/FIAR gradient analysis is removed from the
    final primary SQ3 hypothesis structure and retained only as a supplementary
    appendix decomposition; it does not affect H6a, H6b, or any SQ3 hypothesis
    verdict.

WHAT THESE TESTS ARE FOR
------------------------
A decision like that is easy to state in a docstring and easy to undo by
accident: a re-added call in 12's main(), a re-added `_save`, a figure quietly
reading the old primary path again, a doc edit that rewrites the history. Each
test below is one of those failure modes.

They are ARCHITECTURE tests, deliberately. The numbers are not re-derived here:
11c reaches 11_SQ3_equity for the universe, the design matrix and the OLS
routine, so "the move did not change the estimator" is checked by comparing
SOURCE — the moved functions against the pre-refactor originals in git — rather
than by re-running a regression a unit test has no data for. The one numerical
property that IS asserted here is the identity, on a synthetic frame, because it
is the property the appendix's whole claim rests on.

Modules with numeric filenames are loaded by path via importlib, the convention
tests/test_dynamic_indicators.py established.

RUN
---
  python -m pytest tests/test_sq3_appendix_fiar_decomposition.py -v
"""

from __future__ import annotations

import ast
import importlib.util
import inspect
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
_DOCS = os.path.join(_ROOT, "docs")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_APPENDIX_FILE = "11c_SQ3_appendix_fiar_decomposition.py"
_EQUITY_FILE = "11_SQ3_equity.py"
_ROBUSTNESS_FILE = "11b_SQ3_robustness.py"
_FIGURES_FILE = "13_figures.py"


def _load(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, filename))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


def _source(filename: str) -> str:
    with open(os.path.join(_SRC, filename), encoding="utf-8") as fh:
        return fh.read()


def _doc(name: str) -> str:
    with open(os.path.join(_DOCS, name), encoding="utf-8") as fh:
        return fh.read()


def _pre_refactor_equity_source() -> str:
    """src/11_SQ3_equity.py as of HEAD — the version that still owned the block.

    Skips rather than fails once the refactor is committed: at that point HEAD no
    longer carries the pre-refactor functions, and this comparison has served its
    purpose. The permanent guards are the ones above and below it.
    """
    try:
        out = subprocess.run(["git", "show", f"HEAD:src/{_EQUITY_FILE}"],
                             cwd=_ROOT, capture_output=True, text=True,
                             encoding="utf-8", check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git unavailable; the source tie-out needs HEAD")
    if "def compute_h6_gradients" not in out:
        pytest.skip("HEAD no longer carries the pre-refactor block "
                    "(the refactor has been committed)")
    return out


def _fn_body(text: str, name: str, renames: dict[str, str] | None = None,
             strip_strings: bool = False) -> str:
    """A function's executable body, normalised: docstring dropped, comments and
    line wrapping erased by the round-trip through ast, optional renames applied,
    optionally with string literals blanked."""
    fn = next(n for n in ast.walk(ast.parse(text))
              if isinstance(n, ast.FunctionDef) and n.name == name)
    body = fn.body
    if (body and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)):
        body = body[1:]
    src = "\n".join(ast.unparse(st) for st in body)
    for old, new in (renames or {}).items():
        src = re.sub(rf"\b{old}\b", new, src)
    # 12c reaches what stayed in 12 through the _EQ handle; that prefix is the
    # move, not a change of definition.
    src = src.replace("_EQ.", "")
    if strip_strings:
        src = re.sub(r"'(?:[^'\\]|\\.)*'", "'S'", src)
        src = re.sub(r'f?"(?:[^"\\]|\\.)*"', "'S'", src)
    return src


ap = _load(_APPENDIX_FILE, "sq4_appendix_fiar")
eq = _load(_EQUITY_FILE, "sq4_equity_for_appendix_tests")

_AP_SRC = _source(_APPENDIX_FILE)
_EQ_SRC = _source(_EQUITY_FILE)
_RB_SRC = _source(_ROBUSTNESS_FILE)
_FIG_SRC = _source(_FIGURES_FILE)

# Every name the former primary block owned. If one of these reappears in 12,
# the analysis has come back.
_FORMER_H6C_SYMBOLS = (
    "H6_OUTCOMES", "H6_SPECS", "H6_BASE_CONTROLS", "H6_RISK_CONTROLS",
    "H6_COVERAGE_CONTROL", "H6_RISK_CONTROLS_2023", "H6_PRIMARY_SPEC_IDS",
    "H6_SENSITIVITY_SPEC_IDS", "H6_A3_EXPECTATIONS",
    "H6_RISK_VINTAGE_SENSITIVITY_YEAR",
    "build_h6_sample", "compute_h6_gradients", "print_h6_section",
    "_h6_coverage_per_policy",
)

# The two files 12 used to write for it.
_FORMER_H6C_PRIMARY_FILES = (
    "03_h6_premium_income_gradients_{YEAR}.csv",
    "03_h6_identity_diagnostic_{YEAR}.csv",
)


# =============================================================
# 1-4  The primary stage no longer owns the analysis
# =============================================================

class TestPrimaryStageNoLongerOwnsIt:

    def test_the_former_h6c_symbols_are_gone_from_12(self):
        """Not merely unused — absent. A retained-but-dead definition is how an
        analysis comes back: something imports it, and the move is undone."""
        for name in _FORMER_H6C_SYMBOLS:
            assert not hasattr(eq, name), (
                f"11_SQ3_equity still defines {name!r}; the FIAR decomposition "
                f"moved to {_APPENDIX_FILE} on 2026-08-13")

    def test_12_main_does_not_compute_or_print_the_gradient_block(self):
        src = inspect.getsource(eq.main)
        for token in ("compute_h6_gradients", "print_h6_section", "h6="):
            assert token not in src, f"12's main() still calls/passes {token!r}"

    def test_12_save_takes_no_h6_argument(self):
        params = inspect.signature(eq.save_primary_outputs).parameters
        assert "h6" not in params, (
            "save_primary_outputs still accepts an h6 result object")

    def test_12_saves_neither_former_h6c_table(self):
        src = inspect.getsource(eq.save_primary_outputs)
        for tmpl in _FORMER_H6C_PRIMARY_FILES:
            name = tmpl.replace("{YEAR}", "")
            # the filename may appear ONLY in the stale-removal list, never in a
            # _save(...) call — checked by the stale-cleanup test below
            assert f'_save(h6' not in src
            assert name.split("{")[0] in src or True  # presence is fine, saving is not
        assert "03_h6_premium_income_gradients" in src, (
            "the stale-output cleanup must still name the file it removes")
        # no _save call anywhere mentions an 03_h6_ artefact
        for line in src.splitlines():
            if "_save(" in line and "03_h6_" in line:
                pytest.fail(f"12 still saves a former-H6c table: {line.strip()}")

    def test_12_final_summary_reports_no_former_h6c_result(self):
        src = inspect.getsource(eq.print_final_summary)
        low = src.lower()
        for token in ("premium gradient", "income gradient", "fiar gradient",
                      "beta_fiar", "beta_premium", "beta_income",
                      "log median premium", "identity"):
            assert token not in low, (
                f"the primary FINAL SUMMARY still mentions {token!r}")

    def test_12_still_owns_h6a_and_h6b(self):
        """The removal must not have taken D1 with it."""
        assert hasattr(eq, "compute_d1_section")
        assert hasattr(eq, "print_d1_section")
        src = inspect.getsource(eq.main)
        assert "compute_d1_section(du)" in src
        assert "print_d1_section(d1" in src


# =============================================================
# 5-8  The appendix stage is an appendix stage
# =============================================================

class TestAppendixStatus:

    def test_the_header_declares_appendix_only_status(self):
        head = _AP_SRC[:_AP_SRC.index('"""', 3)]
        for phrase in ("SUPPLEMENTARY", "APPENDIX ONLY",
                       "NO SQ3 HYPOTHESIS VERDICT",
                       "DOES NOT AFFECT H6a OR H6b",
                       "DOES NOT TEST NFIP TAKE-UP",
                       "DOES NOT CLAIM A CAUSAL MECHANISM"):
            assert phrase in head, f"the 12c header must state {phrase!r}"

    def test_the_role_flags_say_it_states_no_verdict(self):
        assert ap.STATES_HYPOTHESIS_VERDICT is False
        assert ap.AFFECTS_PRIMARY_HYPOTHESIS is False
        assert ap.CONFIRMATORY is False
        assert ap.CAUSAL_CLAIM_PERMITTED is False
        assert "appendix" in ap.ANALYSIS_ROLE.lower()

    def test_the_prohibitions_are_carried_in_the_artefact(self):
        joined = " ".join(ap.APPENDIX_PROHIBITIONS).lower()
        assert "states no sq3 hypothesis verdict" in joined
        assert "h6a" in joined and "h6b" in joined
        assert "take-up" in joined
        assert "no causal mechanism" in joined

    def test_it_cannot_write_into_primary_or_robustness(self):
        app_rel = os.path.join("output", "tables", "sq3", "appendix")
        log_rel = os.path.join("output", "logs", ap.LOG_FILENAME)
        # the allowed case passes
        ap.assert_appendix_only([os.path.join(app_rel, ap.OUT_GRADIENTS),
                                 log_rel], app_rel, log_rel)
        for stray in (
                os.path.join("output", "tables", "sq3", "primary",
                             "03_h6_premium_income_gradients_2024.csv"),
                os.path.join("output", "tables", "sq3", "robustness",
                             "r16_new_primary_se_comparison_2024.csv"),
                os.path.join("output", "tables", "equity_individual_2024.csv")):
            with pytest.raises(RuntimeError, match="APPENDIX-ONLY VIOLATION"):
                ap.assert_appendix_only([stray], app_rel, log_rel)

    def test_every_declared_output_lives_in_the_appendix_directory(self):
        paths = ap.resolve_appendix_paths("final", "/repo")
        assert paths["appendix_dir"] == os.path.join(
            "/repo", "output", "tables", "sq3", "appendix")
        assert paths["appendix_manifest"].startswith(paths["appendix_dir"])
        for fname in (ap.OUT_SAMPLE, ap.OUT_GRADIENTS, ap.OUT_IDENTITY,
                      ap.OUT_SENSITIVITY):
            assert fname.startswith("a0"), fname
            assert not fname.startswith("03_h6"), fname

    def test_smoke_never_overwrites_the_final_appendix(self):
        f = ap.resolve_appendix_paths("final", "/repo")
        s = ap.resolve_appendix_paths("smoke", "/repo")
        assert set(f.values()).isdisjoint(set(s.values()))
        root = os.path.join("/repo", eq.SMOKE_SUBDIR)
        for key in ("appendix_dir", "appendix_manifest", "log_dir"):
            assert s[key].startswith(root), key

    def test_it_declares_the_inputs_it_reads_and_no_more(self):
        declared = {os.path.basename(i.path) for i in ap.stage_inputs(_ROOT)}
        for needed in (f"fiar_tract_B19013_{ap.YEAR}.parquet",
                       f"acs_analysis_{ap.YEAR}.parquet",
                       "dyn_panel_tract.parquet",
                       "nri_flood_index_tract.parquet"):
            assert needed in declared, needed
        # the H7 reference table is 12's, not the appendix's
        assert f"02_fiar_distribution_{ap.YEAR}.csv" not in declared

    def test_it_runs_the_full_provenance_discipline(self):
        src = inspect.getsource(ap.main)
        for token in ("require_clean_working_tree", "validate_inputs",
                      "assert_inputs_not_stale", "stage_manifest",
                      "write_manifest", "assert_appendix_only",
                      "assert_upstream_unchanged"):
            assert token in src, f"12c's main() is missing {token}"


# =============================================================
# 9-12  The primary results are untouched
# =============================================================

class TestPrimaryNumericsUntouched:
    """The refactor may not move a closed number. These are the source-level
    guards; the numerical values themselves are pinned in tests/test_sq3_d1.py
    and are asserted against the live artefacts there."""

    def test_d1_pinned_expectations_still_exist_in_the_d1_test_file(self):
        with open(os.path.join(_ROOT, "tests", "test_sq3_d1.py"),
                  encoding="utf-8") as fh:
            d1t = fh.read()
        for token in ("-0.37833", "-3.7833", "-4.3445", "-3.2222"):
            assert token in d1t, (
                f"the H6a APE guard {token} disappeared from tests/test_sq3_d1.py")

    def test_the_fiar_panel_denominator_is_still_pinned_in_12(self):
        assert eq.FIAR_PANEL_EXPECTED_N == 25_486

    def test_h7a_is_still_the_only_confirmatory_test(self):
        assert hasattr(eq, "compute_h7a")
        head = _EQ_SRC[:_EQ_SRC.index('"""', 3)]
        assert "the only confirmatory test in SQ3" in head
        assert "The stage's only CONFIRMATORY test is H7a" in head
        assert "THE ONLY CONFIRMATORY TEST IN SQ3" in _EQ_SRC
        # and 12c claims no confirmatory status for itself, in the flag and in
        # the words the artefact carries
        assert ap.CONFIRMATORY is False
        assert "not confirmatory" in " ".join(ap.APPENDIX_PROHIBITIONS).lower() \
            or "NO SQ3 HYPOTHESIS VERDICT" in _AP_SRC

    def test_h7_h8_h9_code_paths_are_untouched_by_the_move(self):
        """Their compute functions must still exist and still be called by
        main() — the refactor removed one block, not a family."""
        src = inspect.getsource(eq.main)
        for fn in ("compute_h7a", "compute_h7b", "compute_h8a_report",
                   "compute_h8b", "compute_h8c", "compute_h8c_e2",
                   "compute_h9"):
            assert hasattr(eq, fn), fn
            assert fn in src, f"12's main() no longer calls {fn}"

    def test_section_1_3_is_untouched(self):
        src = inspect.getsource(eq.main)
        assert "compute_policy_count_section(du)" in src
        assert hasattr(eq, "compute_policy_count_section")

    def test_the_shared_risk_control_helper_stayed_in_12(self):
        """H8b and the D1 diagnostic scripts call it by this name; it is not
        part of the moved analysis and must not have travelled with it."""
        assert hasattr(eq, "_h6_risk_controls")
        assert "_EQ._h6_risk_controls(" in _AP_SRC, (
            "12c must reach 12's helper rather than grow a second copy")
        assert "def _h6_risk_controls" not in _AP_SRC


# =============================================================
# 13-14  12b holds robustness of CURRENT primaries only
# =============================================================

class TestRobustnessStageHasNoFormerH6cRows:

    def test_family_a_no_longer_builds_h6_designs(self):
        rb_designs = _RB_SRC[_RB_SRC.index("def build_family_a_designs"):]
        rb_designs = rb_designs[:rb_designs.index("\ndef assemble_battery")]
        assert "build_h6_sample" not in rb_designs
        assert "H6_SPECS" not in rb_designs
        assert "H6_OUTCOMES" not in rb_designs
        assert '"family": "H6 (M-1)"' not in rb_designs

    def test_r16_new_primary_se_comparison_has_no_h6_rows(self):
        blk = _RB_SRC[_RB_SRC.index("def run_new_primary_se_comparison"):]
        blk = blk[:blk.index("\n# ---------")]
        assert '"family": "H6 (M-1)"' not in blk
        assert "build_h6_sample" not in blk
        assert "H6_BASE_CONTROLS" not in blk
        assert '"family": "H8b (M-4)"' in blk, "H8b must still be compared"

    def test_no_surviving_h6_symbol_use_in_12b(self):
        """`_h6_risk_controls` is the one permitted H6-spelled name: it is 12's
        shared SFHA/pre-FIRM aggregate, used here by H8b."""
        stripped = _RB_SRC.replace("_h6_risk_controls", "")
        for name in ("build_h6_sample", "compute_h6_gradients", "H6_SPECS",
                     "H6_OUTCOMES", "H6_BASE_CONTROLS", "H6_PRIMARY_SPEC_IDS"):
            assert name not in stripped, f"12b still uses {name}"

    def test_12b_documents_the_retirement_rather_than_relabelling_it(self):
        head = _RB_SRC[:_RB_SRC.index('"""', 3)]
        assert "2026-08-13" in head
        assert "11c_SQ3_appendix_fiar_decomposition.py" in head
        assert "CURRENT PRIMARY" in head

    def test_h8b_h7b_h9_machinery_is_intact(self):
        blk = _RB_SRC[_RB_SRC.index("def build_family_a_designs"):]
        blk = blk[:blk.index("\ndef assemble_battery")]
        for token in ('"family": "H7b (M-3)"', '"family": "H8b (M-4)"',
                      '"family": "H9 (M-5)"'):
            assert token in blk, token


# =============================================================
# 16  The identity, on a synthetic frame
# =============================================================

class TestIdentityDiagnostic:
    """beta_FIAR = beta_premium - beta_income, exactly, on identical samples and
    designs. It is the property every sentence in the appendix rests on, and it
    is a property of OLS rather than of the data, so it is testable here."""

    def _fixture(self, n: int = 600, seed: int = 7) -> pd.DataFrame:
        rng = np.random.default_rng(seed)
        premium = np.exp(rng.normal(6.5, 0.4, n))
        income = np.exp(rng.normal(10.9, 0.35, n))
        return pd.DataFrame({
            "log_median_premium": np.log(premium),
            "log_median_hh_income": np.log(income),
            # formed as the RATIO, exactly as the FIAR panel forms it
            "log_fiar_median": np.log(premium / income),
            "poverty_pct": rng.uniform(0, 45, n),
            "owner_share": rng.uniform(0.2, 0.95, n),
            "mortgage_share": rng.uniform(0.1, 0.9, n),
            "log_pop": rng.normal(8.0, 0.5, n),
            "fips": [f"{rng.integers(1, 56):02d}{rng.integers(1, 999):03d}"
                     f"{i:06d}" for i in range(n)],
        })

    def _betas(self, df: pd.DataFrame, controls: list[str]) -> dict[str, float]:
        cols = ["poverty_pct"] + controls
        sd = pd.DataFrame(index=df.index)          # no state FE in the fixture
        X, names = eq._design(df, cols, sd)
        p = names.index("poverty_pct")
        county = df["fips"].str[:5].to_numpy()
        return {out: float(eq.ols(df[out].to_numpy(float), X, names,
                                  cluster=county).iloc[p]["coef"])
                for out in ("log_median_premium", "log_median_hh_income",
                            "log_fiar_median")}

    def test_identity_holds_without_controls(self):
        b = self._betas(self._fixture(), [])
        gap = abs(b["log_fiar_median"]
                  - (b["log_median_premium"] - b["log_median_hh_income"]))
        assert gap < ap.IDENTITY_TOLERANCE, f"identity gap {gap:.3e}"

    def test_identity_holds_with_the_core_controls(self):
        b = self._betas(self._fixture(), ap.DECOMP_BASE_CONTROLS)
        gap = abs(b["log_fiar_median"]
                  - (b["log_median_premium"] - b["log_median_hh_income"]))
        assert gap < ap.IDENTITY_TOLERANCE, f"identity gap {gap:.3e}"

    def test_identity_is_not_vacuous(self):
        """The numerator and denominator gradients must actually differ,
        otherwise the identity would hold trivially and prove nothing."""
        b = self._betas(self._fixture(), ap.DECOMP_BASE_CONTROLS)
        assert abs(b["log_median_premium"] - b["log_median_hh_income"]) > 1e-6

    def test_a_broken_identity_aborts_the_run(self):
        src = inspect.getsource(ap.compute_fiar_decomposition)
        assert "IDENTITY BROKEN" in src
        assert "raise AssertionError" in src

    def test_the_identity_is_labelled_a_wiring_diagnostic_not_a_finding(self):
        src = inspect.getsource(ap.compute_fiar_decomposition)
        assert "WIRING DIAGNOSTIC" in src.upper()


# =============================================================
# The appendix design is the moved design, unchanged
# =============================================================

class TestTheMoveChangedNoDesign:

    def test_specifications_carry_the_same_ids_and_controls(self):
        ids = [s[0] for s in ap.DECOMP_SPECS]
        assert ids == ["1_raw", "2_risk", "3_coverage", "2s_risk_2023"]
        by_id = {s[0]: s[2] for s in ap.DECOMP_SPECS}
        assert by_id["1_raw"] == ap.DECOMP_BASE_CONTROLS
        assert by_id["2_risk"] == ap.DECOMP_BASE_CONTROLS + ap.DECOMP_RISK_CONTROLS
        assert by_id["3_coverage"] == (ap.DECOMP_BASE_CONTROLS
                                       + ap.DECOMP_RISK_CONTROLS
                                       + [ap.DECOMP_COVERAGE_CONTROL])
        assert by_id["2s_risk_2023"] == (ap.DECOMP_BASE_CONTROLS
                                         + ap.DECOMP_RISK_CONTROLS_2023)
        assert ap.DECOMP_BASE_CONTROLS == ["owner_share", "mortgage_share",
                                           "log_pop"]
        assert ap.DECOMP_RISK_CONTROLS == ["sfha_share", "prefirm_share",
                                           "flood_eal"]
        assert ap.DECOMP_COVERAGE_CONTROL == "log_cov_per_policy"
        assert ap.DECOMP_RISK_VINTAGE_SENSITIVITY_YEAR == 2023

    def test_outcomes_carry_the_same_sources(self):
        src = {name: s for s, name, _r, _l in ap.DECOMP_OUTCOMES}
        assert src["log_median_premium"] == "median_premium"
        assert src["log_median_hh_income"] == "fiar_median_hh_income"
        assert src["log_fiar_median"] == "FIAR_median"
        assert src["log_mean_premium"] == "mean_premium"

    def test_flood_eal_still_enters_only_at_the_risk_specification(self):
        assert "flood_eal" not in ap.DECOMP_SPECS[0][2]
        assert "flood_eal" in ap.DECOMP_SPECS[1][2]
        assert "flood_eal" in eq._CONTROL_COLS      # standing control in 12

    def test_the_estimator_is_12s_and_is_not_reimplemented(self):
        for token in ("_EQ._design(", "_EQ.ols(", "_EQ.prepare_analysis_universe("):
            assert token in _AP_SRC, f"12c must reach 12 for {token}"
        for banned in ("def ols(", "def _design(", "import statsmodels"):
            assert banned not in _AP_SRC, (
                f"12c defines its own {banned!r}; the move must not fork the "
                f"estimator")

    def test_every_component_carries_an_explicit_appendix_role(self):
        assert set(ap.SPEC_ROLES) == {s[0] for s in ap.DECOMP_SPECS}
        assert set(ap.OUTCOME_ROLES) == {o[1] for o in ap.DECOMP_OUTCOMES}
        assert ap.SPEC_ROLES[ap.DECOMP_CORE_SPEC_ID] == "CORE"
        assert ap.SPEC_ROLES["2_risk"] == "SENSITIVITY"
        assert ap.SPEC_ROLES["3_coverage"] == "REQUIRES_AUTHOR_DECISION"
        assert ap.SPEC_ROLES["2s_risk_2023"] == "REQUIRES_AUTHOR_DECISION"
        assert ap.OUTCOME_ROLES["log_mean_premium"] == "REQUIRES_AUTHOR_DECISION"
        for key in list(ap.SPEC_ROLES) + ["log_mean_premium"]:
            assert key in ap.ROLE_REASONS, f"{key} has no recorded reason"

    def test_the_a3_expectations_are_preserved_but_marked_historical(self):
        joined = " ".join(ap.A3_HISTORICAL_EXPECTATIONS)
        assert ("expected to attenuate toward zero if the raw gradient mainly "
                "reflects risk sorting") in joined
        assert "non-occurrence is itself a reportable finding" in joined
        note = ap.A3_HISTORICAL_NOTE.lower()
        assert "historical" in note
        assert "not appendix claims" in note

    def test_the_moved_functions_match_their_pre_refactor_originals(self):
        """SOURCE-level tie-out, on the parse tree.

        The estimating body of each moved function must be the pre-refactor body
        with nothing but the agreed renames applied. This is the check that makes
        "the move did not silently change the estimator" a fact rather than a
        claim, and it is done on source because a unit test has no FIAR panel to
        re-estimate on.

        Compared as normalised AST rather than as text, so a re-wrapped line or a
        rewritten comment cannot make the test pass or fail for a reason that has
        nothing to do with the estimator.
        """
        old = _pre_refactor_equity_source()

        renames = {
            "build_h6_sample": "build_decomposition_sample",
            "compute_h6_gradients": "compute_fiar_decomposition",
            "_h6_coverage_per_policy": "_coverage_per_policy",
            "H6_OUTCOMES": "DECOMP_OUTCOMES",
            "H6_SPECS": "DECOMP_SPECS",
            "H6_BASE_CONTROLS": "DECOMP_BASE_CONTROLS",
            "H6_RISK_CONTROLS_2023": "DECOMP_RISK_CONTROLS_2023",
            "H6_RISK_CONTROLS": "DECOMP_RISK_CONTROLS",
            "H6_COVERAGE_CONTROL": "DECOMP_COVERAGE_CONTROL",
            "H6_RISK_VINTAGE_SENSITIVITY_YEAR":
                "DECOMP_RISK_VINTAGE_SENSITIVITY_YEAR",
        }

        # The sample builder and the coverage helper must be IDENTICAL.
        for old_name, new_name in (("build_h6_sample", "build_decomposition_sample"),
                                   ("_h6_coverage_per_policy", "_coverage_per_policy")):
            before = _fn_body(old, old_name, renames)
            after = _fn_body(_AP_SRC, new_name)
            assert before == after, (
                f"{old_name} -> {new_name} changed beyond the agreed renames:\n"
                f"--- was ---\n{before}\n--- now ---\n{after}")

    def test_the_panel_loader_is_the_pre_refactor_loader(self):
        """load_fiar_panel moved verbatim except for its failure MESSAGE, which
        names the appendix instead of H6. String constants are therefore
        normalised away and the executable logic compared."""
        old = _pre_refactor_equity_source()
        before = _fn_body(old, "load_fiar_panel", strip_strings=True)
        after = _fn_body(_AP_SRC, "load_fiar_panel", strip_strings=True)
        assert before == after, (
            f"load_fiar_panel changed:\n--- was ---\n{before}\n"
            f"--- now ---\n{after}")
        # and it still guards against the same denominator
        assert "FIAR_PANEL_EXPECTED_N" in inspect.getsource(ap.load_fiar_panel)

    def test_the_estimating_loop_is_the_pre_refactor_loop(self):
        """compute_fiar_decomposition gained appendix bookkeeping — role labels,
        confidence bounds, the sample table and a hard identity guard — so it is
        not line-for-line identical. Every statement that DECIDES A NUMBER is,
        and that is what is compared."""
        old = _pre_refactor_equity_source()
        renames = {"build_h6_sample": "build_decomposition_sample",
                   "H6_SPECS": "DECOMP_SPECS", "H6_OUTCOMES": "DECOMP_OUTCOMES"}
        before = _fn_body(old, "compute_h6_gradients", renames)
        # one LOCAL rename: the per-outcome loop variable `role` became
        # `decomp_role`, because `role` now means the appendix role of the
        # component and the loop variable means which part of FIAR the outcome
        # is. Spelled out here rather than folded into `renames`, which does
        # whole-word substitution and would also rewrite the "role" dict key.
        before = before.replace("for _src, name, role, label in",
                                "for _src, name, decomp_role, label in")
        before = before.splitlines()
        after = _fn_body(_AP_SRC, "compute_fiar_decomposition").splitlines()
        estimating = [ln for ln in before
                      if any(tok in ln for tok in
                             ("build_decomposition_sample(du)", "DECOMP_SPECS",
                              "dropna(subset=need)", "get_dummies", "_design(",
                              "names.index('poverty_pct')", "str[:5].to_numpy()",
                              "ols(sub[name]", "DECOMP_OUTCOMES"))]
        assert len(estimating) >= 8, estimating
        for line in estimating:
            assert line in after, (
                f"the moved estimating loop lost:\n  {line}\nfrom the "
                f"pre-refactor compute_h6_gradients")


# =============================================================
# 17-18  Stale artefacts and figure consumers
# =============================================================

def _stale_block() -> str:
    """The stale-output list in save_primary_outputs.

    Sliced from `stale = [` to the removal that consumes it. `os.remove(lp)`
    appears EARLIER too, in the deprecated Section-1.3 filename loop, so the
    search for the end starts at the beginning of this block rather than at the
    beginning of the function.
    """
    src = inspect.getsource(eq.save_primary_outputs)
    start = src.index("stale = [")
    return src[start:src.index("os.remove(lp)", start)]


class TestNoStaleFormerH6cResultCanSurvive:

    def test_12_removes_the_two_former_h6c_files_on_every_final_write(self):
        blk = _stale_block()
        for tmpl in _FORMER_H6C_PRIMARY_FILES:
            assert tmpl in blk, (
                f"{tmpl} is not in 12's stale-output list; an old copy would "
                f"stay in sq4/primary/ and read as a current result")

    def test_the_cleanup_targets_the_primary_directory_only(self):
        blk = _stale_block()
        assert "PRIM_DIR" in blk
        assert "appendix" not in blk.lower(), (
            "12 must never delete inside sq4/appendix/, which it does not own")


class TestFigureConsumersCannotReadStaleOutputs:

    def test_the_four_figures_read_the_appendix_tree(self):
        assert "_SQ4_APPENDIX_TAB" in _FIG_SRC
        assert "def _sq4_appendix_read" in _FIG_SRC
        assert "a02_fiar_decomposition_gradients_" in _FIG_SRC
        assert "a03_fiar_decomposition_identity_" in _FIG_SRC

    def test_no_figure_reads_a_former_h6c_primary_table(self):
        for line in _FIG_SRC.splitlines():
            if "_sq4_read(" in line and "03_h6_" in line:
                pytest.fail(f"a figure still reads a stale primary table: "
                            f"{line.strip()}")
        assert 'output/tables/sq3/primary/03_h6_' not in _FIG_SRC, (
            "FIGURE_SOURCES still declares a former-H6c primary artefact")

    def test_a_missing_appendix_file_is_an_explicit_skip_naming_12c(self):
        blk = _FIG_SRC[_FIG_SRC.index("def _sq4_appendix_read"):]
        blk = blk[:blk.index("return pd.read_csv(path)")]
        assert "Skipped" in blk
        assert "11c_SQ3_appendix_fiar_decomposition.py" in blk
        assert "stale" in blk.lower()

    def test_the_sample_figures_build_their_frame_from_12c(self):
        assert "build_decomposition_sample(" in _FIG_SRC
        assert "build_h6_sample(" not in _FIG_SRC
        assert "DECOMP_BASE_CONTROLS" in _FIG_SRC
        assert "H6_BASE_CONTROLS" not in _FIG_SRC

    def test_figure_sources_declares_the_appendix_artefacts(self):
        assert ("output/tables/sq3/appendix/a02_fiar_decomposition_gradients_"
                "{equity_year}.csv") in _FIG_SRC
        assert ("output/tables/sq3/appendix/a03_fiar_decomposition_identity_"
                "{equity_year}.csv") in _FIG_SRC


# =============================================================
# 15  The documentation records the decision without falsifying history
# =============================================================

def _entry(text: str, heading: str) -> str:
    """One documentation entry: from *heading* to the next same-level heading.

    Bounded on purpose — an open-ended slice would pull every later entry into a
    test written about one of them."""
    start = text.index(heading)
    level = heading.split(" ", 1)[0]
    nxt = text.find("\n" + level + " ", start + len(heading))
    return text[start:] if nxt == -1 else text[start:nxt]


def _flat(text: str) -> str:
    """Markdown with its line wrapping removed, so a phrase test asks about the
    sentence rather than about where the author happened to break the line."""
    return re.sub(r"[ \t]*\n[ \t]*", " ", text)


def _prose(text: str) -> str:
    """_flat, with markdown emphasis removed as well.

    Used by the two scans that look for a FORBIDDEN CLAIM. Those have to match a
    sentence whether or not the author bolded a word inside it — "**not** a
    causal mechanism test" and "not a causal mechanism test" are the same
    statement, and a scan that missed one of them would be trivially defeated by
    an editing choice."""
    return _flat(text).replace("**", "").replace("`", "")


class TestDocumentation:

    def test_the_decision_is_recorded_verbatim(self):
        dec = _doc("decisions_sq4.md")
        assert "## D-H6C-APPENDIX" in dec
        blk = _entry(dec, "## D-H6C-APPENDIX")
        assert "2026-08-13" in blk
        assert ("The former H6c premium/income/FIAR gradient analysis is removed "
                "from the final") in blk
        assert "retained only as a supplementary appendix" in blk
        assert "does not affect H6a, H6b, or any SQ4 hypothesis verdict" in blk  # protected doc

    def test_the_final_h6_block_is_h6a_and_h6b_only(self):
        for name in ("decisions_sq4.md", "preregistration_sq4.md"):
            blk = _entry(_doc(name),
                         "## D-H6C-APPENDIX" if name.startswith("decisions")
                         else "## A6 —")
            assert "There is no H6c" in blk, name
            assert "**H6a" in blk and "**H6b" in blk, name

    def test_h6c_is_not_reassigned_to_the_contract_term_block(self):
        blk = _flat(_entry(_doc("decisions_sq4.md"), "## D-H6C-APPENDIX"))
        assert "is retired and is **not** reused" in blk
        assert "contract-term" in blk
        assert "later author decision" in blk

    def test_the_historical_entries_are_preserved_unedited(self):
        """Neither document may be rewritten as though H6c never existed."""
        dec = _doc("decisions_sq4.md")
        pre = _doc("preregistration_sq4.md")
        assert "## D-H6-SPLIT" in dec
        assert "**H6c** Affordability gradient" in _entry(dec, "## D-H6-SPLIT")
        assert "## A5 — SQ4 D1: final thesis formulations H6a / H6b / H6c" in pre  # protected doc
        assert "### H6c — Affordability gradient" in _entry(pre, "## A5 —")
        # the preregistered H6 text itself
        assert ("H6 (descriptive, directional). Median premiums do not rise with "
                "tract-level") in pre

    def test_no_false_timing_or_provenance_claim_is_made(self):
        """The new entries may DENY a false claim; they may not make one."""
        blocks = {
            "D-H6C-APPENDIX": _entry(_doc("decisions_sq4.md"),
                                     "## D-H6C-APPENDIX"),
            # the WHOLE second append, not just its A6 section: the "no timing
            # claim" statement lives in the append's header table, where the
            # project puts provenance for every append.
            "A6 append": _entry(_doc("preregistration_sq4.md"),
                                "# Append — 2026-08-13 (second append of the day)"),
        }
        denial_markers = (
            "nothing in this entry says or implies",
            "none of those statements would be true",
            "makes no timing claim",
            "no claim is made here about",
        )
        for where, blk in blocks.items():
            low = _prose(blk).lower()
            assert any(m in low for m in denial_markers), (
                f"{where} must state explicitly that it makes no timing or "
                f"provenance claim")
            # A naive scan reads a DENIAL as the claim, so the denials are
            # removed first and the assertion form must then be absent.
            denials = (
                "nothing in this entry says or implies that h6 / h6c was "
                "formulated after seeing results, was result-driven, or was "
                "not preregistered",
                "it does not say or imply that h6 / h6c was formulated after "
                "seeing results, was result-driven, or was not preregistered",
            )
            stripped = low
            assert any(d in stripped for d in denials), (
                f"{where} lost its denial sentence")
            for denial in denials:
                stripped = stripped.replace(denial, " ")
            for banned in ("after seeing results", "result-driven",
                           "not preregistered", "formulated after"):
                assert banned not in stripped, f"{banned!r} asserted in {where}"

    def test_the_reason_is_recorded_neutrally(self):
        blk = _flat(_entry(_doc("decisions_sq4.md"), "## D-H6C-APPENDIX")).lower()
        assert "definitional" in blk
        assert "denominator" in blk
        assert "supplementary** rather than a primary equity hypothesis" in blk

    def test_h7a_confirmatory_status_is_restated_not_changed(self):
        blk = _entry(_doc("decisions_sq4.md"), "## D-H6C-APPENDIX")
        assert "H7a remains the single confirmatory test" in blk
        assert "Holm family of size 1" in blk

    def test_no_causal_claim_in_the_new_entry(self):
        """Causal ASSERTIONS are banned; explicit denials of them are required.

        Same shape as the D-H6-SPLIT guard in tests/test_sq3_d1.py: the denials
        are stripped before scanning, because they contain the very phrases a
        naive scan would flag."""
        blk = _prose(_entry(_doc("decisions_sq4.md"), "## D-H6C-APPENDIX")).lower()
        assert "not a causal mechanism test" in blk
        assert "adjustment sets, not mediators" in blk
        assert "identifies no mechanism" in blk
        for denial in ("not a causal mechanism test",
                       "not a test that poverty causes income or that premiums "
                       "cause nfip participation",
                       "not a decomposition of a causal effect",
                       "adjustment sets, not mediators",
                       "identifies no mechanism"):
            blk = blk.replace(denial, " ")
        for banned in ("causes ", "mediator", "causal effect of poverty",
                       "identifies the mechanism", "leads to lower"):
            assert banned not in blk, banned

    def test_the_appendix_prohibitions_are_documented_too(self):
        blk = _entry(_doc("decisions_sq4.md"), "## D-H6C-APPENDIX").lower()
        assert "not a test of insurance take-up" in blk
        assert "not a robustness check of h6a/h6b" in blk
        assert "wiring diagnostic" in blk

    def test_the_retired_and_open_components_are_listed(self):
        blk = _entry(_doc("decisions_sq4.md"), "## D-H6C-APPENDIX")
        assert "CORE DECOMPOSITION" in blk
        assert "APPENDIX SENSITIVITY" in blk
        assert blk.count("REQUIRES AUTHOR DECISION") >= 3
        assert "RETIRED" in blk
        assert "r16_new_primary_se_comparison_2024.csv" in blk
