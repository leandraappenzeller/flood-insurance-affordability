"""test_in_force_single_definition.py - one in-force definition, one checked wrapper

COVERS    07_acs_nfip_match.{in_force_predicate, in_force_sql_checked} and every
          src/ module that reaches them
PINS      source text of src/ (call-site counts)
FIXTURES  -
DATA      synthetic only
REGISTER  C20; D4.4

PURPOSE
-------
"In force in year Y" has exactly one definition in this project:
`07_acs_nfip_match.in_force_predicate`, controlled by `config.IN_FORCE_MODE`,
`config.IN_FORCE_SNAPSHOT_MONTH_DAY` and `config.EXCLUDE_CANCELLED_AT_SNAPSHOT`.
And it has exactly one CHECKED wrapper (D4.4): `07_acs_nfip_match.
in_force_sql_checked`, which asserts the predicate against config.IN_FORCE_MODE
before it is used. Until D4.4 five stages carried a private copy of that check
(07b, 09c, 13, 15, sq2_core); now they bind the one wrapper to their old name
(`_in_force_sql = _MATCH.in_force_sql_checked`, sq2_core's public
`in_force_sql` likewise) or, in 13 (which loads 07 lazily), call it through
the loader.

Several downstream scripts aggregate raw NFIP records themselves. Any of them
that re-typed the SUPERSEDED annual window

    policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01'

while reading tract files that 07 built under the snapshot definition would mix
two counting units in one analysis. The window is an overlap condition: with
annual terms a continuously insured household contributes two records to one
analysis year, and the measured window/snapshot ratio is 2.05-2.08. Nothing about
such a failure would be visible in the output.

WHAT IS TESTED
--------------
  1. the checked wrapper is defined once, in 07, asks in_force_predicate for
     the condition, checks it against config.IN_FORCE_MODE and raises;
  2. no file under src/ defines any other in-force wrapper;
  3. each module that BINDS the wrapper binds exactly 07's, once, and uses it
     at exactly its known number of SQL sites; 13 calls it through its loader
     at its sites;
  4. a module that CONSUMES sq2_core's binding defines and binds none of its
     own and names sq2_core at every site;
  5. no other file binds or calls the wrapper, and nothing outside 07 and the
     one enumerated exception calls 07's predicate directly;
  6. no file under src/ restates the window condition, except the small,
     enumerated set that is ALLOWED to.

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

DEFINER = "07_acs_nfip_match.py"
CHECKED_DEF = re.compile(r"^def in_force_sql_checked\(", re.M)
# Any other function definition that looks like an in-force wrapper.
ANY_WRAPPER_DEF = re.compile(r"^\s*def\s+_?in_force_sql(?!_checked\()\w*\(", re.M)
# The binding of a stage's old name to the one wrapper.
BINDING = re.compile(r"^(_?in_force_sql) = _MATCH\.in_force_sql_checked$", re.M)
ANY_BINDING = re.compile(r"^\s*_?in_force_sql\s*=", re.M)
# Uses of a bound name: `_in_force_sql(` / `in_force_sql(`, not part of a longer
# identifier; prose mentions carry EMPTY parentheses and are not uses.
NAME_CALL = re.compile(r"(?<![A-Za-z0-9_.])_?in_force_sql\(")
NAME_PROSE = re.compile(r"(?<![A-Za-z0-9_.])_?in_force_sql\(\)")
# Calls, not prose mentions (those carry empty parentheses).
LOADER_CALL = re.compile(r"_match_module\(\)\.in_force_sql_checked\((?!\))")
SQ2_CORE_CALL = re.compile(r"\bsq2_core\.in_force_sql\((?!\))")
DIRECT_07_CALL = re.compile(r"_MATCH\.in_force_predicate\(")

# Modules that BIND the wrapper to their old name, with the number of SQL sites
# that use it. The count is asserted so that a module which grows a new
# aggregate cannot satisfy this file by having one routed query and one
# re-typed one.
BINDERS: dict[str, int] = {
    # C20 treatment A: the per-code count and the per-unit aggregate.
    "07b_tract_units.py": 2,
    "09c_FIAR_response_link.py": 1,
    # SQ1-2020: the 2020-12-31 snapshot, one site (bound to `snapshot`, used in
    # the count, the load and the snapshot flag); 08-31 goes through 09's
    # in_force_predicate_at, which this file does not call directly.
    "09f_SQ1_benchmark_2020.py": 1,
    # The 4.1 overview, Version B: every NFIP record of the raw extract in force
    # at the 2024-12-31 snapshot, per tract code (author ruling 2026-10-18).
    "11b_SQ3_coverage_gaps.py": 1,
    # The national long-run stock series. Four sites: the single-pass local
    # aggregation, the counting-unit diagnostic, the SFH counting-unit safety
    # check, and the OData translation for the OpenFEMA API - which does not
    # restate the rule but ASSERTS the canonical SQL predicate's clauses
    # against the filter it builds.
    "15_nfip_long_run_policy_count.py": 4,
    # The SQ2 family core: the public in_force_sql, used once here
    # (aggregate_outcome_year) and borrowed by the consumers below.
    "sq2_core.py": 1,
}

# 13 loads 07 lazily (a figure run must not pay for 07 at import), so it calls
# the wrapper through its loader instead of binding it. One site since CL-5.2
# (2026-10-28): the H2 context figure's three year-end counts.
LOADER_CALLERS: dict[str, int] = {"13_figures.py": 1}

# Modules that CONSUME sq2_core's binding: no definition, no binding, no direct
# call of 07, every site qualified `sq2_core.in_force_sql(...)`.
CONSUMERS: dict[str, int] = {
    # The tract-level pass (aggregate_year) and the deductible-level pass
    # (deductible_distribution). The SQ3 stage issues no in-force SQL at all:
    # since its 2026-09-28 rebuild it reads the tract panel 10 already wrote.
    "10_SQ2_indicators.py": 2,
    "11_SQ3_equity.py": 0,
}

# The one file that calls 07's predicate directly WITHOUT the checked wrapper,
# and why it may. Enumerated rather than exempted by omission: without this list
# the sweep below could not run at all, and a new script calling 07 directly
# would go unnoticed exactly as it did before.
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


def _name_sites(text: str) -> int:
    """Real uses of a bound name: every call, less the prose mentions."""
    return len(NAME_CALL.findall(text)) - len(NAME_PROSE.findall(text))


def _line(text: str, pos: int) -> int:
    return text[:pos].count("\n") + 1


def test_the_checked_wrapper_is_defined_once_in_07_and_raises() -> None:
    text = _read(DEFINER)
    defs = CHECKED_DEF.findall(text)
    assert len(defs) == 1, f"{DEFINER} defines in_force_sql_checked {len(defs)} times."
    body = text[CHECKED_DEF.search(text).end():]
    body = body[:body.find("\ndef ")]
    assert "in_force_predicate(year, alias=alias)" in body, (
        "in_force_sql_checked does not ask in_force_predicate for the condition.")
    assert "IN_FORCE_MODE" in body, (
        "in_force_sql_checked does not check the predicate against "
        "config.IN_FORCE_MODE.")
    assert "raise RuntimeError" in body, (
        "in_force_sql_checked does not raise on a mismatch. A divergence between "
        "07 and config must stop the run, not annotate it.")


def test_no_file_defines_another_in_force_wrapper() -> None:
    """The definition sweep: the one wrapper is 07's, and no file under src/
    has a function that looks like a second one."""
    offenders = [f"src/{name}:{_line(text, m.start())}"
                 for name in _src_files()
                 for text in (_read(name),)
                 for m in ANY_WRAPPER_DEF.finditer(text)]
    assert not offenders, (
        "An in-force wrapper is defined outside 07_acs_nfip_match.in_force_sql_checked:\n"
        + "\n".join(f"    {o}" for o in offenders)
        + "\n\n  Bind the one wrapper instead (`_in_force_sql = "
          "_MATCH.in_force_sql_checked`), or borrow sq2_core.in_force_sql.")


@pytest.mark.parametrize("script,n_sites", sorted(BINDERS.items()))
def test_a_binder_binds_07s_wrapper_and_uses_it_at_its_sites(script: str,
                                                              n_sites: int) -> None:
    text = _read(script)
    assert "07_acs_nfip_match.py" in text, (
        f"{script} does not load 07_acs_nfip_match, so it cannot be using the "
        f"project's in-force definition.")
    bindings = BINDING.findall(text)
    assert len(bindings) == 1, (
        f"{script} binds 07's in_force_sql_checked {len(bindings)} times; exactly "
        f"one binding is expected.")
    assert len(ANY_BINDING.findall(text)) == 1, (
        f"{script} assigns its in-force name more than once; a second assignment "
        f"could replace the checked wrapper.")
    assert not DIRECT_07_CALL.search(text), (
        f"{script} calls 07's in_force_predicate directly, bypassing the check.")
    sites = _name_sites(text)
    assert sites == n_sites, (
        f"{script} uses its in-force name at {sites} site(s); {n_sites} expected. "
        f"Either a SQL site was added without routing it through the shared "
        f"predicate, or one was removed and this expectation is stale.")


@pytest.mark.parametrize("script,n_sites", sorted(LOADER_CALLERS.items()))
def test_a_lazy_loader_calls_07s_wrapper_at_its_sites(script: str, n_sites: int) -> None:
    text = _read(script)
    assert not DIRECT_07_CALL.search(text) and "in_force_predicate(" not in text, (
        f"{script} calls 07's in_force_predicate directly, bypassing the check.")
    assert not ANY_BINDING.search(text), f"{script} binds an in-force name of its own."
    calls = len(LOADER_CALL.findall(text))
    assert calls == n_sites, (
        f"{script} calls in_force_sql_checked through its loader at {calls} "
        f"site(s); {n_sites} expected.")
    assert _name_sites(text) == 0, f"{script} calls an unbound in-force name."


@pytest.mark.parametrize("script,n_sites", sorted(CONSUMERS.items()))
def test_a_consumer_borrows_sq2_cores_binding(script: str, n_sites: int) -> None:
    """A consumer defines and binds nothing, calls 07 through nobody, and names
    sq2_core at every site, so the source of the definition is visible where it
    is used."""
    text = _read(script)
    assert not ANY_BINDING.search(text), f"{script} binds an in-force name of its own."
    assert not DIRECT_07_CALL.search(text), (
        f"{script} calls 07's in_force_predicate directly; it must go through "
        f"sq2_core.in_force_sql, so the config check sees the predicate it uses.")
    calls = len(SQ2_CORE_CALL.findall(text))
    assert calls == n_sites, (
        f"{script} calls sq2_core.in_force_sql at {calls} site(s); {n_sites} expected.")
    assert _name_sites(text) == 0, (
        f"{script} calls an unqualified in-force name; every call must read "
        f"`sq2_core.in_force_sql(...)`.")


def test_no_other_file_binds_or_calls_the_wrapper() -> None:
    """The use sweep: binding, loader calls and consumer calls happen only in
    the listed modules, so a new SQL site in a new file is seen here."""
    listed = set(BINDERS) | set(LOADER_CALLERS) | set(CONSUMERS) | {DEFINER}
    offenders = []
    for name in _src_files():
        if name in listed:
            continue
        text = _read(name)
        for rx in (ANY_BINDING, LOADER_CALL, SQ2_CORE_CALL):
            offenders += [f"src/{name}:{_line(text, m.start())}" for m in rx.finditer(text)]
        if _name_sites(text):
            offenders.append(f"src/{name}: {_name_sites(text)} in-force name call(s)")
    assert not offenders, (
        "The in-force wrapper is bound or used outside the listed modules:\n"
        + "\n".join(f"    {o}" for o in offenders)
        + "\n\n  List the module and its site count in this file.")


def test_only_07_and_the_exemption_call_the_predicate_directly() -> None:
    licensed = set(DIRECT_CALLERS_WITHOUT_A_WRAPPER)
    offenders = []
    for name in _src_files():
        if name in licensed or name == DEFINER:
            continue
        text = _read(name)
        offenders += [f"src/{name}:{_line(text, m.start())}"
                      for m in DIRECT_07_CALL.finditer(text)]
    assert not offenders, (
        "07_acs_nfip_match.in_force_predicate is called directly from "
        f"{len(offenders)} place(s) that are not the checked wrapper:\n"
        + "\n".join(f"    {o}" for o in offenders)
        + "\n\n  A direct call is a predicate the config check has not seen. Use "
          "in_force_sql_checked instead.")


@pytest.mark.parametrize("name", sorted(DIRECT_CALLERS_WITHOUT_A_WRAPPER))
def test_the_direct_caller_exemption_stays_needed(name: str) -> None:
    """An exemption for a file that has stopped calling 07 directly is removed,
    not kept - same rule as the window allowlist below."""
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
