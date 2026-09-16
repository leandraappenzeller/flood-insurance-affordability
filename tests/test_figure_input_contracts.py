"""
tests/test_figure_input_contracts.py
====================================
The figure stage's input contracts: declared columns, SQ2 estimation validity,
and the preflight that checks both before a single PNG is written.

WHY THIS EXISTS
---------------
Three producer changes reached 13_figures.py as broken consumers, and only one
of them was loud:

* the unmatched-tract category split raised KeyError (repaired, 9a7b8c8);
* D4 made "one tract, one observation" the SQ2 estimand and dropped the policy
  `weight` column, leaving two threshold helpers reading a column that no longer
  exists — and FIGURE_SOURCES still declaring it;
* two threshold guards were written against `estimation_ok`, a producer-INTERNAL
  variable that has never been a column of threshold_h3_summary.csv or
  threshold_h3_robustness.csv in ANY commit. One guard's membership test was
  therefore never operative and the other defaulted to True, so a failed
  estimate would have been drawn as though it were interpretable.

The last two were silent. Nothing in the suite compared a declared column
against the artefact that is supposed to carry it, so a declaration could name a
column that had never existed and no test would notice.

So what is pinned here is the property whose absence let all three survive: a
figure's DECLARED inputs must match what its producer actually publishes today,
and an estimate the producer marked uninterpretable must not be drawn — while an
estimate that merely fails to support its hypothesis must still be.

Behavioural, with one deliberate exception: the path-contract tests call the
stage's own AST scanner, because two of the three stale case-study sites were
directory constants and no amount of running the code reveals a path the code
never reaches. That scan is structural, not string-matching — it resolves
os.path.join expressions — and every other test here runs real logic.

RUN
---
  python -m pytest tests/test_figure_input_contracts.py -v
"""

from __future__ import annotations

import importlib.util
import os
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")

FIG3 = "sq2t_fig3_h3_sign_specification_artifact"
FIG4 = "sq2t_fig4_margin_consistency_at_cer_break"
_ROBUST = os.path.join(_ROOT, "output", "tables", "sq2",
                       "threshold_h3_robustness.csv")
_SUMMARY = os.path.join(_ROOT, "output", "tables", "sq2",
                        "threshold_h3_summary.csv")


