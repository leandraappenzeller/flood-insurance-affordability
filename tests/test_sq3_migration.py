"""
tests/test_sq3_migration.py
===========================
The 2026-08-14 restructure, pinned.

WHAT THIS PROTECTS
------------------
The thesis moved from `SQ3 = coastal/inland, SQ4 = Equity` to `SQ3 = Equity`,
with the FL/AZ/IL state comparison retained as appendix case studies. That is a
STRUCTURAL change: not one model, estimand, sample rule or number moved.

The failure modes worth a test are the ones a reader would not notice:

* a **dangling dynamic import** — the project loads digit-prefixed stages by
  FILENAME through `core_io.load_sibling`, so a rename that misses one site
  fails at run time, not at import time, and only on the path that reaches it;
* a **duplicate canonical tree** — Equity results under both `sq4/` and `sq3/`,
  where a reader cannot tell which is current;
* a **stale claim** — the case studies still calling themselves SQ3, or a
  manifest still naming a file that no longer exists.

Historical provenance is deliberately NOT policed here: `docs/decisions_sq4.md`,
`docs/preregistration_sq4.md`, `scripts/sq4_*.py` and
`output/tables/sq4/diagnostics/` keep the SQ4 label on purpose, because the
decisions they record were taken under it.

RUN
---
  python -m pytest tests/test_sq3_migration.py -v
"""

from __future__ import annotations

import io
import json
import os
import re

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
_TAB = os.path.join(_ROOT, "output", "tables")

GONE = ("12_SQ4_equity.py", "12b_SQ4_robustness.py",
        "12c_SQ4_appendix_fiar_decomposition.py", "11_SQ3_coastal_inland.py",
        "11_SQ3_statecomparison.py")
PRESENT = ("11_SQ3_equity.py", "11b_SQ3_robustness.py",
           "11c_SQ3_appendix_fiar_decomposition.py", "14_casestudies.py",
           "14b_casestudies_robustness.py")


def _code(root):
    """Every .py under src/, tests/ and scripts/, as (path, text)."""
    for base in ("src", "tests", "scripts"):
        for dirpath, _d, files in os.walk(os.path.join(root, base)):
            if "__pycache__" in dirpath:
                continue
            for f in sorted(files):
                if f.endswith(".py"):
                    p = os.path.join(dirpath, f)
                    yield p, io.open(p, encoding="utf-8").read()


# =============================================================
# 1-2  The files themselves
# =============================================================

@pytest.mark.parametrize("name", GONE)
def test_the_old_source_is_gone(name):
    assert not os.path.exists(os.path.join(_SRC, name)), name


@pytest.mark.parametrize("name", PRESENT)
def test_the_new_source_is_present(name):
    assert os.path.exists(os.path.join(_SRC, name)), name


# =============================================================
# 3, 11  No dangling reference, no dangling dynamic import
# =============================================================

def test_no_current_source_names_a_deleted_or_renamed_file():
    """Historical mentions are allowed and are the point of a decision record;
    a mention inside CODE is not."""
    offenders = []
    for p, text in _code(_ROOT):
        rel = os.path.relpath(p, _ROOT).replace(os.sep, "/")
        if rel.startswith("scripts/sq4_") or rel == "tests/test_sq3_migration.py":
            continue    # provenance scripts, and this file's own GONE tuple
        for name in GONE:
            for m in re.finditer(re.escape(name), text):
                # A WINDOW, not a line: a retirement note often carries its
                # "retired" / "deleted" in the sentence around the filename, and
                # a line-only check reads the wrap as a live pointer.
                lo = max(0, m.start() - 220)
                hi = min(len(text), m.end() + 220)
                window = text[lo:hi].lower()
                line = text[text.rfind("\n", 0, m.start()) + 1:
                            text.find("\n", m.start())]
                historical = any(w in window for w in
                                 ("retired", "used to", "until", "renamed",
                                  "former", "deleted", "no longer", "was "))
                if not historical:
                    offenders.append(f"{rel}: {line.strip()[:90]}")
    assert not offenders, offenders


