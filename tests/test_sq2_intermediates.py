"""
TEST_SQ2_INTERMEDIATES.PY — no consumer inherits a cell it did not name
================================================================================
PURPOSE
-------
Until 2026-08-21 `10_SQ2_threshold._write_cell_intermediates` wrote its four
frames for ONE cell of the twelve — FIAR/bivariate — and stemmed them on the
outcome alone. That single owner was chosen for the regime-fit FIGURES, which
draw a bare line and so need a bivariate fit. Nothing else agreed to it, and
nothing else was asked: the DII diagnostic, the eta diagnostics, the trim
diagnostic and the status report all opened `..._DII.parquet` and silently got a
specification the thesis does not headline. The Moran's I in the limitation
paragraph came from that fit. Commit 2b was this bug surfacing as unexplained
drift in a file nobody had edited.

Every cell writes now, and the stem carries the cell's identity, so a consumer
that wants a cell has to name it. That is only true while it stays true, which is
what this file is for.

WHAT IS PINNED
--------------
1. COVERAGE — one intermediates set per estimated summary row, at the stem the
   row declares. Not "at least one": exactly the twelve.
2. THE DII DIAGNOSTIC READS THE PRIMARY — its residual table reproduces a direct
   recomputation from the PRIMARY cell's parquet at abs diff 0 on all twenty
   binned means. Recomputed here from the parquet rather than compared to a
   frozen number, so the test says WHICH FIT the artefact came from.
3. THE FIGURES READ THE BIVARIATE CELL — deliberately, and by name.
4. NO IMPLICIT READER ANYWHERE — an AST/text sweep of src/, scripts/ and tests/
   for an intermediates path that is not stemmed on a full cell identity. This is
   the test that would have caught the original bug, so it is the one that must
   not be allowed to pass vacuously.

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_intermediates.py -v
"""

from __future__ import annotations

import ast
import io
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

import core_io  # noqa: E402

SUMMARY_PATH = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary",
                            "threshold_h3_summary.csv")
DII_RESID_PATH = os.path.join(REPO_ROOT, "output", "tables", "sq2", "diagnostics",
                              "dii", "sq2_dii_residual_structure.csv")

# The four families, and the cell the FIGURES draw.
FAMILIES = ("threshold_h3_panel", "threshold_h3_lr_profile",
            "threshold_h3_residual_diagnostics", "threshold_h3_regime_vif")
FIGURE_CELL = ("FIAR", "bivariate")


@pytest.fixture(scope="module")
def tr():
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_intermediates_test")


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    if not os.path.exists(SUMMARY_PATH):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    return pd.read_csv(SUMMARY_PATH, float_precision="round_trip")


@pytest.fixture(scope="module")
def proc_dir(tr) -> str:
    return tr.resolve_out_dirs("final", REPO_ROOT)["proc_dir"]


# =============================================================
# 1. COVERAGE
# =============================================================

class TestEveryCellWrites:

    def test_the_summary_declares_a_stem_per_row(self, summary):
        assert "intermediates_stem" in summary.columns, (
            "threshold_h3_summary.csv has no intermediates_stem column; a "
            "consumer has nothing to select a cell by")
        assert "wrote_intermediates" not in summary.columns, (
            "wrote_intermediates is back. It named a single owner cell, which is "
            "the arrangement this file exists to prevent")
        assert summary["intermediates_stem"].notna().all()
        assert (summary["intermediates_stem"].astype(str).str.len() > 0).all()

    def test_stems_are_unique(self, summary):
        st = summary["intermediates_stem"]
        assert st.is_unique, (
            f"{len(st) - st.nunique()} stem(s) are shared by two rows; a stem "
            f"must identify exactly one cell or one file overwrites another")

    def test_the_stem_is_what_the_producer_builds(self, tr, summary):
        """Not re-spelled here — asked of the function the writer used."""
        for _, r in summary.iterrows():
            want = tr.intermediates_stem(r["outcome"], r["threshold_variable"],
                                         r["specification"])
            assert r["intermediates_stem"] == want, (
                f"row {r['outcome']}/{r['threshold_variable']}/"
                f"{r['specification']} declares {r['intermediates_stem']!r}, "
                f"intermediates_stem() builds {want!r}")

    @pytest.mark.parametrize("family", FAMILIES)
    def test_one_set_exists_per_estimated_row(self, tr, summary, proc_dir, family):
        ext = ".csv" if family.endswith("regime_vif") else ".parquet"
        missing = []
        for _, r in summary.iterrows():
            if not bool(r.get("estimation_ok", True)):
                continue
            p = os.path.join(proc_dir, f"{family}_{r['intermediates_stem']}{ext}")
            if not os.path.exists(p):
                missing.append(os.path.basename(p))
        if missing:
            pytest.skip(f"{family}: {len(missing)} file(s) absent "
                        f"(re-run 10 --mode final): {missing[:3]}")
        assert not missing

    def test_no_outcome_only_stem_survives_on_disk(self, proc_dir, summary):
        """The old three-file layout must be gone, not sitting beside the new
        twelve where a stale reader could still open it."""
        if not os.path.isdir(proc_dir):
            pytest.skip("processed dir absent")
        stale = []
        for f in os.listdir(proc_dir):
            for fam in FAMILIES:
                m = re.fullmatch(rf"{fam}_(CER|CDI|DII)\.(parquet|csv)", f)
                if m:
                    stale.append(f)
        assert not stale, (
            f"outcome-only intermediates still on disk: {sorted(stale)}. A reader "
            f"that was never updated would open these and get the old owner cell "
            f"silently. Delete them.")


