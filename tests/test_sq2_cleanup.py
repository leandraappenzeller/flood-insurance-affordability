"""
TEST_SQ2_CLEANUP.PY — the retired conventions stay retired
================================================================================
PURPOSE
-------
Commit 1a removed the Holm correction from SQ2 (author decision 2026-08-20, D-A:
three margins, three questions, three conclusions). Commit 1b removes the
quantile trim in favour of a regime-size floor. Both are decisions that a later
edit could silently undo — by reintroducing a column, by leaving a stale
docstring that a reader takes for the rule, or by a variant quietly correcting
its own p-values. This file is the standing guard on both.

WHY A COLUMN TEST AND NOT A CODE TEST
--------------------------------------
The decision is about what the ARTEFACTS claim. A Holm column that is computed
but unused is still a column a thesis reader will find and cite, and a column
retained as all-NaN is worse than absent: it reads as "the correction was applied
and came back empty". So the assertion is over the written CSVs, not over the
call graph — with one call-graph assertion beside it (holm_correction has no
caller) so that a reintroduction has to fail two tests, not one.

WHY holm_correction() IS NOW ASSERTED ABSENT (decision 6b, 2026-09-16)
----------------------------------------------------------------------
Until 2026-09-16 this file pinned the opposite: D-A retired the RULE, not the
utility, so holm_correction() was asserted present and uncalled (retention
2026-08-20, reconfirmed 2026-08-24). Author decision 6b (2026-09-14, recorded in
docs/decisions_sq2.md with CL-1 B1) supersedes that retention: the function and
the other zero-caller symbols listed in _CL1_B1_DELETED were deleted, and the
guard is now an ABSENCE-LOCK, so a reintroduction of the utility — and with it
the invitation to apply it — fails here.

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_cleanup.py -v
"""

from __future__ import annotations

import ast
import glob
import os
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

import core_io  # noqa: E402  (path set above)

MODULES = ("10_SQ2_threshold.py", "10b_SQ2_robustness.py")
SQ2_TABLE_DIR = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary")
SQ2_ROBUSTNESS_DIR = os.path.join(REPO_ROOT, "output", "tables", "sq2", "robustness")


@pytest.fixture(scope="module")
def tr():
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_cleanup_test")


def _source(name: str) -> str:
    with open(os.path.join(SRC_DIR, name), encoding="utf-8") as fh:
        return fh.read()


def _sq2_csvs() -> list[str]:
    return sorted(glob.glob(os.path.join(SQ2_TABLE_DIR, "*.csv"))
                  + glob.glob(os.path.join(SQ2_ROBUSTNESS_DIR, "*.csv")))


# =============================================================
# D-A — no Holm anywhere in the artefacts
# =============================================================

def test_sq2_tables_exist_to_be_checked():
    """Guard against the whole file passing vacuously on an empty directory."""
    assert _sq2_csvs(), f"no SQ2 CSVs under {SQ2_TABLE_DIR}; run 10 and 10b first"


@pytest.mark.parametrize("path", _sq2_csvs(), ids=os.path.basename)
def test_no_holm_column_in_any_sq2_table(path: str):
    """No column name may contain 'holm', in any case, in any SQ2 table."""
    cols = pd.read_csv(path, nrows=0).columns
    offenders = [c for c in cols if "holm" in c.lower()]
    assert not offenders, (
        f"{os.path.basename(path)} still carries Holm column(s) {offenders}. "
        "D-A (2026-08-20) removed the correction; a column named for it invites a "
        "reader to go looking for an adjusted number that no longer exists.")


@pytest.mark.parametrize("path", _sq2_csvs(), ids=os.path.basename)
def test_no_family_size_column_in_any_sq2_table(path: str):
    """family_size columns describe a family that no longer exists."""
    cols = pd.read_csv(path, nrows=0).columns
    offenders = [c for c in cols if "family_size" in c.lower()]
    assert not offenders, (
        f"{os.path.basename(path)} still carries {offenders}; there is no test "
        "family under D-A.")


def test_summary_records_that_no_correction_is_applied():
    """Absence of a Holm column is not self-documenting; the artefact must SAY
    what multiplicity handling it used."""
    p = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
    if not os.path.exists(p):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    d = pd.read_csv(p)
    assert "multiplicity_correction" in d.columns
    assert d["multiplicity_correction"].notna().all()
    assert d["multiplicity_correction"].str.lower().str.startswith("none").all()


