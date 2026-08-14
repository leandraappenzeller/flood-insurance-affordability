"""
tests/test_casestudies_cleanup.py
=================================
The Phase-1 cleanup defects that apply to the RETAINED case-study analysis.

PROVENANCE. These twelve tests were carried over from
`tests/test_sq3_phase1_cleanup.py` at the 2026-08-14 restructure. That file
pinned six defect classes found by the SQ3 audit of 2026-08-11; four of them
were about the coastal/inland cut, which has been retired, and went with it. The
two classes below are about the STATE COMPARISON and its robustness companion,
which survive as appendix case studies — so they survive too, with their
assertions unchanged and only the module and path names updated.

Nothing here is weakened. `TestRobustnessInputResolution` still pins the exact
invariant whose breach caused the original bug: the stage that WRITES the rank
summary and the resolver that READS it must agree on one path, and a missing
input must raise and name its producer rather than degrade to None.

RUN
---
  python -m pytest tests/test_casestudies_cleanup.py -v
"""

from __future__ import annotations

import ast
import importlib.util
import io
import os
import sys
import tempfile
import tokenize

import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)


def _load(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(
        alias, os.path.join(_SRC, filename))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


cs = _load("14_casestudies.py", "_cs_cleanup")
rob = _load("14b_casestudies_robustness.py", "_cs_rob_cleanup")

_ROB_PATH = os.path.join(_SRC, "14b_casestudies_robustness.py")
_CS_PATH = os.path.join(_SRC, "14_casestudies.py")


def _code_only(path: str) -> str:
    """Source with comments AND docstrings stripped.

    Both are necessary: these modules explain at length why the silent-
    degradation path was removed, so a naive substring scan matches the
    paragraph recording the removal and reports the very thing it checks is
    gone."""
    src = open(path, encoding="utf-8").read()
    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
            if t.type != tokenize.COMMENT]
    tree = ast.parse(tokenize.untokenize(
        [(t.type, t.string, t.start, t.end, t.line) for t in toks]))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef, ast.Module)) \
                and ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


# =============================================================
# Robustness input resolution — the writer and the reader agree
# =============================================================

class TestRobustnessInputResolution:

    def test_the_resolver_points_at_the_casestudy_result_tree(self):
        with tempfile.TemporaryDirectory() as d:
            p = cs.state_rank_summary_path(d)
        rel = os.path.relpath(p, d).replace(os.sep, "/")
        assert rel == (f"output/tables/casestudies/{cs._PAIR_SLUG_US}/"
                       f"{cs.FIAR_H4_STATE_RANK_FILENAME}"), rel
        assert "data/processed" not in rel
        assert "/sq3/" not in rel, "the case studies must not sit under sq3/"

    def test_the_writer_and_the_reader_agree(self):
        """The state module WRITES into CASESTUDY_CANONICAL_SUBDIR; the resolver
        must resolve there. This is the invariant whose breach caused the bug."""
        with tempfile.TemporaryDirectory() as d:
            assert os.path.dirname(cs.state_rank_summary_path(d)) == \
                os.path.join(d, cs.CASESTUDY_CANONICAL_SUBDIR)

    def test_14b_uses_the_resolver_rather_than_rebuilding_the_path(self):
        code = _code_only(_ROB_PATH)
        assert "state_rank_summary_path" in code
        assert "proc_dir, FIAR_H4_STATE_RANK_FILENAME" not in code, (
            "14b rebuilds the rank-summary path against proc_dir again")

    def test_a_missing_rank_summary_raises_and_names_the_producer(self):
        with tempfile.TemporaryDirectory() as d:
            with pytest.raises(rob.MissingUpstreamArtefact) as exc:
                rob._require_state_rank_summary(d)
        msg = str(exc.value)
        assert "14_casestudies.py" in msg, "the error must name the producer"
        assert "run order" in msg.lower(), "the error must state the execution order"
        assert cs.FIAR_H4_STATE_RANK_FILENAME in msg

    def test_a_present_rank_summary_loads(self):
        with tempfile.TemporaryDirectory() as d:
            path = cs.state_rank_summary_path(d)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            pd.DataFrame({"state_abbr": ["FL"], "median_rank": [54.8],
                          "year": [2024]}).to_csv(path, index=False)
            got = rob._require_state_rank_summary(d)
        assert list(got["state_abbr"]) == ["FL"]

    def test_the_missing_input_is_not_declared_optional(self):
        """Declaring it optional is what let the gap through the provenance
        layer as well as the loader."""
        code = _code_only(_ROB_PATH)
        i = code.find("StageInput(")
        assert i != -1, "14b no longer declares a StageInput"
        window = code[i:i + 400]
        assert "state_rank_summary_path" in window, (
            "the StageInput does not use the canonical resolver")
        assert "optional=False" in window, (
            "the state-rank summary is still declared optional to the "
            "provenance layer")

    def test_the_loader_no_longer_degrades_to_none(self):
        code = _code_only(_ROB_PATH)
        assert "rank_summary = None" not in code, (
            "the silent-degradation path is back")


# =============================================================
# Connecticut: 51 units, not 50
# =============================================================

class TestConnecticutIsNoLongerAssumedAbsent:

    def test_the_state_universe_has_fifty_one_members(self):
        assert len(cs.US_STATES_AND_DC) == 51
        assert "CT" in cs.US_STATES_AND_DC
        assert "DC" in cs.US_STATES_AND_DC

    def test_no_source_asserts_a_fifty_state_universe(self):
        for path in (_CS_PATH, _ROB_PATH):
            code = _code_only(path)
            assert "== 50" not in code, f"{os.path.basename(path)} asserts 50 states"

    def test_the_reference_universe_label_names_dc(self):
        label = cs.REFERENCE_UNIVERSE_LABEL.lower()
        assert "51" in label or "dc" in label or "columbia" in label

    def test_the_docstring_does_not_claim_fifty(self):
        doc = open(_CS_PATH, encoding="utf-8").read()
        head = doc[:doc.index('"""', 3)]
        assert "50 states" not in head, (
            "the module docstring still claims a 50-state universe")

    def test_the_case_studies_are_not_presented_as_a_subquestion(self):
        """ADDED at the 2026-08-14 restructure, in the spirit of the class it
        joins: the file must not claim to be SQ3, which is now the Equity
        analysis."""
        doc = open(_CS_PATH, encoding="utf-8").read()
        head = doc[:doc.index('"""', 3)]
        assert "SUBQUESTION 3" not in head
        assert "case stud" in head.lower()