# =============================================================
# 2. THE DII DIAGNOSTIC READS THE THESIS PRIMARY
# =============================================================

@pytest.fixture(scope="module")
def primary_row(summary) -> pd.Series:
    """The DII thesis-primary row, from the summary's own flag."""
    m = summary[(summary["outcome"] == "DII")
                & summary["is_thesis_primary_cell"].astype(bool)]
    assert len(m) == 1, f"DII marks {len(m)} primary cells, expected 1"
    return m.iloc[0]


@pytest.fixture(scope="module")
def fig_src() -> str:
    return io.open(os.path.join(SRC_DIR, "13_figures.py"), encoding="utf-8").read()


class TestDiiDiagnosticReadsThePrimary:

    def test_the_primary_is_the_controlled_cell(self, primary_row):
        """Anti-vacuity: if the DII primary were bivariate, every assertion below
        would pass against the OLD artefact and prove nothing."""
        assert primary_row["specification"] == "censoring_controls"
        assert primary_row["threshold_variable"] == "FIAR"

    def test_binned_means_reproduce_the_primary_cell_parquet(
            self, primary_row, proc_dir):
        """abs diff 0 on all twenty vigintile means, recomputed from the parquet.

        This is the assertion that distinguishes the two cells: run against the
        bivariate parquet it fails, because the residuals are a different fit's.
        """
        if not os.path.exists(DII_RESID_PATH):
            pytest.skip("sq2_dii_residual_structure.csv absent; run the DII diagnostic")
        stem = str(primary_row["intermediates_stem"])
        rp = os.path.join(proc_dir,
                          f"threshold_h3_residual_diagnostics_{stem}.parquet")
        if not os.path.exists(rp):
            pytest.skip(f"{os.path.basename(rp)} absent; re-run 10 --mode final")

        got = pd.read_csv(DII_RESID_PATH, float_precision="round_trip")
        res = pd.read_parquet(rp)
        n_bins = len(got)
        binid = pd.qcut(res["fiar"], n_bins, labels=False,
                        duplicates="drop").to_numpy()
        rv = res["resid"].to_numpy(dtype=float)
        want = np.array([rv[binid == b].mean()
                         for b in sorted(pd.Series(binid).dropna().unique())])
        have = got.sort_values("bin")["resid_mean"].to_numpy(dtype=float)
        assert len(want) == len(have) == n_bins
        d = np.abs(want - have).max()
        assert d == 0.0, (
            f"the DII residual table does not come from {os.path.basename(rp)}: "
            f"max abs diff {d:.3e} on the binned means. It is describing another "
            f"cell's fit.")

    def test_the_diagnostic_names_the_primary_rather_than_a_specification(self):
        """It must follow is_thesis_primary_cell, so that if D-E's primary moves
        the diagnostic moves with it instead of describing the old one."""
        src = io.open(os.path.join(SCRIPTS_DIR, "sq2_dii_diagnostic.py"),
                      encoding="utf-8").read()
        assert "summary_primary_cell(" in src
        assert "is_thesis_primary_cell" in src
        assert 'threshold_h3_residual_diagnostics_DII.parquet' not in src, (
            "the DII diagnostic still names an outcome-only path")

    def test_it_raises_rather_than_falling_back(self):
        src = io.open(os.path.join(SCRIPTS_DIR, "sq2_dii_diagnostic.py"),
                      encoding="utf-8").read()
        i = src.index("D9 READS THE DII THESIS PRIMARY")
        window = src[i:i + 1600]
        assert "raise RuntimeError" in window, (
            "D9 has no raise: an absent primary parquet must stop the section, "
            "not send it quietly to another cell")
        assert "SKIPPED" not in window


