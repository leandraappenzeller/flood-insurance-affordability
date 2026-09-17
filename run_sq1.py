"""
RUN_SQ1.PY — run the SQ1 chain, in order, for one income basis
============================================================================
PURPOSE
-------
One command that runs the SQ1 script family in dependency order and stops at the
first failure, so a reproduction does not depend on remembering the order or
noticing that step three printed an error and step four used its stale output.

SCOPE — THE SQ1 CHAIN ONLY
--------------------------
    07  ACS x NFIP match            (both bases; it writes one set per basis)
    09  primary analysis            --income-basis
    09b robustness battery          --income-basis
    09c FIAR x coverage-response    B19013 only (see below)
    09d benchmark appendix          B19013 only (see below)
    09e income-basis comparison     needs BOTH bases' tract files

03b and 03c are included only if those files exist; they are diagnostics that
feed nothing here, so they are run first and their absence is not an error.

Nothing outside SQ1 is run. 00-06 are data acquisition and filtering (slow, and
network-dependent for 04); 08 and 10-15 belong to other research questions or
serve all of them (figures, case studies, national context). This runner
deliberately does not know about them.

09c AND 09d ARE B19013-ONLY, BY DESIGN
--------------------------------------
Both write to fixed paths with no basis in the name, and both declare
ANALYSIS_INCOME_BASIS = "B19013" and assert the tract file matches it. Running
them under --income-basis B25119_owner would either overwrite the B19013 results
with owner-occupied ones under the same filenames, or fail the assertion. They
are therefore SKIPPED, with a printed reason, for any other basis.

09e needs BOTH bases' tract files, so it is skipped with a printed reason until
the other basis has been run.

STALENESS
---------
A stage is SKIPPED when all of its declared outputs are newer than all of its
declared inputs, unless --force. The check is a convenience, not a guarantee:
it compares modification times, so editing a source file does not by itself make
a stage stale. --force is the honest default for a reproduction run, and
--check-only prints the plan without running anything.

RUN
---
    python run_sq1.py                                  (B19013, the analysis)
    python run_sq1.py --income-basis B25119_owner      (the inspection basis)
    python run_sq1.py --force                          (ignore staleness)
    python run_sq1.py --check-only                     (print the plan only)
    python run_sq1.py --allow-dirty                    (pass through to stages)

A full reproduction of both bases is two invocations, in this order:

    python run_sq1.py --income-basis B19013  --force
    python run_sq1.py --income-basis B25119_owner --force
    python run_sq1.py --income-basis B19013  --force   # 09e, now that both exist

THIS FILE MAY NEVER
-------------------
  * compute a statistic, or read an analysis artefact for anything but its
    modification time;
  * continue past a non-zero exit;
  * add a stage outside the SQ1 chain.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(REPO_ROOT, "src")

# 07 prints a U+2713 in its vintage-orphan diagnostic. On Windows a piped stdout
# defaults to cp1252 and the run dies on the encode rather than on the data, so
# every child is given a UTF-8 stdout. Without this, `python run_sq1.py > log`
# fails at stage one for a reason that has nothing to do with the analysis.
CHILD_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}

BASES = ("B19013", "B25119_owner")
DEFAULT_BASIS = "B19013"

# Where each basis writes, mirroring sq1_core.basis_paths(). Duplicated here on
# purpose: this runner must not import the analysis modules, because importing
# them to plan a run is how a runner ends up depending on the thing it runs.
TREE = {"B19013": "output/tables/sq1", "B25119_owner": "output/tables/sq1_B25119"}


class Stage:
    """One script, what it consumes, what it produces, and when it applies."""

    def __init__(self, name, script, args=(), inputs=(), outputs=(),
                 bases=BASES, optional=False, needs_both_bases=False, note=""):
        self.name = name
        self.script = script
        self.args = tuple(args)
        self.inputs = tuple(inputs)
        self.outputs = tuple(outputs)
        self.bases = tuple(bases)
        self.optional = optional            # skip silently if the file is absent
        self.needs_both_bases = needs_both_bases
        self.note = note


def stages(basis: str) -> list[Stage]:
    """The chain for *basis*, in dependency order."""
    tree = TREE[basis]
    proc = "data/processed"
    other = [b for b in BASES if b != basis][0]
    return [
        Stage("03b diagnostic", "03b_counting_unit_diagnostic.py", optional=True,
              note="counting-unit diagnostic; feeds nothing in this chain"),
        Stage("03c cohorts", "03c_rate_generation_cohorts.py", optional=True,
              note="rate-generation cohorts; feeds nothing in this chain"),
        Stage("07 ACSxNFIP match", "07_acs_nfip_match.py",
              inputs=[f"{proc}/nfip_sfh_analysis.parquet",
                      f"{proc}/acs_analysis_{{year}}.parquet"],
              outputs=[f"{proc}/matched_tract_{basis}_{{year}}.parquet"],
              note="writes one matched set per basis in a single run"),
        Stage("09 primary", "09_SQ1_national.py",
              args=["--income-basis", basis],
              inputs=[f"{proc}/matched_tract_{basis}_{{year}}.parquet"],
              outputs=[f"{proc}/fiar_tract_{basis}_{{year}}.parquet",
                       f"{tree}/sq1_primary_manifest.json"]),
        Stage("09b robustness", "09b_SQ1_robustness.py",
              args=["--income-basis", basis],
              inputs=[f"{proc}/fiar_tract_{basis}_{{year}}.parquet",
                      f"{tree}/sq1_primary_manifest.json"],
              outputs=[f"{tree}/sq1_robustness_manifest.json"]),
        Stage("09c response link", "09c_FIAR_response_link.py",
              bases=("B19013",),
              inputs=[f"{proc}/fiar_tract_B19013_{{year}}.parquet"],
              # D-RULE move (2026-08-02): 09c's results are under output/tables/.
              outputs=["output/tables/sq1/response/fiar_response_gradient.csv",
                       "output/tables/sq1/response/fiar_response_association.csv"],
              note="B19013 only: writes fixed paths with no basis in the name"),
        Stage("09d appendix", "09d_benchmark_appendix.py",
              bases=("B19013",),
              inputs=[f"{proc}/fiar_tract_B19013_{{year}}.parquet",
                      "output/tables/sq1/sq1_robustness_manifest.json"],
              outputs=["output/tables/sq1/appendix/sq1_choi_appendix_manifest.json"],
              note="B19013 only: the appendix describes its numbers as that basis"),
        Stage("09e basis comparison", "09e_income_basis_comparison.py",
              bases=("B19013",), needs_both_bases=True,
              inputs=[f"{proc}/fiar_tract_B19013_{{year}}.parquet",
                      f"{proc}/fiar_tract_{other}_{{year}}.parquet"],
              outputs=["output/tables/sq1/sq1_income_basis_manifest.json"],
              note="needs BOTH bases' tract files"),
    ]


def _expand(patterns: tuple[str, ...], years: tuple[int, ...]) -> list[str]:
    """Absolute paths, expanding the {year} placeholder."""
    out: list[str] = []
    for pat in patterns:
        if "{year}" in pat:
            out += [os.path.join(REPO_ROOT, pat.format(year=y)) for y in years]
        else:
            out.append(os.path.join(REPO_ROOT, pat))
    return out


def is_stale(stage: Stage, years: tuple[int, ...]) -> tuple[bool, str]:
    """Whether *stage* needs to run, and why.

    Stale when an output is missing, or when any input is newer than the oldest
    output. Modification times only — see the module docstring; this is a
    convenience, not a guarantee.
    """
    outs = _expand(stage.outputs, years)
    ins = _expand(stage.inputs, years)
    if not outs:
        return (True, "no declared outputs to compare")
    missing = [o for o in outs if not os.path.exists(o)]
    if missing:
        return (True, f"{len(missing)} declared output(s) missing")
    present_ins = [i for i in ins if os.path.exists(i)]
    if not present_ins:
        return (False, "outputs present; no declared input found to compare")
    newest_in = max(os.path.getmtime(i) for i in present_ins)
    oldest_out = min(os.path.getmtime(o) for o in outs)
    if newest_in > oldest_out:
        return (True, "an input is newer than an output")
    return (False, "outputs are newer than every input")


def tract_file_exists(basis: str, years: tuple[int, ...]) -> bool:
    return all(os.path.exists(os.path.join(
        REPO_ROOT, "data", "processed", f"fiar_tract_{basis}_{y}.parquet"))
        for y in years)


def tracked_dirty_paths() -> list[str]:
    """Tracked files with uncommitted modifications, project-relative.

    Untracked files are deliberately NOT reported: every SQ1 stage writes into
    gitignored data/ as well, and an untracked artefact there is the normal
    state of a working run. What matters is a TRACKED write, because that is
    what the next stage's clean-tree guard will refuse to run past.
    """
    proc = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                          cwd=REPO_ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        return []
    return [line[3:].strip() for line in proc.stdout.splitlines() if line.strip()]


def _stop_for_commit(stage: Stage, dirty: list[str], basis: str) -> None:
    """Explain the stop, name the files, and print the two commands to resume.

    WHY THE RUNNER STOPS RATHER THAN CONTINUING (author decision A-P7a).
    Every stage refuses to run on a dirty working tree unless told otherwise,
    because an artefact produced from uncommitted code corresponds to no commit
    and cannot support a reproducibility claim. Since the D-RULE move, SQ1
    stages write TRACKED results (output/tables/...), so a completed stage
    leaves the tree dirty and the next stage's guard is right to refuse.

    The two ways to make the chain run straight through are both excluded on
    purpose: auto-committing would put the runner in charge of the project's
    commit history, and defaulting to --allow-dirty would disable the guard
    that makes the provenance claim true. So the runner stops HERE, where the
    state is clean and understood, and hands back the exact commands.
    """
    print()
    print("=" * 78)
    print(f"STOPPING after [{stage.name}] — it wrote tracked files.")
    print("=" * 78)
    print("This is the intended workflow, not a failure. The next stage's "
          "clean-tree")
    print("guard would refuse to run, and it would be right to: an artefact "
          "built from")
    print("an uncommitted tree corresponds to no commit.")
    print()
    print(f"{len(dirty)} tracked path(s) changed:")
    for pth in dirty[:20]:
        print(f"    {pth}")
    if len(dirty) > 20:
        print(f"    ... and {len(dirty) - 20} more")
    print()
    print("Commit them, then resume:")
    print(f'    git add -A && git commit -m "sq1: {stage.name} outputs"')
    print(f"    python run_sq1.py --income-basis {basis}")
    print()
    print("(The resume command skips every stage that is already up to date, "
          "so it")
    print(" continues from here rather than starting again.)")


def run_stage(stage: Stage, extra: list[str]) -> tuple[int, float]:
    cmd = [sys.executable, os.path.join("src", stage.script), *stage.args, *extra]
    started = time.time()
    proc = subprocess.run(cmd, cwd=REPO_ROOT, env=CHILD_ENV)
    return (proc.returncode, time.time() - started)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the SQ1 chain in order for one income basis.")
    parser.add_argument("--income-basis", choices=BASES, default=DEFAULT_BASIS)
    parser.add_argument("--force", action="store_true",
                        help="run every stage regardless of staleness")
    parser.add_argument("--check-only", action="store_true",
                        help="print the plan and exit without running anything")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="passed through to every stage that accepts it; the "
                             "stages refuse to run on a dirty working tree without it")
    parser.add_argument("--years", type=int, nargs="+", default=[2023, 2024],
                        help="analysis years, for the staleness check only")
    args = parser.parse_args()

    years = tuple(args.years)
    basis = args.income_basis
    extra = ["--allow-dirty"] if args.allow_dirty else []

    print("=" * 78)
    print(f"SQ1 chain — income basis {basis}")
    print("=" * 78)

    plan = stages(basis)
    results: list[tuple[str, str, float]] = []
    total = time.time()

    for stage in plan:
        script_path = os.path.join(SRC, stage.script)

        if stage.optional and not os.path.exists(script_path):
            results.append((stage.name, "absent (optional)", 0.0))
            continue
        if not os.path.exists(script_path):
            print(f"\n[{stage.name}] MISSING: src/{stage.script}")
            return 1
        if basis not in stage.bases:
            reason = stage.note or f"not applicable to {basis}"
            print(f"\n[{stage.name}] skipped — {reason}")
            results.append((stage.name, "skipped (basis)", 0.0))
            continue
        if stage.needs_both_bases:
            other = [b for b in BASES if b != basis][0]
            if not tract_file_exists(other, years):
                print(f"\n[{stage.name}] skipped — {stage.note}; "
                      f"fiar_tract_{other}_* not found. Run "
                      f"`python run_sq1.py --income-basis {other}` first.")
                results.append((stage.name, "skipped (needs both bases)", 0.0))
                continue

        stale, why = is_stale(stage, years)
        if not stale and not args.force:
            print(f"\n[{stage.name}] up to date — {why} (use --force to re-run)")
            results.append((stage.name, "up to date", 0.0))
            continue

        if args.check_only:
            print(f"\n[{stage.name}] WOULD RUN — {why}")
            results.append((stage.name, "would run", 0.0))
            continue

        print(f"\n{'-' * 78}\n[{stage.name}] running src/{stage.script} "
              f"{' '.join(stage.args)} — {why}\n{'-' * 78}")
        code, secs = run_stage(stage, extra)
        if code != 0:
            print(f"\n[{stage.name}] FAILED with exit code {code} after {secs:.1f}s.")
            print("Stopping: a later stage would read this stage's stale output.")
            results.append((stage.name, f"FAILED ({code})", secs))
            _summary(results, time.time() - total, basis)
            return code
        results.append((stage.name, "ok", secs))

        # A-P7(a): stop cleanly the moment a stage has dirtied the tree.
        # --allow-dirty means the author has already accepted that the
        # outputs correspond to no commit, so the stop does not apply.
        if not args.allow_dirty:
            dirty = tracked_dirty_paths()
            if dirty:
                _stop_for_commit(stage, dirty, basis)
                _summary(results, time.time() - total, basis)
                return 0

    _summary(results, time.time() - total, basis)
    return 0


def _summary(results, total: float, basis: str) -> None:
    print(f"\n{'=' * 78}\nSummary — income basis {basis}\n{'=' * 78}")
    print(f"  {'Stage':<26} {'Status':<28} {'Runtime':>9}")
    for name, status, secs in results:
        secs_s = f"{secs:8.1f}s" if secs else "        -"
        print(f"  {name:<26} {status:<28} {secs_s:>9}")
    print(f"\n  Total: {total:.1f}s")


if __name__ == "__main__":
    sys.exit(main())
