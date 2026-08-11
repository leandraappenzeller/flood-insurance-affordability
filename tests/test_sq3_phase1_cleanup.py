"""
TEST_SQ3_PHASE1_CLEANUP.PY — the four defects Phase 1 fixed, pinned
===================================================================
Each class below corresponds to one defect found by the SQ3 diagnostic audit of
2026-08-11 and fixed in the Phase 1 technical cleanup. None of them asserts a
statistical result: Phase 1 changed no estimator, no weighting, no test and no
multiple-testing rule, and a test here that pinned a number would fail the moment
Phase 2 legitimately moved it.

WHAT EACH ONE GUARDS

  1. PART 2D RETIRED (D-E9). The coastal/inland Hansen threshold arm is gone. Its
     artefacts came from a superseded SQ2 method generation, so the danger is not
     that the code returns — it is that a stale group-scope threshold number gets
     quoted beside the frozen national SQ2 and contradicts it.

  2. MANIFEST HONESTY (D-E11). The 2026-08-09 manifest claimed
     threshold_h3_summary_coastal_inland.csv as its own output, in a 34.6-second
     run that never executed PART 2D, because the file happened to exist. The
     output list was built with os.path.exists(). It is now built by recording
     writes. The test reproduces the exact failure: plant a stale file, run a
     section that does not write it, assert the manifest does not claim it.

  3. CANONICAL RESULT PATHS (D-E10). The coastal/inland results moved out of
     data/processed/ into output/tables/sq3/coastal_inland/, where the
     state-comparison results have lived since the D-RULE of 2026-08-02.

  4. 11b's INPUT PATH AND ITS SILENCE. 11b resolved the state-rank summary against
     proc_dir after the file had moved, found nothing, and dropped half its report
     without failing. Both halves are pinned: the path comes from the shared
     resolver, and a genuine miss now raises.

RUN
---
  python -m pytest tests/test_sq3_phase1_cleanup.py -v
"""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import tokenize

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)


def _load(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(
        alias, os.path.join(_SRC, filename))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


ci = _load("11_SQ3_coastal_inland.py", "_sq3_ci_phase1")
sq3 = ci._SQ3
rob = _load("11b_SQ3_robustness.py", "_sq3_rob_phase1")


def _code_only(path: str) -> str:
    """Source with comments AND docstrings stripped.

    Both are necessary here. These modules explain at length WHY PART 2D was
    retired, so a naive substring scan for "PART 2D" matches the paragraph
    recording the retirement and reports the very thing it is checking is gone.
    """
    src = open(path, encoding="utf-8").read()
    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
            if t.type != tokenize.COMMENT]
    tree = ast.parse(tokenize.untokenize(
        [(t.type, t.string, t.start, t.end, t.line) for t in toks]))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                             ast.Module)) and ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


_CI_PATH = os.path.join(_SRC, "11_SQ3_coastal_inland.py")
_ROB_PATH = os.path.join(_SRC, "11b_SQ3_robustness.py")


# =============================================================
# 1 — PART 2D is retired
# =============================================================

