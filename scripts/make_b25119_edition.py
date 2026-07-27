"""Generate the B25119 editions of the SQ1 primary and robustness scripts.

Each edition is a copy of its B19013 twin with a SMALL, ENUMERATED delta:
the income-basis block, the output tree, the log/manifest names, and the
cross-references. Every substitution asserts its expected hit count, so a
silent miss fails here rather than producing a file that quietly analyses the
wrong denominator.

Re-runnable: it always regenerates from the B19013 file, so the twins cannot
drift apart through this path.
"""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")


def transform(src_name: str, dst_name: str, subs, banner: str) -> None:
    src_path = os.path.join(SRC, src_name)
    dst_path = os.path.join(SRC, dst_name)
    s = io.open(src_path, encoding="utf-8").read()
    for old, new, expected in subs:
        n = s.count(old)
        assert n == expected, (
            f"{dst_name}: {old[:80]!r} found {n}x, expected {expected}x")
        s = s.replace(old, new)
    # Stamp the generated-file banner right after the module docstring.
    end = s.index('"""', s.index('"""') + 3) + 3
    s = s[:end] + banner + s[end:]
    io.open(dst_path, "w", encoding="utf-8", newline="").write(s)
    print(f"wrote src/{dst_name}  ({len(s.splitlines()):,} lines)")


PRIMARY_BANNER = '''

# =============================================================
# B25119 EDITION — generated from 09_SQ1_B19013.py
# =============================================================
# This file is the OWNER-OCCUPIED-INCOME twin of 09_SQ1_B19013.py. The two are
# byte-identical apart from the income-basis constants and the output tree
# below, so any difference between their results is attributable to the
# DENOMINATOR alone and to nothing else.
#
#   denominator   median_hh_income_owner (B25119_002E), owner-occupied units
#   input         data/processed/matched_tract_B25119_owner_{year}.parquet
#   tract file    data/processed/fiar_tract_B25119_owner_{year}.parquet
#   tables        output/tables/sq1_B25119/...
#
# The B19013 edition remains THE analysis: every downstream script (09c, 09d,
# 10, 11, 12, 13) reads the B19013 tract files and the output/tables/sq1/ tree.
# This edition exists to be compared against it, not to replace it.
#
# Regenerate after editing the B19013 file so the two cannot drift:
#   python scripts/make_b25119_edition.py
# =============================================================
'''

ROBUSTNESS_BANNER = '''

# =============================================================
# B25119 EDITION — generated from 09b_SQ1_robustness_B19013.py
# =============================================================
# The owner-occupied-income twin of 09b_SQ1_robustness_B19013.py, identical
# apart from the income-basis constants and the output tree. ROB2 and ROB3
# rebuild their samples through 07's own aggregate_year()/match_acs(), which
# take the denominator as a parameter, so the robustness battery itself is the
# same code running on a different income column.
#
# Reads  output/tables/sq1_B25119/primary/*.csv  (09_SQ1_B25119.py)
# Writes output/tables/sq1_B25119/robustness/*.csv
#
# Regenerate after editing the B19013 file:
#   python scripts/make_b25119_edition.py
# =============================================================
'''

# ---------------------------------------------------------------- primary
transform(
    "09_SQ1_B19013.py", "09_SQ1_B25119.py",
    [
        # --- income basis ---
        ('INCOME_BASES: tuple[str, ...] = ("B19013", "B25119_owner")',
         'INCOME_BASES: tuple[str, ...] = ("B25119_owner",)', 1),
        ('PRIMARY_INCOME_BASIS: str = "B19013"',
         'PRIMARY_INCOME_BASIS: str = "B25119_owner"', 1),
        # --- output tree: must NOT collide with the B19013 edition ---
        ('SQ1_TABLE_ROOT      = os.path.join("output", "tables", "sq1")',
         'SQ1_TABLE_ROOT      = os.path.join("output", "tables", "sq1_B25119")', 1),
        ('LOG_PATH            = os.path.join("output", "logs", "sq1_national.log")',
         'LOG_PATH            = os.path.join("output", "logs", "sq1_B25119.log")', 1),
        # --- self-references ---
        ("python src/09_SQ1_B19013.py            [--report-mode summary|full|debug]",
         "python src/09_SQ1_B25119.py            [--report-mode summary|full|debug]", 1),
        ("Run 07_ACSNFIPMatch.py before 09_SQ1_B19013.py.",
         "Run 07_ACSNFIPMatch.py before 09_SQ1_B25119.py.", 1),
    ],
    PRIMARY_BANNER,
)

# ------------------------------------------------------------- robustness
transform(
    "09b_SQ1_robustness_B19013.py", "09b_SQ1_robustness_B25119.py",
    [
        # --- income basis ---
        ('INCOME_BASIS                = "B19013"',
         'INCOME_BASIS                = "B25119_owner"', 1),
        ('INCOME_ACS_COLUMN           = "median_hh_income"',
         'INCOME_ACS_COLUMN           = "median_hh_income_owner"', 1),
        ('INCOME_RESCUE_FROM_BRACKETS = True     # B19001 brackets estimate THIS median',
         'INCOME_RESCUE_FROM_BRACKETS = False    # B19001 is an ALL-household\n'
         '                                       # distribution; it does not estimate an\n'
         '                                       # owner-occupied median. 07 falls back to\n'
         '                                       # the area-weighted average of successor\n'
         '                                       # medians, which is biased.', 1),
        # --- inputs ---
        ('ACS_RAW_INCOME_TMPL        = "acs_B19013_{year}.parquet"',
         'ACS_RAW_INCOME_TMPL        = "acs_B25119_{year}.parquet"', 1),
        ('FIAR_TRACT_FILENAME_TMPL   = "fiar_tract_B19013_{year}.parquet"',
         'FIAR_TRACT_FILENAME_TMPL   = "fiar_tract_B25119_owner_{year}.parquet"', 1),
        ('UNMATCHED_TRACTS_FILENAME  = "fiar_unmatched_tracts_B19013.csv"',
         'UNMATCHED_TRACTS_FILENAME  = "fiar_unmatched_tracts_B25119_owner.csv"', 1),
        # --- output tree ---
        ('SQ1_TABLE_ROOT   = os.path.join("output", "tables", "sq1")',
         'SQ1_TABLE_ROOT   = os.path.join("output", "tables", "sq1_B25119")', 1),
        ('LOG_PATH         = os.path.join("output", "logs", "sq1_robustness.log")',
         'LOG_PATH         = os.path.join("output", "logs", "sq1_robustness_B25119.log")', 1),
        # --- cross-references to the primary script it depends on ---
        ("python src/09_SQ1_B19013.py       (must succeed first)",
         "python src/09_SQ1_B25119.py       (must succeed first)", 1),
        ("Run `python src/09_SQ1_B19013.py` before this script.",
         "Run `python src/09_SQ1_B25119.py` before this script.", 1),
        ("run 09_SQ1_B19013.py first.", "run 09_SQ1_B25119.py first.", 1),
    ],
    ROBUSTNESS_BANNER,
)
