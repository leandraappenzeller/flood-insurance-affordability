"""
TEST_SQ2_METHOD_LOCK.PY — the author-approved SQ2/H3 method lock (D8, 2026-08-10)
=================================================================================
Four properties, each of which a future edit could plausibly break silently:

  1. Hansen `nonpar=1` is the PRIMARY Stage-2b nuisance scale, everywhere.
  2. `nonpar=2` cannot reach a primary result — not as a default, not as a
     fallback, not through a method string that mislabels it.
  3. H3 reports SLOPE (inferential) and LEVEL (descriptive) COMPONENT-WISE. There
     is no composite OR rule, no omnibus p-value and no significance claim
     attached to the level shift.
  4. A disconnected LR confidence SET is preserved as a set and never collapsed
     into an interval.

WHY THESE ARE SOURCE-LEVEL AS WELL AS BEHAVIOURAL
-------------------------------------------------
Properties 2 and 3 are about what the code MUST NOT do. A behavioural test can
only observe the paths that execute; a composite rule added on a branch that this
data does not reach would pass every numeric assertion. So the prohibitions are
checked against the source too.

RUN
---
  python -m pytest tests/test_sq2_method_lock.py -v
"""

from __future__ import annotations

import importlib.util
import inspect
import os
import sys

import numpy as np
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

_spec = importlib.util.spec_from_file_location(
    "_sq2_method_lock", os.path.join(_SRC, "10_SQ2_threshold.py"))
tr = importlib.util.module_from_spec(_spec)
sys.modules["_sq2_method_lock"] = tr
_spec.loader.exec_module(tr)

_THRESHOLD_SRC = open(os.path.join(_SRC, "10_SQ2_threshold.py"), encoding="utf-8").read()


def _code_only(src: str) -> str:
    """Source with comments and docstrings removed.

    Necessary because this file's prohibitions are stated IN PROSE in the module
    being tested ("there is no omnibus p-value", "no significance claim"), so a
    naive substring scan matches the sentence that promises the absence. Only
    executable code is evidence of behaviour."""
    import ast, io, tokenize
    out, prev_end = [], (1, 0)
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            continue
        out.append(tok)
    stripped = tokenize.untokenize(
        [(t.type, t.string, t.start, t.end, t.line) for t in out])
    tree = ast.parse(stripped)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                             ast.Module)) and ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


_THRESHOLD_CODE = _code_only(_THRESHOLD_SRC)


def _estimator_source() -> str:
    """The source of the WHOLE cell estimator: estimate_outcome_h3 and every part
    it was decomposed into (CL-1 B4). A lock on the estimator reads all of them,
    so moving a guarded call into a helper cannot take it out of the lock's
    sight; TestCellEstimatorPartsAreComplete keeps the parts list honest."""
    return "\n".join(inspect.getsource(f) for f in tr._CELL_ESTIMATOR_PARTS)


def _case(seed: int = 7, n: int = 500):
    rng = np.random.default_rng(seed)
    q = rng.uniform(0.002, 0.030, n)
    y = np.where(q <= 0.012, 0.1 + 2.0 * q, 0.25 + 0.5 * q) + rng.normal(0, 0.02, n)
    X = np.empty((n, 0))
    grid = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
    tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
    return q, X, fit, tau, sse_seq, grid


# ===========================================================================
class TestNonpar1IsPrimary:
    def test_the_constants_say_so(self):
        assert tr.ETA_NONPAR_PRIMARY == tr.ETA_NONPAR_QUADRATIC == 1
        assert tr.ETA_NONPAR_DIAGNOSTIC == tr.ETA_NONPAR_KERNEL == 2

    def test_the_default_argument_is_the_quadratic(self):
        """A caller that omits `nonpar` must get the PRIMARY method. This is the
        single highest-traffic way the promotion could be undone."""
        sig = inspect.signature(tr.estimate_eta_hat_sq)
        assert sig.parameters["nonpar"].default == tr.ETA_NONPAR_PRIMARY == 1

    def test_a_default_call_returns_a_nonpar_1_result(self):
        q, X, fit, tau, *_ = _case()
        out = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau)
        assert out["nonpar"] == 1

    def test_the_method_string_names_the_quadratic_and_only_it(self):
        """TAU_CI_METHOD describes the method that RAN, so a reader of a result
        column cannot mistake the option that did not run for the one that did.
        (The separate TAU_CI_DIAGNOSTIC_NOTE constant this also checked was never
        written into any artefact and was deleted 2026-09-16, CL-1 B1b.)"""
        m = tr.TAU_CI_METHOD.lower()
        assert "nonpar=1" in m and "quadratic" in m
        assert "nonpar=2" not in m and "kernel" not in m

    def test_the_stage_2b_call_site_asks_for_the_primary_constant(self):
        src = _estimator_source()
        assert "nonpar=ETA_NONPAR_PRIMARY" in src
        assert "nonpar=ETA_NONPAR_DIAGNOSTIC" in src


