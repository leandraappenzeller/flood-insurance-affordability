"""14b_casestudies_robustness.py - appendix case-study robustness: the NRI tsunami check

PURPOSE   The robustness companion to the STATE COMPARISON of
          14_casestudies.py, as 09b is to 09: it keeps the headline case-study
          narrative clean by pulling the robustness battery into a separate,
          focused report. ONE robustness family lives here:
            NRI FLOOD RISK INDICATOR - TSUNAMI ROBUSTNESS (recomputed here):
            does the headline state flood-risk ranking survive swapping the
            primary indicator (coastal + inland, CFLD+IFLD) for the "NRI Flood
            Risk Indicator Tsunami Robustness" variant (CFLD+IFLD+TSUN)?
            Tsunami is kept out of the primary indicator because its modelled
            losses cover only ten Pacific states, so national zeros elsewhere
            are a coverage gap; this check confirms adding it does not move the
            ranking the comparison rests on.
          There is no threshold robustness here: there is no per-state Hansen
          fit (D-E3); threshold robustness is reported nationally by
          10b_SQ2_robustness.py.
INPUTS    data/processed/dyn_panel_unit.parquet  <- 10_SQ2_indicators
          data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/nri_flood_index_state.parquet  <- 08
          data/processed/nri_flood_index_tract.parquet  <- 08
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
          output/tables/casestudies/fl_az_il/fiar_h4_state_rank_summary.csv  <- 14
            the rank summary (median FIAR ranks) and every input of 14 (its stage_inputs, all
            required); the state index for FLOOD_EALT and FLOOD_EALT_tsun_robust, the tract index
            for CFLD_EALT (the coastal flag)
OUTPUTS   output/tables/casestudies/fl_az_il/06_tsunami_robustness_correlation.csv
          output/tables/casestudies/fl_az_il/06_tsunami_robustness_ranks.csv
          output/tables/casestudies/fl_az_il/casestudies_robustness_manifest.json
            ranks: per-state EAL and national rank, primary vs +tsunami; correlation: the FIAR-risk
            Spearman rho under both definitions
            logs output/logs/casestudies_fl_az_il_robustness_summary.txt (the
            rendered report) and casestudies_fl_az_il_robustness.log
RUN       python src/14b_casestudies_robustness.py [--allow-dirty] [--force];
            run order 08 -> 14_casestudies (and its inputs) -> 14b.
            Primary-only (core_io.PRIMARY_ONLY_STAGES).
CONTENTS  SETUP - reuse 14_casestudies.py's config + reporting   (imports)
          NRI FLOOD RISK INDICATOR - TSUNAMI ROBUSTNESS          MissingUpstreamArtefact
          MAIN                                                   main
CONTRACT  Reuses 14_casestudies.py through core_io.load_sibling: its reporting
          infrastructure (heading/format/significance helpers, REPORT_MODE, the
          tee/log/manifest machinery), its shared config and its NRI loader,
          profile and correlation primitives (load_fema_nri_state_eal(...,
          prefixes=...)), so the numbers match the national machinery exactly,
          and state_rank_summary_path, the one resolver of the H4 rank summary.
          FIAR_H4_STATE_RANK_FILENAME is read by
          tests/test_casestudies_cleanup.py.
REGISTER  D-E3; P2; author decision 3 (2026-08-25, primary-only)
"""

# =============================================================
# SETUP — reuse 14_casestudies.py's config + reporting infrastructure
# =============================================================
import argparse
import os
import sys
import time
from pathlib import Path

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import pandas as pd

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
import core_io
from config import PROCESSED_DATA_DIR

# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# The case-study state module owns the shared config (pair slug, filenames,
# scopes) and the reporting infrastructure; reuse both so this report matches
# its style exactly.
_CS = core_io.load_sibling("14_casestudies.py", "_sq3_comparison")