def test_every_dynamic_import_target_resolves():
    bad = []
    for p, text in _code(_ROOT):
        for m in re.finditer(r"""load_sibling\(\s*["']([^"']+)["']""", text):
            if not os.path.exists(os.path.join(_SRC, m.group(1))):
                bad.append((os.path.relpath(p, _ROOT), m.group(1)))
        for m in re.finditer(r"""spec_from_file_location\([^)]*?["']([0-9][^"']*\.py)["']""",
                             text, re.S):
            if not os.path.exists(os.path.join(_SRC, m.group(1))):
                bad.append((os.path.relpath(p, _ROOT), m.group(1)))
    assert not bad, bad


# =============================================================
# 4-7, 10  The output trees
# =============================================================

def test_sq3_holds_the_equity_canonical_trees():
    for sub in ("primary", "robustness", "descriptive", "appendix"):
        d = os.path.join(_TAB, "sq3", sub)
        assert os.path.isdir(d), sub
        assert [f for f in os.listdir(d) if f.endswith(".csv")], sub


def test_casestudies_holds_the_state_comparison():
    d = os.path.join(_TAB, "casestudies", "fl_az_il")
    assert os.path.isdir(d)
    assert len([f for f in os.listdir(d) if f.endswith(".csv")]) >= 15


def test_sq4_holds_no_canonical_equity_output():
    d = os.path.join(_TAB, "sq4")
    if not os.path.isdir(d):
        return
    for sub in ("primary", "robustness", "descriptive", "appendix"):
        assert not os.path.isdir(os.path.join(d, sub)), sub


def test_only_historical_diagnostics_may_remain_under_sq4():
    d = os.path.join(_TAB, "sq4")
    if not os.path.isdir(d):
        return
    assert set(os.listdir(d)) <= {"diagnostics"}, os.listdir(d)


def test_no_canonical_result_exists_in_two_trees():
    """A file present under both sq3/ and sq4/ would be two canonical truths."""
    dup = []
    for sub in ("primary", "robustness", "descriptive", "appendix"):
        a = os.path.join(_TAB, "sq3", sub)
        b = os.path.join(_TAB, "sq4", sub)
        if os.path.isdir(a) and os.path.isdir(b):
            dup += sorted(set(os.listdir(a)) & set(os.listdir(b)))
    assert not dup, dup


def test_the_old_coastal_inland_outputs_are_gone():
    assert not os.path.isdir(os.path.join(_TAB, "sq3", "coastal_inland"))
    assert not os.path.isdir(os.path.join(_TAB, "sq3", "fl_az_il"))


# =============================================================
# 8  The case studies no longer claim to be a subquestion
# =============================================================

def test_the_case_studies_do_not_claim_to_be_sq3():
    for name in ("14_casestudies.py", "14b_casestudies_robustness.py"):
        text = io.open(os.path.join(_SRC, name), encoding="utf-8").read()
        for line in text.splitlines():
            if "SQ3" not in line:
                continue
            ok = any(w in line for w in (
                "D-SQ3", "11_SQ3_coastal_inland", "11_SQ3_statecomparison",
                "11b_SQ3_robustness", "11_SQ3_equity", "RETIRED", "retired",
                "was ", "used to", "until", "thesis's SQ3", "old numbering",
                "09b_SQ1", "_SQ1"))
            assert ok, f"{name}: {line.strip()[:100]}"
        head = text[:text.index('"""', 3)]
        assert "SUBQUESTION 3" not in head, name
        assert "case stud" in head.lower(), name


# =============================================================
# 9  Manifests name the renamed scripts
# =============================================================