class TestPart2DIsRetired:

    @pytest.mark.parametrize("gone", [
        "run_coastal_inland_threshold",
        "_assert_group_out_dir_is_isolated",
        "_print_coastal_inland_threshold_report",
        "THRESHOLD_COASTAL_INLAND_FILENAME",
        "COASTAL_INLAND_THRESHOLD_SUBDIR",
    ])
    def test_the_threshold_symbols_are_gone(self, gone):
        assert not hasattr(ci, gone), (
            f"{gone} is back. PART 2D was retired by author decision D-E9; the "
            f"burden threshold is reported nationally by 10_SQ2_threshold.py.")
        assert gone not in _code_only(_CI_PATH), (
            f"{gone} appears in executable code")

    def test_the_module_no_longer_reaches_the_sq2_threshold_estimator(self):
        """The retirement is only real if the import is gone too.

        A load_sibling("10_SQ2_threshold.py") left behind would let a future edit
        re-grow the arm without touching anything this test names.
        """
        code = _code_only(_CI_PATH)
        # The IMPORT, not the name: the argparse error that explains the retirement
        # legitimately says "reported nationally by 10_SQ2_threshold.py", and a
        # bare substring check would flag the very message doing the explaining.
        assert 'load_sibling("10_SQ2_threshold' not in code, (
            "11_SQ3_coastal_inland still loads the SQ2 threshold module")
        assert "sq2.run_h3_analysis" not in code and "sq2.build_h3_summary" not in code, (
            "the H3 estimator is still called from SQ3")
        # NOTE (2026-08-11, Phase 2): this test used to assert `duckdb` was absent,
        # on the grounds that it had been imported only to rebuild the SQ2 panel for
        # PART 2D. That proxy is now obsolete -- Phase 2's market-structure and
        # premium blocks read the policy-level parquet through DuckDB for an
        # unrelated and approved reason (D-E22, D-E29). The assertions above test
        # the actual property directly, so nothing is lost by dropping the proxy;
        # keeping it would have forced a real analysis to route around a test.
        assert "build_base_panel" not in code and "assemble_outcomes" not in code, (
            "the SQ2 threshold panel builders are reachable from SQ3 again")

    def test_main_takes_no_threshold_mode(self):
        import inspect
        params = list(inspect.signature(ci.main).parameters)
        assert params == ["allow_dirty", "force"], (
            f"main() signature is {params}; threshold_mode belonged to PART 2D")

    def test_passing_the_retired_flags_fails_loudly(self):
        """--mode / --threshold must error with the DECISION, not 'unrecognized'.

        A flag that simply vanishes produces an argparse message that reads like a
        typo, which sends the reader hunting for the correct spelling of something
        that no longer exists.
        """
        for flag in ("--mode", "--threshold"):
            proc = subprocess.run(
                [sys.executable, os.path.join(_SRC, "11_SQ3_coastal_inland.py"),
                 flag, "final"],
                capture_output=True, text=True, cwd=_ROOT, timeout=600)
            assert proc.returncode != 0, f"{flag} was accepted"
            combined = (proc.stdout + proc.stderr)
            assert "D-E9" in combined or "RETIRED" in combined.upper(), (
                f"{flag} failed without naming the retirement decision:\n{combined[-800:]}")

    def test_no_threshold_artefact_is_declared_as_an_output(self):
        """Whatever the stage declares, none of it may be a threshold artefact."""
        code = _code_only(_CI_PATH)
        for token in ("threshold_h3_summary", "threshold_h3_panel",
                      "threshold_h3_lr_profile", "threshold_h3_bootstrap"):
            assert token not in code, f"{token} is still referenced in code"

    def test_the_retired_artefact_tree_is_not_present_as_a_live_result(self):
        """The stale tree must not sit where a reader could take it as current.

        Skipped rather than failed if the tree is absent, which is the normal
        state — the point is that it must not COME BACK into a live result path.
        """
        stale = os.path.join(_ROOT, "data", "processed", "sq3_coastal_inland")
        assert not os.path.exists(stale), (
            f"{stale} exists again. It holds coastal/inland Hansen fits from a "
            f"superseded SQ2 method generation (44 columns that no longer exist, "
            f"and the pre-repair 26,309-tract sample). Quoting it beside the frozen "
            f"SQ2 chapter would contradict that chapter on estimator and sample.")


# =============================================================
# 2 — the manifest may claim only what this run wrote
# =============================================================

