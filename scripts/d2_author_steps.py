"""d2_author_steps.py - the D2 author steps on tests/ files

PURPOSE   Exact-match edits the author ran for D2: switch the _D2_2026_10
          ledger entries on, retire them, and re-measure the two
          pass-invariance pins D2 moved.
INPUTS    tests/test_sq2_regression.py; tests/test_pass_invariance.py (its
          fingerprint()); output/tables/sq1/primary/04_h1_summary_2024.csv;
          output/tables/sq2/primary/threshold_h3_summary.csv
OUTPUTS   edits tests/test_sq2_regression.py (ledger-on, ledger-retire) or
          tests/test_pass_invariance.py (repin) in place; writes nothing on a
          failed match
RUN       python scripts/d2_author_steps.py repin - from the repo root with
          FIA_PAIR unset, after a declared move of those two tables:
          re-measures their PINS entries (n_rows, n_keys, n_columns, the two
          digests, file sha256, mtime). ledger-on and ledger-retire are spent
          (retired 2026-10-01). Was C:\\cl1_runs\\d2_author_steps.py (usage
          below).
REGISTER  D2; D3.5

D2 author steps on tests/ files - exact-match edits, each must hit once.

  python C:\\cl1_runs\\d2_author_steps.py ledger-on     # LEDGER += _D2_2026_10
  python C:\\cl1_runs\\d2_author_steps.py ledger-retire # move the three entries to RETIRED
  python C:\\cl1_runs\\d2_author_steps.py repin         # re-measure the two D2 pins

Run from C:\\thesis\\Code with FIA_PAIR unset. Writes nothing on a failed match.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime

LEDGER_FILE = os.path.join("tests", "test_sq2_regression.py")
PIN_FILE = os.path.join("tests", "test_pass_invariance.py")
ANCHOR = "\n\n\ndef ledger_for(artefact: str) -> list[LedgerEntry]:"
ON_LINE = "\n\nLEDGER = LEDGER + _D2_2026_10\n"
RETIRE_BLOCK = (
    "\n\nRETIRED = RETIRED + _retire(\n"
    "    _D2_2026_10,\n"
    "    on=\"2026-10-01\",\n"
    "    reason=(\"spent: verified LIVE by test_ledger_entries_are_live after the D2 \"\n"
    "            \"re-capture (labels only, scripts/d2_label_diff.py exit 0 on every \"\n"
    "            \"stage), then realised in the SQ2 baseline re-captured the same day\"),\n"
    ")\n"
)
PINS = [
    ("output/tables/sq1/primary/04_h1_summary_2024.csv", ("research_question",)),
    ("output/tables/sq2/primary/threshold_h3_summary.csv",
     ("threshold_variable", "outcome", "specification")),
]


def read(p):
    """The file's text, line endings kept."""
    with open(p, encoding="utf-8", newline="") as fh:
        return fh.read()


def write(p, s):
    """Write *s* to *p*, line endings kept."""
    with open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write(s)


def replace_once(text, old, new, what):
    """Replace *old* by *new*, exiting unless it occurs exactly once."""
    n = text.count(old)
    if n != 1:
        sys.exit(f"ABORT {what}: expected exactly one match, found {n}")
    return text.replace(old, new)


def ledger_on():
    """Switch the _D2_2026_10 ledger entries on (refused when on or retired)."""
    t = read(LEDGER_FILE)
    nl = "\r\n" if "\r\n" in t else "\n"
    if "LEDGER = LEDGER + _D2_2026_10" in t:
        sys.exit("ABORT: ledger already on")
    # F-122: ledger-retire replaces the "on" line, so the check above cannot see a
    # retired entry; a second ledger-on would license it again.
    if re.search(r"RETIRED = RETIRED \+ _retire\(\s*_D2_2026_10,", t):
        sys.exit("ABORT: _D2_2026_10 is already retired (RETIRED = RETIRED + "
                 "_retire(_D2_2026_10, ...)); ledger-on would license it again")
    t = replace_once(t, ANCHOR.replace("\n", nl),
                     ON_LINE.replace("\n", nl) + ANCHOR.replace("\n", nl), "ledger-on")
    write(LEDGER_FILE, t)
    print("ledger on: LEDGER = LEDGER + _D2_2026_10")


def ledger_retire():
    """Move the _D2_2026_10 entries to RETIRED."""
    t = read(LEDGER_FILE)
    nl = "\r\n" if "\r\n" in t else "\n"
    t = replace_once(t, ON_LINE.replace("\n", nl), RETIRE_BLOCK.replace("\n", nl),
                     "ledger-retire")
    write(LEDGER_FILE, t)
    print("ledger retired: _D2_2026_10 -> RETIRED (2026-10-01)")


def sha256(p):
    """The sha256 hex digest of the file at *p*."""
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def repin():
    """Re-measure the two D2 PINS entries and rewrite them in place."""
    sys.path[:0] = ["tests", "src", "."]
    import test_pass_invariance as tpi  # noqa: E402
    t = read(PIN_FILE)
    for path, key in PINS:
        fp = tpi.fingerprint(path, key)
        mtime = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M:%S")
        start = t.index(f'    "{path}": _Pin(')
        m = re.compile(r'mtime_at_capture="[^"]*"\),').search(t, start)
        if m is None:
            sys.exit(f"ABORT repin: block end not found for {path}")
        end = m.end()
        block = t[start:end]
        new = block
        for field in ("n_rows", "n_keys", "n_columns"):
            new = re.sub(rf"{field}=\d+", f"{field}={fp[field]}", new, count=1)
        for field in ("columns_sha256", "values_sha256"):
            new = re.sub(rf'{field}="[0-9a-f]{{64}}"', f'{field}="{fp[field]}"', new, count=1)
        new = re.sub(r'file_sha256_at_capture="[0-9a-f]{64}"',
                     f'file_sha256_at_capture="{sha256(path)}"', new, count=1)
        new = re.sub(r'mtime_at_capture="[^"]*"', f'mtime_at_capture="{mtime}"', new, count=1)
        if new == block:
            sys.exit(f"ABORT repin: nothing changed for {path}")
        t = t[:start] + new + t[end:]
        print(path)
        print("  ", json.dumps({k: fp[k] for k in ("n_rows", "n_keys", "n_columns",
                                                  "columns_sha256", "values_sha256")}))
    write(PIN_FILE, t)
    print("pins rewritten in", PIN_FILE)


if __name__ == "__main__":
    {"ledger-on": ledger_on, "ledger-retire": ledger_retire, "repin": repin}[sys.argv[1]]()
