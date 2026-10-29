"""Tests that src/ has one in-force definition and one checked wrapper.

"In force in year Y" is defined once, by 07_acs_nfip_match.in_force_predicate
(controlled by config.IN_FORCE_MODE, config.IN_FORCE_SNAPSHOT_MONTH_DAY and
config.EXCLUDE_CANCELLED_AT_SNAPSHOT), and checked once, by
07_acs_nfip_match.in_force_sql_checked. A script that re-typed the annual
window condition while reading tract files built under the snapshot
definition would mix two counting units: with annual terms a continuously
insured household gives two records per year (window/snapshot ratio
2.05-2.08), and nothing in the output would show it.

Notes
-----
Reads the source text of src/ only. The tests check that the wrapper is
defined once in 07 and raises on a mismatch; that every module that binds,
loads or borrows it does so at its known number of SQL sites; that no
other file defines, binds or calls it or calls 07's predicate directly;
and that only an enumerated set of files states the window condition.
The test works on text because the failure it must catch, a re-typed
condition in a new query, is a property of the source; a behavioural test
would see it only after the script had run and its results were out.
"""

from __future__ import annotations

import os
import re

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")

# The window's open bound. The snapshot predicate uses `> DATE 'Y-12-31'`, never
# `>=` against a year-open date, so this pattern separates the two definitions.
# It also matches the condition when a docstring or comment only describes it,
# because such a description advertises the wrong counting unit.
WINDOW_BOUND = re.compile(r"policyTerminationDate\s*>=")

DEFINER = "07_acs_nfip_match.py"
CHECKED_DEF = re.compile(r"^def in_force_sql_checked\(", re.M)
# Any other function definition that looks like an in-force wrapper.
ANY_WRAPPER_DEF = re.compile(r"^\s*def\s+_?in_force_sql(?!_checked\()\w*\(", re.M)
# The binding of a stage's old name to the one wrapper.
BINDING = re.compile(r"^(_?in_force_sql) = _MATCH\.in_force_sql_checked$", re.M)
ANY_BINDING = re.compile(r"^\s*_?in_force_sql\s*=", re.M)
# Uses of a bound name: `_in_force_sql(` / `in_force_sql(`, not part of a longer
# identifier; prose mentions carry empty parentheses and are not uses.
NAME_CALL = re.compile(r"(?<![A-Za-z0-9_.])_?in_force_sql\(")
NAME_PROSE = re.compile(r"(?<![A-Za-z0-9_.])_?in_force_sql\(\)")
# Calls, not prose mentions (those carry empty parentheses).
LOADER_CALL = re.compile(r"_match_module\(\)\.in_force_sql_checked\((?!\))")
SQ2_CORE_CALL = re.compile(r"\bsq2_core\.in_force_sql\((?!\))")
DIRECT_07_CALL = re.compile(r"_MATCH\.in_force_predicate\(")

# Modules that bind the wrapper to a name of their own, with the number of SQL
# sites that use it. The count is asserted so that a module which grows a new
# aggregate cannot pass with one routed query and one re-typed one.
BINDERS: dict[str, int] = {
    # The per-code count and the per-unit aggregate.
    "07b_tract_units.py": 2,
    # The 2020-12-31 snapshot, one site (bound to `snapshot`, used in the
    # count, the load and the snapshot flag); 08-31 goes through 09's
    # in_force_predicate_at, which this file does not call directly.
    "09f_SQ1_benchmark_2020.py": 1,
    # The 4.1 overview: every NFIP record of the raw extract in force at the
    # 2024-12-31 snapshot, per tract code.
    "11b_SQ3_coverage_gaps.py": 1,
    # The national long-run stock series. Four sites: the single-pass local
    # aggregation, the counting-unit diagnostic, the SFH counting-unit safety
    # check, and the OData translation for the OpenFEMA API, which asserts
    # the canonical SQL predicate's clauses against the filter it builds.
    "15_nfip_long_run_policy_count.py": 4,
    # The SQ2 family core: the public in_force_sql, used once here
    # (aggregate_outcome_year) and borrowed by the consumers below.
    "sq2_core.py": 1,
}

# 13 loads 07 lazily (a figure run must not pay for 07 at import), so it calls
# the wrapper through its loader instead of binding it. One site: the H2
# context figure's three year-end counts.
LOADER_CALLERS: dict[str, int] = {"13_figures.py": 1}