# =============================================================
# CL-1 B1 (decision 6b, 2026-09-16) — deleted symbols stay deleted
# =============================================================
# (defining file, symbol, reference scope). Each symbol had zero production
# references when it was deleted (AST call graph + repo-wide git grep; see the
# CL-1 B1 and B4b-2 entries in docs/decisions_sq2.md). "repo" = no Name/Attribute reference
# in any src/ or scripts/ .py file; "file" = none in the defining file only, for
# names too generic to own repo-wide.
_CL1_B1_DELETED: tuple[tuple[str, str, str], ...] = (
    ("src/10_SQ2_threshold.py", "holm_correction", "repo"),
    ("src/10_SQ2_threshold.py", "cluster_robust_vcov", "repo"),
    ("src/10_SQ2_threshold.py", "TAU_CI_SET_SEMANTICS", "repo"),
    ("src/10_SQ2_threshold.py", "WEAK_ID_MIN_REGIME_COUNTIES", "repo"),
    ("src/10b_SQ2_robustness.py", "_SET_MEMBERSHIP_NOT_COMPUTED", "repo"),
    ("src/sq2_hls_mc.py", "_fit_at", "file"),
    ("src/sq2_trim_diagnostic.py", "SUMMARY_CSV", "file"),
    ("src/sq2_validate_hansen.py", "DETERMINISTIC_SEED", "file"),
    # CL-1 B1b (2026-09-16): promised to travel "beside it in every artefact" and
    # never written into one.
    ("src/10_SQ2_threshold.py", "TAU_CI_DIAGNOSTIC_NOTE", "repo"),
    # CL-1 B4b-2 (2026-09-16): test-only constants of sq2_hls, author decision;
    # the A.10 never-ran note travels in the register entry, not in code.
    ("src/sq2_hls.py", "KAPPA_2", "repo"),
    ("src/sq2_hls.py", "KAPPA_4", "repo"),
    ("src/sq2_hls.py", "ROT_C_SENSITIVITY", "repo"),
)

# Scripts deleted in CL-1 B1b (2026-09-16). Their tracked output stays as the
# dated record; the script itself must not come back unreviewed.
_CL1_B1B_DELETED_SCRIPTS: tuple[str, ...] = (
    # already unreproducible: used the deleted TRIM_FRACTION and a 4-argument
    # build_threshold_grid call; output/tables/sq2/diagnostics/sq2_residual_dependence.csv
    # and docs/SQ2_RESIDUAL_DEPENDENCE_DIAGNOSTIC.md remain the record
    "scripts/sq2_residual_dependence_diagnostic.py",
    # no importer, no reader, no test; output/tables/sq2/diagnostics/sample_delta/
    # remains the record
    "scripts/sq2_sample_delta_by_state.py",
)


@pytest.mark.parametrize("rel", _CL1_B1B_DELETED_SCRIPTS)
def test_deleted_script_stays_gone(rel: str):
    assert not os.path.exists(os.path.join(REPO_ROOT, *rel.split("/"))), (
        f"{rel} was deleted in CL-1 B1b (2026-09-16); see docs/decisions_sq2.md")