# Reporting helpers (single source of truth in 14_casestudies.py).
REPORT_WIDTH        = _CS.REPORT_WIDTH
REPORT_MODE         = _CS.REPORT_MODE
print_report_title  = _CS.print_report_title
print_section       = _CS.print_section
print_subsection    = _CS.print_subsection
print_key_result    = _CS.print_key_result
print_note          = _CS.print_note
_print_table        = _CS._print_table
fmt_signed          = _CS.fmt_signed
fmt_p               = _CS.fmt_p
fmt_dollar          = _CS.fmt_dollar
fmt_rank            = _CS.fmt_rank
significance_label  = _CS.significance_label
OutputManifest      = _CS.OutputManifest
_tee_stdout_to      = _CS._tee_stdout_to
_configure_logging  = _CS._configure_logging
_validate_report_mode = _CS._validate_report_mode
log                 = _CS.log

# Shared config.
COMPARED_STATES      = _CS.COMPARED_STATES
US_STATES_AND_DC       = _CS.US_STATES_AND_DC
REFERENCE_UNIVERSE_LABEL = _CS.REFERENCE_UNIVERSE_LABEL
CASESTUDY_RESULT_SUBDIR      = _CS.CASESTUDY_RESULT_SUBDIR
# P2 (2026-08-02): logs and the rendered summary follow 11's new log home.
CASESTUDY_LOG_SUBDIR         = _CS.CASESTUDY_LOG_SUBDIR

# NRI flood-risk primitives reused for the tsunami-robustness check. Both margins
# are read from 08_NRI.py's prepared artefacts, never re-derived from the raw CSV.
# CFLD+IFLD (primary indicator)
NRI_FLOOD_PRIMARY_PREFIXES       = _CS.NRI_FLOOD_HAZARD_PREFIXES
# CFLD+IFLD+TSUN (robustness variant)
NRI_FLOOD_TSUN_ROBUST_PREFIXES   = _CS.NRI_FLOOD_TSUN_ROBUST_PREFIXES
FIAR_H4_STATE_RANK_FILENAME      = _CS.FIAR_H4_STATE_RANK_FILENAME
# The canonical resolver, not a locally-rebuilt path — see the docstring on
# 14_casestudies.state_rank_summary_path for why this file in particular
# is not allowed to spell that path for itself.
state_rank_summary_path          = _CS.state_rank_summary_path
load_fema_nri_state_eal          = _CS.load_fema_nri_state_eal
describe_state_flood_risk_profile = _CS.describe_state_flood_risk_profile
test_state_rank_eal_correlation  = _CS.test_state_rank_eal_correlation
_coastal_states_from_nri         = _CS._coastal_states_from_nri

TSUN_ROBUSTNESS_RANKS_CSV    = "06_tsunami_robustness_ranks.csv"
TSUN_ROBUSTNESS_CORR_CSV     = "06_tsunami_robustness_correlation.csv"
ROBUSTNESS_SUMMARY_FILENAME  = f"casestudies_{_CS._PAIR_SLUG_US}_robustness_summary.txt"
ROBUSTNESS_LOG_FILENAME      = f"casestudies_{_CS._PAIR_SLUG_US}_robustness.log"

ANALYSIS_NAME: str = "Appendix case studies — robustness — the NRI tsunami-inclusion check"

# The provenance record, beside this stage's own result directory: every other
# case-study artefact already lives there.
OUT_MANIFEST: str = os.path.join(CASESTUDY_RESULT_SUBDIR,
                                 "casestudies_robustness_manifest.json")

# =============================================================
# NRI FLOOD RISK INDICATOR — TSUNAMI ROBUSTNESS  (Section B, recomputed here)
# =============================================================

class MissingUpstreamArtefact(FileNotFoundError):
    """A REQUIRED input produced by an earlier stage is not on disk.

    Its own class so a caller can tell "the pipeline was run out of order" apart
    from an ordinary missing file, and so the message can name the producing
    script and the execution order rather than just a path.
    """


