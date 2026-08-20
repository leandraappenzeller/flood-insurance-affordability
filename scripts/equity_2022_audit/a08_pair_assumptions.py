"""
A08 — the repository-wide pair-assumption inventory (brief section 8).

Scans the LIVE post-Equity-reconstruction source tree for every place the
analysis pair is expressed, and classifies each site.

CLASSES
-------
PAIR-SAFE            derives from YEARS in a way that is correct for ANY
                     two-element YEARS, including [2022, 2023].
YEAR-LOOP-SAFE       iterates YEARS; correct for any length.
TWO-YEAR-ONLY        assumes exactly two analysis years — correct for a pair,
                     wrong or inert for three.
THREE-YEAR-UNSAFE    uses min/max(YEARS) (or YEARS[0]/[-1]) as "the pair", so a
                     three-element YEARS silently redefines the interval.
HARD-CODED-2024      a literal 2023/2024 that is not derived from YEARS.
DISPLAY-ONLY         a literal year in a docstring, comment, label or filename
                     that no computation reads.
UNKNOWN              not classified; must be resolved by reading, never guessed.

A site can be BOTH pair-safe and three-year-unsafe — that is the central point
of the brief's section 3, and the two columns are therefore separate.
"""
from __future__ import annotations

import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

SRC = os.path.join(A.REPO_ROOT, "src")

PATTERNS: dict[str, re.Pattern] = {
    "min(YEARS)": re.compile(r"\bmin\(YEARS\)"),
    "max(YEARS)": re.compile(r"\bmax\(YEARS\)"),
    "YEARS[index]": re.compile(r"\bYEARS\[\s*-?\d+\s*\]"),
    "sorted(YEARS)": re.compile(r"\bsorted\(YEARS\)"),
    "len(YEARS)": re.compile(r"\blen\(YEARS\)"),
    "for-in-YEARS": re.compile(r"\bfor\s+\w+\s+in\s+(?:list\()?YEARS"),
    "literal-2023-or-2024-assignment": re.compile(
        r"^\s*[A-Za-z_][A-Za-z0-9_]*(?:\s*:\s*[A-Za-z_\[\], ]+)?\s*=\s*20(?:22|23|24)\b"),
}

# The stages that are ON the 2022 extension path, i.e. the ones a [2022, 2023]
# run actually executes. Everything else is inventoried but marked off-path.
ON_PATH = {
    "00_nfip_data_load.py", "01_nfip_explore.py", "02_nfip_quality_check.py",
    "03_nfip_filters_applied.py", "04_acs_data_load.py", "04b_acs_race_load.py",
    "05_acs_quality_check.py", "06_acs_filters_applied.py",
    "07_acs_nfip_match.py", "08_NRI.py", "09_SQ1_national.py",
    "10_SQ2_indicators.py", "sq2_core.py", "core_geo.py", "core_io.py",
    "core_stats.py", "sq3_equity_core.py", "sq3_changes_core.py",
    "sq3_levels_core.py", "sq3_race_core.py", "11_SQ3_equity.py",
}