# Modules that consume sq2_core's binding: no definition, no binding, no direct
# call of 07, every site qualified `sq2_core.in_force_sql(...)`.
CONSUMERS: dict[str, int] = {
    # The tract-level pass (aggregate_year) and the deductible-level pass
    # (deductible_distribution). The SQ3 stage issues no in-force SQL; it
    # reads the tract panel that 10 wrote.
    "10_SQ2_indicators.py": 2,
    "11_SQ3_equity.py": 0,
}

# The one file that calls 07's predicate directly without the checked wrapper,
# and why it may. The list is explicit so that the sweep below can run and a
# new script calling 07 directly is caught.
DIRECT_CALLERS_WITHOUT_A_WRAPPER: dict[str, str] = {
    "09_SQ1_national.py": (
        "it has a DIFFERENT checked helper, in_force_predicate_at(), because "
        "SQ1's snapshot-date sensitivity has to ask 07 for the predicate at a "
        "date other than the configured one — a question the config-equality "
        "wrapper cannot express. Its calls are checked there instead."),
}

# Files that may state the window condition, with the reason each one may. The
# allowlist is one of purposes, not of files: a new script does not join it by
# being new, and the last test below fails on an entry that is no longer needed.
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
}


def _read(rel_path: str) -> str:
    """Return the text of a file under src/.

    Parameters
    ----------
    rel_path : str
        File name relative to src/.

    Returns
    -------
    str
        File content, read as UTF-8.
    """
    with open(os.path.join(SRC_DIR, rel_path), encoding="utf-8") as fh:
        return fh.read()


def _src_files() -> list[str]:
    """Return the Python files directly under src/.

    Returns
    -------
    list of str
        Sorted file names.
    """
    return sorted(f for f in os.listdir(SRC_DIR) if f.endswith(".py"))


def _hits(text: str) -> list[tuple[int, str]]:
    """Return the lines that state the window's open bound.

    Parameters
    ----------
    text : str
        Source text.

    Returns
    -------
    list of tuple of (int, str)
        Line number (from 1) and stripped line of each match.
    """
    return [(i, line.strip())
            for i, line in enumerate(text.splitlines(), start=1)
            if WINDOW_BOUND.search(line)]


def _name_sites(text: str) -> int:
    """Count the real uses of a bound in-force name.

    Parameters
    ----------
    text : str
        Source text.

    Returns
    -------
    int
        Number of calls less the prose mentions with empty parentheses.
    """
    return len(NAME_CALL.findall(text)) - len(NAME_PROSE.findall(text))


def _line(text: str, pos: int) -> int:
    """Return the line number of a character offset.

    Parameters
    ----------
    text : str
        Source text.
    pos : int
        Character offset into `text`.

    Returns
    -------
    int
        Line number, counted from 1.
    """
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
    """Check that no file under src/ defines a second in-force wrapper."""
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
    """Check that a consumer binds nothing and names sq2_core at every site.

    The qualified call shows where the definition comes from at each use.
    """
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
    """Check that only the listed modules bind or call the wrapper."""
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
    """Check that each exempted file still calls 07's predicate directly."""
    assert os.path.exists(os.path.join(SRC_DIR, name)), (
        f"{name} is exempted from the direct-call sweep but does not exist. "
        f"Remove the entry.")
    assert DIRECT_07_CALL.search(_read(name)), (
        f"{name} no longer calls 07's predicate directly, so its exemption — "
        f"{DIRECT_CALLERS_WITHOUT_A_WRAPPER[name]} — is now a standing licence "
        f"for a file that does not need one. Remove it.")


def test_no_unlicensed_script_restates_the_window_condition() -> None:
    """Check that only allowlisted files state the window's open bound."""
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
    """Check that each allowlisted file still states the window condition.

    An unused exemption is a licence waiting for the next query to use.
    """
    assert os.path.exists(os.path.join(SRC_DIR, name)), (
        f"{name} is on the window allowlist but does not exist. Remove the entry.")
    assert _hits(_read(name)), (
        f"{name} no longer states the window condition, so its allowlist entry — "
        f"{MAY_STATE_THE_WINDOW[name]} — is now a standing exemption for a file "
        f"that does not need one. Remove it.")