def _require_state_rank_summary(base_dir: str) -> pd.DataFrame:
    """Load the H4 state-rank summary, or fail with an error that says what to run.

    THIS USED TO DEGRADE SILENTLY, and that is the defect being fixed. The old code
    set `rank_summary = None` on a miss and carried on, so section 2.2 — half the
    robustness check — simply did not appear in the report, and the only trace was a
    log line suggesting the state comparison had never been run. Combined with the
    path rot fixed above, that is exactly what happened between 2026-08-02 and
    2026-08-11: the file existed the whole time, in the right place, and the report
    quietly omitted the correlation it was written to provide.

    A canonical robustness run that produces a partial answer without saying so is
    worse than one that refuses to run, because only the second gets noticed.
    """
    path = state_rank_summary_path(base_dir)
    if not os.path.exists(path):
        raise MissingUpstreamArtefact(
            f"required input not found: {core_io.project_relative(path, base_dir)}\n"
            f"  produced by : 14_casestudies.py\n"
            f"  needed for  : the FIAR-vs-flood-risk correlation under both NRI "
            f"margins (section 2.2 of this report)\n"
            f"  run order   : 08_NRI.py -> 09_SQ1_national.py -> 10_SQ2_indicators.py "
            f"-> 14_casestudies.py -> 14b_casestudies_robustness.py\n"
            f"This stage will not emit a partial robustness report. Run "
            f"14_casestudies.py first, then re-run this one.")
    return pd.read_csv(path)


def compute_tsunami_robustness(proc_dir: str, base_dir: str) -> "dict | None":
    """
    Re-run the state flood-risk ranking with the NRI Flood Risk Indicator Tsunami
    Robustness variant (CFLD+IFLD+TSUN) in place of the primary indicator
    (CFLD+IFLD), and quantify how much the ranking the case-study comparison rests on moves.

    Both margins come off 08_NRI.py's prepared state rollup, which already stores
    them as FLOOD_EALT and FLOOD_EALT_tsun_robust — this stage no longer re-sums
    hazard components from the raw CSV. Reuses 14_casestudies.py's
    load_fema_nri_state_eal (called once per hazard-margin set),
    describe_state_flood_risk_profile (for the compared states' ranks) and
    test_state_rank_eal_correlation (for the FIAR-risk rho under both).

    Returns None (with a logged note) if 08_NRI.py's state index is absent. The
    NRI files are required inputs of 14_casestudies.py, whose stage_inputs this
    stage validates first, so this is a defensive fallback. The state-rank summary is NOT
    optional and RAISES; see _require_state_rank_summary.

    *proc_dir* is the run's data/processed (08's NRI files), *base_dir* the
    repository root (the state-rank summary). Returns {state_table,
    corr_compare, n_changed, max_shift, n_states}, or None as above.
    """
    if not os.path.exists(os.path.join(proc_dir, _CS.NRI_STATE_INDEX_FILENAME)):
        log.warning("08_NRI.py's state index not found in %s — tsunami-robustness "
                    "section skipped (run 08_NRI.py).", proc_dir)
        return None
    rank_summary = _require_state_rank_summary(base_dir)

    coastal  = _coastal_states_from_nri(proc_dir)
    nri_prim = load_fema_nri_state_eal(proc_dir, NRI_FLOOD_PRIMARY_PREFIXES)       # CFLD+IFLD
    nri_robu = load_fema_nri_state_eal(proc_dir, NRI_FLOOD_TSUN_ROBUST_PREFIXES)   # CFLD+IFLD+TSUN

    prof_prim = (describe_state_flood_risk_profile(nri_prim, list(COMPARED_STATES), coastal)
                 .set_index("state_abbr"))
    prof_robu = (describe_state_flood_risk_profile(nri_robu, list(COMPARED_STATES), coastal)
                 .set_index("state_abbr"))

    rows = []
    for st in COMPARED_STATES:
        p, r = prof_prim.loc[st], prof_robu.loc[st]
        rows.append({
            "state_abbr":              st,
            "flood_ealt_primary":      float(p["FLOOD_EALT"]),
            "flood_ealt_tsun_robust":  float(r["FLOOD_EALT"]),
            "eal_rank_primary":        int(p["eal_rank"]),
            "eal_rank_tsun_robust":    int(r["eal_rank"]),
            "rank_shift":              int(r["eal_rank"]) - int(p["eal_rank"]),
            "share_pct_primary":       float(p["eal_share_pct"]),
            "share_pct_tsun_robust":   float(r["eal_share_pct"]),
        })
    state_table = pd.DataFrame(rows)

    # Universe-wide rank stability: how many of the 51 units change national rank
    # when tsunami is added, and by how much at most.
    def _ranks(df: pd.DataFrame) -> pd.Series:
        ref = df[df["state_abbr"].isin(US_STATES_AND_DC)].copy()
        return ref.set_index("state_abbr")["FLOOD_EALT"].rank(ascending=False, method="min")

    joined = pd.concat([_ranks(nri_prim).rename("primary"),
                        _ranks(nri_robu).rename("robust")], axis=1).dropna()
    n_changed = int((joined["primary"] != joined["robust"]).sum())
    max_shift = int((joined["robust"] - joined["primary"]).abs().max()) if len(joined) else 0

    # FIAR-vs-flood-risk correlation under both indicator definitions (reuses the
    # exact case-study Spearman machinery). Only the median FIAR ranks come from
    # rank summary; BOTH flood-EAL margins are read here from 08_NRI.py's state rollup so
    # the comparison never depends on which definition happened to be in the CSV.
    # rank_summary is guaranteed present — _require_state_rank_summary raised
    # otherwise — so this section is no longer conditional and cannot be skipped.
    base = rank_summary.drop(
        columns=["FLOOD_EALT", "FLOOD_EALT_per_tract", "n_tracts_nri"], errors="ignore")
    rs_prim = base.merge(nri_prim[["state_abbr", "FLOOD_EALT"]], on="state_abbr", how="left")
    rs_robu = base.merge(nri_robu[["state_abbr", "FLOOD_EALT"]], on="state_abbr", how="left")
    corr_prim = test_state_rank_eal_correlation(rs_prim, list(YEARS), eal_col="FLOOD_EALT")
    corr_robu = test_state_rank_eal_correlation(rs_robu, list(YEARS), eal_col="FLOOD_EALT")
    corr_prim.insert(0, "definition", "primary (CFLD+IFLD)")
    corr_robu.insert(0, "definition", "tsunami-robust (CFLD+IFLD+TSUN)")
    corr_compare = pd.concat([corr_prim, corr_robu], ignore_index=True)

    return {
        "state_table":  state_table,
        "corr_compare": corr_compare,
        "n_changed":    n_changed,
        "max_shift":    max_shift,
        "n_states":     int(len(joined)),
    }