@pytest.fixture(scope="module")
def fig():
    if _SRC not in sys.path:
        sys.path.insert(0, _SRC)
    spec = importlib.util.spec_from_file_location(
        "figures_for_contract_tests", os.path.join(_SRC, "13_figures.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def insufficient(fig):
    return fig.h3_verdict_insufficient()


# =============================================================
# A  The declared-column contract  (section 17)
# =============================================================

def test_every_declared_column_exists_in_its_artefact(fig):
    """THE general check that would have caught both silent defects.

    Subset, never equality: a producer may add columns this stage ignores.
    """
    values = fig._column_hole_values()
    problems = []
    for stem in sorted(fig.FIGURE_GROUPS):
        for template, columns in fig.FIGURE_SOURCES[stem]:
            wanted = sorted({c for col in columns
                             if not fig._PROSE_DECLARATION.match(col)
                             for c in fig._expand_holes(col, values)})
            if not wanted:
                continue
            for rel in fig._expand_holes(template, values):
                if not rel.endswith((".csv", ".parquet")):
                    continue
                path = os.path.join(_ROOT, *rel.split("/"))
                if not os.path.exists(path):
                    continue
                have = fig._tabular_columns(path)
                absent = [c for c in wanted if c not in have]
                if absent:
                    problems.append(f"{stem}: {rel} lacks {absent}")
    assert not problems, "\n".join(problems)


def test_the_two_repaired_declarations_name_current_columns(fig):
    """Anti-vacuity for the test above: these are the exact two that were stale,
    so if the general check ever stops examining them this fails first."""
    declared3 = dict((p, set(c)) for p, c in fig.FIGURE_SOURCES[FIG3])
    robust = fig._tabular_columns(_ROBUST)
    assert "estimation_ok" not in {c for cols in declared3.values() for c in cols}
    assert "estimation_ok" not in robust
    assert declared3["output/tables/sq2/threshold_h3_robustness.csv"] <= robust

    panel_cols = {c for p, cols in fig.FIGURE_SOURCES[FIG4]
                  if "threshold_h3_panel" in p for c in cols}
    assert "weight" not in panel_cols
    for outcome in ("CER", "CDI", "DII"):
        have = fig._tabular_columns(os.path.join(
            _ROOT, "data", "processed",
            f"threshold_h3_panel_{outcome}_FIAR_bivariate.parquet"))
        assert "weight" not in have          # the producer really did drop it
        assert panel_cols <= have


def test_a_reintroduced_stale_column_is_caught(fig, monkeypatch):
    """Declaring `weight` again must fail the preflight, not pass quietly."""
    stale = tuple(
        (p, tuple(c) + ("weight",)) if "threshold_h3_panel" in p else (p, c)
        for p, c in fig.FIGURE_SOURCES[FIG4])
    monkeypatch.setitem(fig.FIGURE_SOURCES, FIG4, stale)
    with pytest.raises(ValueError) as exc:
        fig.validate_figure_inputs(_ROOT)
    assert "weight" in str(exc.value) and FIG4 in str(exc.value)


def test_a_reintroduced_estimation_ok_declaration_is_caught(fig, monkeypatch):
    stale = tuple((p, tuple(c) + ("estimation_ok",))
                  for p, c in fig.FIGURE_SOURCES[FIG3])
    monkeypatch.setitem(fig.FIGURE_SOURCES, FIG3, stale)
    with pytest.raises(ValueError) as exc:
        fig.validate_figure_inputs(_ROOT)
    assert "estimation_ok" in str(exc.value)


def test_prose_declarations_are_not_treated_as_column_names(fig):
    """"(all)", "(B19001_BINS keys)" and the risk-control note document sets
    computed at read time. Treating them as headers would fail every run."""
    for token in ("(all)", "(B19001_BINS keys)",
                  "(sq2_core.aggregate_outcome_year risk controls)"):
        assert fig._PROSE_DECLARATION.match(token), token
    assert not fig._PROSE_DECLARATION.match("delta_beta")
    assert not fig._PROSE_DECLARATION.match("tau_hat")


def test_column_templates_expand_each_hole_independently(fig):
    """bc_bldg_{dir}_cont_{dir} is a 3x3 cross. Binding both holes together
    would check three cells and silently ignore the other six."""
    values = fig._column_hole_values()
    got = fig._expand_holes("bc_bldg_{dir}_cont_{dir}", values)
    assert len(got) == 9
    assert "bc_bldg_grew_cont_thinned" in got
    assert len(fig._expand_holes("{indicator}_agg", values)) == 6


def test_an_undeclared_template_hole_is_an_error_not_a_silent_pass(fig):
    with pytest.raises(KeyError):
        fig._expand_holes("{no_such_hole}_agg", fig._column_hole_values())


# =============================================================
# B  SQ2 estimation validity — the published contract
# =============================================================

def test_the_insufficient_verdict_is_the_producers_own_constant(fig, insufficient):
    """Read through load_sibling, never retyped: a magic string here would drift
    the moment 10_SQ2_threshold reworded its verdict."""
    import core_io
    producer = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_for_test")
    assert insufficient == producer.H3_VERDICT_INSUFFICIENT
    assert insufficient          # non-empty


def test_both_artefacts_verdict_columns_are_covered(fig):
    """The summary calls it outcome_h3_verdict, the robustness table verdict."""
    assert set(fig.H3_VERDICT_COLUMNS) == {"outcome_h3_verdict", "verdict"}
    assert "outcome_h3_verdict" in fig._tabular_columns(_SUMMARY)
    assert "verdict" in fig._tabular_columns(_ROBUST)


# --- section 18: a synthetic failed estimate -------------------------------

def _failed_summary_row(insufficient):
    """One row exactly as the producer's failure branch writes it: the row is
    still emitted, the verdict is INSUFFICIENT and every core estimate is NaN."""
    return pd.Series({
        "outcome": "CER", "outcome_h3_verdict": insufficient,
        "tau_hat": np.nan, "alpha_below": np.nan, "alpha_above": np.nan,
        "beta_below": np.nan, "beta_above": np.nan, "delta_beta": np.nan,
        "existence_p_raw": np.nan, "threshold_supported": False,
    })


def test_a_failed_summary_estimate_is_not_drawable(fig, insufficient):
    assert fig.h3_estimate_is_drawable(
        _failed_summary_row(insufficient), ("tau_hat",)) is False


def test_the_verdict_alone_rejects_it_even_with_a_finite_estimate(fig, insufficient):
    """INSUFFICIENT also covers a hard weak-identification failure, where the
    coefficients ARE finite. The NaN test cannot catch that one."""
    row = _failed_summary_row(insufficient)
    row["tau_hat"] = 0.0123
    row["delta_beta"] = 0.42
    assert fig.h3_estimate_is_drawable(row, ("tau_hat",)) is False
    assert fig.h3_estimate_is_drawable(row, ("delta_beta",)) is False


def test_the_nan_alone_rejects_it_even_with_a_substantive_verdict(fig):
    row = pd.Series({"outcome_h3_verdict": "H3 supported", "tau_hat": np.nan})
    assert fig.h3_estimate_is_drawable(row, ("tau_hat",)) is False


def test_a_failed_robustness_row_is_skipped(fig, insufficient):
    row = pd.Series({"variant": "primary", "outcome": "CER",
                     "verdict": insufficient, "delta_beta": np.nan,
                     "delta_beta_se": np.nan})
    assert fig.h3_estimate_is_drawable(row, ("delta_beta",)) is False


def test_anti_vacuity_the_old_estimation_ok_logic_would_have_drawn_it(fig, insufficient):
    """The defect this replaces. Both retired guards are reproduced verbatim and
    both ACCEPT the failed rows above — which is why nothing ever failed."""
    failed = _failed_summary_row(insufficient)
    frame = failed.to_frame().T

    # retired site 1: the membership test on a frame with no such column.
    assert not ("estimation_ok" in frame.columns
                and not bool(failed.get("estimation_ok", True)))

    # retired site 2, on the weak-identification row: finite delta_beta, so the
    # old predicate kept it; the new one drops it on the verdict.
    weak = failed.copy()
    weak["verdict"] = insufficient
    weak["delta_beta"] = 0.42
    old_skips = (not bool(weak.get("estimation_ok", True))
                 or not np.isfinite(weak["delta_beta"]))
    assert old_skips is False
    assert fig.h3_estimate_is_drawable(weak, ("delta_beta",)) is False


# --- section 19: a valid but unsupported estimate --------------------------

@pytest.mark.parametrize("verdict", [
    "H3 not supported - no threshold evidence",
    "H3 not supported - no evidence of slope steepening",
    "H3 supported",
])
def test_a_substantive_verdict_is_always_drawable(fig, verdict):
    """The guard protects ESTIMABILITY, not statistical significance. Dropping
    unsupported results would turn a specification chart into a display of its
    own confirmations."""
    row = pd.Series({"verdict": verdict, "delta_beta": -0.31,
                     "delta_beta_se": 0.12, "tau_hat": 0.0100})
    assert fig.h3_estimate_is_drawable(row, ("delta_beta",)) is True
    assert fig.h3_estimate_is_drawable(row, ("tau_hat",)) is True


def test_only_weakly_identified_rows_are_undrawable(fig):
    """Which rows figure 3 skips, and why.

    Until D-B (2026-08-20) no row in the artefact was a failed estimate and this
    test asserted that all 18 were drawable. The looser regime_floor_0.025 rung
    admits candidates the 15% trim used to exclude, and on CER one of them is
    weakly identified -- so 10b downgrades that cell to the INSUFFICIENT verdict
    and figure 3 correctly leaves it blank.

    The claim is therefore no longer "every row draws" but the sharper one: a row
    is undrawable ONLY when its own verdict says the estimate is not
    interpretable. A row that went blank for any other reason -- a NaN
    delta_beta, a missing column -- would fail here."""
    frame = pd.read_csv(_ROBUST)
    insufficient = fig.h3_verdict_insufficient()
    for _, r in frame.iterrows():
        drawable = fig.h3_estimate_is_drawable(r, ("delta_beta",))
        downgraded = any(str(r.get(c)) == insufficient
                         for c in fig.H3_VERDICT_COLUMNS if c in frame.columns)
        assert drawable == (not downgraded), (
            f"{r['variant']}/{r['outcome']}: drawable={drawable} but "
            f"downgraded={downgraded}")
    assert len(frame) == 21


def test_every_current_summary_row_is_drawable(fig):
    """C2.4: the summary is 12 cells, of which exactly 3 are the thesis primary.

    Every cell must be drawable -- a NaN tau_hat anywhere would mean an
    estimation failure nothing reported -- and the figure layer must select the
    three primary ones, which _sq2t_summary_row does and this test pins."""
    frame = pd.read_csv(_SUMMARY)
    assert all(fig.h3_estimate_is_drawable(r, ("tau_hat",))
               for _, r in frame.iterrows())
    assert len(frame) == 12
    primary = frame[frame["is_thesis_primary_cell"].astype(bool)]
    assert len(primary) == 3
    assert set(primary["outcome"]) == {"CER", "CDI", "DII"}


# --- section 20: a Stage-2b confidence-set failure is NOT an estimation failure

def test_tau_ci_failure_alone_does_not_make_a_row_undrawable(fig):
    """decisions_sq2.md: a Stage 2b failure is "clean and local" — tau_hat, the
    slopes and the verdict are computed exactly as they otherwise would be.
    Excluding such a row would hide a valid estimate behind a CI technicality."""
    row = pd.Series({
        "variant": "regime_floor_0.025", "outcome": "DII",
        "verdict": "H3 not supported - no threshold evidence",
        "tau_ci_ok": False,
        "tau_ci_failure_reason": "quadratic nuisance-scale estimate invalid (g2 <= 0)",
        "tau_hat": 0.0107, "delta_beta": -0.22, "delta_beta_se": 0.19})
    assert fig.h3_estimate_is_drawable(row, ("tau_hat",)) is True
    assert fig.h3_estimate_is_drawable(row, ("delta_beta",)) is True


def test_the_real_tau_ci_failure_row_survives(fig):
    """That row is not hypothetical — it is in the artefact today."""
    frame = pd.read_csv(_ROBUST)
    failed_ci = frame[~frame["tau_ci_ok"].astype(bool)]
    assert not failed_ci.empty
    assert (failed_ci["variant"] == "regime_floor_0.025").any()
    for _, row in failed_ci.iterrows():
        assert fig.h3_estimate_is_drawable(row, ("delta_beta",)) is True


def test_no_validity_column_at_all_is_treated_as_drawable(fig):
    """A row from an artefact with neither verdict column must not be dropped:
    absence of a verdict is not evidence of failure."""
    assert fig.h3_estimate_is_drawable(
        pd.Series({"delta_beta": 0.1}), ("delta_beta",)) is True


# =============================================================
# C  The preflight itself
# =============================================================

def test_the_preflight_passes_on_the_current_tree(fig):
    counts = fig.validate_figure_inputs(_ROOT)
    # The literal 92 became 73 when the Equity reconstruction retired nineteen
    # figure stems. Asserted against the registry rather than a number, so the
    # contract is 'the preflight counts every registered figure' — which is
    # what it was always meant to say — and a future change to the figure set
    # does not have to be mirrored here.
    assert counts["registered_outputs"] == len(fig.FIGURE_GROUPS)
    assert counts["registered_outputs"] > 0
    assert counts["required_inputs"] > 0
    assert counts["column_assertions"] > 0
    assert counts["variant_configs"] == len(fig._SQ2I_TERCILE_VARIANTS)


def test_the_preflight_checks_the_registered_output_set(fig):
    counts = fig.validate_figure_inputs(_ROOT)
    outputs = fig.registered_figure_outputs(_ROOT)
    assert counts["registered_outputs"] == len(outputs) == len(set(outputs))


def test_a_missing_required_input_is_reported(fig, monkeypatch):
    real = fig.stage_inputs

    def with_a_ghost(base_dir=_ROOT):
        import core_io
        return list(real(base_dir)) + [core_io.StageInput(
            path=os.path.join(base_dir, "data", "processed", "no_such_file.parquet"),
            produced_by="nothing", optional=False)]

    monkeypatch.setattr(fig, "stage_inputs", with_a_ghost)
    with pytest.raises(ValueError) as exc:
        fig.validate_figure_inputs(_ROOT)
    assert "no_such_file.parquet" in str(exc.value)


def test_an_unregistered_variant_stem_is_reported(fig, monkeypatch):
    broken = tuple(dict(v, name="not_a_registered_stem") if i == 0 else v
                   for i, v in enumerate(fig._SQ2I_TERCILE_VARIANTS))
    monkeypatch.setattr(fig, "_SQ2I_TERCILE_VARIANTS", broken)
    with pytest.raises(ValueError) as exc:
        fig.validate_figure_inputs(_ROOT)
    assert "not_a_registered_stem" in str(exc.value)


def test_all_problems_are_reported_together(fig, monkeypatch):
    """One run, one error, every breach named — so a reader fixes the set rather
    than rediscovering the next one on the next run."""
    monkeypatch.setitem(fig.FIGURE_SOURCES, FIG3, tuple(
        (p, tuple(c) + ("estimation_ok",)) for p, c in fig.FIGURE_SOURCES[FIG3]))
    monkeypatch.setitem(fig.FIGURE_SOURCES, FIG4, tuple(
        (p, tuple(c) + ("weight",)) if "threshold_h3_panel" in p else (p, c)
        for p, c in fig.FIGURE_SOURCES[FIG4]))
    with pytest.raises(ValueError) as exc:
        fig.validate_figure_inputs(_ROOT)
    message = str(exc.value)
    assert "estimation_ok" in message and "weight" in message
    assert "NO figure was drawn" in message


def test_the_unmatched_category_vocabulary_is_part_of_the_preflight(fig, monkeypatch):
    """A producer category with no style entry must stop the run at the start,
    not raise KeyError partway through the figure set."""
    def unsupported(observed, source_path):
        raise ValueError(f"unmatched-tract category not supported: 'ghost' ({source_path})")

    monkeypatch.setattr(fig, "assert_unmatched_categories_supported", unsupported)
    with pytest.raises(ValueError) as exc:
        fig.validate_figure_inputs(_ROOT)
    assert "ghost" in str(exc.value)


def test_the_preflight_runs_before_any_figure_is_drawn(fig, monkeypatch):
    """The ordering IS the feature: a run that draws 36 figures and then dies has
    already overwritten 36 files."""
    drawn = []
    monkeypatch.setattr(fig.core_io, "require_clean_working_tree",
                        lambda *a, **k: {"commit": "x", "dirty": False})
    monkeypatch.setattr(fig, "stage_inputs", lambda *a, **k: [])
    monkeypatch.setattr(fig.core_io, "validate_inputs", lambda *a, **k: [])
    monkeypatch.setattr(fig.core_io, "assert_inputs_not_stale", lambda *a, **k: [])
    monkeypatch.setattr(fig, "_assert_outputs_absent_or_forced", lambda *a, **k: None)
    monkeypatch.setattr(fig, "_generate_figures", lambda: drawn.append(True))
    monkeypatch.setattr(fig, "_write_figure_manifest", lambda *a, **k: "manifest")

    def refuse(base_dir=_ROOT):
        raise ValueError("contract breach")

    monkeypatch.setattr(fig, "validate_figure_inputs", refuse)
    with pytest.raises(ValueError, match="contract breach"):
        fig.main(allow_dirty=True, force=True)
    assert not drawn, "figures were drawn despite a failed input contract"


def test_a_passing_preflight_lets_the_run_proceed(fig, monkeypatch):
    """Anti-vacuity for the test above: the same harness with a passing
    preflight must reach the drawing step."""
    drawn = []
    monkeypatch.setattr(fig.core_io, "require_clean_working_tree",
                        lambda *a, **k: {"commit": "x", "dirty": False})
    monkeypatch.setattr(fig, "stage_inputs", lambda *a, **k: [])
    monkeypatch.setattr(fig.core_io, "validate_inputs", lambda *a, **k: [])
    monkeypatch.setattr(fig.core_io, "assert_inputs_not_stale", lambda *a, **k: [])
    monkeypatch.setattr(fig, "_assert_outputs_absent_or_forced", lambda *a, **k: None)
    monkeypatch.setattr(fig, "_generate_figures", lambda: drawn.append(True))
    monkeypatch.setattr(fig, "_write_figure_manifest", lambda *a, **k: "manifest")
    monkeypatch.setattr(fig, "validate_figure_inputs", lambda base_dir=_ROOT: {"ok": 1})
    # The stubbed renderer writes nothing, so the completeness check would (
    # rightly) refuse to certify the run. That check has its own tests in
    # tests/test_figure_generation_ledger.py; what is under test here is only
    # that a PASSING preflight lets drawing happen at all.
    monkeypatch.setattr(fig, "assert_every_figure_written", lambda *a, **k: 0)
    fig.main(allow_dirty=True, force=True)
    assert drawn == [True]


# =============================================================
# D  The equal-tract (D4) figure estimand
# =============================================================

def test_the_h3_panels_carry_no_weight_column(fig):
    """The producer-side fact the repair rests on."""
    for outcome in ("CER", "CDI", "DII"):
        have = fig._tabular_columns(os.path.join(
            _ROOT, "data", "processed",
            f"threshold_h3_panel_{outcome}_FIAR_bivariate.parquet"))
        assert "weight" not in have, outcome


def test_the_regime_line_anchor_is_invariant_to_weighting(fig):
    """Disclosure, pinned. The primary model is BIVARIATE, so fitted equals
    alpha_r + beta_r*FIAR exactly and the control contribution is identically
    zero — the anchor is the same under any weights, which is why removing the
    policy weighting moved no regime line."""
    for outcome in ("CER", "CDI", "DII"):
        panel = pd.read_parquet(os.path.join(
            _ROOT, "data", "processed",
            f"threshold_h3_panel_{outcome}_FIAR_bivariate.parquet"))
        fiar = panel["fiar"].to_numpy(dtype=float)
        fitted = panel["fitted"].to_numpy(dtype=float)
        below = panel["regime_below"].to_numpy(dtype=bool)
        a1, a2 = float(panel["alpha_below"].iloc[0]), float(panel["alpha_above"].iloc[0])
        b1, b2 = float(panel["beta_below"].iloc[0]), float(panel["beta_above"].iloc[0])
        xg = np.where(below, fitted - (a1 + b1 * fiar), fitted - (a2 + b2 * fiar))
        assert np.abs(xg).max() == 0.0, outcome


# =============================================================
# E  Read path == declared path
# =============================================================
# A figure's declaration and the os.path.join in its drawing code were two
# copies of one fact. When the state comparison moved to the case-study
# namespace, the declaration was migrated and the read was not — and every
# existing check passed, because each looked at only one of the two.

FLAZIL = "sq3_fl_az_il_national_distribution"
_RANK_CI = "fiar_h4_state_rank_levels_ci.csv"
_RETIRED_DIR = "output/tables/sq3/fl_az_il"


@pytest.mark.parametrize("stem,basename", [
    (FLAZIL, _RANK_CI),
    ("sq3_risk_vs_burden_normalisation", "fiar_h4_state_rank_summary.csv"),
    ("sq3_risk_vs_burden_normalisation", "fiar_h4_state_rank_eal_corr.csv"),
    ("sq3_fl_az_il_fiar_level_comparison", "02_fiar_levels.csv"),
    ("sq3_fl_az_il_fiar_level_comparison", "casestudies_manifest.json"),
])
def test_every_case_study_read_resolves_to_the_case_study_namespace(fig, stem, basename):
    """All five reads across the three sites the migration left stale."""
    resolved = fig.figure_source_path(stem, basename, _ROOT)
    rel = os.path.relpath(resolved, _ROOT).replace("\\", "/")
    assert rel == f"output/tables/casestudies/fl_az_il/{basename}"
    assert os.path.exists(resolved)


def test_the_retired_sq3_location_is_not_used_and_is_gone(fig):
    """Anti-vacuity: the old path must be both undeclared AND absent, so this
    cannot pass merely because a compatibility copy was left behind."""
    assert not os.path.exists(os.path.join(_ROOT, *_RETIRED_DIR.split("/")))
    declared = {p for stem in fig.FIGURE_GROUPS for p in fig.figure_source_paths(stem)}
    assert not [p for p in declared if p.startswith(_RETIRED_DIR)]


def test_figure_source_path_refuses_an_undeclared_file(fig):
    """The helper's whole point: it can only return something the figure
    declares, so a read cannot quietly diverge from its provenance record."""
    with pytest.raises(KeyError) as exc:
        fig.figure_source_path(FLAZIL, "not_declared_anywhere.csv", _ROOT)
    assert "not_declared_anywhere.csv" in str(exc.value)


def test_every_literal_artefact_path_exists_and_files_are_declared(fig):
    """The general form of the case-study defect, over the whole stage.

    Not restricted to read calls: two of the three stale sites were DIRECTORY
    constants that several reads were then built from, and a read-only scan
    saw neither of them.
    """
    declared = {p for stem in fig.FIGURE_GROUPS for p in fig.figure_source_paths(stem)}
    problems = []
    for lineno, rel in fig._literal_artefact_paths(fig.__file__):
        if not os.path.exists(os.path.join(_ROOT, *rel.split("/"))):
            problems.append(f"line {lineno}: {rel} does not exist")
        elif rel.endswith((".csv", ".parquet", ".json")) and rel not in declared:
            problems.append(f"line {lineno}: {rel} is declared by no figure")
    assert not problems, "\n".join(problems)


def test_no_literal_path_names_the_retired_case_study_namespace(fig):
    """All three stale sites, by the single property that made them wrong."""
    named = [rel for _, rel in fig._literal_artefact_paths(fig.__file__)]
    assert not [r for r in named if r.startswith(_RETIRED_DIR)], named


def test_the_scanner_sees_both_direct_reads_and_directory_constants(fig, tmp_path):
    """Anti-vacuity for the test above, which now has nothing to find. The
    DIRECTORY case is the one a read-only scan missed, so it is pinned here."""
    sample = tmp_path / "stage.py"
    sample.write_text(
        "import os\nimport pandas as pd\nBASE_DIR = '.'\n"
        "d = pd.read_csv(os.path.join(BASE_DIR, 'output', 'tables', 'sq3',\n"
        "                             'fl_az_il', 'gone.csv'))\n"
        "gone_dir = os.path.join(BASE_DIR, 'output', 'tables', 'sq3', 'fl_az_il')\n"
        "e = pd.read_csv(os.path.join(gone_dir, 'also_gone.csv'))\n"
        "f = pd.read_parquet(os.path.join(BASE_DIR, 'data', 'processed', 'x.parquet'))\n"
        "h = pd.read_csv(os.path.join(RUN_ROOT, 'output', 'tables', 'sq2', 'r.csv'))\n"
        "g = pd.read_csv(some_variable_path)\n", encoding="utf-8")
    found = {rel for _, rel in fig._literal_artefact_paths(str(sample))}
    assert "output/tables/sq3/fl_az_il/gone.csv" in found
    assert "output/tables/sq3/fl_az_il" in found      # the directory constant
    assert "data/processed/x.parquet" in found
    # A3 (7213aeb) re-rooted every join to RUN_ROOT and a BASE_DIR-only scan went
    # silent -- 0 paths found while the stage spelled out 7 (C4-R, 2026-09-15).
    assert "output/tables/sq2/r.csv" in found
    assert len(found) == 4          # the variable-routed read is not guessed at


# =============================================================
# F  The SQ2T robustness figure requests the producer's variants
# =============================================================

def _producer_variants():
    return set(pd.read_csv(_ROBUST, usecols=["variant"])["variant"])


def test_the_requested_variants_are_exactly_what_the_producer_emits(fig):
    assert set(fig._SQ2T_VARIANT_ORDER) == _producer_variants()


def test_the_variant_order_follows_the_producer_declaration(fig):
    assert fig._SQ2T_VARIANT_ORDER == (
        "primary", "choi_fiar", "regime_floor_0.025", "regime_floor_0.10",
        "trim_0.15_legacy", "imposed_cer_tau", "building_only")


def test_every_requested_variant_has_a_label(fig):
    assert set(fig._SQ2T_VARIANT_LABEL) == set(fig._SQ2T_VARIANT_ORDER)
    assert all(fig._SQ2T_VARIANT_LABEL[v].strip() for v in fig._SQ2T_VARIANT_ORDER)


@pytest.mark.parametrize("retired", ["with_controls", "risk_controls_only", "unweighted"])
def test_the_retired_variants_are_gone_from_the_figure(fig, retired):
    """10b stopped emitting these on 2026-08-07 / 2026-08-10. Each drew as an
    empty labelled row: a specification the reader is told was examined, with no
    result beside it."""
    assert retired not in fig._SQ2T_VARIANT_ORDER
    assert retired not in fig._SQ2T_VARIANT_LABEL
    assert retired not in _producer_variants()


def test_the_unweighted_label_was_not_recycled_onto_the_primary(fig):
    """Under D4 equal-tract IS the primary estimand, so "average tract, not
    average policy" describes no contrast and must not reappear."""
    every_label = " ".join(fig._SQ2T_VARIANT_LABEL.values()).lower()
    assert "not average policy" not in every_label
    assert "unweighted" not in every_label
    assert "equal-tract" in fig._SQ2T_VARIANT_LABEL["primary"].lower()


def test_no_requested_variant_would_draw_an_empty_row(fig):
    """Section F: the row grid is shared across the three panels, so every
    (variant, outcome) pair must exist or a panel relabels its neighbours."""
    rows = pd.read_csv(_ROBUST, usecols=["variant", "outcome"])
    pairs = set(zip(rows["variant"], rows["outcome"]))
    missing = [(v, o) for v in fig._SQ2T_VARIANT_ORDER
               for o in fig._SQ2T_PANEL_OUTCOMES if (v, o) not in pairs]
    assert not missing, missing
    assert len(fig._SQ2T_VARIANT_ORDER) * len(fig._SQ2T_PANEL_OUTCOMES) == len(rows) == 21


def test_a_retired_variant_fails_the_preflight(fig, monkeypatch):
    monkeypatch.setattr(fig, "_SQ2T_VARIANT_ORDER",
                        fig._SQ2T_VARIANT_ORDER + ("with_controls",))
    with pytest.raises(ValueError) as exc:
        fig.validate_figure_inputs(_ROOT)
    assert "with_controls" in str(exc.value)
    assert "EMPTY labelled row" in str(exc.value)


def test_dropping_a_live_variant_also_fails_the_preflight(fig, monkeypatch):
    """The contract is equality, not subset: a variant the battery ran and the
    figure omits is a result the reader never sees."""
    monkeypatch.setattr(fig, "_SQ2T_VARIANT_ORDER",
                        tuple(v for v in fig._SQ2T_VARIANT_ORDER if v != "choi_fiar"))
    with pytest.raises(ValueError) as exc:
        fig.validate_figure_inputs(_ROOT)
    assert "choi_fiar" in str(exc.value)


def test_the_current_variant_set_passes_the_preflight(fig):
    counts = fig.validate_figure_inputs(_ROOT)
    assert counts["sq2t_variant_rows"] == 21   # 7 variants x 3 outcomes (D-B)
    # 8 -> 6: two literal paths went with the deleted equity drawing cells.
    # 6 -> 7: the Part E mandatory-points path, 2026-08-23
    # Still 7 after A3, but from 2026-08-25 to 2026-09-15 the scanner returned 0:
    # it recognised only BASE_DIR joins. Fixed in _literal_artefact_paths (C4-R);
    # the 7 were measured to be the same path set as at 7213aeb~1.
    assert counts["literal_artefact_paths"] == 7


def test_the_retained_variant_values_are_untouched(fig):
    """Removing empty rows must not move a single plotted estimate."""
    frame = pd.read_csv(_ROBUST)
    # HISTORY. D-B (2026-08-20) moved the grid, so the three `primary` values and
    # choi_fiar's moved with tau_hat, while building_only/CDI and
    # imposed_cer_tau/DII did NOT -- which is why those two were kept: they showed
    # the change was the grid and not a global perturbation. That argument is
    # spent: the 2026-08-25 OpenFEMA re-pull moved all six.
    #
    # RE-PINNED at the one re-freeze (C4-R, 2026-09-15), MEASURED, rounded to 6 dp
    # as before, from delta_beta in output/tables/sq2/threshold_h3_robustness.csv
    # at 1d99e59. The file was last written in eb478c7 (run A, 2026-08-25) and run
    # B (05ce105, sq2_robustness_manifest executed_utc 2026-09-15T05:18:29Z)
    # re-wrote it byte-identically from the same nfip_sfh_analysis input
    # (sha256 13b2d97d...). Full-precision values:
    #   CER primary 1.6675144222420857, CDI primary 0.8599708590553465,
    #   DII primary -0.3511884429020194, CDI building_only 1.0377209525151978,
    #   DII imposed_cer_tau -0.6165333258352695, CER choi_fiar -1.9455870120977692.
    # Previous pins: 1.024372, 0.816102, -0.360447, 1.008102, -0.697333, -7.049911.
    expected = {
        ("CER", "primary"): 1.667514, ("CDI", "primary"): 0.859971,
        ("DII", "primary"): -0.351188, ("CDI", "building_only"): 1.037721,
        ("DII", "imposed_cer_tau"): -0.616533, ("CER", "choi_fiar"): -1.945587,
    }
    for (outcome, variant), value in expected.items():
        row = frame[(frame["outcome"] == outcome) & (frame["variant"] == variant)]
        assert not row.empty, (outcome, variant)
        assert float(row["delta_beta"].iloc[0]) == pytest.approx(value, abs=5e-7)


# =============================================================
# G  sq2t Figure 2 claims the current inferential state (CL-1 B2, decision 4b)
# =============================================================
# Until 2026-09-16 the figure read slope_p_one_sided_holm -- removed by D-A on
# 2026-08-20 -- through .get(), labelled the result "Holm", and printed "not
# tested". Nothing failed, because the summary read was declared "(all)" and the
# preflight skips "(all)". These tests close each of those gaps.

FIG2 = "sq2t_fig2_cer_regime_level_shift"
_FIG2_BLOCK_START = "# sq2t FIGURE 2:"
_FIG2_BLOCK_END = "# sq2t FIGURE 3:"


def _fig2_block() -> str:
    src = open(os.path.join(_SRC, "13_figures.py"), encoding="utf-8").read()
    start, end = src.index(_FIG2_BLOCK_START), src.index(_FIG2_BLOCK_END)
    assert start < end
    return src[start:end]


def _fig2_row(fig):
    tr = fig.sq2_threshold_module()
    summary = pd.read_csv(_SUMMARY)
    stem = tr.intermediates_stem("CER", "FIAR", "bivariate")
    rows = summary[summary["intermediates_stem"] == stem]
    assert len(rows) == 1, stem
    return rows.iloc[0], float(tr.H3_ALPHA)


def test_fig2_declares_its_summary_columns_explicitly(fig):
    summary_decl = [cols for rel, cols in fig.FIGURE_SOURCES[FIG2]
                    if rel.endswith("threshold_h3_summary.csv")]
    assert summary_decl == [fig.SQ2T_FIG2_SUMMARY_COLUMNS]
    assert "(all)" not in fig.SQ2T_FIG2_SUMMARY_COLUMNS
    missing = set(fig.SQ2T_FIG2_SUMMARY_COLUMNS) - set(fig._tabular_columns(_SUMMARY))
    assert not missing, f"fig2 declares columns the summary does not have: {missing}"


def test_fig2_reads_only_declared_summary_columns(fig):
    """Every summary column named in the drawing block or in the text-box helper
    is declared, so the preflight guards every read the figure makes."""
    import inspect
    import re
    header = set(fig._tabular_columns(_SUMMARY))
    text = _fig2_block() + inspect.getsource(fig.sq2t_fig2_text_box)
    named = {m for m in re.findall(r"[\"']([A-Za-z0-9_]+)[\"']", text) if m in header}
    undeclared = named - set(fig.SQ2T_FIG2_SUMMARY_COLUMNS)
    assert not undeclared, f"fig2 reads undeclared summary column(s): {undeclared}"


def test_fig2_carries_no_holm_anywhere(fig):
    import inspect
    text = (_fig2_block() + inspect.getsource(fig.sq2t_fig2_text_box)).lower()
    assert "holm" not in text


def test_fig2_panel_path_is_the_producers_stem(fig):
    tr = fig.sq2_threshold_module()
    panel = [rel for rel, _ in fig.FIGURE_SOURCES[FIG2] if rel.endswith(".parquet")]
    expected = tr.THRESHOLD_H3_PANEL_TMPL.format(
        stem=tr.intermediates_stem("CER", "FIAR", "bivariate"))
    assert [os.path.basename(p) for p in panel] == [expected]
    src = open(os.path.join(_SRC, "13_figures.py"), encoding="utf-8").read()
    stem_def = src[src.index("def _sq2t_stem("):src.index("_SQ2T_SUMMARY_PATH =")]
    assert "intermediates_stem(" in stem_def


def test_fig2_text_box_states_both_iut_components_the_verdict_and_the_quarantined_jump(fig):
    """On the committed CER x FIAR x bivariate row: the box names both D-C
    components with the table's own supported flags, the verdict verbatim, and
    the D-D jump p with its full quarantine label."""
    row, alpha = _fig2_row(fig)
    lines = fig.sq2t_fig2_text_box(row, alpha).split("\n")
    assert len(lines) == 8
    assert lines[0].startswith("H3 test: intersection–union")
    assert "no adjustment" in lines[0] and f"α = {alpha:g}" in lines[0]
    assert "H₀ β_above ≤ 0" in lines[1]
    assert ("(supported)" in lines[1]) == bool(row["beta_above_supported"])
    assert "H₀ Δβ ≤ 0" in lines[2]
    assert ("(supported)" in lines[2]) == bool(row["slope_increase_supported"])
    assert lines[4] == f"verdict: {row['outcome_h3_verdict']}"
    assert lines[5].startswith("level jump at τ̂, H₀ J ≤ 0: p")
    joined = " ".join(lines[6:])
    assert "conditional on the jump specification" in joined
    assert "not a test for" in joined and "presence of a discontinuity" in joined
    assert "enters no verdict" in joined
    # the jump line carries no supported/not-supported word: it decides nothing
    assert "supported" not in " ".join(lines[5:])


def test_fig2_text_box_never_prints_a_number_for_a_missing_p(fig):
    row, alpha = _fig2_row(fig)
    row = row.copy()
    for col in ("beta_above_p_one_sided", "slope_p_one_sided",
                "level_jump_p_one_sided_jumpspec"):
        row[col] = float("nan")
    box = fig.sq2t_fig2_text_box(row, alpha)
    assert box.count("not tested") == 2 and "not computed" in box
    assert "p =" not in box and "p <" not in box



# =============================================================
# H  sq2t Figures 3 and 4 claim what they draw (CL-1 B2b, 2026-09-16)
# =============================================================
# Register B3b found three code defects behind B3's comment fixes: fig3's
# subtitle promised county-block bootstrap CIs where +-1.96 x HC0 is drawn;
# fig3's "significant" tag read slope_change_supported, renamed to
# slope_increase_supported in a8f9b9f, through .get(..., False), so it was never
# drawn and never failed (dropped, author decision 2026-09-16: no inferential
# tag on a figure whose cells all read not-supported); fig4's strip label and
# title promised intervals over
# rows that carry no bounds. These tests hold each figure to what its code draws,
# in the section-G form: the claims are module constants, the reads are declared,
# and the drawing block is read from source between its own markers.

FIG3 = "sq2t_fig3_h3_sign_specification_artifact"
FIG4 = "sq2t_fig4_margin_consistency_at_cer_break"
_FIG3_BLOCK_START = "# sq2t FIGURE 3:"
_FIG4_BLOCK_START = "# sq2t FIGURE 4:"
_FIG5_BLOCK_START = "# sq2t FIGURE 5:"


def _figures_source() -> str:
    return open(os.path.join(_SRC, "13_figures.py"), encoding="utf-8").read()


def _block(start: str, end: str) -> str:
    src = _figures_source()
    a, b = src.index(start), src.index(end)
    assert a < b
    return src[a:b]


def _named_columns(text: str, header: set) -> set:
    import re
    return {m for m in re.findall(r"[\"']([A-Za-z0-9_]+)[\"']", text) if m in header}


def test_fig3_subtitle_and_block_name_the_hc0_interval_not_a_bootstrap(fig):
    assert "HC0" in fig.SQ2T_FIG3_SUBTITLE
    text = (_block(_FIG3_BLOCK_START, _FIG4_BLOCK_START) + fig.SQ2T_FIG3_SUBTITLE).lower()
    # the retired bootstrap may be mentioned as history, never promised as drawn
    assert "with county-block" not in text and "bootstrap 95%" not in text


def test_fig3_draws_no_tag_and_reads_only_declared_robustness_columns(fig):
    """Author decision 2026-09-16: no inferential tag on a figure whose cells
    all read not-supported; the old "significant" tag (a renamed column read
    through .get(), never drawn) is gone rather than repaired."""
    block = _block(_FIG3_BLOCK_START, _FIG4_BLOCK_START)
    assert "annotate(\"significant\"" not in block and "_tag3" not in block
    assert not hasattr(fig, "sq2t_fig3_row_tag")
    header = set(fig._tabular_columns(_ROBUST))
    declared = [cols for rel, cols in fig.FIGURE_SOURCES[FIG3]
                if rel.endswith("threshold_h3_robustness.csv")]
    assert len(declared) == 1
    declared = set(declared[0])
    assert not declared - header, f"fig3 declares columns the table lacks: {declared - header}"
    named = _named_columns(block, header)
    assert not named - declared, f"fig3 reads undeclared robustness column(s): {named - declared}"
    # ABSENCE-LOCK, parsed not grepped (the B1 form): the renamed column may be
    # named as history in a docstring, but never as CODE -- a string constant
    # equal to it (a .get key), a Name or an Attribute.
    import ast
    tree = ast.parse(_figures_source())
    code_uses = [node.lineno for node in ast.walk(tree)
                 if (isinstance(node, ast.Constant) and node.value == "slope_change_supported")
                 or (isinstance(node, ast.Name) and node.id == "slope_change_supported")
                 or (isinstance(node, ast.Attribute) and node.attr == "slope_change_supported")]
    assert not code_uses, f"slope_change_supported is used as code again at lines {code_uses}"


def test_fig4_strip_promises_no_interval(fig):
    for claim in (fig.SQ2T_FIG4_STRIP_XLABEL, fig.SQ2T_FIG4_STRIP_TITLE):
        low = claim.lower()
        assert "county-block" not in low and "95%" not in low and "ci" not in low.split()
        assert "overlapping" not in low
    assert "point estimate" in fig.SQ2T_FIG4_STRIP_XLABEL.lower()
    block = _block(_FIG4_BLOCK_START, _FIG5_BLOCK_START)
    assert "xerr" not in block and "errorbar" not in block
    assert "SQ2T_FIG4_STRIP_XLABEL" in block and "SQ2T_FIG4_STRIP_TITLE" in block


def test_fig4_declares_its_summary_columns_explicitly(fig):
    summary_decl = [cols for rel, cols in fig.FIGURE_SOURCES[FIG4]
                    if rel.endswith("threshold_h3_summary.csv")]
    assert summary_decl == [fig.SQ2T_FIG4_SUMMARY_COLUMNS]
    assert "(all)" not in fig.SQ2T_FIG4_SUMMARY_COLUMNS
    missing = set(fig.SQ2T_FIG4_SUMMARY_COLUMNS) - set(fig._tabular_columns(_SUMMARY))
    assert not missing, f"fig4 declares columns the summary does not have: {missing}"


def test_fig4_reads_only_declared_summary_columns(fig):
    """Every summary column named in the drawing block or in the row selector it
    calls is declared, so the preflight guards every read the figure makes."""
    import inspect
    header = set(fig._tabular_columns(_SUMMARY))
    src = _figures_source()
    selector = src[src.index("def _sq2t_summary_row("):src.index("def _stage2_hook_draw_uncertainty(")]
    text = (_block(_FIG4_BLOCK_START, _FIG5_BLOCK_START) + selector
            + inspect.getsource(fig.h3_estimate_is_drawable))
    named = _named_columns(text, header) | (set(fig.H3_VERDICT_COLUMNS) & header)
    undeclared = named - set(fig.SQ2T_FIG4_SUMMARY_COLUMNS)
    assert not undeclared, f"fig4 reads undeclared summary column(s): {undeclared}"