class TestNonpar2CannotReachPrimary:
    def test_the_primary_columns_are_not_fed_by_the_kernel(self):
        """`eta_hat_sq` and every tau_ci_* primary column must come from the
        PRIMARY estimate; the kernel's numbers live only under _diagnostic_."""
        src = _estimator_source()
        assert '"eta_hat_sq": eta_sq' in src
        for col in ("eta_hat_sq_diagnostic_nonpar2",
                    "tau_ci_low_diagnostic_nonpar2",
                    "tau_ci_n_components_diagnostic_nonpar2"):
            assert col in src, f"{col} must exist and be clearly named diagnostic"
        assert "lr_diag" in src and "lr[" in src

    def test_no_fallback_between_the_two_exists_in_the_source(self):
        src = _estimator_source()
        for banned in ("if not eta[\"ok\"]: eta =", "eta = eta_diag", "eta_sq = eta_diag",
                       "or eta_diag[", "eta_diag if "):
            assert banned not in src, f"a fallback ({banned!r}) exists"

    def test_a_failed_primary_does_not_borrow_the_diagnostic_value(self):
        q, X, fit, tau, *_ = _case()
        prim = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                      nonpar=tr.ETA_NONPAR_PRIMARY)
        diag = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                      nonpar=tr.ETA_NONPAR_DIAGNOSTIC)
        assert prim["nonpar"] == 1 and diag["nonpar"] == 2
        if not diag["ok"]:
            assert np.isnan(diag["eta_hat_sq"])

    def test_the_kernel_formula_is_still_unrepaired(self):
        """The promotion must not have been achieved by editing his kernel."""
        body = inspect.getsource(tr.hansen_kernel_eta_hat_sq).split('"""')[-1]
        assert "2.344" in body and "0.2" in body, "the pilot bandwidth changed"
        assert "sige / denom" in body, "the plug-in bandwidth line changed"
        for banned in ("silverman", "dpill", "np.maximum(hband", "max(hband",
                       "** (1 / 5)", "**0.2)  # fifth"):
            assert banned.lower() not in body.lower(), f"a repair {banned!r} appeared"