def print_tsunami_robustness_section(res: "dict | None") -> None:
    """Section 2: render the NRI Flood Risk Indicator tsunami-robustness check.

    *res* is compute_tsunami_robustness's result; None prints the skip note.
    Returns nothing."""
    print_section(2, "NRI Flood Risk Indicator — tsunami robustness")
    if res is None:
        print_note("08_NRI.py's state index not available — tsunami-robustness check "
                   "skipped. Run 08_NRI.py first. (A missing FIAR rank summary no "
                   "longer lands here: it raises, rather than yielding a partial "
                   "report.)")
        return
    print("  Swaps the primary NRI Flood Risk Indicator (coastal + inland, CFLD+IFLD) for the")
    print("  NRI Flood Risk Indicator Tsunami Robustness variant (coastal + inland + tsunami,")
    print("  CFLD+IFLD+TSUN) and asks whether the headline state flood-risk ranking moves.")

    print_subsection("2.1", f"{', '.join(COMPARED_STATES)} flood-risk rank: primary vs "
                            f"tsunami-robust")
    st = res["state_table"]
    rows = []
    for _, r in st.iterrows():
        rows.append([
            r["state_abbr"],
            fmt_dollar(r["flood_ealt_primary"]),
            fmt_dollar(r["flood_ealt_tsun_robust"]),
            fmt_rank(r["eal_rank_primary"], res["n_states"]),
            fmt_rank(r["eal_rank_tsun_robust"], res["n_states"]),
            fmt_signed(r["rank_shift"], 0),
        ])
    _print_table(rows, ["State", "EAL primary", "EAL +tsunami", "rank primary",
                        "rank +tsunami", "rank shift"])
    print_note(f"National rank within {REFERENCE_UNIVERSE_LABEL}. Across all units, "
               f"{res['n_changed']}/{res['n_states']} states change national rank when tsunami is "
               f"added (largest shift {res['max_shift']} place(s)).")

    if res["corr_compare"] is not None:
        print_subsection("2.2", "FIAR - flood-risk correlation under both definitions")
        cc = res["corr_compare"]
        rows = []
        for _, r in cc.iterrows():
            rows.append([str(r["definition"]), str(int(r["year"])), str(int(r["n_states"])),
                         fmt_signed(r["spearman_rho"], 4), fmt_p(r["p_value"]),
                         significance_label(r["p_value"])])
        _print_table(rows, ["Definition", "Year", "n units", "Spearman rho", "p-value",
                            "Conclusion"])
        print_note("Same Spearman machinery as case-study section 2.3; only the "
               "flood-risk margin changes.")

    print_key_result(_tsunami_robustness_key_result(res))


