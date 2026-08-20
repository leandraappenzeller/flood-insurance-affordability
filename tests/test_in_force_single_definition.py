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
  1. each module that OWNS a wrapper reaches the shared predicate, and reaches
     it as often as it has SQL sites;
  2. each of them checks the predicate it received against config, so a future
     divergence raises instead of silently counting a different unit;
  3. a module that CONSUMES someone else's wrapper defines none of its own and
     names the module it borrows from at every site;
  4. no other file under src/ defines a wrapper at all, and no other file calls
     07's predicate directly;
  5. no file under src/ restates the window condition, except the small,
     enumerated set that is ALLOWED to — the definition itself and the stages
     whose job is the raw file or the comparison between the two definitions.

This is deliberately a TEXT-level test. The failure it has to catch is someone
re-typing the condition into a new query, and that is a property of the source,
not of a run: a behavioural test would only see it once the offending script had
been executed and its results published.

WHAT CHANGED ON 2026-08-02, AND WHY THE GUARANTEE DID NOT WEAKEN
-----------------------------------------------------------------
`_in_force_sql` moved OUT of `10_SQ2_threshold.py` and into `sq2_core.py`, the
SQ2 family core, together with its only caller (`aggregate_outcome_year`) — it
is public there, as `in_force_sql`, because `11_SQ3_equity.py` was already
calling it and had been reaching a PRIVATE symbol of another stage to do so.

A move changes WHERE the site is, so the site accounting had to follow it. Three
things kept the claim at least as strong as it was:

  * the accounting is now split into wrapper OWNERS and wrapper CONSUMERS, so
    11_SQ3_equity is checked explicitly (it was checked by nothing before) and
    10_SQ2_threshold — which after the move has no wrapper, no site and no
    direct call — leaves the owner list because it genuinely owns nothing, not
    because an expectation was relaxed;
  * test_no_other_file_defines_an_in_force_wrapper is NEW. It sweeps every file
    under src/ and fails on a wrapper definition anywhere outside the four
    owners — INCLUDING at the old location. Nothing enforced that before: a
    fifth script could have grown its own wrapper and this file would not have
    noticed, because it only ever looked at the scripts it already knew about;
  * test_only_the_owners_call_07_directly is NEW for the same reason, with one
    documented non-owner (09_SQ1_national.py, below).

The move to a shared core makes the "single site" claim cleaner rather than
looser: the SQ2/SQ3 branch of the pipeline now has ONE wrapper serving two
question families, where it had one wrapper plus one stage reaching into
another stage's internals.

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