class TestComponentWiseH3:
    """Level and slope are reported separately; nothing combines them into a test."""

    def test_all_four_categories_map_as_specified(self):
        f = tr.describe_threshold_pattern
        assert f(+0.01, True) == tr.H3_PATTERN_LEVEL_AND_SLOPE
        assert f(+1e-9, True) == tr.H3_PATTERN_SLOPE_ONLY
        assert f(+0.01, False) == tr.H3_PATTERN_LEVEL_ONLY
        assert f(-0.01, False) == tr.H3_PATTERN_NEITHER

    def test_a_negative_level_shift_is_not_adverse(self):
        """Every outcome is oriented so positive = erosion, so only a POSITIVE
        fitted shift is the adverse direction."""
        assert tr.describe_threshold_pattern(-0.5, True) == tr.H3_PATTERN_SLOPE_ONLY
        assert tr.describe_threshold_pattern(-0.5, False) == tr.H3_PATTERN_NEITHER

    def test_the_pattern_carries_no_p_value_and_no_significance(self):
        src = _code_only(inspect.getsource(tr.describe_threshold_pattern)).lower()
        for banned in ("p_value", "pvalue", "alpha", "significan", "reject",
                       "stats.", "norm.sf"):
            assert banned not in src, (
                f"the descriptive pattern computes {banned!r}")

    def test_the_verdict_still_depends_on_exactly_three_inferential_inputs(self):
        """No composite rule: assign_h3_verdict must not read the level shift.

        THREE inferential inputs since D-C (2026-08-20), not two: Stage 4A is
        now an intersection-union test, so beta_above joins existence and
        delta_beta. What is being locked is unchanged -- the verdict reads
        TESTS and nothing descriptive -- and the level shift is still barred.
        """
        sig = inspect.signature(tr.assign_h3_verdict)
        assert set(sig.parameters) == {
            "estimation_ok", "identification_ok", "existence_supported",
            "beta_above_supported", "slope_increase_supported"}
        src = _code_only(inspect.getsource(tr.assign_h3_verdict)).lower()
        for banned in ("level", "discontinuity", "jump", "pattern"):
            assert banned not in src, f"the verdict reads {banned!r}"

    def test_the_pattern_never_reaches_the_verdict(self):
        src = inspect.getsource(tr.run_h3_analysis) if hasattr(tr, "run_h3_analysis") else ""
        combined = _THRESHOLD_SRC
        assert "fitted_pattern_descriptive" in combined
        # the verdict call must not be passed the pattern or the level shift
        i = combined.index("r[\"outcome_h3_verdict\"] = assign_h3_verdict(")
        call = combined[i:combined.index(")", combined.index("slope_increase_supported", i))]
        for banned in ("pattern", "level", "discontinuity"):
            assert banned not in call.lower()

    def test_no_omnibus_or_composite_significance_rule_exists(self):
        low = _THRESHOLD_CODE.lower()
        for banned in ("omnibus", "composite_p", "combined_p", "p_combined",
                       "slope_or_level", "level_or_slope"):
            assert banned not in low, f"a composite rule token {banned!r} exists"

    def test_the_level_shift_carries_inference_only_under_its_own_caveat(self):
        """Stage 4B, as D-D (2026-08-20) redefined it.

        THIS TEST WAS INVERTED, DELIBERATELY. It used to assert that Stage 4B
        grew NO level_jump_p / level_jump_se at all -- the D9 rule, which was
        "the fitted level shift carries no inference, full stop". D-D replaces
        that with a narrower and stronger rule: a jump test IS computed, and it
        is fenced instead of forbidden. Three things now have to hold, and the
        old assertion could not express any of them.

        1. the test exists and is named for what it is conditional on
           (`_jumpspec`), so a column name cannot be read as an unconditional
           test for a discontinuity;
        2. the caveat travels WITH the number, as a note column on every row;
        3. it reaches no verdict -- pinned in tests/test_sq2_iut.py by a
           mutation test, and by the signature check above.

        The DESCRIPTIVE discontinuity itself still carries no significance
        label, which is the part of the old rule that survives unchanged.
        """
        q, X, fit, tau, *_ = _case()
        rel = tr.regime_relationship(fit, tr.hc0_vcov(fit["Z"], fit["resid"]), tau)
        assert "estimated_level_discontinuity" in rel
        # (1) the test is present and conditionally named
        for key in ("level_jump_se_jumpspec", "level_jump_z_jumpspec",
                    "level_jump_p_one_sided_jumpspec"):
            assert key in rel, f"D-D's jump test lost {key!r}"
            assert key.endswith("_jumpspec"), (
                f"{key!r} drops the _jumpspec suffix; the name is what marks the "
                "test as conditional on the jump specification")
        # the descriptive quantity keeps NO significance label of its own
        assert not any(k.startswith("estimated_level_discontinuity_")
                       and k.endswith(("_p", "_se", "_ci_low", "_ci_high"))
                       for k in rel)
        # (2) the caveat exists and names both limitations
        note = tr.LEVEL_JUMP_NOTE.lower()
        assert "not a test for the presence of a discontinuity" in note
        assert "kink" in note
        # (3) the verdict cannot see it
        assert not [p for p in inspect.signature(tr.assign_h3_verdict).parameters
                    if "jump" in p or "level" in p]

    def test_the_level_shift_is_reported_in_outcome_units(self):
        assert "estimated_level_discontinuity_pp" in _THRESHOLD_SRC, (
            "the level shift must also be available in percentage points")