class TestManifestClaimsOnlyWhatWasWritten:

    def test_written_artefacts_records_a_write(self):
        with tempfile.TemporaryDirectory() as d:
            w = ci.WrittenArtefacts(d)
            rel = w.save(pd.DataFrame({"a": [1]}), os.path.join(d, "sub", "x.csv"))
            assert w.as_list() == [rel] and len(w) == 1
            assert os.path.exists(os.path.join(d, "sub", "x.csv"))

    def test_a_file_that_merely_exists_is_never_claimed(self):
        """THE EXACT 2026-08-09 FAILURE, in miniature."""
        with tempfile.TemporaryDirectory() as d:
            stale = os.path.join(d, "threshold_h3_summary_coastal_inland.csv")
            pd.DataFrame({"tau_hat": [0.01]}).to_csv(stale, index=False)
            w = ci.WrittenArtefacts(d)
            w.save(pd.DataFrame({"a": [1]}), os.path.join(d, "fresh.csv"))
            claimed = w.as_list()
            assert any("fresh.csv" in c for c in claimed)
            assert not any("threshold_h3_summary_coastal_inland" in c for c in claimed), (
                "a pre-existing file was adopted into the manifest — this is the "
                "defect D-E11 fixed")

    def test_recording_the_same_path_twice_does_not_duplicate_it(self):
        with tempfile.TemporaryDirectory() as d:
            w = ci.WrittenArtefacts(d)
            p = os.path.join(d, "x.csv")
            w.save(pd.DataFrame({"a": [1]}), p)
            w.record(p)
            assert len(w) == 1

    def test_a_skipped_section_contributes_nothing(self):
        """PART 2C is skipped when 08_NRI's tract index is absent.

        Even with a stale 2C output sitting in the result directory, the skip must
        leave the written set empty — this is the conditional-section half of the
        same defect.
        """
        with tempfile.TemporaryDirectory() as d:
            out_dir = os.path.join(d, "out")
            os.makedirs(out_dir)
            pd.DataFrame({"indicator": ["CER"]}).to_csv(
                os.path.join(out_dir, ci.DYN_COASTAL_INLAND_FILENAME), index=False)
            w = ci.WrittenArtefacts(d)
            panel = pd.DataFrame({
                "state_fips": ["12"], "in_cer_sample": [True],
                "in_cdidii_sample": [True]})
            # proc_dir empty -> the NRI tract index is missing -> 2C returns early
            ci.run_dyn_coastal_inland_tests(panel, out_dir, d, w)
            assert len(w) == 0, (
                "a skipped PART 2C claimed an output; the file on disk is from an "
                "earlier run")

    def test_the_module_does_not_build_its_output_list_from_the_filesystem(self):
        """Static guard on the mechanism, not just the behaviour."""
        code = _code_only(_CI_PATH)
        assert "OUTPUT_FILENAMES" not in code, (
            "the expected-filenames tuple is back; the manifest must record writes")
        start = code.find("def main(")
        assert start != -1
        assert "written.as_list()" in code[start:], (
            "main() no longer passes the recorded write set to the manifest")


# =============================================================
# 3 — canonical result paths
# =============================================================

class TestCanonicalResultPaths:

    def test_the_result_dir_is_under_output_tables(self):
        got = ci.SQ3_RESULT_SUBDIR.replace(os.sep, "/")
        assert got == "output/tables/sq3/coastal_inland", got

    def test_result_dir_resolves_against_the_base_dir(self):
        with tempfile.TemporaryDirectory() as d:
            assert ci.result_dir(d) == os.path.join(d, ci.SQ3_RESULT_SUBDIR)

    def test_the_manifest_sits_in_the_same_directory_as_the_tables(self):
        assert os.path.dirname(ci.OUT_MANIFEST) == ci.SQ3_RESULT_SUBDIR

    def test_no_result_csv_is_written_into_data_processed(self):
        code = _code_only(_CI_PATH)
        for name in (ci.COASTAL_INLAND_GROUPING_FILENAME,
                     ci.FIAR_COASTAL_INLAND_FILENAME,
                     ci.DYN_COASTAL_INLAND_FILENAME):
            const = [k for k, v in vars(ci).items() if v == name and k.isupper()]
            assert const, name
            assert f"proc_dir, {const[0]}" not in code, (
                f"{name} is still joined onto proc_dir; results belong under "
                f"{ci.SQ3_RESULT_SUBDIR}")

    def test_the_figure_module_reads_the_canonical_path(self):
        """D-E10: SQ3 results are read from output/tables/, never data/processed/.

        The positive half used to name fiar_coastal_inland_comparison.csv, whose
        only consumer was the pooled dot plot sq3_coastal_inland_fiar_comparison.
        D-E41 retired that figure on 2026-08-11, so 13_figures legitimately stopped
        reading the file — and an assertion that a retired figure's input is still
        opened would fail for the one reason that is not a defect. It now names the
        SQ3 result tables the module DOES read, which is the same property about
        the figures that currently exist.

        The negative half is unchanged and is the half that enforces D-E10: no SQ3
        result may be resolved against _PROC_DIR, whichever figure reads it.
        """
        fig = open(os.path.join(_SRC, "13_figures.py"), encoding="utf-8").read()
        for canonical in (
            "output/tables/sq3/coastal_inland/sq3_state_fiar.csv",
            "output/tables/sq3/coastal_inland/sq3_fiar_group_comparison.csv",
        ):
            assert canonical in fig, f"13_figures no longer reads {canonical}"

        code = "\n".join(ln.split("#")[0] for ln in fig.splitlines())
        for result_csv in ("fiar_coastal_inland_comparison.csv",
                           "sq3_state_fiar.csv",
                           "sq3_fiar_group_comparison.csv",
                           "dyn_coastal_inland_national.csv"):
            assert f'_PROC_DIR, "{result_csv}"' not in code, (
                f"13_figures resolves {result_csv} against data/processed; SQ3 "
                f"results live under output/tables/ (D-E10)")