# =============================================================
# 3. THE FIGURES READ THE BIVARIATE CELL, BY NAME
# =============================================================

class TestFiguresSelectExplicitly:

    def test_the_selector_resolves_to_the_bivariate_stem(self, tr, fig_src):
        assert '_SQ2T_FIG_CANDIDATE = "FIAR"' in fig_src
        assert '_SQ2T_FIG_SPEC = "bivariate"' in fig_src
        for outcome in ("CER", "CDI", "DII"):
            want = tr.intermediates_stem(outcome, *FIGURE_CELL)
            assert want == f"{outcome}_FIAR_bivariate"

    def test_the_figure_no_longer_selects_on_the_retired_boolean(self, fig_src):
        code = "\n".join(l for l in fig_src.split("\n")
                         if not l.lstrip().startswith("#"))
        assert 'summary["wrote_intermediates"]' not in code
        assert 'sel["wrote_intermediates"]' not in code

    def test_the_dated_reason_is_recorded(self, fig_src):
        """The choice is a placeholder until the controlled regime-fit at control
        means exists; the file must say so where the next reader will look."""
        assert "control means" in fig_src
        assert "threshold_h3_control_means.csv" in fig_src

    def test_declared_figure_sources_name_the_cell(self, fig_src, tr):
        """Every declared per-cell intermediate names one of the TWELVE cells.

        WIDENED 2026-08-23 (Part E). The guard was written when the only figure
        cell was FIAR/bivariate, so it asserted `endswith("_FIAR_bivariate")`.
        That conflated two different claims: "names a cell" and "names THAT
        cell". Part E draws all twelve, so the second claim is false while the
        first must still hold. The vocabulary is DERIVED from the producer --
        outcomes x threshold candidates x specifications, through the producer's
        own intermediates_stem() -- so a thirteenth cell cannot appear here
        without appearing there first, and no list needs maintaining.
        """
        valid = {tr.intermediates_stem(outcome, cand, spec)
                 for outcome in tr.H3_OUTCOMES
                 for cand in tr.THRESHOLD_CANDIDATES
                 for spec in (tr.SPEC_BIVARIATE, tr.SPEC_CENSORING)}
        assert len(valid) == 12, f"expected twelve cells, got {len(valid)}"

        for fam in ("threshold_h3_panel", "threshold_h3_lr_profile"):
            for m in re.finditer(rf'"data/processed/{fam}_([^"]*)\.parquet"', fig_src):
                declared = m.group(1)
                # A declaration may carry the {outcome} hole the stage expands;
                # it names a cell iff EVERY expansion does.
                stems = ([declared.replace("{outcome}", o) for o in tr.H3_OUTCOMES]
                         if "{outcome}" in declared else [declared])
                unknown = [st for st in stems if st not in valid]
                assert not unknown, (
                    f"FIGURE_SOURCES declares {m.group(0)}, which names no cell: "
                    f"{unknown} is not among the twelve "
                    f"{sorted(valid)[:3]}...")


# =============================================================
# 4. NO IMPLICIT READER ANYWHERE
# =============================================================

def _python_files() -> list[str]:
    out = []
    for d in (SRC_DIR, SCRIPTS_DIR, TESTS_DIR):
        for f in sorted(os.listdir(d)):
            if f.endswith(".py"):
                out.append(os.path.join(d, f))
    return out


# A path is EXPLICIT when its stem ends in a cell identity: a candidate and a
# specification, spelled out or interpolated from something that names one.
_EXPLICIT = re.compile(
    r"(_FIAR_bivariate|_FIAR_censoring_controls"
    r"|_poverty_bivariate|_poverty_censoring_controls"
    r"|\{stem\}|\{st\}|\{_stem\}|_STEM"
    r"|intermediates_stem|_sq2t_stem|TRIM_SPEC|ETA_SPEC)")

# THE SWEEP LOOKS AT STRING LITERALS, NOT AT LINES.
# A line-based grep cannot tell a path from prose about a path, and this file's
# subject matter guarantees prose about paths: every docstring explaining the
# 2026-08-21 change names the old outcome-only form in order to say it is gone.
# Reading the AST removes docstrings structurally rather than by guessing, and
# f-strings are unparsed back to source so an interpolated stem stays visible as
# `{_sq2t_stem(o)}` instead of decomposing into a bare "threshold_h3_panel_".
_GLOB = "*"