# The wrapper, in both spellings it legitimately has: `_in_force_sql` inside a
# stage that owns a private one, `in_force_sql` in sq2_core where it is shared
# API. The lookbehind stops `_in_force_sql(` being counted twice by the second
# spelling, and stops a longer identifier ending in the name from matching.
WRAPPER_CALL = re.compile(r"(?<![A-Za-z0-9_])_?in_force_sql\(")
# Prose mentions name the wrapper with EMPTY parentheses — `_in_force_sql()`.
WRAPPER_PROSE = re.compile(r"(?<![A-Za-z0-9_])_?in_force_sql\(\)")
WRAPPER_DEF = re.compile(r"^\s*def\s+_?in_force_sql\(", re.M)
# A call that goes through the module it belongs to: `sq2_core.in_force_sql(`.
WRAPPER_QUALIFIED_CALL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\._?in_force_sql\(")
DIRECT_07_CALL = re.compile(r"_MATCH\.in_force_predicate\(")

# Modules that OWN a routed wrapper: they call 07's predicate exactly once,
# inside a wrapper that checks it against config, and use that wrapper at every
# SQL site they have. The site count is asserted so that a module which grows a
# new aggregate cannot satisfy this file by having one routed query and one
# re-typed one.
WRAPPER_OWNERS: dict[str, int] = {
    "09c_FIAR_response_link.py": 1,
    "13_figures.py": 2,
    # The national long-run stock series (added 2026-08-19). Four sites: the
    # single-pass local aggregation, the counting-unit diagnostic, the SFH
    # counting-unit safety check, and the OData translation for the OpenFEMA
    # API — which does not restate the rule but ASSERTS the canonical SQL
    # predicate's clauses against the filter it builds, so a drift between 07
    # and the API query fails instead of quietly counting something else.
    "15_nfip_long_run_policy_count.py": 4,
    "sq2_core.py": 1,
}

# Modules that CONSUME a wrapper owned elsewhere. They may call it — that is the
# point of a shared core — but they may not define one and may not call 07
# directly, because a second call is a call the owner's config check has not seen.
WRAPPER_CONSUMERS: dict[str, int] = {
    "10_SQ2_indicators.py": 2,  # sq2_core.in_force_sql; was an OWNER until 2026-08-06
    # sq2_core.in_force_sql, twice: H9's policy universe, and (since the
    # 2026-08-14 equity freeze) the SQ3 contract-term pass that builds the
    # strict valid-code combined deductible from the policy file. Both borrow
    # the same wrapper; neither defines one.
    # The Equity reconstruction moved the two in-force SQL sites out of the
    # stage: the contract-term pass is in sq3_levels_core.py and the
    # mandatory-purchase exposure is in the appendix stage. The stage itself
    # now issues no in-force SQL at all, which is why its expectation is 0 —
    # the RULE is unchanged, and every site still goes through the wrapper.
    "11_SQ3_equity.py": 0,
    "sq3_levels_core.py": 1,
    "11e_SQ3_appendix_mandatory_purchase.py": 2,
}

# The one file that calls 07's predicate directly WITHOUT owning an
# `_in_force_sql` wrapper, and why it may. Enumerated rather than exempted by
# omission: without this list the sweep below could not run at all, and a new
# script calling 07 directly would go unnoticed exactly as it did before.
DIRECT_CALLERS_WITHOUT_A_WRAPPER: dict[str, str] = {
    "09_SQ1_national.py": (
        "it has a DIFFERENT checked helper, in_force_predicate_at(), because "
        "SQ1's snapshot-date sensitivity has to ask 07 for the predicate at a "
        "date other than the configured one — a question the config-equality "
        "wrapper cannot express. Its calls are checked there instead."),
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


def _call_sites(text: str) -> int:
    """Real uses of the wrapper: every occurrence, less the prose mentions
    (empty parentheses) and less its own `def` line."""
    return (len(WRAPPER_CALL.findall(text))
            - len(WRAPPER_PROSE.findall(text))
            - len(WRAPPER_DEF.findall(text)))


@pytest.mark.parametrize("script,n_sites", sorted(WRAPPER_OWNERS.items()))
def test_wrapper_owner_asks_07_for_the_predicate(script: str, n_sites: int) -> None:
    """The module calls 07's predicate, once, through one wrapper — and uses that
    wrapper at every SQL site it has."""
    text = _read(script)

    assert "07_acs_nfip_match.py" in text, (
        f"{script} does not load 07_acs_nfip_match, so it cannot be using the "
        f"project's in-force definition.")
    n_direct = len(DIRECT_07_CALL.findall(text))
    assert n_direct == 1, (
        f"{script} calls 07's in_force_predicate {n_direct} times. It should call "
        f"it exactly once, inside its in-force wrapper, so the config check below "
        f"cannot be bypassed by a second, unchecked call.")

    n_defs = len(WRAPPER_DEF.findall(text))
    assert n_defs == 1, (
        f"{script} defines the in-force wrapper {n_defs} times; exactly one is "
        f"expected. Two definitions in one file is the failure this whole file "
        f"exists to prevent, at the smallest possible scale.")

    calls = _call_sites(text)
    assert calls == n_sites, (
        f"{script} uses its in-force wrapper at {calls} site(s); {n_sites} "
        f"expected. Either a SQL site was added without routing it through the "
        f"shared predicate, or one was removed and this expectation is stale.")


@pytest.mark.parametrize("script", sorted(WRAPPER_OWNERS))
def test_wrapper_owner_checks_the_predicate_against_config(script: str) -> None:
    """The predicate is asserted against config.IN_FORCE_MODE before it is used,
    and the assertion RAISES. A check that only warns is not a check: the run
    that ignores it still writes its artefacts."""
    text = _read(script)
    match = WRAPPER_DEF.search(text)
    assert match is not None, f"{script} has no in-force wrapper."
    wrapper = text[match.end():match.end() + 3000]

    assert "IN_FORCE_MODE" in wrapper, (
        f"{script}'s in-force wrapper does not mention config.IN_FORCE_MODE, so "
        f"it cannot be checking the predicate against the declared mode.")
    assert "raise RuntimeError" in wrapper, (
        f"{script}'s in-force wrapper does not raise on a mismatch. A divergence "
        f"between 07 and config must stop the run, not annotate it.")


@pytest.mark.parametrize("script,n_sites", sorted(WRAPPER_CONSUMERS.items()))
def test_consumer_borrows_a_wrapper_it_does_not_own(script: str, n_sites: int) -> None:
    """A consumer defines no wrapper, calls 07 through nobody, and names the
    module it borrows from at every site.

    The qualification matters: an unqualified `in_force_sql(...)` would mean the
    name had become local again, which is how a shared definition quietly turns
    back into a private copy.
    """
    text = _read(script)

    assert not WRAPPER_DEF.search(text), (
        f"{script} defines its own in-force wrapper. It is listed as a CONSUMER "
        f"of one; a consumer that defines its own has created a second site, and "
        f"the config check in the owner's wrapper no longer covers its queries.")
    n_direct = len(DIRECT_07_CALL.findall(text))
    assert n_direct == 0, (
        f"{script} calls 07's in_force_predicate directly {n_direct} time(s). It "
        f"must go through the wrapper it borrows, so the config check is applied "
        f"to the predicate it actually uses.")

    calls = _call_sites(text)
    assert calls == n_sites, (
        f"{script} uses an in-force wrapper at {calls} site(s); {n_sites} "
        f"expected. Either a SQL site was added or removed, or this expectation "
        f"is stale.")
    qualified = len(WRAPPER_QUALIFIED_CALL.findall(text))
    assert qualified == calls, (
        f"{script} has {calls} wrapper call(s) but only {qualified} of them name "
        f"the module they come from. Every call must read "
        f"`sq2_core.in_force_sql(...)`, so the source of the definition is "
        f"visible at the site that depends on it.")


def test_no_other_file_defines_an_in_force_wrapper() -> None:
    """The definition sweep. A wrapper may exist ONLY in a listed owner.

    This is what makes "one definition site" a property of the repository rather
    than of the four files someone happened to write a test for. It fails on a
    wrapper anywhere else — a new script, or the location a wrapper was moved
    OUT of, if a copy were ever restored there.
    """
    offenders: list[str] = []
    for name in _src_files():
        if name in WRAPPER_OWNERS:
            continue
        text = _read(name)
        for m in WRAPPER_DEF.finditer(text):
            line_no = text[:m.start()].count("\n") + 1
            offenders.append(f"src/{name}:{line_no}")

    assert not offenders, (
        "An in-force wrapper is defined outside the modules that own one:\n"
        + "\n".join(f"    {o}" for o in offenders)
        + "\n\n  The wrapper checks 07's predicate against config before use, and "
          "a second copy of it is a second thing to keep in step with config. "
          "Import the existing one — sq2_core.in_force_sql for the SQ2/SQ3/SQ3 "
          "family — rather than writing another.\n  Owners: "
        + ", ".join(sorted(WRAPPER_OWNERS)))


def test_only_the_owners_call_07_directly() -> None:
    """07's predicate is called from the wrapper that checks it, and nowhere else.

    The single documented exception is enumerated in
    DIRECT_CALLERS_WITHOUT_A_WRAPPER with its reason; every other file must go
    through a wrapper, so no query can run under a predicate the config check
    never saw.
    """
    licensed = set(WRAPPER_OWNERS) | set(DIRECT_CALLERS_WITHOUT_A_WRAPPER)
    offenders: list[str] = []
    for name in _src_files():
        if name in licensed:
            continue
        text = _read(name)
        for m in DIRECT_07_CALL.finditer(text):
            line_no = text[:m.start()].count("\n") + 1
            offenders.append(f"src/{name}:{line_no}")

    assert not offenders, (
        "07_acs_nfip_match.in_force_predicate is called directly from "
        f"{len(offenders)} place(s) that own no checked wrapper:\n"
        + "\n".join(f"    {o}" for o in offenders)
        + "\n\n  A direct call is a predicate the config check has not seen. Ask "
          "an existing wrapper for it instead.")


@pytest.mark.parametrize("name", sorted(DIRECT_CALLERS_WITHOUT_A_WRAPPER))
def test_the_direct_caller_exemption_stays_needed(name: str) -> None:
    """An exemption for a file that has stopped calling 07 directly is removed,
    not kept — same rule as the window allowlist below."""
    assert os.path.exists(os.path.join(SRC_DIR, name)), (
        f"{name} is exempted from the direct-call sweep but does not exist. "
        f"Remove the entry.")
    assert DIRECT_07_CALL.search(_read(name)), (
        f"{name} no longer calls 07's predicate directly, so its exemption — "
        f"{DIRECT_CALLERS_WITHOUT_A_WRAPPER[name]} — is now a standing licence "
        f"for a file that does not need one. Remove it.")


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
