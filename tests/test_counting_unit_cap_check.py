"""test_counting_unit_cap_check.py - 03b compares 03's EFFECTIVE contents cap

COVERS    03b_counting_unit_diagnostic._assert_contents_cap_matches_filter_03
PINS      -
FIXTURES  b03 (the stage module)
DATA      synthetic only (a stand-in 03 in tmp_path)
REGISTER  D4.2d

03b's part E measures the contents cap Filter 7 applies, and refuses to run
when 03 uses a different one. Until D4.2d it found 03's cap by parsing 03's
source text for a literal; D4.2 moved the literal into nfip_universes, the line
became an expression, and the night run of 2026-10-08 stopped at 03b with
"could not convert string to float". The check now reads the value 03's module
holds. Pinned:

  * on the repository's own 03 (an expression, not a literal) it passes - the
    old text parse fails exactly here;
  * a 03 whose cap differs, written as an expression, is refused;
  * a 03 without the constant is refused.
"""
from __future__ import annotations

import importlib.util
import os
import sys

import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO, "src")
sys.path[:0] = [_SRC, _REPO]


@pytest.fixture(scope="module")
def b03():
    """03b_counting_unit_diagnostic.py, loaded once for the module."""
    spec = importlib.util.spec_from_file_location(
        "_counting_unit_for_cap_check", os.path.join(_SRC, "03b_counting_unit_diagnostic.py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules["_counting_unit_for_cap_check"] = m
    spec.loader.exec_module(m)
    return m


def _fake_03(tmp_path, body: str) -> str:
    src = tmp_path / "src"
    src.mkdir()
    (src / "03_nfip_filters_applied.py").write_text(body, encoding="utf-8")
    return str(tmp_path)


def test_the_repository_03_passes_although_its_cap_is_an_expression(b03) -> None:
    with open(os.path.join(_SRC, "03_nfip_filters_applied.py"), encoding="utf-8") as fh:
        line = next(ln for ln in fh if ln.startswith("NFIP_MAX_CONTENTS_COVERAGE"))
    # the premise: the old check, float() of the text after "=", cannot read it
    with pytest.raises(ValueError):
        float(line.split("=", 1)[1].split("#")[0].strip().replace("_", ""))
    b03._assert_contents_cap_matches_filter_03(_REPO)


def test_a_different_cap_in_03_is_refused(b03, tmp_path) -> None:
    base = _fake_03(tmp_path, "NFIP_MAX_CONTENTS_COVERAGE: float = float(2 * 75_000)\n")
    with pytest.raises(ValueError, match="150,000 but this file measures 100,000"):
        b03._assert_contents_cap_matches_filter_03(base)


def test_a_03_without_the_constant_is_refused(b03, tmp_path) -> None:
    base = _fake_03(tmp_path, "OTHER = 1\n")
    with pytest.raises(ValueError, match="declares no NFIP_MAX_CONTENTS_COVERAGE"):
        b03._assert_contents_cap_matches_filter_03(base)
