"""test_d2_author_steps.py - ledger-on cannot re-license a retired D2 entry

COVERS    scripts/d2_author_steps.py.{ledger_on, ledger_retire}
PINS      -
FIXTURES  steps, ledger (a synthetic tests/test_sq2_regression.py in tmp_path)
DATA      synthetic only
REGISTER  F-122; CL-4.12

scripts/d2_author_steps.py edits the SQ2 ledger by exact text. Its ledger-on
step guarded only against its own line, which ledger-retire replaces, so a
second ledger-on after the retirement would have licensed the retired
_D2_2026_10 entries again (F-122). Pinned on a synthetic ledger file, in a
temporary working directory (the script works on relative paths):
  * on a fresh ledger, ledger-on adds its line and ledger-retire replaces it;
  * after the retirement, ledger-on stops with a non-zero exit and a message,
    and the file is unchanged;
  * ledger-on twice in a row still stops on its own line.
"""
from __future__ import annotations

import importlib.util
import os

import pytest

import helpers

SCRIPT = os.path.join(helpers.REPO_ROOT, "scripts", "d2_author_steps.py")
LEDGER = (
    "_D2_2026_10: tuple = ()\n"
    "\n"
    "\n"
    "def ledger_for(artefact: str) -> list[LedgerEntry]:\n"
    "    return []\n")


@pytest.fixture
def steps():
    """scripts/d2_author_steps.py, freshly loaded."""
    spec = importlib.util.spec_from_file_location("_d2_author_steps", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    """A copy of the ledger file under tmp_path, which becomes the cwd."""
    (tmp_path / "tests").mkdir()
    path = tmp_path / "tests" / "test_sq2_regression.py"
    path.write_text(LEDGER, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return path


def test_on_then_retire_on_a_fresh_ledger(steps, ledger):
    steps.ledger_on()
    assert "LEDGER = LEDGER + _D2_2026_10" in ledger.read_text(encoding="utf-8")
    steps.ledger_retire()
    text = ledger.read_text(encoding="utf-8")
    assert "LEDGER = LEDGER + _D2_2026_10" not in text
    assert "RETIRED = RETIRED + _retire(\n    _D2_2026_10," in text


def test_ledger_on_refuses_after_the_retirement(steps, ledger):
    steps.ledger_on()
    steps.ledger_retire()
    before = ledger.read_bytes()
    with pytest.raises(SystemExit) as exc:
        steps.ledger_on()
    assert "already retired" in str(exc.value.code)        # a message: exit status 1
    assert ledger.read_bytes() == before


def test_ledger_on_twice_still_refuses(steps, ledger):
    steps.ledger_on()
    with pytest.raises(SystemExit, match="already on"):
        steps.ledger_on()


def test_the_unused_import_is_gone():
    with open(SCRIPT, encoding="utf-8") as fh:
        assert "import subprocess" not in fh.read()