# This file is EXCLUDED from its own sweep, and only this file: it is the written
# form of the rule, so it has to quote the forbidden spellings in order to forbid
# them. test_the_sweep_is_not_vacuous and the two tmp_path probes below are what
# stop that exemption from widening into a sweep that examines nothing.
_SWEEP_EXEMPT = {os.path.abspath(__file__)}


def _path_literals(path: str) -> list[tuple[int, str]]:
    """Every non-docstring string literal in *path*, as (lineno, source text)."""
    tree = ast.parse(io.open(path, encoding="utf-8").read())
    docstrings: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)):
            body = getattr(node, "body", None)
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                docstrings.add(id(body[0].value))
    # An f-string is reported ONCE, as its source form. Its literal fragments are
    # Constant nodes too, and ast.walk reaches them, so they are excluded here --
    # otherwise f"..._{stem}.parquet" decomposes into a bare "..._" that names no
    # cell and the sweep condemns the very form it is meant to require.
    inside_fstring: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            for child in ast.walk(node):
                if child is not node:
                    inside_fstring.add(id(child))
    out: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr) and id(node) not in inside_fstring:
            out.append((node.lineno, ast.unparse(node)))
        elif (isinstance(node, ast.Constant) and isinstance(node.value, str)
              and id(node) not in docstrings and id(node) not in inside_fstring):
            out.append((node.lineno, node.value))
    return out


def _offending_literals(path: str) -> list[tuple[int, str]]:
    """Literals in *path* that name an intermediates file but no cell."""
    bad = []
    for lineno, text in _path_literals(path):
        if _GLOB in text:
            continue              # a glob in a message names no single file
        for fam in FAMILIES:
            if f"{fam}_" not in text:
                continue
            if _EXPLICIT.search(text):
                continue
            bad.append((lineno, text))
    return bad


class TestNoImplicitReaders:

    def test_no_intermediates_path_without_a_cell(self):
        offenders: list[str] = []
        for path in _python_files():
            if os.path.abspath(path) in _SWEEP_EXEMPT:
                continue
            rel = os.path.relpath(path, REPO_ROOT).replace(os.sep, "/")
            for lineno, text in _offending_literals(path):
                offenders.append(f"{rel}:{lineno}: {text.strip()[:96]}")
        assert not offenders, (
            "intermediates path that names no cell — this is exactly how the DII "
            "residual structure came to describe the bivariate fit:"
            + "".join("\n    " + o for o in sorted(set(offenders))))

    def test_the_sweep_is_not_vacuous(self):
        """It must actually reach literals in the files it is allowed to judge.
        A broken regex or a widened exemption would otherwise leave the test
        above passing forever."""
        judged, hits = 0, 0
        for path in _python_files():
            if os.path.abspath(path) in _SWEEP_EXEMPT:
                continue
            judged += 1
            for _, text in _path_literals(path):
                if any(f"{fam}_" in text for fam in FAMILIES):
                    hits += 1
        assert judged >= 20, f"only {judged} file(s) swept"
        assert hits >= 10, (
            f"the sweep found only {hits} intermediates literal(s); it is not "
            f"examining the files it claims to")

    def test_a_reintroduced_implicit_path_would_be_caught(self, tmp_path):
        """Anti-vacuity with teeth: the OLD spelling must still be flagged."""
        bad = tmp_path / "offender.py"
        bad.write_text('p = "data/processed/threshold_h3_panel_DII.parquet"',
                       encoding="utf-8")
        assert _offending_literals(str(bad)), (
            "the sweep would NOT catch a reintroduced outcome-only path")

    def test_an_explicit_path_is_accepted(self, tmp_path):
        ok = tmp_path / "fine.py"
        ok.write_text(
            'p = "data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet"',
            encoding="utf-8")
        assert not _offending_literals(str(ok)), (
            "the sweep rejects a correctly-named path")

    def test_an_interpolated_stem_is_accepted(self, tmp_path):
        """The production form: the stem comes from a variable, not a literal."""
        ok = tmp_path / "interp.py"
        ok.write_text(
            'p = f"data/processed/threshold_h3_panel_{stem}.parquet"',
            encoding="utf-8")
        assert not _offending_literals(str(ok))

    def test_the_producer_has_no_owner_flag_left(self):
        src = io.open(os.path.join(SRC_DIR, "10_SQ2_threshold.py"),
                      encoding="utf-8").read()
        code = "\n".join(l for l in src.split("\n")
                         if not l.lstrip().startswith("#"))
        assert "writes_figure_inputs" not in code, (
            "10 still computes an owner cell")
        assert "wrote_intermediates" not in code
