"""
TEST_SQ2_STATUS_REPORT.PY — the reporter reads, and reads what is actually there
================================================================================
PURPOSE
-------
`src/10c_SQ2_status_report.py` exists to describe the state of SQ2 from the
artefacts on disk. It reaches no conclusion and changes no analysis, so there is
nothing here about numbers being right. There are only three things it can get
wrong, and this file holds all three:

  1. it does not run at all against the artefacts that are actually present;
  2. it writes somewhere other than output/reports/;
  3. components(), the one piece of real logic in it, miscounts.

WHY (2) IS CHECKED HERE AND NOT LEFT TO THE SESSION GUARD
---------------------------------------------------------
tests/test_no_writes_to_data_or_output.py fingerprints ALL of output/ and data/
and has no allow-list — output/reports/ is not exempt from it, and a CREATED
file there would fail the session exactly like a modified artefact. That is why
this file drives main() with `write_file=False` and never with the default: the
reporter's ONE write is legitimate when a human runs the script and illegitimate
inside a pytest session, and the flag is the whole difference. The assertion
below is therefore the stronger one — under write_file=False the reporter must
create nothing whatsoever, anywhere under the guarded trees.

WHY components() GETS ITS OWN CASES
-----------------------------------
The Hansen LR accepted set is kept as a per-candidate boolean flag and is
routinely DISCONNECTED — CER's primary set has 14 components, CDI's has 39, so a
pair of outer bounds is not an interval and the component count is the thing
that says so. components() counts rising edges: a run of Trues that starts at
index 0 has no rising edge inside the array, which is the case the naive
implementation drops. [T, F, T, F, T] is the case that separates "3 components"
from "3 accepted candidates" from "1 span".

RUN
---
  python -m pytest tests/test_sq2_status_report.py -v
"""

from __future__ import annotations

import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
REPORTS_DIR_REL = "output/reports"
GUARDED_TREES = ("output", "data")

REPORTER_MODULE = "10c_SQ2_status_report.py"
REPORTER_ALIAS = "_sq2_status_report_under_test"


def _tree(root: str) -> set[str]:
    """Every FILE under *root*, repo-relative and slash-joined. Missing -> empty."""
    out: set[str] = set()
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            path = os.path.join(dirpath, name)
            out.add(os.path.relpath(path, REPO_ROOT).replace(os.sep, "/"))
    return out


def _guarded_tree() -> set[str]:
    files: set[str] = set()
    for tree in GUARDED_TREES:
        files |= _tree(os.path.join(REPO_ROOT, tree))
    return files


@pytest.fixture(scope="module")
def reporter():
    """The reporter module, imported by path (its name starts with a digit).

    Importing it also imports 10_SQ2_threshold through core_io.load_sibling, so
    this fixture would already fail loudly if either stage lost its
    `if __name__ == "__main__":` guard.
    """
    if SRC_DIR not in sys.path:
        sys.path.insert(0, SRC_DIR)
    import core_io
    return core_io.load_sibling(REPORTER_MODULE, REPORTER_ALIAS)


# ---------------------------------------------------------------------------
# (a) it runs end to end on the artefacts that are on disk right now
# ---------------------------------------------------------------------------
def test_main_runs_on_the_current_artefacts(reporter, capsys) -> None:
    """main(write_file=False) completes and returns 0.

    "End to end" is the point: every section is column-tolerant by design, so a
    missing column must produce the word MISSING rather than an exception. If
    this test fails, a section is raising on the real artefacts.
    """
    assert reporter.main(write_file=False) == 0
    text = capsys.readouterr().out
    # The report went to stdout, and it is the report rather than a stub.
    assert "# SQ2 status report" in text
    for heading in ("0. Artefact inventory",
                    "1. Analysis constants",
                    "2. H3 primary",
                    "3. LR profiles",
                    "4. Robustness battery",
                    "5. H2",
                    "6. Documentation vs code",
                    "7. Open items"):
        assert heading in text, f"section missing from the report: {heading}"


# ---------------------------------------------------------------------------
# (b) it writes nothing outside output/reports/ — and nothing at all here
# ---------------------------------------------------------------------------
def test_main_creates_no_file_outside_output_reports(reporter) -> None:
    """
    Two claims in one, because the second is what the session guard needs:

      * no file appears anywhere under output/ or data/ except, at most, under
        output/reports/ — the reporter's only sanctioned destination;
      * with write_file=False no file appears there either, which is why this
        suite can run the reporter without tripping
        test_no_writes_to_data_or_output.py.

    Existing files are checked for disappearance too: a reporter that read an
    artefact with a mode that truncates it would show up as a DELETED entry.
    """
    before = _guarded_tree()
    assert reporter.main(write_file=False) == 0
    after = _guarded_tree()

    created = sorted(after - before)
    deleted = sorted(before - after)

    stray = [p for p in created if not p.startswith(REPORTS_DIR_REL + "/")]
    assert not stray, ("the reporter wrote outside output/reports/:\n"
                       + "\n".join(f"    {p}" for p in stray))
    assert not deleted, ("the reporter removed files it must only read:\n"
                         + "\n".join(f"    {p}" for p in deleted))
    assert not created, ("write_file=False must produce no file at all, but the "
                         "reporter created:\n" + "\n".join(f"    {p}" for p in created))


# ---------------------------------------------------------------------------
# (c) components() counts connected runs, including the run that starts at 0
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("mask, expected", [
    ([], 0),                                # nothing accepted, nothing to count
    ([True, True, True], 1),                # one run, and it starts at index 0
    ([True, False, True, False, True], 3),  # disconnected: 3 runs, not 1 span
])
def test_components_counts_runs(reporter, mask, expected) -> None:
    assert reporter.components(mask) == expected