# Curated classification. Key: (file, pattern) -> (class, safe_for_22_23,
# safe_for_three_year, risk, refactor). Everything not listed here is resolved
# by the generic rules in classify() and, failing that, left UNKNOWN.
CURATED: dict[tuple[str, str], tuple[str, str, str, str, str]] = {
    ("00_nfip_data_load.py", "min(YEARS)"): (
        "PAIR-SAFE / THREE-YEAR-UNSAFE", "YES", "NO",
        "Stage 00's calendar-window pre-filter is built from min(YEARS) and "
        "max(YEARS) ONLY. For a pair that is exactly right. For YEARS = "
        "[2022, 2023, 2024] it would keep records overlapping 2022 or 2024 and "
        "silently drop a record that overlaps ONLY 2023.",
        "replace the two-branch OR with a per-year OR over all of YEARS"),
    ("00_nfip_data_load.py", "max(YEARS)"): (
        "PAIR-SAFE / THREE-YEAR-UNSAFE", "YES", "NO",
        "same site as min(YEARS) above", "same"),
    ("03_nfip_filters_applied.py", "min(YEARS)"): (
        "PAIR-SAFE", "YES", "YES",
        "POLICY_EFFECTIVE_DATE_MIN_YEAR = min(YEARS) - 1. For [2022, 2023] it "
        "resolves to 2021, which is what the 2022 snapshot needs; the trailing "
        "comment '# = 2022' is a stale annotation of the 2023/24 pair, not a "
        "constant.",
        "none required; correct the trailing comment"),
    ("10_SQ2_indicators.py", "min(YEARS)"): (
        "PAIR-SAFE / THREE-YEAR-UNSAFE", "YES", "NO",
        "Y0 = min(YEARS), Y1 = max(YEARS) — the change interval itself. Under "
        "YEARS = [2022, 2023, 2024] every indicator would become a 2022->2024 "
        "two-year change while still being labelled as the annual pair.",
        "make the change interval an explicit (y0, y1) pair object"),
    ("10_SQ2_indicators.py", "max(YEARS)"): (
        "PAIR-SAFE / THREE-YEAR-UNSAFE", "YES", "NO",
        "same site as min(YEARS) above", "same"),
    ("07_acs_nfip_match.py", "YEARS[index]"): (
        "PAIR-SAFE / THREE-YEAR-UNSAFE", "YES", "NO",
        "y0, y1 = YEARS[0], YEARS[-1] in the cross-year minimum-policy rescue. "
        "Correct for a pair; under three years it would rescue across the outer "
        "interval only.",
        "same pair object as 10"),
    ("04_acs_data_load.py", "sorted(YEARS)"): (
        "TWO-YEAR-ONLY", "YES", "NO",
        "compare_tract_coverage() returns early unless len(YEARS) == 2, so a "
        "three-year run silently loses the vintage tract-coverage comparison "
        "rather than failing.",
        "generalise to all adjacent pairs, or fail loudly"),
    ("04_acs_data_load.py", "len(YEARS)"): (
        "TWO-YEAR-ONLY", "YES", "NO", "see sorted(YEARS) above", "same"),
    ("09_SQ1_national.py", "max(YEARS)"): (
        "PAIR-SAFE / THREE-YEAR-UNSAFE", "YES", "NO",
        "PRIMARY_YEAR = max(YEARS), CONTEXT_YEAR = min(YEARS). Under "
        "[2022, 2023] SQ1's primary H1 year would become 2023, not 2024 — "
        "which is why the audit runs SQ1 in the shadow for FIAR construction "
        "only and never re-points the frozen H1 benchmark.",
        "pin SQ1's primary year explicitly rather than deriving it"),
    ("09_SQ1_national.py", "min(YEARS)"): (
        "PAIR-SAFE / THREE-YEAR-UNSAFE", "YES", "NO",
        "see max(YEARS) above", "same"),
}

GENERIC = {
    "for-in-YEARS": ("YEAR-LOOP-SAFE", "YES", "YES",
                     "iterates the configured years; correct for any length",
                     "none"),
}

# Literal-year constants resolved by reading the line, one entry per site.
# A literal 2023/2024 is NOT automatically a pair assumption: three of these
# name an EXTERNAL fact (a benchmark's publication year, a data vintage) that
# would be wrong to move with config.YEARS.
LITERAL_SITES: dict[tuple[str, int], tuple[str, str, str, str, str]] = {
    ("sq3_equity_core.py", 120): (
        "HARD-CODED-2024", "NO - needs an adapter", "NO",
        "YEAR = 2024. THE central limitation for the extension: the whole SQ3 "
        "Equity spine reads its level year from this constant, and the frame's "
        "SQL aliases the baseline columns with a literal '_2023' suffix. A "
        "[2022, 2023] equity block cannot be produced by config alone.",
        "promote YEAR/YEAR_BASE to arguments of build_equity_frame() and derive "
        "the baseline suffix from YEAR_BASE"),
    ("sq3_equity_core.py", 121): (
        "HARD-CODED-2024", "NO - needs an adapter", "NO",
        "YEAR_BASE = 2023, the change baseline. Same site as YEAR above.",
        "same"),
    ("10_SQ2_threshold.py", 264): (
        "HARD-CODED-2024", "NO - needs an adapter", "NO",
        "BASELINE_YEAR = 2023 in the SQ2 threshold stage. OFF the Equity "
        "extension path, but it would have to move for any 22->23 threshold "
        "analysis.",
        "derive from the pair object if SQ2 is ever extended"),
    ("11c_SQ3_appendix_fiar_decomposition.py", 291): (
        "HARD-CODED-2024", "NO - needs an adapter", "NO",
        "DECOMP_RISK_VINTAGE_SENSITIVITY_YEAR = 2023 in the FIAR-decomposition "
        "appendix. Appendix-only.",
        "parameterise if the appendix is extended"),
    ("13_figures.py", 8739): (
        "DISPLAY-ONLY", "YES", "YES",
        "_SQ4_YEAR = 2024 selects which frozen SQ3 table a figure reads; it "
        "labels and locates an artefact rather than defining an analysis year.",
        "none for the audit"),
    ("15_nfip_long_run_policy_count.py", 221): (
        "EXTERNAL-CONSTANT", "YES", "YES",
        "VINTAGE_BRIDGE_YEAR = 2024 is the year at which the local extract and "
        "the OpenFEMA API series are spliced. It is a property of the DATA "
        "SOURCES, not of the analysis pair, and must NOT follow config.YEARS.",
        "none"),
    ("sq1_core.py", 426): (
        "EXTERNAL-CONSTANT", "YES", "YES",
        "CHOI_BENCHMARK_YEAR = 2024 is the year of an external published "
        "benchmark. Moving it with config.YEARS would misattribute someone "
        "else's result.",
        "none"),
}

