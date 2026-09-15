"""
TEST_FIGURE_REGISTRY.PY — every figure has exactly one declared home
============================================================================
PURPOSE
-------
`13_figures.FIGURE_GROUPS` is the single place deciding which chapter folder a
figure is saved into. Moving a figure between chapters is meant to be a
one-line edit there, and `fig_path()` is the only way a save site learns a path.

That only holds if the registry and the code cannot drift apart. Three ways they
could, and one test each:

  1. a registry entry naming a figure nothing draws any more — a stale line that
     reads like a live decision;
  2. a save site whose figure is NOT registered — which `fig_path()` raises on
     at run time, but only for the branches that actually execute, and large
     parts of this script are inside `try:`/`except` blocks that skip silently
     when geometry or an upstream table is missing;
  3. a group nobody has agreed to — a typo like "appendix/sq5" would create an
     eleventh folder that no chapter reads. (The allowed set is not fixed
     forever: appendix/sq2 was added on 2026-08-03 when four SQ2 figures moved
     out of the chapter. What the test holds is that adding a group is a
     deliberate edit to FIGURE_GROUPS_ALLOWED, not a side effect of a typo in a
     figure's registry line.)

WHY THIS IS A STATIC SCAN
-------------------------
The alternative is running the figure script, which takes minutes, downloads
Census shapefiles and writes ~74 files. The property under test is a property of
the SOURCE — which names are drawn where — so the source is what is read.

DYNAMIC SAVE SITES
------------------
A few save sites build their filename in a loop (`equity_additional_{m}.png`,
`sq3_nri_flood_risk_indicator_{slug}_county_map.png`, the per-year ones). Those
are matched as PATTERNS: the f-string's `{...}` holes become `.+`, and a
registry entry counts as produced when exactly one call site — literal or
pattern — matches it. That keeps the accounting exact for the literal majority
without pretending the loops can be resolved statically.

RUN
---
  python -m pytest tests/test_figure_registry.py -v
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
FIGURES_PATH = os.path.join(SRC_DIR, "13_figures.py")


def _figures_module():
    if SRC_DIR not in sys.path:
        sys.path.insert(0, SRC_DIR)
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)
    spec = importlib.util.spec_from_file_location("figures_registry_probe", FIGURES_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)          # side-effect-free; see the sibling test
    return module


FIG = _figures_module()
FIGURE_GROUPS: dict[str, str] = FIG.FIGURE_GROUPS
ALLOWED: tuple[str, ...] = FIG.FIGURE_GROUPS_ALLOWED

# The registry is filled in step 1b. While it is empty every test here would pass
# vacuously, which is worse than not running: skip loudly instead, naming why.
EMPTY_REASON = ("FIGURE_GROUPS is still empty (registry infrastructure landed in "
                "step 1a; the assignment lands in step 1b)")
pytestmark = pytest.mark.skipif(not FIGURE_GROUPS, reason=EMPTY_REASON)


def _stem(filename: str) -> str:
    stem, _, _ext = filename.rpartition(".")
    return stem or filename


def _module_variant_tables(tree: ast.Module) -> dict[str, list[dict[str, str]]]:
    """Module-level `NAME = ({"key": "literal", ...}, ...)` tables, by name.

    These are the variant configurations a save loop iterates, e.g.
    `_SQ2I_TERCILE_VARIANTS`. Only constant string values are kept, so a row is
    exactly what the source spells out and nothing is evaluated.
    """
    tables: dict[str, list[dict[str, str]]] = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)):
            name, value = node.targets[0].id, node.value
        elif (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                and node.value is not None):
            name, value = node.target.id, node.value
        else:
            continue
        if (isinstance(value, (ast.Tuple, ast.List)) and value.elts
                and all(isinstance(e, ast.Dict) for e in value.elts)):
            tables[name] = [
                {k.value: v.value for k, v in zip(d.keys, d.values)
                 if isinstance(k, ast.Constant) and isinstance(v, ast.Constant)
                 and isinstance(v.value, str)}
                for d in value.elts]
    return tables


def _fig_path_arguments() -> list[tuple[int, str, bool]]:
    """(lineno, stem-or-pattern, is_pattern) for every fig_path(...) call.

    A literal argument yields its stem verbatim. An f-string yields a regex in
    which each interpolated hole is `.+`, with the literal parts escaped.

    LOOP-BOUND F-STRINGS ARE RESOLVED, NOT PATTERNED (2026-09-15, C4-R). A save
    site `for v in TABLE: fig_path(f'{v["name"]}.png')` has no literal part at
    all, so its pattern was `.+` and it matched EVERY registry entry — each one
    then counted two save sites. When TABLE is a module-level tuple of dict
    literals, the names are in the source and are expanded one literal per row.
    An f-string that is still nothing but holes is reported as unresolvable
    rather than allowed to match everything.
    """
    with open(FIGURES_PATH, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())

    tables = _module_variant_tables(tree)
    # id(fig_path call) -> {loop variable: rows of the table it iterates}
    bindings: dict[int, dict[str, list[dict[str, str]]]] = {}
    for loop in ast.walk(tree):
        if (isinstance(loop, ast.For) and isinstance(loop.target, ast.Name)
                and isinstance(loop.iter, ast.Name) and loop.iter.id in tables):
            for sub in ast.walk(loop):
                if isinstance(sub, ast.Call):
                    bindings.setdefault(id(sub), {})[loop.target.id] = tables[loop.iter.id]

    out: list[tuple[int, str, bool]] = []

    def expand_loop_bound(arg: ast.JoinedStr,
                          bound: dict[str, list[dict[str, str]]]) -> "list[str] | None":
        holes = [p for p in arg.values if not isinstance(p, ast.Constant)]
        if not holes:
            return None
        variables = set()
        for hole in holes:
            if not (isinstance(hole, ast.FormattedValue) and hole.conversion == -1
                    and hole.format_spec is None
                    and isinstance(hole.value, ast.Subscript)
                    and isinstance(hole.value.value, ast.Name)
                    and hole.value.value.id in bound
                    and isinstance(hole.value.slice, ast.Constant)
                    and isinstance(hole.value.slice.value, str)):
                return None
            variables.add(hole.value.value.id)
        if len(variables) != 1:
            return None
        names = []
        for row in bound[variables.pop()]:
            text = []
            for piece in arg.values:
                if isinstance(piece, ast.Constant):
                    text.append(str(piece.value))
                elif piece.value.slice.value in row:
                    text.append(row[piece.value.slice.value])
                else:
                    return None
            names.append("".join(text))
        return names

    def resolve(lineno: int, arg: ast.expr, bound: dict[str, list[dict[str, str]]]) -> None:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            out.append((lineno, _stem(arg.value), False))
        elif isinstance(arg, ast.JoinedStr):
            expanded = expand_loop_bound(arg, bound) if bound else None
            if expanded is not None:
                out.extend((lineno, _stem(name), False) for name in expanded)
                return
            parts = []
            for piece in arg.values:
                if isinstance(piece, ast.Constant) and isinstance(piece.value, str):
                    parts.append(re.escape(piece.value))
                else:
                    parts.append(".+")
            pattern = "".join(parts)
            # strip a trailing extension hole/literal so patterns compare as stems
            pattern = re.sub(r"(?:\\\.(?:png|pdf)|\\\.\.\+|\.\+)$", "", pattern)
            if not pattern.replace(".+", ""):
                # nothing literal left: it would match every entry
                out.append((lineno, "<unresolvable>", True))
                return
            out.append((lineno, pattern, True))
        elif isinstance(arg, ast.IfExp):
            # `fig_path(a if cond else b)` — a year-suffixed name, for instance.
            # BOTH branches are real save targets and both must be registered.
            resolve(lineno, arg.body, bound)
            resolve(lineno, arg.orelse, bound)
        else:
            out.append((lineno, "<unresolvable>", True))

    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "fig_path" and node.args):
            resolve(node.lineno, node.args[0], bindings.get(id(node), {}))
    return out


def _matches(entry: str, arg: str, is_pattern: bool) -> bool:
    if not is_pattern:
        return entry == arg
    if arg == "<unresolvable>":
        return False
    return re.fullmatch(arg, entry) is not None


def test_every_registered_figure_is_produced_by_exactly_one_save_site() -> None:
    """No stale entries, and no figure drawn twice into one registered name.

    Two save sites writing one name means the second silently overwrites the
    first, and the registry would still look correct.
    """
    args = _fig_path_arguments()
    problems: list[str] = []
    for entry in sorted(FIGURE_GROUPS):
        hits = [(ln, a) for ln, a, p in args if _matches(entry, a, p)]
        if len(hits) != 1:
            where = ", ".join(f"line {ln}" for ln, _ in hits) or "no save site"
            problems.append(f"{entry}: {len(hits)} save site(s) [{where}]")
    assert not problems, (
        "Registry entries that are not produced exactly once:\n"
        + "\n".join(f"    {p}" for p in problems)
        + "\n\n  0 sites = a stale entry: the figure is registered but nothing "
          "draws it. >1 = two save sites share a filename, so one overwrites "
          "the other.")


def test_every_fig_path_call_has_a_registry_entry() -> None:
    """No silent orphans: every save site's figure is registered.

    fig_path() raises on an unregistered name at run time, but only along the
    branch that runs — and much of this script sits inside try/except blocks
    that skip when geometry or an upstream table is absent. A figure that is
    only drawn when the shapefiles are present would otherwise go unregistered
    until the day someone runs it with a full cache.
    """
    problems: list[str] = []
    for lineno, arg, is_pattern in _fig_path_arguments():
        if arg == "<unresolvable>":
            problems.append(
                f"line {lineno}: fig_path() is called with an expression this "
                f"test cannot read. Pass a literal or an f-string.")
            continue
        if not any(_matches(entry, arg, is_pattern) for entry in FIGURE_GROUPS):
            shown = arg if not is_pattern else f"pattern {arg!r}"
            problems.append(f"line {lineno}: {shown} matches no registry entry")
    assert not problems, (
        "Save sites drawing figures that are not in FIGURE_GROUPS:\n"
        + "\n".join(f"    {p}" for p in problems)
        + "\n\n  Add the figure to the registry at the top of 13_figures.py.")


def test_a_loop_bound_save_site_resolves_to_its_names_not_to_everything() -> None:
    """Anti-vacuity for the loop resolution in _fig_path_arguments (C4-R).

    `for _v5 in _SQ2I_TERCILE_VARIANTS: fig_path(f'{_v5["name"]}.png')` is the
    site whose all-hole pattern matched every registry entry. It must come back
    as exactly its table's two names, and no pattern may be all holes.
    """
    args = _fig_path_arguments()
    literal = {a for _, a, is_pattern in args if not is_pattern}
    assert {"sq2I_fig5_indicators_by_income_tercile",
            "sq2I_fig5b_cer_cdi_dii_by_income_tercile"} <= literal
    assert not [a for _, a, is_pattern in args
                if is_pattern and a != "<unresolvable>" and not a.replace(".+", "")]


def test_registry_values_are_allowed_groups() -> None:
    """Only the agreed folders. A typo would create one nobody reads."""
    bad = {k: v for k, v in FIGURE_GROUPS.items() if v not in ALLOWED}
    assert not bad, (
        "Registry entries with an unknown group:\n"
        + "\n".join(f"    {k} -> {v!r}" for k, v in sorted(bad.items()))
        + f"\n\n  Allowed: {', '.join(ALLOWED)}")


def test_registry_keys_are_stems_not_filenames() -> None:
    """Keys carry no extension, which is what lets a png/pdf pair share one entry."""
    with_ext = sorted(k for k in FIGURE_GROUPS if k.endswith((".png", ".pdf")))
    assert not with_ext, (
        "Registry keys must be filename STEMS (no extension), so a figure saved "
        "as both .png and .pdf routes from one line:\n"
        + "\n".join(f"    {k}" for k in with_ext))


def test_no_save_site_bypasses_the_registry() -> None:
    """savefig() is reached through fig_path() and nothing else.

    The registry only decides where figures go if every save site consults it.
    A lingering `os.path.join(FIG_DIR, "...")` would put a file straight into
    the output root, ungrouped, and every test above would still pass.
    """
    with open(FIGURES_PATH, encoding="utf-8") as fh:
        text = fh.read()
    tree = ast.parse(text)
    lines = text.splitlines()

    # fig_path() itself is of course allowed to join FIG_DIR — that is its job.
    fig_path_def = next(n for n in ast.walk(tree)
                        if isinstance(n, ast.FunctionDef) and n.name == "fig_path")
    inside_fig_path = range(fig_path_def.lineno, (fig_path_def.end_lineno or 0) + 1)

    offenders: list[str] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "join"):
            continue
        if node.lineno in inside_fig_path:
            continue
        if any(isinstance(a, ast.Name) and a.id == "FIG_DIR" for a in node.args):
            src_line = lines[node.lineno - 1].strip()
            offenders.append(f"line {node.lineno}: {src_line[:100]}")

    assert not offenders, (
        "os.path.join(FIG_DIR, ...) outside fig_path() — these bypass the "
        "registry and land in the output root:\n"
        + "\n".join(f"    {o}" for o in offenders)
        + "\n\n  Route the save site through fig_path(filename).")

def test_tabular_columns_reads_a_csv_with_a_leading_comment_block(tmp_path) -> None:
    """A CSV that documents itself in a leading comment block is still readable.

    THE PROPERTY THIS PINS. `_tabular_columns` backs the figure-input contract:
    it reports which declared columns an artefact does not have. Read without
    `comment="#"`, the first comment line becomes the header and EVERY real
    column reads as absent -- so a self-documenting artefact makes its consumers
    look stale when nothing is wrong. That is not hypothetical: it took out all
    twelve Part E figures on 2026-08-23, because threshold_h3_hls_set.csv opens
    with the block carrying the outer-hull / measure / component-count
    definitions.
    """
    csv = tmp_path / "documented.csv"
    csv.write_text(
        "# documented.csv - a table that explains itself before the header.\n"
        "# second comment line, because real header blocks are multi-line.\n"
        "alpha,beta_pp,n_components\n"
        "0.5,1.25,3\n",
        encoding="utf-8")

    assert FIG._tabular_columns(str(csv)) == {"alpha", "beta_pp", "n_components"}

    # and the un-commented read is what the amendment fixed: it finds none of
    # them, which is why the assertion above is worth pinning.
    import pandas as pd
    naive = set(pd.read_csv(csv, nrows=0).columns)
    assert "alpha" not in naive


def test_tabular_columns_still_reads_a_plain_csv(tmp_path) -> None:
    """The amendment must not change the ordinary case, which is every other
    source: of the 361 tracked CSVs under output/ and data/, only the two HLS
    set tables carry a comment header block.
    """
    csv = tmp_path / "plain.csv"
    csv.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
    assert FIG._tabular_columns(str(csv)) == {"a", "b", "c"}