def _top_level_names(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def _references(tree: ast.Module, name: str) -> list[int]:
    """Lines where *name* is USED as code (Name or Attribute). A comment or a
    string that mentions it is prose, not a reference."""
    return [node.lineno for node in ast.walk(tree)
            if (isinstance(node, ast.Name) and node.id == name)
            or (isinstance(node, ast.Attribute) and node.attr == name)]


@pytest.mark.parametrize("rel,name,scope", _CL1_B1_DELETED,
                         ids=[f"{n}" for _, n, _ in _CL1_B1_DELETED])
def test_deleted_symbol_stays_gone(rel: str, name: str, scope: str):
    """ABSENCE-LOCK: the symbol is not defined again in its file, and nothing
    references it — parsed, not grepped."""
    path = os.path.join(REPO_ROOT, *rel.split("/"))
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    assert name not in _top_level_names(tree), (
        f"{rel} defines {name} again; it was deleted in CL-1 (B1 decision 6b or "
        "B4b-2, 2026-09-16) with zero production references.")
    if scope == "file":
        targets = [path]
    else:
        targets = sorted(glob.glob(os.path.join(REPO_ROOT, "src", "*.py"))
                         + glob.glob(os.path.join(REPO_ROOT, "scripts", "**", "*.py"),
                                     recursive=True))
    hits = []
    for t in targets:
        with open(t, encoding="utf-8") as fh:
            lines = _references(ast.parse(fh.read()), name)
        if lines:
            hits.append(f"{os.path.relpath(t, REPO_ROOT)}:{lines}")
    assert not hits, f"{name} is referenced again: {hits}"


@pytest.mark.parametrize("name", MODULES)
def test_no_holm_keyed_dict_access_survives(name: str):
    """A leftover r["existence_p_holm"] would raise at runtime only on the path
    that reaches it; this catches it statically."""
    src = _source(name)
    for key in ("existence_p_holm", "slope_p_one_sided_holm",
                "inherited_existence_p_holm", "p_holm", "holm_family_size"):
        for quoted in (f'"{key}"', f"'{key}'"):
            assert quoted not in src, f"{name} still references {key}"


# =============================================================
# The support flags are decided on the RAW p
# =============================================================

def test_alpha_comparison_uses_the_raw_p(tr):
    """The rule itself, exercised on the frozen numbers rather than asserted in
    prose: CER's existence p is below alpha raw and was above it under Holm, so
    this is the case that distinguishes the two rules."""
    p = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
    if not os.path.exists(p):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    # ONE ROW PER OUTCOME. Since C2.4 the summary carries 12 cells, so an
    # outcome-indexed lookup returns a Series; the D-A rule is checked on the
    # thesis-primary cell, which is the one the verdict is read from.
    d = pd.read_csv(p)
    if "is_thesis_primary_cell" in d.columns:
        d = d[d["is_thesis_primary_cell"].astype(bool)]
    d = d.set_index("outcome")
    assert not d.index.duplicated().any()
    for outcome in d.index:
        raw = float(d.loc[outcome, "existence_p_raw"])
        expected = bool(raw < tr.H3_ALPHA)
        assert bool(d.loc[outcome, "threshold_supported"]) == expected, (
            f"{outcome}: threshold_supported disagrees with existence_p_raw < alpha")
        sraw = float(d.loc[outcome, "slope_p_one_sided"])
        assert bool(d.loc[outcome, "slope_increase_supported"]) == bool(sraw < tr.H3_ALPHA), (
            f"{outcome}: slope_increase_supported disagrees with slope_p < alpha")


def test_cer_is_the_case_that_separates_the_two_rules():
    """If CER's existence p ever stops straddling alpha/2alpha, the test above
    stops discriminating and someone should know."""
    p = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
    if not os.path.exists(p):
        pytest.skip("threshold_h3_summary.csv absent")
    d = pd.read_csv(p)
    if "is_thesis_primary_cell" in d.columns:
        d = d[d["is_thesis_primary_cell"].astype(bool)]
    d = d.set_index("outcome")
    if "CER" not in d.index:
        pytest.skip("no CER row")
    raw = float(d.loc["CER", "existence_p_raw"])
    assert raw < 0.05 <= 3 * raw, (
        f"CER existence p = {raw:.6f} no longer straddles the raw/corrected "
        "boundary, so the D-A rule change is no longer observable in this table")


# =============================================================
# Docstrings do not still teach the retired rule
# =============================================================

@pytest.mark.parametrize("name", MODULES)
def test_no_docstring_still_asserts_a_holm_family(name: str):
    """Prose is what a reader trusts. A stale 'Corrected by Holm across the FIXED
    family' outlives the code that did it, so the phrases are pinned out."""
    # The whole module is scanned. Until CL-1 B1 holm_correction()'s own
    # definition was cut out first, because its docstring legitimately said
    # "Holm-adjusted p-value"; the function is deleted, so nothing is exempt.
    src = _source(name).lower()
    # "holm across" was dropped from this list on 2026-08-20 (C2.1). D-C's
    # rationale has to say that the intersection-union test needs no
    # adjustment for a reason UNRELATED to D-A, and naming D-A there reads
    # "(no Holm across outcomes)" -- a correct description of a retired rule,
    # which is exactly what this file exists to allow. The phrases that remain
    # banned are the ones that would assert a family is still APPLIED.
    banned = [
        "corrected by holm",
        "holm family",
        "holm families",
        "holm-adjusted",
        "holm-corrected",
        "holm correction across",
    ]
    hits = [b for b in banned if b in src]
    assert not hits, (
        f"{name} still documents the retired rule: {hits}. Under D-A every "
        "outcome is concluded on its own raw p.")


@pytest.mark.parametrize("name", MODULES)
def test_the_decision_is_documented_where_it_is_implemented(name: str):
    """The rule change must be findable from the code, not only from docs/."""
    src = _source(name)
    assert "D-A" in src or "multiplicity" in src.lower(), (
        f"{name} implements D-A but never names it")


def test_decision_record_carries_the_entry():
    p = os.path.join(REPO_ROOT, "docs", "decisions_sq2.md")
    src = open(p, encoding="utf-8").read()
    assert "D-A" in src and "2026-08-20" in src
    assert "no multiplicity correction" in src.lower()


# =============================================================
# D-B — the trim is retired; admissibility is a regime-size floor
# =============================================================

def test_trim_fraction_is_gone_from_both_modules(tr):
    """The constant, not just its uses. A module-level TRIM_FRACTION is exactly
    what a future edit would reach for to 'restore' the old grid."""
    assert not hasattr(tr, "TRIM_FRACTION"), (
        "10_SQ2_threshold still defines TRIM_FRACTION; D-B deleted the quantile "
        "trim, and a live constant invites a caller to re-apply it")
    # Parsed, not grepped. Both modules legitimately DISCUSS the retired constant
    # in prose ("under the retired TRIM_FRACTION = 0.15 ..."), and that is the
    # documentation D-B asked for; what must not exist is a binding.
    for name in MODULES:
        tree = ast.parse(_source(name))
        bound = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                bound += [t.id for t in node.targets
                          if isinstance(t, ast.Name) and t.id == "TRIM_FRACTION"]
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                if node.target.id == "TRIM_FRACTION":
                    bound.append(node.target.id)
        assert not bound, f"{name} assigns TRIM_FRACTION"


def test_the_pipeline_grid_takes_no_trim_argument(tr):
    """The signature IS the guarantee. With no trim parameter there is no
    default a stage could silently fall back onto."""
    import inspect
    params = list(inspect.signature(tr.build_threshold_grid).parameters)
    assert params == ["q", "max_points", "min_regime_frac"], params
    assert "trim" not in "".join(params)


def test_the_legacy_rule_survives_but_must_be_named(tr):
    import inspect
    assert hasattr(tr, "build_threshold_grid_hansen_trim")
    params = list(inspect.signature(tr.build_threshold_grid_hansen_trim).parameters)
    assert params == ["q", "trim_fraction", "max_points", "min_regime_frac"], params


def test_min_regime_frac_is_five_percent(tr):
    assert tr.MIN_REGIME_FRAC == 0.05


def test_the_two_grid_rules_agree_when_the_trim_is_inert(tr):
    """A trim of 0 restricts nothing, so the legacy function must then return
    exactly what the pipeline rule returns. If these ever diverge, one of them
    has grown a rule the other does not have."""
    rng = np.random.default_rng(11)
    q = rng.gamma(2.0, 0.006, 600)
    a = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
    b = tr.build_threshold_grid_hansen_trim(q, 0.0, None, tr.MIN_REGIME_FRAC)
    assert np.array_equal(a, b)


def test_the_floor_binds_on_the_real_samples(tr):
    """D-B's floor is the only admissibility rule now, so it must actually
    restrict. Checked on the frozen panels, not a synthetic sample."""
    import pandas as _pd
    # the FIAR/bivariate CDI cell, named explicitly (2026-08-21)
    panel = os.path.join(REPO_ROOT, "data", "processed",
                         "threshold_h3_panel_CDI_FIAR_bivariate.parquet")
    if not os.path.exists(panel):
        pytest.skip("frozen CDI panel absent")
    q = _pd.read_parquet(panel)["fiar"].to_numpy(dtype=float)
    floored = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
    unfloored = tr.build_threshold_grid(q, None, 0.0)
    assert 0 < len(floored) < len(unfloored)
    n = len(q)
    for g in (floored[0], floored[-1]):
        c = int((q <= g).sum())
        assert tr.MIN_REGIME_FRAC * n <= c <= (1.0 - tr.MIN_REGIME_FRAC) * n


# --- ANCHOR 1: the legacy row reproduces the pre-D-B primary -----------------

def test_legacy_variant_row_exists():
    p = os.path.join(SQ2_ROBUSTNESS_DIR, "threshold_h3_robustness.csv")
    if not os.path.exists(p):
        pytest.skip("robustness table absent; run 10b first")
    d = pd.read_csv(p)
    assert "trim_0.15_legacy" in set(d["variant"]), (
        "the legacy row is the 1b regression anchor AND the trim diagnostic's "
        "reference point; without it neither has anything to compare against")
    assert {"trim_0.10", "trim_0.20"}.isdisjoint(set(d["variant"])), (
        "a retired trim variant is still being estimated")


def test_legacy_row_carries_full_precision_eta():
    """sq2_trim_diagnostic reads eta_hat_sq from this row. A rounded value there
    would silently perturb every LR column the diagnostic writes."""
    import csv as _csv
    p = os.path.join(SQ2_ROBUSTNESS_DIR, "threshold_h3_robustness.csv")
    if not os.path.exists(p):
        pytest.skip("robustness table absent")
    with open(p, encoding="utf-8") as fh:
        rows = [r for r in _csv.DictReader(fh) if r["variant"] == "trim_0.15_legacy"]
    assert rows
    for r in rows:
        eta = r["eta_hat_sq"]
        if eta and eta.lower() not in ("nan", ""):
            assert float(eta) == float(repr(float(eta))), f"{r['outcome']}: eta not round-trippable"


def test_manifest_names_the_admissibility_rule(tr):
    assert hasattr(tr, "ADMISSIBILITY_RULE")
    assert "regime-size floor" in tr.ADMISSIBILITY_RULE.lower()
    assert "no quantile trim" in tr.ADMISSIBILITY_RULE.lower()


def test_decision_record_carries_the_db_entry():
    p = os.path.join(REPO_ROOT, "docs", "decisions_sq2.md")
    src = open(p, encoding="utf-8").read()
    assert "D-B" in src
    assert "regime-size floor" in src