# len(YEARS) in a figure LAYOUT expression (bar widths, subplot counts) adapts
# to any number of years and gates nothing.
FIGURE_LAYOUT = re.compile(
    r"bar_(?:width|height)|plt\.subplots|figsize|offset\s*=|len\(YEARS\)\s*==\s*1")


def classify(fname: str, pattern: str, line: str,
             line_no: int = 0) -> tuple[str, str, str, str, str]:
    if (fname, line_no) in LITERAL_SITES:
        return LITERAL_SITES[(fname, line_no)]
    if (fname, pattern) in CURATED:
        return CURATED[(fname, pattern)]
    if pattern == "len(YEARS)" and FIGURE_LAYOUT.search(line):
        return ("YEAR-LOOP-SAFE", "YES", "YES",
                "figure layout arithmetic: adapts to any number of years and "
                "gates no computation", "none")
    if pattern in GENERIC:
        return GENERIC[pattern]
    if pattern == "literal-2023-or-2024-assignment":
        return ("UNKNOWN", "UNKNOWN", "UNKNOWN",
                "a literal analysis year assigned to a module constant, not yet "
                "resolved by reading — add it to LITERAL_SITES rather than "
                "guessing what it controls", "")
    if pattern in ("min(YEARS)", "max(YEARS)", "YEARS[index]", "sorted(YEARS)"):
        return ("PAIR-SAFE / THREE-YEAR-UNSAFE", "YES", "NO",
                "derives the interval from the extremes of YEARS: right for a "
                "pair, silently wrong for three years",
                "use an explicit pair object")
    if pattern == "len(YEARS)":
        return ("TWO-YEAR-ONLY", "YES", "NO",
                "branches on there being exactly two years", "generalise")
    return ("UNKNOWN", "UNKNOWN", "UNKNOWN",
            "not classified — resolve by reading, do not assume", "")


def enclosing_def(lines: list[str], idx: int) -> str:
    for j in range(idx, -1, -1):
        m = re.match(r"^\s*(?:async\s+)?def\s+(\w+)", lines[j])
        if m:
            return m.group(1)
        if re.match(r"^\s*class\s+(\w+)", lines[j]):
            return "class " + re.match(r"^\s*class\s+(\w+)", lines[j]).group(1)
    return "(module level)"


def main() -> None:
    A.ensure_dirs()
    rows: list[dict] = []
    for fname in sorted(f for f in os.listdir(SRC) if f.endswith(".py")):
        text = open(os.path.join(SRC, fname), encoding="utf-8").read()
        lines = text.splitlines()
        in_doc = False
        for i, line in enumerate(lines):
            # crude but sufficient docstring tracking: a line that opens or
            # closes a triple quote toggles the state.
            n_triple = line.count('"""') + line.count("'''")
            stripped = line.strip()
            is_comment = stripped.startswith("#")
            for pname, pat in PATTERNS.items():
                if not pat.search(line):
                    continue
                cls, safe22, safe3, risk, refactor = classify(fname, pname, line, i + 1)
                if in_doc or is_comment:
                    cls, safe22, safe3 = "DISPLAY-ONLY", "YES", "YES"
                    risk = "prose or comment; no computation reads it"
                    refactor = "none"
                rows.append({
                    "file": f"src/{fname}",
                    "line": i + 1,
                    "function": enclosing_def(lines, i),
                    "pattern": pname,
                    "logic": stripped[:220],
                    "on_2022_extension_path": fname in ON_PATH,
                    "current_role": ("docstring/comment" if (in_doc or is_comment)
                                     else "executable"),
                    "classification": cls,
                    "safe_for_22_23_pair": safe22,
                    "safe_for_three_year": safe3,
                    "risk": risk,
                    "future_refactor_needed": refactor,
                })
            if n_triple % 2 == 1:
                in_doc = not in_doc

    out = pd.DataFrame(rows).sort_values(["file", "line"])
    A.write_table(out, "04_pair_assumption_inventory.csv")

    print("\n  classification tally (executable sites only):")
    ex = out[out["current_role"] == "executable"]
    print(ex["classification"].value_counts().to_string())
    print("\n  executable sites NOT safe for the [2022, 2023] pair:")
    bad = ex[~ex["safe_for_22_23_pair"].astype(str).str.startswith("YES")]
    if len(bad):
        print(bad[["file", "line", "function", "classification"]].to_string(index=False))
    else:
        print("    none")
    print(f"\n  UNKNOWN sites needing manual resolution: "
          f"{int((ex['classification'] == 'UNKNOWN').sum())}")


if __name__ == "__main__":
    main()
