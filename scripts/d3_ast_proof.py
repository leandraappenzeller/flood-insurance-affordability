"""
scripts/d3_ast_proof.py - D3: a file was reordered and re-documented, not changed
==================================================================================
READ-ONLY. For each FILE given (a path under src/), compares the working tree
with the same file at the anchor commit (git show ANCHOR:src/FILE):

  A  every def/class AST (any nesting level is inside its top-level node)
     identical with ALL docstrings stripped, after the approved string-literal
     edits of that file are applied in reverse, minus the approved deletions
  B  the same with docstrings KEPT, except the docstrings listed in
     DOCSTRING_EDITS[file] (module docstring always excluded)
  C  the top-level NON-def statements (imports, constants, globals, the main
     guard; module docstring excluded) identical and in the same order, after
     the reverse string edits, minus approved non-def deletions
  D  every deleted def/class has zero references in src/, tests/, scripts/
     at the working tree (AST names/attributes and code text)

Comments are not in the AST; banner and comment edits are reviewed in the diff.
Exit 0 and "D3 AST PROOF: PASS ..." last, or exit 1 and "... FAIL ...".

The approved lists are the record of what D3 changed beyond order. Every
entry traces to the author's WEITER of the batch that added it.
"""

from __future__ import annotations

import argparse
import ast
import io
import os
import re
import subprocess
import sys
import tokenize

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANCHOR = "5f60330"

# file -> qualified names (dotted: "Class.method") whose docstring was edited
DOCSTRING_EDITS: dict[str, tuple[str, ...]] = {
    "nfip_universes.py": ("_occupancy_sql", "explore_filter_clauses",
                          "failure_flag_sql", "rule_set"),
    "core_geo.py": ("_read_ct_universes", "ct_tract_map"),
    "core_io.py": ("RunContext", "assert_not_primary_tree", "primary_input",
                   "primary_reads_extra", "provenance_block"),
    "sq1_core.py": ("fiar_formula", "BasisSpec", "basis_spec_from_manifest",
                    "compute_fiar_ratios", "county_block_bootstrap", "spearman_rho",
                    "valid_draws", "benchmark_effect_sizes",
                    "benchmark_inferential_status", "benchmark_verdict_directional",
                    "validate_fiar_frame"),
    "sq2_core.py": ("in_force_sql", "aggregate_outcome_year",
                    "aggregate_outcome_year_ct_harmonised", "rollup_cache",
                    "cluster_bootstrap_ci", "mwu_normal_approx", "holm_pvalues",
                    "print_comparison"),
    "07b_tract_units.py": ("read_unit_files", "add_means", "censoring_caps",
                           "_pass_record"),
}
# file -> (qualified def name or "<module>", old literal, new literal)
STRING_EDITS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "core_geo.py": (
        ("build_ct_tract_map",
         ". The Census inputs have changed shape; re-derive the diagnostic in "
         "output/tables/geography_diagnostics/connecticut/ before changing this "
         "constant.",
         ". The Census inputs have changed shape; re-check that the 2020 and 2022 "
         "tract-code sets are still identical and unique before changing this "
         "constant."),
    ),
    "core_io.py": (
        ("RunContext.years",
         "; exactly two are required. Sixty sites in the pipeline read "
         "min(YEARS)/max(YEARS) as 'baseline' and 'current' and are not "
         "defined for a third year.",
         "; exactly two are required. The pipeline reads "
         "min(YEARS)/max(YEARS) as 'baseline' and 'current' at many sites, "
         "none of them defined for a third year."),
        ("require_primary_run",
         "; see docs/decisions_sq4.md D-J",
         "; see PASS-1 in docs/decisions_sq1.md"),
    ),
    "07b_tract_units.py": (
        ("main",
         "; the two runs must share y0 exactly (PASS-1 ruling 1). Re-run 00 and "
         "03 in the pass.",
         "; the two runs must share y0 exactly (PASS-1, finding F-46). Re-run 00 "
         "and 03 in the pass."),
    ),
}
# file -> top-level def/class names deleted
DELETED_DEFS: dict[str, tuple[str, ...]] = {
    "core_geo.py": ("vintage_topology_of",),
    "core_io.py": ("text_columns", "RunContext.as_manifest_block"),
}


def _git_show(repo: str, anchor: str, rel: str) -> str:
    return subprocess.run(["git", "show", f"{anchor}:{rel}"], cwd=repo, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def _is_doc(stmt: ast.stmt) -> bool:
    return (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str))


