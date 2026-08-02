"""
TEST_IN_FORCE_SINGLE_DEFINITION.PY — one in-force definition, one copy of it
============================================================================
PURPOSE
-------
"In force in year Y" has exactly one definition in this project:
`07_acs_nfip_match.in_force_predicate`, controlled by `config.IN_FORCE_MODE`,
`config.IN_FORCE_SNAPSHOT_MONTH_DAY` and `config.EXCLUDE_CANCELLED_AT_SNAPSHOT`.

Four downstream scripts aggregate raw NFIP records themselves. Until 2026-07-28
each of them re-typed the SUPERSEDED annual window

    policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01'

while reading tract files that 07 had built under the snapshot definition, so
their analyses mixed two counting units. The window is an overlap condition: with
annual terms a continuously insured household contributes two records to one
analysis year, and the measured window/snapshot ratio is 2.05-2.08. Nothing about
that failure was visible in the output.

WHAT IS TESTED
--------------
  1. each of the four scripts reaches the shared predicate, and reaches it as
     often as it has SQL sites;
  2. each of them checks the predicate it received against config, so a future
     divergence raises instead of silently counting a different unit;
  3. no file under src/ restates the window condition, except the small,
     enumerated set that is ALLOWED to — the definition itself and the stages
     whose job is the raw file or the comparison between the two definitions.

This is deliberately a TEXT-level test. The failure it has to catch is someone
re-typing the condition into a new query, and that is a property of the source,
not of a run: a behavioural test would only see it once the offending script had
been executed and its results published.

RUN
---
  python -m pytest tests/test_in_force_single_definition.py -v
"""

from __future__ import annotations

import os
import re

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")

# The window's open bound. The snapshot predicate uses `> DATE 'Y-12-31'`, never
# `>=` against a year-open date, so this pattern separates the two definitions
# without matching the one that is current. It also catches the condition when it
# is only DESCRIBED, in a docstring or a comment, which is how three of the four
# scripts advertised the wrong counting unit while their SQL agreed with it.
WINDOW_BOUND = re.compile(r"policyTerminationDate\s*>=")

# The four scripts routed through the shared predicate, and how many SQL sites
# each of them has. The count is asserted so that a script which grows a new
# aggregate cannot satisfy this file by having one routed query and one re-typed
# one.
ROUTED_SCRIPTS: dict[str, int] = {
    "09c_FIAR_response_link.py": 1,
    "10_SQ2_indicators.py": 2,
    "10_SQ2_threshold.py": 1,
    "13_figures.py": 2,
}

# Files that may state the window condition, with the reason each one may. This
# is an allowlist of PURPOSES, not of files: a new script does not join it by
# being new, and an entry that stops being needed is removed by the last test
# below rather than left behind as a standing exemption.
MAY_STATE_THE_WINDOW: dict[str, str] = {
    "07_acs_nfip_match.py": (
        "the definition itself. in_force_predicate's window branch is the only "
        "place the condition may be written, and it exists so that "
        "pre-correction results can still be reproduced exactly."),
    "00_nfip_data_load.py": (
        "a LOAD-time year filter over the raw OpenFEMA extract: it decides which "
        "records are downloaded into the project at all, before any analysis "
        "sample or counting unit exists. Narrowing it to the snapshot would "
        "discard the records the snapshot rule itself needs to see."),
    "01_nfip_explore.py": (
        "exploration of that same raw extract, mirroring 00's pre-filter so the "
        "counts it prints describe the file that was loaded."),
    "02_nfip_quality_check.py": (
        "quality checks on the raw extract, mirroring 00's pre-filter for the "
        "same reason."),
    "03b_counting_unit_diagnostic.py": (
        "the diagnostic that MEASURES window against snapshot. It has to state "
        "both conditions; that is its entire subject."),
}


def _read(rel_path: str) -> str:
    with open(os.path.join(SRC_DIR, rel_path), encoding="utf-8") as fh:
        return fh.read()


def _src_files() -> list[str]:
    return sorted(f for f in os.listdir(SRC_DIR) if f.endswith(".py"))