# =============================================================
# 4 — 11b: canonical input, and no silent partial report
# =============================================================

class TestRobustnessInputResolution:

    def test_the_resolver_points_at_the_sq3_result_tree(self):
        with tempfile.TemporaryDirectory() as d:
            p = sq3.state_rank_summary_path(d)
        rel = os.path.relpath(p, d).replace(os.sep, "/")
        assert rel == (f"output/tables/sq3/{sq3._PAIR_SLUG_US}/"
                       f"{sq3.FIAR_H4_STATE_RANK_FILENAME}"), rel
        assert "data/processed" not in rel

    def test_the_writer_and_the_reader_agree(self):
        """The state module WRITES into SQ3_CANONICAL_SUBDIR; the resolver must
        resolve there. This is the invariant whose breach caused the bug."""
        with tempfile.TemporaryDirectory() as d:
            assert os.path.dirname(sq3.state_rank_summary_path(d)) == \
                os.path.join(d, sq3.SQ3_CANONICAL_SUBDIR)

    def test_11b_uses_the_resolver_rather_than_rebuilding_the_path(self):
        code = _code_only(_ROB_PATH)
        assert "state_rank_summary_path" in code
        assert "proc_dir, FIAR_H4_STATE_RANK_FILENAME" not in code, (
            "11b rebuilds the rank-summary path against proc_dir again")

    def test_a_missing_rank_summary_raises_and_names_the_producer(self):
        with tempfile.TemporaryDirectory() as d:
            with pytest.raises(rob.MissingUpstreamArtefact) as exc:
                rob._require_state_rank_summary(d)
        msg = str(exc.value)
        assert "11_SQ3_statecomparison.py" in msg, "the error must name the producer"
        assert "run order" in msg.lower(), "the error must state the execution order"
        assert sq3.FIAR_H4_STATE_RANK_FILENAME in msg

    def test_a_present_rank_summary_loads(self):
        with tempfile.TemporaryDirectory() as d:
            path = sq3.state_rank_summary_path(d)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            pd.DataFrame({"state_abbr": ["FL"], "median_rank": [54.8],
                          "year": [2024]}).to_csv(path, index=False)
            got = rob._require_state_rank_summary(d)
        assert list(got["state_abbr"]) == ["FL"]

    def test_the_missing_input_is_not_declared_optional(self):
        """Declaring it optional is what let the gap through the provenance layer
        as well as the loader."""
        code = _code_only(_ROB_PATH)
        i = code.find("StageInput(")
        assert i != -1, "11b no longer declares a StageInput"
        window = code[i:i + 400]
        assert "state_rank_summary_path" in window, (
            "the StageInput does not use the canonical resolver")
        assert "optional=False" in window, (
            "the state-rank summary is still declared optional to the provenance "
            "layer")

    def test_the_loader_no_longer_degrades_to_none(self):
        code = _code_only(_ROB_PATH)
        assert "rank_summary = None" not in code, (
            "the silent-degradation path is back")


# =============================================================
# 5 — Connecticut: 51 units, not 50
# =============================================================