def _walk_defs(node: ast.AST, prefix: str = ""):
    """(qualname, node) for every def/class inside *node*, depth-first."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            q = f"{prefix}{child.name}"
            yield q, child
            yield from _walk_defs(child, q + ".")
        else:
            yield from _walk_defs(child, prefix)


def _reverse_strings(node: ast.AST, qual_top: str, edits) -> int:
    """Replace approved NEW literals by OLD inside the def they belong to."""
    hits = 0
    scopes = [(qual_top, node)] + [(f"{qual_top}.{q}", n) for q, n in _walk_defs(node)] \
        if qual_top != "<module>" else [("<module>", node)]
    for where, old, new in edits:
        for q, n in scopes:
            if q != where:
                continue
            for c in ast.walk(n):
                if isinstance(c, ast.Constant) and c.value == new:
                    c.value = old
                    hits += 1
    return hits


def _dump(node: ast.AST, strip: str, keep_doc_for: set[str], qual_top: str) -> str:
    n = ast.parse(ast.unparse(node)).body[0]
    targets = [(qual_top, n)] + [(f"{qual_top}.{q}", c) for q, c in _walk_defs(n)] \
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else []
    for q, c in targets:
        drop = strip == "all" or (strip == "listed" and q in keep_doc_for)
        if drop and c.body and _is_doc(c.body[0]):
            c.body = c.body[1:] or [ast.Pass()]
    return ast.dump(n, include_attributes=False)


def _split(text: str, rel: str, edits, reverse: bool):
    body = ast.parse(text).body
    if body and _is_doc(body[0]):
        body = body[1:]
    applied = 0
    if reverse:
        for node in body:
            q = node.name if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else "<module>"
            mine = [e for e in edits if e[0] == q or e[0].startswith(q + ".")]
            if q == "<module>":
                mine = [e for e in edits if e[0] == "<module>"]
            applied += _reverse_strings(node, q, mine)
    defs = {n.name: n for n in body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    rest = [n for n in body if not isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    return defs, rest, applied


def _code_text(path: str) -> str:
    """The file with comments and string tokens blanked (code text only)."""
    src = open(path, encoding="utf-8", errors="replace").read()
    out = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type not in (tokenize.COMMENT, tokenize.STRING):
                out.append(tok.string)
    except (tokenize.TokenError, IndentationError):
        return src
    return " ".join(out)


def _references(repo: str, name: str) -> list[str]:
    hits = []
    pat = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])")
    for d in ("src", "tests", "scripts"):
        for dp, dns, fs in os.walk(os.path.join(repo, d)):
            dns[:] = [x for x in dns if x != "__pycache__"]
            for f in fs:
                if f.endswith(".py"):
                    p = os.path.join(dp, f)
                    if pat.search(_code_text(p)):
                        hits.append(os.path.relpath(p, repo).replace(os.sep, "/"))
    return hits


def prove(repo: str, anchor: str, rel: str) -> tuple[bool, str]:
    base = os.path.basename(rel)
    old_text = _git_show(repo, anchor, rel)
    new_text = open(os.path.join(repo, rel), encoding="utf-8").read()
    s_edits = STRING_EDITS.get(base, ())
    d_edits = set(DOCSTRING_EDITS.get(base, ()))
    deleted = set(DELETED_DEFS.get(base, ()))

    old_defs, old_rest, _ = _split(old_text, rel, (), False)
    new_defs, new_rest, applied = _split(new_text, rel, s_edits, True)
    fails: list[str] = []
    if applied < len(s_edits):
        fails.append(f"only {applied} of {len(s_edits)} approved string edits found")
    for name in sorted(deleted):
        top, _, member = name.partition(".")
        if member:                        # a method / nested def of a top-level class
            cls = old_defs.get(top)
            hit = [c for c in (cls.body if cls else [])
                   if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                   and c.name == member]
            if not hit:
                fails.append(f"approved deletion {name} not in the anchor file")
            else:
                cls.body = [c for c in cls.body if c is not hit[0]]
            if top in new_defs and any(
                    isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                    and c.name == member for c in new_defs[top].body):
                fails.append(f"approved deletion {name} still defined")
        else:
            if name not in old_defs:
                fails.append(f"approved deletion {name} not in the anchor file")
            if name in new_defs:
                fails.append(f"approved deletion {name} still defined")
        refs = _references(repo, member or name)
        if refs:
            fails.append(f"D: deleted {name} still referenced in {', '.join(refs)}")
    old_keep = {k: v for k, v in old_defs.items() if k not in deleted}

    for label, strip in (("A", "all"), ("B", "listed")):
        o = {k: _dump(v, strip, d_edits, k) for k, v in old_keep.items()}
        n = {k: _dump(v, strip, d_edits, k) for k, v in new_defs.items()}
        for k in sorted(o.keys() - n.keys()):
            fails.append(f"{label}: missing {k}")
        for k in sorted(n.keys() - o.keys()):
            fails.append(f"{label}: added {k}")
        for k in sorted(o.keys() & n.keys()):
            if o[k] != n[k]:
                fails.append(f"{label}: changed {k}")
    o_c = [ast.dump(s, include_attributes=False) for s in old_rest]
    n_c = [ast.dump(s, include_attributes=False) for s in new_rest]
    if o_c != n_c:
        i = next((j for j, (x, y) in enumerate(zip(o_c, n_c)) if x != y), min(len(o_c), len(n_c)))
        fails.append(f"C: non-def sequence differs at position {i} (old {len(o_c)}, new {len(n_c)})")

    for f in fails:
        print(f"  FAIL {base}: {f}")
    for q in sorted(d_edits):
        print(f"  docstring edit  {base}: {q}")
    for q, old, new in s_edits:
        print(f"  string edit     {base}: {q}: {old[:60]!r} -> {new[:60]!r}")
    for name in sorted(deleted):
        print(f"  deleted         {base}: {name}")
    verdict = "FAIL" if fails else "PASS"
    line = (f"D3 AST PROOF {base}: {verdict} - {len(new_defs)} defs, {len(n_c)} non-defs, "
            f"{len(deleted)} deletion(s), {len(d_edits)} docstring edit(s), "
            f"{len(s_edits)} string edit(s)")
    print(line)
    return not fails, line


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("files", nargs="+", help="paths relative to the repo, e.g. src/core_io.py")
    ap.add_argument("--anchor", default=ANCHOR)
    ap.add_argument("--repo", default=REPO)
    a = ap.parse_args()
    ok = True
    for rel in a.files:
        ok &= prove(a.repo, a.anchor, rel.replace("\\", "/"))[0]
    print(f"D3 AST PROOF: {'PASS' if ok else 'FAIL'} - {len(a.files)} file(s) against {a.anchor}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
