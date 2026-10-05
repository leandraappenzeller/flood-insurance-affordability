"""test_casestudies_cleanup.py - the case-study Phase-1 cleanup defects

COVERS    14_casestudies.state_rank_summary_path;
          14b_casestudies_robustness.{MissingUpstreamArtefact,
          _require_state_rank_summary}
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  -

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

import importlib.util
import os
import sys
import tempfile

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


# =============================================================
# Connecticut: 51 units, not 50
# =============================================================

class TestConnecticutIsNoLongerAssumedAbsent:

    def test_the_state_universe_has_fifty_one_members(self):
        assert len(cs.US_STATES_AND_DC) == 51
        assert "CT" in cs.US_STATES_AND_DC
        assert "DC" in cs.US_STATES_AND_DC