class TestConnecticutIsNoLongerAssumedAbsent:

    def test_no_module_hardcodes_a_50_unit_denominator(self):
        """The count must be read from the data, never carried as a literal.

        That is why no number changed when the Stage-07 repair restored CT: the
        code already counted. Only the prose was stale.

        Note REFERENCE_UNIVERSE_LABEL legitimately reads "50 states plus the
        District of Columbia, 51 units in total" — that is the universe described
        correctly (DC is not a 51st state), not a hardcoded denominator. What must
        not appear is a fixed COUNT standing in for something the code should
        measure.
        """
        for path in (os.path.join(_SRC, "11_SQ3_statecomparison.py"), _CI_PATH,
                     _ROB_PATH):
            code = _code_only(path)
            for literal in ("n_states = 50", "n_states=50", '"n_states": 50',
                            "51-unit correlation", "runs on 50"):
                assert literal not in code, f"{literal!r} hardcoded in {path}"

    def test_the_universe_label_says_51_units_in_total(self):
        label = sq3.REFERENCE_UNIVERSE_LABEL
        assert "51 units in total" in label, label
        assert "51 states" not in label, "DC is not a 51st state"

    def test_the_analysis_universe_is_51_units(self):
        assert len(sq3.US_STATES_AND_DC) == 51
        assert "CT" in sq3.US_STATES_AND_DC
        assert "51" in sq3.REFERENCE_UNIVERSE_LABEL

    def test_the_stale_connecticut_sentence_is_gone_from_the_docstring(self):
        doc = open(os.path.join(_SRC, "11_SQ3_statecomparison.py"),
                   encoding="utf-8").read()
        assert "Connecticut contributes no tracts, so the correlation runs on 50" \
            not in doc, ("the superseded D-E4 sentence is back; CT contributes 285 "
                         "tracts since the Stage-07 repair")

    @pytest.mark.skipif(
        not os.path.exists(os.path.join(
            _ROOT, "data", "processed", "fiar_tract_B19013_2024.parquet")),
        reason="FIAR panel not built in this checkout")
    def test_connecticut_is_actually_in_the_panel(self):
        d = pd.read_parquet(os.path.join(
            _ROOT, "data", "processed", "fiar_tract_B19013_2024.parquet"),
            columns=["propertyState"])
        assert (d["propertyState"] == "CT").sum() > 0, (
            "CT has no tracts — the Stage-07 geography repair has regressed")
        assert d["propertyState"].nunique() == 51


# =============================================================
# 6 — Phase 1 changed no statistics
# =============================================================

class TestNoStatisticalChange:
    """Phase 1 was a technical cleanup. These pin the boundary it must not cross.

    Not a substitute for review — a guard against the specific way a "cleanup"
    silently becomes a redesign, by having the retained sections' estimators and
    corrections quietly adjusted while paths move around them.
    """

    def test_part_2b_still_reports_the_same_statistics(self):
        df = pd.DataFrame({
            "propertyState": ["FL", "FL", "FL", "AZ", "AZ", "AZ"],
            "FIAR_median": [0.01, 0.01, 0.09, 0.03, 0.03, 0.09],
            "n_policies": [100.0, 100.0, 1.0, 100.0, 100.0, 1.0],
        })
        with tempfile.TemporaryDirectory() as d:
            pd.DataFrame([
                {"fips11": "12000000001", "state_fips": "12",
                 "STATEABBRV": "FL", "CFLD_EALT": 1000.0},
                {"fips11": "04000000001", "state_fips": "04",
                 "STATEABBRV": "AZ", "CFLD_EALT": 0.0},
            ]).to_parquet(os.path.join(d, sq3.NRI_TRACT_INDEX_FILENAME), index=False)
            out = ci.compute_coastal_inland_comparison({2023: df}, [2023], d,
                                                       n_boot=100, seed=0)
        r = out.iloc[0]
        # the closed-form gap, unchanged by the path migration
        assert np.isclose(r["pw_p50_gap_coastal_minus_inland"], -0.02)
        # and the full statistic set is still emitted, none added or dropped
        for col in ("mw_u_stat", "mw_p_value", "rank_biserial_r",
                    "pw_p50_gap_ci_lo", "pw_p50_gap_ci_hi", "pw_p50_gap_p_value"):
            assert col in out.columns, f"{col} disappeared from PART 2B"
        assert set(out["role"]) == {"descriptive"}, "D-E2's stamp is gone"

    def test_part_2c_still_holm_corrects_over_the_six_indicators(self):
        code = _code_only(_CI_PATH)
        assert "_ind_holm_pvalues" in code, "PART 2C's Holm correction was removed"
        assert len(ci._IND_INDICATORS) == 6, (
            f"the indicator family changed size: {ci._IND_INDICATORS}")

    def test_the_state_comparison_tests_are_untouched(self):
        for fn in ("test_fl_az_rank_gap", "test_state_rank_eal_correlation",
                   "dyn_fl_az_tests", "compute_state_rank_summary",
                   "policy_weighted_rank"):
            assert hasattr(sq3, fn), f"{fn} went missing in a technical cleanup"