class TestConfidenceSetIsNotCollapsed:
    def test_the_readout_calls_a_disconnected_set_a_SET(self):
        r = dict(estimation_ok=True, tau_ci_ok=True, tau_ci_n_accepted=8091,
                 tau_ci_n_candidates=17794, tau_ci_n_components=14,
                 tau_ci_low=0.009183, tau_ci_high=0.016598,
                 tau_ci_disconnected=True, tau_ci_covers_full_support=False)
        out = tr._describe_tau_ci(r)
        assert "confidence set" in out and "DISCONNECTED" in out
        assert "outer envelope" in out and "REJECTED" in out
        assert "confidence interval" not in out

    def test_full_support_is_stated_as_a_result_not_a_failure(self):
        r = dict(estimation_ok=True, tau_ci_ok=True, tau_ci_n_accepted=16367,
                 tau_ci_n_candidates=16367, tau_ci_n_components=1,
                 tau_ci_low=0.0055, tau_ci_high=0.0167,
                 tau_ci_disconnected=False, tau_ci_covers_full_support=True)
        out = tr._describe_tau_ci(r)
        assert "spans the full admissible threshold support" in out
        assert "not localised" in out
        for banned in ("fail", "error", "invalid"):
            assert banned not in out.lower()

    def test_a_connected_set_is_still_called_a_set(self):
        r = dict(estimation_ok=True, tau_ci_ok=True, tau_ci_n_accepted=100,
                 tau_ci_n_candidates=1000, tau_ci_n_components=1,
                 tau_ci_low=0.01, tau_ci_high=0.012,
                 tau_ci_disconnected=False, tau_ci_covers_full_support=False)
        out = tr._describe_tau_ci(r)
        assert "confidence set" in out and "confidence interval" not in out

    def test_the_component_boundaries_are_exported_not_only_counted(self):
        assert "tau_ci_components" in _THRESHOLD_SRC
        assert "_format_components(" in _THRESHOLD_SRC

    def test_the_authoritative_per_candidate_flag_survives(self):
        """The set's authoritative form is one accept flag per candidate in the
        LR-profile parquet. Bounds are a convenience; the flags are the object."""
        assert "accepted_robust" in _THRESHOLD_SRC
        assert "_lr_profile" in _THRESHOLD_SRC

    def test_the_summary_marks_the_object_as_a_set(self):
        assert "tau_ci_is_set_not_interval" in _THRESHOLD_SRC
        assert "tau_ci_readout" in _THRESHOLD_SRC


class TestDependencePostureUnchanged:
    def test_primary_inference_is_still_observation_level(self):
        assert tr.DEPENDENCE_ASSUMPTION == "independent tracts for primary inference"
        assert tr.HETEROSKEDASTICITY == "allowed"

    def test_no_cluster_covariance_reaches_the_primary_path(self):
        src = _estimator_source()
        assert "hc0_vcov(" in src
        assert "cluster_robust_vcov(" not in src


class TestCellEstimatorPartsAreComplete:
    """The estimator locks in this file read tr._CELL_ESTIMATOR_PARTS (CL-1 B4).
    They are only as strong as that list: a helper split out of the estimator and
    left off it would carry its calls out of every lock's sight."""

    @staticmethod
    def _module_functions():
        return [f for _, f in inspect.getmembers(tr, inspect.isfunction)
                if f.__module__ == tr.__name__]

    def test_every_function_defined_in_the_estimator_block_is_a_part(self):
        parts = tr._CELL_ESTIMATOR_PARTS
        first = inspect.getsourcelines(tr.estimate_outcome_h3)[1]
        last = max(inspect.getsourcelines(p)[1] for p in parts)
        in_block = {f.__name__ for f in self._module_functions()
                    if first <= inspect.getsourcelines(f)[1] <= last}
        assert in_block == {p.__name__ for p in parts}, (
            "functions defined among the estimator's parts but not listed in "
            f"_CELL_ESTIMATOR_PARTS: {sorted(in_block - {p.__name__ for p in parts})}")

    def test_every_part_is_reached_from_the_entry_point(self):
        """No padding: each listed part is called, directly or through another
        part, from estimate_outcome_h3."""
        import ast
        import textwrap
        by_name = {p.__name__: p for p in tr._CELL_ESTIMATOR_PARTS}
        reached, todo = {"estimate_outcome_h3"}, ["estimate_outcome_h3"]
        while todo:
            tree = ast.parse(textwrap.dedent(inspect.getsource(by_name[todo.pop()])))
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id in by_name and node.func.id not in reached):
                    reached.add(node.func.id)
                    todo.append(node.func.id)
        assert reached == set(by_name), sorted(set(by_name) - reached)