def _hits(text: str) -> list[tuple[int, str]]:
    return [(i, line.strip())
            for i, line in enumerate(text.splitlines(), start=1)
            if WINDOW_BOUND.search(line)]


@pytest.mark.parametrize("script,n_sites", sorted(ROUTED_SCRIPTS.items()))
def test_routed_script_asks_07_for_the_predicate(script: str, n_sites: int) -> None:
    """The script calls 07's predicate, once, through one wrapper — and uses that
    wrapper at every SQL site it has."""
    text = _read(script)

    assert "07_acs_nfip_match.py" in text, (
        f"{script} does not load 07_acs_nfip_match, so it cannot be using the "
        f"project's in-force definition.")
    n_direct = len(re.findall(r"_MATCH\.in_force_predicate\(", text))
    assert n_direct == 1, (
        f"{script} calls 07's in_force_predicate {n_direct} times. It should call "
        f"it exactly once, inside _in_force_sql(), so the config check below "
        f"cannot be bypassed by a second, unchecked call.")

    # Occurrences of the wrapper, less its own `def` line and less the mentions
    # in prose, which name it with empty parentheses — `_in_force_sql()`.
    calls = (text.count("_in_force_sql(")
             - text.count("_in_force_sql()")
             - text.count("def _in_force_sql("))
    assert calls == n_sites, (
        f"{script} uses _in_force_sql() at {calls} site(s); {n_sites} expected. "
        f"Either a SQL site was added without routing it through the shared "
        f"predicate, or one was removed and this expectation is stale.")


@pytest.mark.parametrize("script", sorted(ROUTED_SCRIPTS))
def test_routed_script_checks_the_predicate_against_config(script: str) -> None:
    """The predicate is asserted against config.IN_FORCE_MODE before it is used,
    and the assertion RAISES. A check that only warns is not a check: the run
    that ignores it still writes its artefacts."""
    text = _read(script)
    body = text.split("def _in_force_sql(", 1)
    assert len(body) == 2, f"{script} has no _in_force_sql() wrapper."
    wrapper = body[1][:3000]

    assert "IN_FORCE_MODE" in wrapper, (
        f"{script}'s _in_force_sql() does not mention config.IN_FORCE_MODE, so it "
        f"cannot be checking the predicate against the declared mode.")
    assert "raise RuntimeError" in wrapper, (
        f"{script}'s _in_force_sql() does not raise on a mismatch. A divergence "
        f"between 07 and config must stop the run, not annotate it.")


def test_no_unlicensed_script_restates_the_window_condition() -> None:
    """The core assertion. Every occurrence of the window's open bound under
    src/ belongs to a file that is allowed to carry it."""
    offenders: list[str] = []
    for name in _src_files():
        if name in MAY_STATE_THE_WINDOW:
            continue
        for line_no, line in _hits(_read(name)):
            offenders.append(f"src/{name}:{line_no}: {line}")

    assert not offenders, (
        "The superseded annual-window condition is stated in "
        f"{len(offenders)} place(s) that may not state it:\n"
        + "\n".join(f"    {o}" for o in offenders)
        + "\n\n  'In force in year Y' is defined once, by "
          "07_acs_nfip_match.in_force_predicate. Ask it for the condition instead "
          "of writing the condition, and describe the snapshot rather than the "
          "window in the docstring beside it.")


@pytest.mark.parametrize("name", sorted(MAY_STATE_THE_WINDOW))
def test_the_allowlist_stays_minimal(name: str) -> None:
    """An entry that no longer needs its exemption is removed, not kept.

    A standing exemption for a file that has stopped restating the condition is
    a licence waiting for the next query to use.
    """
    assert os.path.exists(os.path.join(SRC_DIR, name)), (
        f"{name} is on the window allowlist but does not exist. Remove the entry.")
    assert _hits(_read(name)), (
        f"{name} no longer states the window condition, so its allowlist entry — "
        f"{MAY_STATE_THE_WINDOW[name]} — is now a standing exemption for a file "
        f"that does not need one. Remove it.")