@pytest.mark.parametrize("rel,script", [
    ("sq3/sq3_equity_manifest.json", "11_SQ3_equity.py"),
    ("sq3/sq3_robustness_manifest.json", "11b_SQ3_robustness.py"),
    ("sq3/appendix/sq3_fiar_decomposition_manifest.json",
     "11c_SQ3_appendix_fiar_decomposition.py"),
])
def test_the_manifest_names_the_renamed_script(rel, script):
    p = os.path.join(_TAB, rel)
    if not os.path.exists(p):
        pytest.skip(f"{rel} absent — run the stage")
    m = json.load(io.open(p, encoding="utf-8"))
    assert m["script"] == script
    assert "SQ4" not in m.get("analysis", "")
    for o in m.get("outputs", []):
        assert "tables/sq4" not in o.replace("\\", "/"), o


# =============================================================
# 12-13  The decision records say which is which
# =============================================================

def _doc(name):
    return io.open(os.path.join(_ROOT, "docs", name), encoding="utf-8").read()


def test_the_old_sq3_record_is_marked_retired():
    for name in ("decisions_sq3.md", "sq3_baseline_hashes.md"):
        s = _doc(name)
        assert "RETIRED" in s[:1200], name
        assert "2026-08-14" in s[:1200], name


def test_the_equity_record_documents_the_rename():
    s = _doc("decisions_sq4.md")
    assert "SQ4" in s, "the historical label must survive"
    low = s.lower()
    assert "renumber" in low or "renamed" in low
    assert "11_sq3_equity" in low
    # and it is NOT rewritten to pretend Equity was always SQ3
    assert "D-SQ4-FREEZE" in s


def test_the_results_manifest_is_current():
    """It may still POINT AT the protected historical names — the decision
    records and the diagnostics tree deliberately keep the SQ4 label — but it
    must not describe a current output tree or a source file that is gone."""
    s = _doc("sq3_results_manifest.md")
    protected = ("docs/decisions_sq4.md", "docs/preregistration_sq4.md",
                 "output/tables/sq4/diagnostics")
    stripped = s
    for x in protected:
        stripped = stripped.replace(x, "")
    stripped = stripped.replace("decisions_sq4.md", "").replace(
        "preregistration_sq4.md", "")
    assert "output/tables/sq4" not in stripped
    for name in GONE[:3]:
        assert name not in s, name


# =============================================================
# 14-15  The two guards the 2026-08-17 cleanup added
# =============================================================
#
# Both defects below survived the migration because the checks above ask
# STRUCTURAL questions — does the file exist, does the path resolve — and
# neither defect was structural:
#
#   * a manifest naming `11b_SQ3_robustness.py` resolved perfectly well. It
#     just named the WRONG ANALYSIS: that filename used to mean the state
#     comparison and now means Equity robustness, so the case-study manifest
#     silently re-attributed itself to a different chapter;
#   * a log file DECLARED as a canonical output existed and was zero bytes,
#     because the handler was attached to logger "sq3" while every record was
#     emitted on "sq4.equity" — a sibling tree, so nothing propagated.
#
# Existence is therefore not the bar. The bar is that a manifest names a script
# from its OWN family, and that a declared artefact actually contains something.

MANIFEST_FAMILY: dict[str, str] = {
    "sq3/sq3_equity_manifest.json":                    "11_SQ3_equity.py",
    "sq3/sq3_robustness_manifest.json":                "11b_SQ3_robustness.py",
    "sq3/appendix/sq3_fiar_decomposition_manifest.json":
        "11c_SQ3_appendix_fiar_decomposition.py",
    "casestudies/fl_az_il/casestudies_manifest.json":  "14_casestudies.py",
    "casestudies/fl_az_il/casestudies_robustness_manifest.json":
        "14b_casestudies_robustness.py",
}

# An Equity stage must never appear in a case-study manifest, nor the reverse.
_EQUITY_STAGES = ("11_SQ3_equity.py", "11b_SQ3_robustness.py",
                  "11c_SQ3_appendix_fiar_decomposition.py")
_CASESTUDY_STAGES = ("14_casestudies.py", "14b_casestudies_robustness.py")