class TestLevelShiftCanNeverBecomeInferential:
    """The semantic safeguard (author instruction, 2026-08-10).

    The fitted level shift is descriptive because NO formal continuity/jump test
    is conducted. It must therefore be incapable of producing inferential wording
    anywhere -- not in a verdict, not in a pattern label, not in a column name."""

    _INFERENTIAL = ("h3 supported", "significant", "signficant", "reject",
                    "p-value", "p =", "confirmed", "evidence that h3",
                    "supports h3", "threshold effect is")

    def test_every_pattern_string_is_marked_descriptive(self):
        for pat in tr.H3_PATTERNS:
            assert pat.startswith(tr.H3_PATTERN_PREFIX), (
                f"pattern not marked descriptive: {pat!r}")
            assert "not an H3 verdict" in pat

    def test_no_pattern_string_carries_inferential_language(self):
        for pat in tr.H3_PATTERNS:
            low = pat.lower()
            for banned in self._INFERENTIAL:
                assert banned not in low, f"{pat!r} contains {banned!r}"

    def test_every_pattern_mentioning_a_level_shift_says_why_it_is_descriptive(self):
        for pat in tr.H3_PATTERNS:
            if "level shift" in pat.lower():
                assert tr.LEVEL_SHIFT_DESCRIPTIVE_CLAUSE in pat, (
                    f"{pat!r} mentions a level shift without the caveat")

    def test_a_positive_level_shift_alone_never_yields_a_supported_verdict(self):
        """Exhaustive over the verdict's actual inputs: whatever the level shift
        is, it is not one of them, so no value of it can reach 'H3 supported'."""
        for est_ok in (True, False):
            for ident_ok in (True, False):
                for exist in (True, False):
                    for babv in (True, False):
                        v = tr.assign_h3_verdict(
                            estimation_ok=est_ok, identification_ok=ident_ok,
                            existence_supported=exist,
                            beta_above_supported=babv,
                            slope_increase_supported=False)
                        assert v != tr.H3_VERDICT_SUPPORTED, (
                            "a supported verdict was reached without slope evidence")

    def test_the_level_shift_note_states_magnitude_units_and_the_caveat(self):
        note = tr.describe_level_shift(0.0332998, False)
        assert "3.33 percentage points" in note
        assert "positive level shift" in note
        assert tr.LEVEL_SHIFT_DESCRIPTIVE_CLAUSE in note
        assert "No formal evidence of post-threshold slope steepening" in note
        for banned in self._INFERENTIAL:
            assert banned not in note.lower(), f"note contains {banned!r}"

    def test_the_note_reports_a_supported_slope_without_crediting_the_level(self):
        note = tr.describe_level_shift(0.02, True)
        assert "Formal evidence of post-threshold slope steepening is detected" in note
        assert tr.LEVEL_SHIFT_DESCRIPTIVE_CLAUSE in note

    def test_the_column_name_does_not_imply_an_h3_decision(self):
        assert "fitted_pattern_descriptive" in _THRESHOLD_SRC
        assert '"h3_threshold_pattern"' not in _THRESHOLD_SRC, (
            "an h3_-prefixed column reading the level shift implies it is part "
            "of the H3 decision")

    def test_the_inferential_status_travels_in_every_row(self):
        st = tr.LEVEL_SHIFT_INFERENTIAL_STATUS.lower()
        assert "descriptive only" in st and "no formal continuity" in st
        assert "no p-value" in st and "reaches no h3 verdict" in st
        assert "level_shift_inferential_status" in _THRESHOLD_SRC

    def test_the_overall_narrative_never_mentions_the_level_shift(self):
        src = _code_only(inspect.getsource(tr._overall_h3_conclusion)).lower()
        for banned in ("level", "discontinuity", "jump", "shift"):
            assert banned not in src, f"the H3 narrative reads {banned!r}"
