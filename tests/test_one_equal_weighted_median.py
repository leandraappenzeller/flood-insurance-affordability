"""Check that SQ1 has one equal-weighted median, in sq1_core.

09, 09b, 09d and 09e each carried a copy until 2026-11-04, and 12 read
09's private one. The test reads the sources, so it needs no data.
"""

from __future__ import annotations

import os
import re

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGES = ("09_SQ1_national.py", "09b_SQ1_robustness.py", "09d_benchmark_appendix.py",
          "09e_income_basis_comparison.py", "12_stability.py")


@pytest.mark.parametrize("stage", STAGES)
def test_no_stage_defines_its_own_median(stage: str) -> None:
    with open(os.path.join(REPO_ROOT, "src", "analysis", stage), encoding="utf-8") as fh:
        source = fh.read()
    assert not re.search(r"def _?equal_weighted_median\(", source)
    assert "E09._equal_weighted_median" not in source


def test_sq1_core_defines_it() -> None:
    with open(os.path.join(REPO_ROOT, "src", "lib", "sq1_core.py"), encoding="utf-8") as fh:
        assert "def equal_weighted_median(" in fh.read()