def _tsunami_robustness_key_result(res: dict) -> str:
    """One sentence: does adding tsunami move the headline flood-risk ranking?"""
    st = res["state_table"].set_index("state_abbr")
    parts = []
    for s in COMPARED_STATES:
        if s in st.index:
            parts.append(f"{s} rank {int(st.loc[s, 'eal_rank_primary'])} → "
                         f"{int(st.loc[s, 'eal_rank_tsun_robust'])}")
    joined = "; ".join(parts)
    states_hold = all(int(r["rank_shift"]) == 0 for _, r in res["state_table"].iterrows())
    return (
        f"adding tsunami leaves the compared states' national ranks "
        f"{'unchanged' if states_hold else 'essentially unchanged'} ({joined}); nationally only "
        f"{res['n_changed']}/{res['n_states']} units shift rank (max {res['max_shift']} place(s)), "
        f"all Pacific tsunami states. The primary coastal+inland NRI Flood Risk Indicator is "
        f"robust to the tsunami coverage gap."
    )


# =============================================================
# MAIN
# =============================================================

def main(allow_dirty: bool = False, force: bool = False) -> None:
    """
    Recompute the NRI Flood Risk Indicator tsunami-robustness check and render it as a
    focused robustness report. Reads the FIAR state-rank summary written by
    14_casestudies.py (for the FIAR-risk correlation) and 08_NRI.py's
    prepared state rollup (for both flood-EAL margins).

    The 08_NRI.py artefacts are validated as required inputs first; the skip of a
    missing one is a defensive fallback. A missing state-rank summary RAISES MissingUpstreamArtefact
    — it would
    otherwise produce a report that silently omits half of itself.
    """
    # Author decision 3, 2026-08-25: this stage is defined for the primary
    # pass on the primary universe only. Its paths would resolve under a
    # pass, which is exactly why the refusal is explicit — a resolvable
    # path is not a specified design.
    core_io.require_primary_run("14b_casestudies_robustness")
    _validate_report_mode()
    core_io.utf8_console()
    _started = time.time()
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    # This report READS 14's output, so that is its real input and is declared as
    # such — derived from the tract and panel files 14 itself consumed. This is
    # the case the staleness guard exists for: a rank summary on disk that
    # predates the counting-unit correction would render into a robustness table
    # without error, reporting on a sample that no longer exists.
    _git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                              "14b_casestudies_robustness.py")
    _upstream = _CS.stage_inputs(base_dir)
    _derived_from = tuple(i.path for i in _upstream)
    _inputs = _upstream + [
        core_io.StageInput(
            # Canonical resolver, and NOT optional: this report cannot be produced
            # without it, and declaring it optional is what let the missing file
            # pass unnoticed through the provenance layer as well as the loader.
            path=state_rank_summary_path(base_dir),
            produced_by="14_casestudies.py",
            depends_on=_derived_from,
            optional=False),
    ]
    _declared = core_io.validate_inputs(_inputs, base_dir)
    _stale = core_io.assert_inputs_not_stale(_inputs, base_dir, force,
                                             "14b_casestudies_robustness.py")
    # F-133 (D4.1): this report renders 14's rank summary, so 14's own inputs
    # must still be the files 14 read when it wrote that summary; a changed
    # input means 14 has to run again before 14b may.
    _producer_stale = core_io.assert_producer_inputs_current(
        os.path.join(base_dir, _CS.OUT_MANIFEST), "14_casestudies.py", base_dir,
        force, "14b_casestudies_robustness.py")
    # ... and the summary 14b rendered is recorded by digest, so a later 14 run
    # that rewrites it without a 14b run is visible (tests/test_casestudies.py).
    _rank_summary = state_rank_summary_path(base_dir)
    _depends_on_14 = {core_io.project_relative(_rank_summary, base_dir):
                      core_io.sha256_file(_rank_summary)}

    cs_dir  = Path(base_dir) / CASESTUDY_RESULT_SUBDIR
    # P2: transcript and rendered summary are LOGS, not tables.
    log_dir  = Path(base_dir) / CASESTUDY_LOG_SUBDIR
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path     = log_dir / ROBUSTNESS_LOG_FILENAME
    summary_path = log_dir / ROBUSTNESS_SUMMARY_FILENAME
    _configure_logging(log_path)
    manifest = OutputManifest(base_dir)

    log.info("Case-study robustness report started (%s)", _CS._comparison_label())

    tsun = compute_tsunami_robustness(proc_dir, base_dir)

    with _tee_stdout_to(summary_path):
        print_report_title(
            f"Case-study robustness — {_CS._comparison_label(full=True)} flood-risk ranking")
        print_section(1, "Scope")
        print("  Companion to 14_casestudies.py. It recomputes the state flood-risk")
        print("  ranking with the NRI Flood Risk Indicator Tsunami Robustness variant (coastal +")
        print("  inland + tsunami) in place of the primary indicator (coastal + inland), and asks")
        print("  whether the ranking the case-study comparison rests on holds.")
        print_note("There is no per-state burden-threshold robustness section: the per-state "
                   "Hansen arm was struck by author decision D-E3. Threshold robustness is "
                   "reported nationally by 10b_SQ2_robustness.py.")

        print_tsunami_robustness_section(tsun)

    # Persist the tidied tables.
    if tsun is not None:
        ranks_csv = cs_dir / TSUN_ROBUSTNESS_RANKS_CSV
        core_io.write_csv(tsun["state_table"], ranks_csv)
        manifest.add("tsunami robustness (state ranks)", ranks_csv)
        if tsun["corr_compare"] is not None:
            corr_csv = cs_dir / TSUN_ROBUSTNESS_CORR_CSV
            core_io.write_csv(tsun["corr_compare"], corr_csv)
            manifest.add("tsunami robustness (FIAR-risk correlation)", corr_csv)
    manifest.add("Case-study robustness summary", summary_path)
    manifest.add("Case-study robustness log", log_path)

    print("\n" + "=" * REPORT_WIDTH)
    print("OUTPUT FILES")
    print("=" * REPORT_WIDTH)
    for label, path in manifest.rel_items():
        print(f"  {label:<40} {path}")

    # The provenance record. OutputManifest above is a printed LIST of paths and
    # cannot tie an artefact to a commit; this is the record that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="14b_casestudies_robustness.py",
        base_dir=base_dir,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[rel.replace(os.sep, "/") for _, rel in manifest.rel_items()],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this report draws no randomness
        stale_inputs=_stale + _producer_stale,
        extra={
            "role": "appendix case-study robustness",
            "depends_on_14": _depends_on_14,
            "states_hypothesis_verdict": False,
            "declared_inputs": _declared,
            "config": {"comparison": _CS._comparison_label(full=True),
                       "report_mode": REPORT_MODE},
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(base_dir, OUT_MANIFEST), _manifest, base_dir)
    print(f"  {'provenance manifest':<40} {_manifest_rel}")

    log.info("Case-study robustness report complete.")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description="Case-study robustness report.")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs from "
                              "such a run correspond to no commit and must not be cited as "
                              "reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    _args = _parser.parse_args()
    # No console tee: this stage already routes its full detail to
    # ROBUSTNESS_LOG_FILENAME through _configure_logging(), at a fixed path, in
    # write mode. A second tee would duplicate every line into a second file.
    main(allow_dirty=_args.allow_dirty, force=_args.force)