@pytest.mark.parametrize("rel,script", sorted(MANIFEST_FAMILY.items()))
def test_the_manifest_names_a_script_of_its_own_family(rel, script):
    p = os.path.join(_TAB, rel)
    if not os.path.exists(p):
        pytest.fail(f"{rel} is missing — the stage that owns it has not been run "
                    "since the rename, so its provenance record is stale")
    named = json.load(io.open(p, encoding="utf-8"))["script"]
    assert named == script, f"{rel} names {named!r}, expected {script!r}"
    assert os.path.exists(os.path.join(_SRC, named)), f"{rel} -> {named} does not exist"

    family = _CASESTUDY_STAGES if rel.startswith("casestudies/") else _EQUITY_STAGES
    other = _EQUITY_STAGES if rel.startswith("casestudies/") else _CASESTUDY_STAGES
    assert named in family and named not in other, (
        f"{rel} names {named!r}, which belongs to the other analysis family")


def test_no_stale_sq3_named_manifest_survives_under_casestudies():
    """The moved tree kept the manifests of the stage it used to be."""
    d = os.path.join(_TAB, "casestudies", "fl_az_il")
    if not os.path.isdir(d):
        pytest.skip("case-study tree absent")
    stale = sorted(f for f in os.listdir(d)
                   if f.endswith(".json") and f.startswith("sq3_"))
    assert not stale, stale


DECLARED_LOG_MANIFESTS = ("sq3/sq3_equity_manifest.json",
                          "sq3/sq3_robustness_manifest.json",
                          "sq3/appendix/sq3_fiar_decomposition_manifest.json")


@pytest.mark.parametrize("rel", DECLARED_LOG_MANIFESTS)
def test_every_declared_log_output_actually_holds_something(rel):
    p = os.path.join(_TAB, rel)
    if not os.path.exists(p):
        pytest.skip(f"{rel} absent — run the stage")
    logs = [o for o in json.load(io.open(p, encoding="utf-8")).get("outputs", [])
            if str(o).replace("\\", "/").endswith(".log")]
    assert logs, f"{rel} declares no log output; the stage used to declare one"
    for o in logs:
        q = os.path.join(_ROOT, str(o).replace("\\", "/").replace("/", os.sep))
        assert os.path.isfile(q), f"{rel} declares {o}, which is not a file"
        assert os.path.getsize(q) > 0, (
            f"{rel} declares {o}, which is EMPTY — the emitting logger is "
            "probably not under the tree the handler is attached to")


def test_the_emitting_logger_sits_under_the_handler_tree():
    """Static form of the same guard, so it fails without needing a run.

    Asking "does some logger here look like an ancestor" would pass vacuously —
    a logger is its own ancestor. The question is whether the logger that
    _setup_logging ATTACHES HANDLERS TO is a strict ancestor of the one records
    are emitted on. When it is not, records propagate past the file handler and
    the declared log is created empty, which is exactly what happened when the
    handler moved to "sq3" while emission stayed on "sq4.equity".
    """
    for name, child in (("11_SQ3_equity.py", "sq3.equity"),
                        ("11b_SQ3_robustness.py", "sq3.robustness"),
                        ("11c_SQ3_appendix_fiar_decomposition.py",
                         "sq3.appendix.fiar")):
        text = io.open(os.path.join(_SRC, name), encoding="utf-8").read()

        emitted = re.findall(r'^log = logging\.getLogger\("([^"]+)"\)',
                             text, re.M)
        assert emitted == [child], (
            f"{name} emits on {emitted}, expected [{child!r}]")

        # the logger _setup_logging hangs its FileHandler on
        body = text[text.index("def _setup_logging("):]
        body = body.split('\ndef ')[0]
        roots = re.findall(r'root = logging\.getLogger\("([^"]+)"\)', body)
        assert len(roots) == 1, f"{name}: expected one handler root, got {roots}"
        root = roots[0]

        assert child.startswith(root + "."), (
            f"{name} attaches its handlers to {root!r} but emits on {child!r}. "
            f"{child!r} does not sit under {root!r}, so records propagate past "
            "the file handler and the declared log is written empty.")
