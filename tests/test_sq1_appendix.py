"""
TEST_SQ1_APPENDIX.PY — regression tests for the SQ1 Choi appendix (09d)
============================================================================
These tests guard the properties that moving the Choi comparison out of the
primary analysis was carried out to establish. They import the SHIPPED code
(sq1_core, 09, 09b, 09d) rather than re-implementing any formula, so they cannot
pass while the shipped code drifts.

Grouped by what they protect:
  1  the appendix measure is the MEAN-premium ratio, correctly constructed
  2  the appendix and the primary comparison share one sample
  3  the reference value and the comparability posture
  4  the appendix cannot reach the primary H1 verdict
  5  the appendix does not recompute or overwrite anything upstream
  6  generated wording carries no causal or normative-threshold claim
  7  effect sizes and share definitions are arithmetically correct
  8  import purity and reproducibility
"""

import ast
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

# --- the shared SQ1 library is a NORMAL import now that it carries no pipeline
#     number. It is side-effect-free, so this runs nothing. ---
_SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")

import core_io
import core_stats
import sq1_core as core

PRIMARY_DIR    = os.path.join(_ROOT, "output", "tables", "sq1", "primary")
ROBUSTNESS_DIR = os.path.join(_ROOT, "output", "tables", "sq1", "robustness")
APPENDIX_DIR   = os.path.join(_ROOT, "output", "tables", "sq1", "appendix")
PROC_DIR       = os.path.join(_ROOT, "data", "processed")

YEAR = 2024

A01 = os.path.join(APPENDIX_DIR, "a01_choi_definition_comparison.csv")
A02 = os.path.join(APPENDIX_DIR, "a02_choi_benchmark_comparison.csv")
A03 = os.path.join(APPENDIX_DIR, f"a03_choi_distribution_{YEAR}.csv")
A04 = os.path.join(APPENDIX_DIR, "a04_choi_robustness_summary.csv")
A05 = os.path.join(APPENDIX_DIR, "a05_choi_appendix_summary.csv")
MANIFEST = os.path.join(APPENDIX_DIR, "sq1_choi_appendix_manifest.json")


def _load(filename: str, alias: str):
    """Import a numbered sibling module by path (their names start with a digit)."""
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _source(filename: str) -> str:
    return io.open(os.path.join(_SRC, filename), encoding="utf-8").read()


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# The published run log. Nothing here writes it any more — the two subprocess
# tests redirect it into tmp_path with the appendix tables — and the
# session-wide guard in tests/test_no_writes_to_data_or_output.py fails the run
# if anything under output/ moves. Named so the path stays documented.
APPENDIX_LOG = os.path.join(_ROOT, "output", "logs", "sq1_choi_appendix.log")


def _run_09d(output_dir):
    """Run 09d for real, writing into *output_dir* instead of the published tree.

    Two tests below execute 09d as a subprocess, deliberately: "it reproduces"
    and "it does not touch upstream" are claims about what the script DOES, and
    asserting them in prose would prove nothing.

    They used to run it against its fixed paths and put the thesis's Choi
    appendix back afterwards — five CSVs, the log and the manifest — from a
    snapshot taken beforehand. Restoring is strictly weaker than not writing: an
    interrupt, a failing assertion inside the block, or a crash between the run
    and the restore leaves the published appendix overwritten. That is not
    hypothetical. The manifest records the interpreter of the run that wrote it,
    and a suite run under a different Python restamped the published appendix
    with the TEST environment's version, after which the artefact agreed with the
    test environment for a reason that had nothing to do with the analysis having
    been run there.

    09d now takes --output-dir, so these runs never open a published file at all
    and there is nothing to put back. The appendix-only guard inside 09d follows
    the parameter: it refuses any write outside THIS directory just as strictly.

    --allow-dirty: a test run is not a thesis artefact, and the working tree is
    routinely dirty while the suite is being run.
    """
    return subprocess.run(
        [sys.executable, os.path.join(_SRC, "09d_benchmark_appendix.py"),
         "--allow-dirty", "--output-dir", str(output_dir)],
        cwd=_ROOT, capture_output=True, text=True, timeout=900)


needs_appendix = pytest.mark.skipif(
    not os.path.exists(A05),
    reason="requires a completed `python src/09d_benchmark_appendix.py` run")

needs_tracts = pytest.mark.skipif(
    not os.path.exists(os.path.join(PROC_DIR, f"fiar_tract_B19013_{YEAR}.parquet")),
    reason="requires fiar_tract_B19013_{YEAR}.parquet from 09_SQ1_national.py")


# =============================================================
# 1 — THE APPENDIX MEASURE
# =============================================================

class TestAppendixMeasure:
    @needs_tracts
    def test_fiar_mean_equals_mean_premium_over_median_income(self):
        """Requirement 1: the appendix measure is exactly what its name says."""
        tr = pd.read_parquet(os.path.join(PROC_DIR, f"fiar_tract_B19013_{YEAR}.parquet"),
                             columns=["FIAR_mean", "mean_premium", "median_hh_income"])
        expected = tr["mean_premium"].to_numpy(float) / tr["median_hh_income"].to_numpy(float)
        assert np.allclose(tr["FIAR_mean"].to_numpy(float), expected, rtol=1e-9, atol=0.0)

    @needs_tracts
    def test_the_appendix_uses_the_mean_premium_not_the_median_premium(self):
        """Requirement 3. Premiums are right-skewed, so on real data the two
        ratios differ; an appendix that had silently taken the median-premium
        column would land on the CBO number instead."""
        app = _load("09d_benchmark_appendix.py", "_app_measure")
        assert app.CHOI_REFERENCE == core.CHOI_BENCHMARK
        assert core.BENCHMARK_DEFINITION["Choi"] == "FIAR_mean"

        tr = pd.read_parquet(os.path.join(PROC_DIR, f"fiar_tract_B19013_{YEAR}.parquet"))
        got  = app._equal_weighted_median(tr["FIAR_mean"].to_numpy(float))
        cbo  = app._equal_weighted_median(tr["FIAR_median"].to_numpy(float))
        assert got != pytest.approx(cbo), "the appendix collapsed onto the CBO measure"

        a02 = pd.read_csv(A02) if os.path.exists(A02) else None
        if a02 is not None:
            assert float(a02.iloc[0]["estimate"]) == pytest.approx(got, rel=1e-12)

    @needs_tracts
    def test_the_national_statistic_is_an_equally_weighted_median(self):
        """Requirement 4. Recompute the estimand straight from the tract file and
        check the stored value matches the EQUAL-weighted median, not the
        policy-weighted one."""
        app = _load("09d_benchmark_appendix.py", "_app_agg")
        tr = pd.read_parquet(os.path.join(PROC_DIR, f"fiar_tract_B19013_{YEAR}.parquet"),
                             columns=["FIAR_mean", "n_policies"])
        v = tr["FIAR_mean"].to_numpy(float)
        w = tr["n_policies"].to_numpy(float)
        equal  = core_stats.weighted_quantiles(v, core.equal_weights(len(v)), [50])[0]
        policy = core_stats.weighted_quantiles(v, w, [50])[0]
        assert app._equal_weighted_median(v) == pytest.approx(equal, rel=1e-12)
        assert equal != pytest.approx(policy), "the two estimands collapsed into one"

    @needs_appendix
    def test_the_appendix_reports_the_equally_weighted_aggregation(self):
        a02 = pd.read_csv(A02).iloc[0]
        assert a02["weighting"] == core.WEIGHT_EQUAL
        assert "equally-weighted median" in str(a02["aggregation"])


# =============================================================
# 2 — SAMPLE EQUIVALENCE
# =============================================================

class TestSampleEquivalence:
    @needs_appendix
    def test_cbo_and_choi_comparisons_use_identical_tract_and_policy_totals(self):
        """Requirement 2 and 12: the CBO-Choi difference must not be produced by
        a sample difference."""
        primary = pd.read_csv(os.path.join(
            PRIMARY_DIR, f"03_benchmark_comparison_{YEAR}.csv"))
        cbo = primary[primary["benchmark_id"] == "CBO"].iloc[0]
        app = pd.read_csv(A02).iloc[0]
        assert int(app["n_tracts"]) == int(cbo["n_tracts"])
        assert int(app["n_policies"]) == int(cbo["n_policies"])

    @needs_appendix
    def test_the_definition_comparison_holds_every_column_but_the_premium_constant(self):
        a01 = pd.read_csv(A01)
        for year, g in a01.groupby("year"):
            assert len(g) == 2, f"{year} does not carry exactly two definitions"
            for col in ("income_denominator", "weighting", "aggregation",
                        "n_tracts", "n_policies", "sample_definition"):
                assert g[col].nunique() == 1, \
                    f"{year}: {col} differs between the two definitions"
            assert g["premium_statistic"].nunique() == 2, \
                f"{year}: the premium statistic is the one thing that must differ"

    @needs_tracts
    def test_the_sample_equivalence_check_fails_loudly_when_samples_differ(self):
        """The guard must actually fire. Feed it a frame where one ratio is NaN
        for a tract the other has, and it must raise rather than warn."""
        app = _load("09d_benchmark_appendix.py", "_app_equiv")
        df = pd.DataFrame({
            "fips11": ["12086000101", "12086000102"],
            "n_policies": [10, 20],
            "FIAR_median": [0.01, 0.01],
            "FIAR_mean": [0.011, np.nan],
        })
        with pytest.raises(ValueError, match="DIFFERENT tract"):
            app.assert_identical_samples(df, YEAR, [])


# =============================================================
# 3 — REFERENCE VALUE AND COMPARABILITY POSTURE
# =============================================================

class TestReferenceAndComparability:
    def test_the_reference_value_is_stored_as_one_hundredth(self):
        """Requirement 5."""
        assert core.CHOI_BENCHMARK == 0.0100
        app = _load("09d_benchmark_appendix.py", "_app_ref")
        assert app.CHOI_REFERENCE == 0.0100

    def test_the_appendix_refuses_to_run_on_a_changed_reference_value(self):
        src = _source("09d_benchmark_appendix.py")
        assert "CHOI_REFERENCE != 0.0100" in src, \
            "the reference-value guard disappeared from main()"

    def test_exact_replication_is_false_and_the_role_is_supplementary(self):
        """Requirement 7."""
        app = _load("09d_benchmark_appendix.py", "_app_role")
        assert app.EXACT_REPLICATION is False
        assert app.INFERENTIAL_ROLE == "supplementary"
        assert app.COMPARABILITY_STATUS == core.COMPARABILITY_APPROX_OPERATIONAL
        assert app.AFFECTS_PRIMARY_H1_VERDICT is False
        assert app.CAUSAL_CLAIM_PERMITTED is False

    @needs_appendix
    def test_the_stored_outputs_carry_the_same_posture(self):
        a02 = pd.read_csv(A02).iloc[0]
        a05 = pd.read_csv(A05).iloc[0]
        for row in (a02, a05):
            assert bool(row["exact_replication"]) is False
            assert row["comparability_status"] == core.COMPARABILITY_APPROX_OPERATIONAL
            assert bool(row["affects_primary_h1_verdict"]) is False
        assert bool(a05["causal_claim_permitted"]) is False
        assert a05["inferential_role"] == "supplementary"

    @needs_appendix
    def test_the_reference_is_described_as_a_study_specific_split(self):
        """Requirement 6: never as a universal or normative threshold."""
        a05 = pd.read_csv(A05).iloc[0]
        desc = str(a05["choi_reference_description"]).lower()
        assert "study-specific" in desc
        assert "median" in desc
        for banned in ("universal", "normative", "objectively", "validated threshold"):
            assert banned not in desc

    @needs_appendix
    def test_the_manifest_records_the_known_source_differences(self):
        m = json.load(io.open(MANIFEST, encoding="utf-8"))
        diffs = " ".join(m["comparability"]["known_source_differences"]).lower()
        assert "non-sfha" in diffs
        assert "totalinsurancepremium" in diffs
        assert m["comparability"]["exact_replication"] is False
        assert m["reference"]["is_normative_threshold"] is False


# =============================================================
# 4 — THE APPENDIX CANNOT REACH THE H1 VERDICT
# =============================================================

class TestNoInfluenceOnH1:
    def test_the_verdict_function_does_not_accept_a_choi_argument(self):
        """Requirement 8, enforced structurally: there is no parameter to pass a
        Choi result through."""
        import inspect
        params = list(inspect.signature(core.h1_overall_verdict).parameters)
        assert params == ["cbo_verdict", "cbo_comparability"]

    def test_the_appendix_states_no_h1_verdict(self):
        src = _source("09d_benchmark_appendix.py")
        assert "h1_overall_verdict" not in src
        assert "benchmark_verdict_directional" not in src

    @needs_appendix
    def test_no_appendix_output_carries_an_h1_verdict_column(self):
        for path in (A01, A02, A03, A04, A05):
            d = pd.read_csv(path)
            offenders = [c for c in d.columns
                         if "verdict" in c.lower() and c != "affects_primary_h1_verdict"]
            assert not offenders, f"{os.path.basename(path)} carries {offenders}"

    @needs_appendix
    def test_no_stale_choi_row_remains_in_the_primary_h1_table(self):
        """Requirement 23."""
        b = pd.read_csv(os.path.join(PRIMARY_DIR, f"03_benchmark_comparison_{YEAR}.csv"))
        assert set(b["benchmark_id"]) == {"CBO"}
        h = pd.read_csv(os.path.join(PRIMARY_DIR, f"04_h1_summary_{YEAR}.csv"))
        assert "choi_verdict" not in h.columns

    def test_the_appendix_refuses_to_run_against_a_primary_table_with_a_choi_row(self):
        app = _load("09d_benchmark_appendix.py", "_app_guard")
        src = _source("09d_benchmark_appendix.py")
        assert "still carries a Choi row" in src, \
            "the stale-primary-row guard disappeared from load_primary()"
        assert callable(app.load_primary)

    @needs_tracts
    def test_fiar_mean_remains_available_downstream(self):
        """Requirement 9: the shared tract files must keep the column, because
        09d, 10_SQ2 and 13_figures all read it from there."""
        for year in (2023, 2024):
            path = os.path.join(PROC_DIR, f"fiar_tract_B19013_{year}.parquet")
            if not os.path.exists(path):
                pytest.skip(f"fiar_tract_{year} not built")
            df = pd.read_parquet(path)
            assert "FIAR_mean" in df.columns
            assert np.isfinite(df["FIAR_mean"].to_numpy(float)).all()


# =============================================================
# 5 — NO RECOMPUTATION, NO UPSTREAM WRITES
# =============================================================

class TestIsolationFromUpstream:
    def test_the_appendix_reads_robustness_outputs_instead_of_rerunning_them(self):
        """Requirement 11. It must never import 07's matcher or rebuild a sample:
        those are the two ways a "synthesis" turns into a second pipeline.

        The scan runs over the CODE, with the module docstring removed — the
        docstring legitimately names 07 in its RUN ORDER section, and banning the
        string everywhere would forbid documenting the pipeline order.
        """
        src = _source("09d_benchmark_appendix.py")
        tree = ast.parse(src)
        body = tree.body[1:] if ast.get_docstring(tree) else tree.body
        code = "\n".join(ast.unparse(node) for node in body)

        for forbidden in ("07_acs_nfip_match", "aggregate_year",
                          "match_acs", "compute_per_year_passing_tracts",
                          "compute_fiar_ratios", "duckdb"):
            assert forbidden not in code, f"09d's code references {forbidden}"

        # The shared helper is now a plain "import sq1_core", so 09d needs no
        # file-path loader at all and the mechanism is bannable again. The
        # invariant that actually matters is "never load a sample-rebuilding
        # module": those are 07 and 09b, and pulling either in is what would turn
        # the appendix into a second pipeline. Both the loader and the modules it
        # used to reach are therefore forbidden outright.
        # BOTH spellings are banned. A bare `_load_sibling(...)` is an ast.Name
        # call; `core_io.load_sibling(...)` is an ast.Attribute one. Matching only
        # the first would leave this check passing while blind to the spelling the
        # rest of the repository actually uses.
        loaded = [node.args[0].value
                  for node in ast.walk(ast.parse(code))
                  if isinstance(node, ast.Call)
                  and (getattr(node.func, "id", None) == "_load_sibling"
                       or getattr(node.func, "attr", None) in ("load_sibling",
                                                               "_load_sibling"))
                  and node.args and isinstance(node.args[0], ast.Constant)]
        assert loaded == [], (
            f"09d loads sibling modules by file path {loaded}; it needs none — "
            "the shared helper is a normal 'import sq1_core'")
        assert "r02_no_contents_coverage_subsample.csv" in code
        assert "r03_minimum_policy_floor.csv" in code

    def test_the_appendix_writes_no_parquet_and_no_upstream_path(self):
        """Requirement 10."""
        src = _source("09d_benchmark_appendix.py")
        assert "to_parquet" not in src, "09d must never write a parquet file"

        # Every CSV write must go through the single write_table(), which appends
        # the path it wrote to `written` — the list assert_appendix_only() then
        # checks against the appendix directory. A direct to_csv() call site would
        # write a file whose path never enters `written`, so the guard would never
        # see it. write_table moved to core_io on 2026-08-06; the property is
        # unchanged and is checked at its new address below.
        tree = ast.parse(src)
        writers = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "to_csv"
        ]
        assert not writers, (
            f"09d writes CSV directly at {len(writers)} site(s). Every write must "
            f"go through core_io.write_table(), which records the path in `written` "
            f"where assert_appendix_only() can see it.")

        assert not [n for n in ast.walk(tree)
                    if isinstance(n, ast.FunctionDef) and n.name == "write_table"], \
            "09d has regrown a local write_table(); it must use core_io's."

        # The writes it does make go through the shared writer, and every one of
        # them targets the directory the guard checks.
        calls = [n for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "write_table"]
        assert calls, "09d writes no table through core_io.write_table()"
        for call in calls:
            assert isinstance(call.func.value, ast.Name) and call.func.value.id == "core_io", \
                "a write_table() call in 09d does not come from core_io"
            directory = call.args[1]
            assert isinstance(directory, ast.Name) and directory.id == "appendix_dir", \
                (f"core_io.write_table() at line {call.lineno} writes to "
                 f"{ast.unparse(directory)}, not the appendix_dir that "
                 f"assert_appendix_only() guards")

        # The single to_csv() still exists in exactly one place, and still sits
        # inside the writer that records into `written`. Without this the checks
        # above would pass against a core_io that had stopped writing at all.
        core_tree = ast.parse(_source("core_io.py"))
        core_writer = next(n for n in ast.walk(core_tree)
                           if isinstance(n, ast.FunctionDef) and n.name == "write_table")
        core_csv = [n for n in ast.walk(core_tree)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr == "to_csv"]
        assert len(core_csv) == 1, \
            f"expected exactly one to_csv() call site in core_io, found {len(core_csv)}"
        assert core_csv[0] in list(ast.walk(core_writer)), \
            "core_io's single to_csv() call does not live inside write_table()"
        assert any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                   and n.func.attr == "append" for n in ast.walk(core_writer)), \
            "core_io.write_table() no longer records the path it wrote into `written`"

    def test_the_appendix_only_guard_rejects_a_primary_or_processed_path(self):
        app = _load("09d_benchmark_appendix.py", "_app_paths")
        app.assert_appendix_only([
            "output/tables/sq1/appendix/a01_choi_definition_comparison.csv",
            "output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
            "output/logs/sq1_choi_appendix.log",
        ])
        for stray in ("output/tables/sq1/primary/03_benchmark_comparison_2024.csv",
                      "output/tables/sq1/robustness/r02_no_contents_coverage_subsample.csv",
                      "data/processed/fiar_tract_B19013_2024.parquet"):
            with pytest.raises(RuntimeError, match="wrote outside"):
                app.assert_appendix_only([stray])

    @needs_appendix
    def test_appendix_output_paths_do_not_overlap_primary_or_robustness(self):
        appendix = {os.path.basename(p) for p in os.listdir(APPENDIX_DIR)}
        primary  = set(os.listdir(PRIMARY_DIR)) if os.path.isdir(PRIMARY_DIR) else set()
        robust   = set(os.listdir(ROBUSTNESS_DIR)) if os.path.isdir(ROBUSTNESS_DIR) else set()
        assert not (appendix & primary)
        assert not (appendix & robust)

    @needs_appendix
    def test_running_the_appendix_leaves_every_upstream_hash_untouched(self, tmp_path):
        """Requirements 20, 21, 22 — executed for real, not asserted in prose."""
        watched = [os.path.join(PROC_DIR, f"fiar_tract_B19013_{y}.parquet") for y in (2023, 2024)]
        watched += [os.path.join(PRIMARY_DIR, f) for f in os.listdir(PRIMARY_DIR)]
        if os.path.isdir(ROBUSTNESS_DIR):
            watched += [os.path.join(ROBUSTNESS_DIR, f) for f in os.listdir(ROBUSTNESS_DIR)]
        watched = [p for p in watched if os.path.isfile(p)]
        before = {p: _sha256(p) for p in watched}

        r = _run_09d(tmp_path)
        assert r.returncode == 0, f"09d failed:\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}"

        changed = [p for p, d in before.items() if _sha256(p) != d]
        assert not changed, f"09d modified upstream file(s): {changed}"

    @needs_appendix
    def test_the_robustness_rows_name_their_source_file_and_disclaim_recomputation(self):
        a04 = pd.read_csv(A04)
        assessed = a04[a04["qualitative_reading_changed"].notna()]
        assert len(assessed) >= 1, "no robustness row was synthesised"
        for _, r in assessed.iterrows():
            assert bool(r["recomputed_here"]) is False
            assert str(r["source_output_file"]).startswith("output/tables/sq1/robustness/")

    @needs_appendix
    def test_the_robustness_values_match_09b_exactly(self):
        """The synthesis must REPRODUCE 09b's numbers, not approximate them."""
        a04 = pd.read_csv(A04)
        for filename, rid in (("r02_no_contents_coverage_subsample.csv", "ROB2"),
                              ("r03_minimum_policy_floor.csv", "ROB3"),
                              ("r03_minimum_policy_floor.csv", "ROB3b")):
            path = os.path.join(ROBUSTNESS_DIR, filename)
            if not os.path.exists(path):
                continue
            src = pd.read_csv(path)
            src_row = src[(src["robustness_id"] == rid) & (src["year"] == YEAR)]
            app_row = a04[a04["robustness_id"] == rid]
            if src_row.empty or app_row.empty:
                continue
            assert float(app_row.iloc[0]["robustness_estimate"]) == pytest.approx(
                float(src_row.iloc[0]["fiar_mean_analog_robust"]), rel=1e-12)
            assert float(app_row.iloc[0]["primary_estimate"]) == pytest.approx(
                float(src_row.iloc[0]["fiar_mean_analog_primary"]), rel=1e-12)

    @needs_appendix
    def test_rob1_is_excluded_with_a_stated_reason_rather_than_silently(self):
        a04 = pd.read_csv(A04)
        rob1 = a04[a04["robustness_id"] == "ROB1"]
        assert len(rob1) == 1
        assert pd.isna(rob1.iloc[0]["qualitative_reading_changed"])
        assert "no tract-level" in str(rob1.iloc[0]["limitation"]).lower()


# =============================================================
# 6 — GENERATED WORDING
# =============================================================

class TestGeneratedWording:
    def test_the_wording_guard_catches_a_causal_claim(self):
        """Requirement 16."""
        assert core.find_prohibited_wording("RR 2.0 caused the difference")
        assert core.find_prohibited_wording("this raised FIAR by 0.2 points")
        with pytest.raises(ValueError, match="prohibited phrase"):
            core.assert_no_prohibited_wording("RR 2.0 raised the burden", "t")

    def test_the_wording_guard_catches_a_normative_threshold_claim(self):
        """Requirement 17."""
        for phrase in ("a universal affordability threshold",
                       "the verified 1% affordability threshold",
                       "these tracts are objectively unaffordable",
                       "Choi proves that 1% is unaffordable"):
            assert core.find_prohibited_wording(phrase), phrase

    def test_an_unqualified_replication_claim_is_caught_but_a_denial_is_not(self):
        assert core.find_prohibited_wording("this is an exact replication of Choi")
        assert not core.find_prohibited_wording(
            "a supplementary operational comparison rather than an exact replication")
        assert not core.find_prohibited_wording(
            "this is not a replication of Choi")

    def test_clean_appendix_wording_passes(self):
        assert core.find_prohibited_wording(
            "The Choi-analog measure lies above the 1% reference value.") == []

    @needs_appendix
    def test_no_generated_appendix_string_carries_prohibited_wording(self):
        for path in (A01, A02, A03, A04, A05):
            d = pd.read_csv(path)
            for col in d.columns:
                if not core_io.is_text_column(d[col]):
                    continue
                for value in d[col].dropna().astype(str):
                    hits = core.find_prohibited_wording(value)
                    assert not hits, f"{os.path.basename(path)}.{col}: {hits}"

    @needs_appendix
    def test_the_conclusion_comes_from_the_fixed_category_list(self):
        app = _load("09d_benchmark_appendix.py", "_app_concl")
        allowed = {app.CONCLUSION_ABOVE_STABLE, app.CONCLUSION_ABOVE_SENSITIVE,
                   app.CONCLUSION_POSITION_CHANGES, app.CONCLUSION_REFERENCE_IN_CI,
                   app.CONCLUSION_BELOW_REFERENCE, app.CONCLUSION_UNAVAILABLE}
        a05 = pd.read_csv(A05).iloc[0]
        assert a05["conclusion_category"] in allowed

    @needs_appendix
    def test_the_conclusion_never_claims_h1_support(self):
        a05 = pd.read_csv(A05).iloc[0]
        text = str(a05["thesis_ready_conclusion"]).lower()
        assert "h1 supported" not in text
        assert "supported by choi" not in text
        assert "supplementary" in text or "does not determine" in text

    @needs_appendix
    def test_the_relation_to_the_primary_finding_uses_the_permitted_vocabulary(self):
        a05 = pd.read_csv(A05).iloc[0]
        assert str(a05["relation_to_primary_descriptive_finding"]) in {
            "consistent with", "not clearly distinguishable from", "not consistent with"}

    @needs_appendix
    def test_no_p_value_is_reported_and_none_could_print_as_zero(self):
        a02 = pd.read_csv(A02).iloc[0]
        assert "not reported" in str(a02["p_value"]).lower()
        numeric_p = [c for c in pd.read_csv(A02).columns
                     if "p_value" in c.lower() and c != "p_value"]
        assert not numeric_p
        log = os.path.join(_ROOT, "output", "logs", "sq1_choi_appendix.log")
        if os.path.exists(log):
            assert "p = 0.0000" not in io.open(log, encoding="utf-8").read()


# =============================================================
# 7 — ARITHMETIC
# =============================================================

class TestArithmetic:
    @needs_appendix
    def test_percentage_point_differences_are_correct(self):
        """Requirement 13."""
        a02 = pd.read_csv(A02).iloc[0]
        est, ref = float(a02["estimate"]), float(a02["benchmark_value"])
        assert float(a02["absolute_difference"]) == pytest.approx(est - ref)
        assert float(a02["difference_percentage_points"]) == pytest.approx(
            100.0 * (est - ref))

    @needs_appendix
    def test_relative_differences_are_correct(self):
        """Requirement 14: relative to the REFERENCE, not to the estimate."""
        a02 = pd.read_csv(A02).iloc[0]
        est, ref = float(a02["estimate"]), float(a02["benchmark_value"])
        assert float(a02["relative_difference_percent"]) == pytest.approx(
            100.0 * (est - ref) / ref)
        expected = core.benchmark_effect_sizes(est, ref)
        assert float(a02["absolute_difference"]) == pytest.approx(
            expected["absolute_difference"])

    @needs_appendix
    def test_the_percent_columns_are_exactly_one_hundred_times_the_ratio(self):
        for path in (A01, A02, A03):
            d = pd.read_csv(path)
            pairs = [(c, f"{c}_percent") for c in d.columns
                     if f"{c}_percent" in d.columns]
            for ratio_col, pct_col in pairs:
                sub = d[[ratio_col, pct_col]].dropna()
                assert np.allclose(sub[pct_col], 100.0 * sub[ratio_col]), \
                    f"{os.path.basename(path)}: {pct_col} != 100 * {ratio_col}"

    @needs_appendix
    def test_the_equal_tract_and_policy_weighted_shares_are_distinct_quantities(self):
        """Requirement 15."""
        a03 = pd.read_csv(A03)
        share = a03[a03["statistic"].str.startswith("share_above")]
        assert set(share["weighting"]) == {core.WEIGHT_EQUAL, core.WEIGHT_POLICY}
        eq = float(share[share["weighting"] == core.WEIGHT_EQUAL]["estimate"].iloc[0])
        pw = float(share[share["weighting"] == core.WEIGHT_POLICY]["estimate"].iloc[0])
        assert eq != pytest.approx(pw), "the two shares collapsed into one number"
        for _, r in share.iterrows():
            assert "not a share of households" in str(r["interpretation"])

    @needs_tracts
    @needs_appendix
    def test_the_distribution_matches_a_recomputation_from_the_tract_file(self):
        tr = pd.read_parquet(os.path.join(PROC_DIR, f"fiar_tract_B19013_{YEAR}.parquet"),
                             columns=["FIAR_mean", "n_policies"])
        v = tr["FIAR_mean"].to_numpy(float)
        w_eq = core.equal_weights(len(v))
        a03 = pd.read_csv(A03)
        for q in (10, 25, 50, 75, 90, 95, 99):
            stored = float(a03[(a03["statistic"] == f"P{q}")]["estimate"].iloc[0])
            assert stored == pytest.approx(
                core_stats.weighted_quantiles(v, w_eq, [q])[0], rel=1e-12)
        eq_share = float(a03[(a03["statistic"].str.startswith("share_above"))
                             & (a03["weighting"] == core.WEIGHT_EQUAL)]["estimate"].iloc[0])
        assert eq_share == pytest.approx(
            core.weighted_share_above(v, w_eq, 0.01), rel=1e-12)

    @needs_appendix
    def test_the_iqr_equals_p75_minus_p25(self):
        a03 = pd.read_csv(A03).set_index("statistic")["estimate"]
        assert float(a03["iqr"]) == pytest.approx(float(a03["P75"]) - float(a03["P25"]))


# =============================================================
# 8 — IMPORT PURITY AND REPRODUCIBILITY
# =============================================================

class TestImportPurityAndReproducibility:
    def test_importing_the_appendix_has_no_side_effects(self):
        """Requirement 18: no print, no file write, no analysis at import."""
        import contextlib
        buf = io.StringIO()
        appendix_before = (sorted(os.listdir(APPENDIX_DIR))
                           if os.path.isdir(APPENDIX_DIR) else [])
        with contextlib.redirect_stdout(buf):
            _load("09d_benchmark_appendix.py", "_app_purity")
        assert buf.getvalue() == "", f"import printed: {buf.getvalue()!r}"
        appendix_after = (sorted(os.listdir(APPENDIX_DIR))
                          if os.path.isdir(APPENDIX_DIR) else [])
        assert appendix_before == appendix_after

    def test_the_analysis_is_guarded_behind_a_main_block(self):
        """main() must be reachable only through `if __name__ == "__main__"`.

        Module-level sys.path.append() is allowed and expected — every numbered
        script in src/ needs it to import config and sq1_core. What must not
        appear at module level is a call that RUNS anything.
        """
        src = _source("09d_benchmark_appendix.py")
        assert 'if __name__ == "__main__":' in src
        tree = ast.parse(src)

        analysis_calls = {"main", "report", "write_table", "write_manifest",
                          "read_parquet", "read_csv", "to_csv"}
        # Only statements that EXECUTE at import time. A def/class body does not
        # run until called, and the If is the __main__ guard.
        deferred = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.If)
        for node in tree.body:
            if isinstance(node, deferred):
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Call):
                    name = (inner.func.attr if isinstance(inner.func, ast.Attribute)
                            else getattr(inner.func, "id", ""))
                    assert name not in analysis_calls, \
                        f"module-level {name}() would run on import"

    @needs_tracts
    def test_repeated_runs_with_the_same_inputs_reproduce_identical_outputs(self, tmp_path):
        """Requirement 19. The seed is fixed, so the bootstrap interval - the only
        stochastic output - must be byte-identical across runs.

        Two FRESH runs into two directories are compared. The published tables
        are not one of them: between a code commit and its artefact commit they
        may lawfully differ from the current code, and that difference belongs
        to the regression ledger (tests/test_sq1_regression.py), not here.
        """
        first, second = tmp_path / "first", tmp_path / "second"
        for out in (first, second):
            out.mkdir()
            r = _run_09d(out)
            assert r.returncode == 0, f"09d failed:\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}"
        changed = []
        for name in (os.path.basename(p) for p in (A01, A02, A03, A04, A05)):
            a, b = os.path.join(first, name), os.path.join(second, name)
            assert os.path.exists(a) and os.path.exists(b), f"a run wrote no {name}"
            if _sha256(a) != _sha256(b):
                changed.append(name)
        assert not changed, f"non-reproducible output(s): {changed}"

    @needs_appendix
    def test_every_required_appendix_output_exists(self):
        for path in (A01, A02, A03, A04, A05, MANIFEST):
            assert os.path.exists(path), f"missing {os.path.basename(path)}"

    @needs_appendix
    def test_the_manifest_is_complete_and_free_of_absolute_user_paths(self):
        m = json.load(io.open(MANIFEST, encoding="utf-8"))
        for key in ("analysis", "script", "role", "purpose", "executed_utc",
                    "runtime_seconds", "environment", "git", "input_hashes",
                    "years", "measure", "reference", "comparability", "inference",
                    "result", "robustness", "validation", "outputs", "warnings"):
            assert key in m, f"manifest missing {key}"
        assert m["robustness"]["recomputed_here"] is False
        assert m["inference"]["seed"] == 42
        assert m["inference"]["bootstrap_draws_requested"] == 2000
        assert "county" in m["inference"]["bootstrap_unit"]
        for digest in m["input_hashes"].values():
            assert len(digest) == 64
        blob = json.dumps(m)
        assert "C:\\Users" not in blob and "/Users/" not in blob

    @needs_appendix
    def test_the_validation_report_records_a_count_for_every_check(self):
        m = json.load(io.open(MANIFEST, encoding="utf-8"))
        v = m["validation"]
        assert v["n_checks"] == len(v["checks"]) > 0
        assert v["n_passed"] == v["n_checks"], "a validation check did not pass"
        assert v["n_rows_dropped"] == 0
        for check in v["checks"]:
            for field in ("year", "check", "n_failing", "n_rows", "outcome"):
                assert field in check

    @needs_appendix
    def test_no_stale_appendix_output_survives_beside_the_canonical_set(self):
        expected = {
            "a01_choi_definition_comparison.csv",
            "a02_choi_benchmark_comparison.csv",
            f"a03_choi_distribution_{YEAR}.csv",
            "a04_choi_robustness_summary.csv",
            "a05_choi_appendix_summary.csv",
            "sq1_choi_appendix_manifest.json",
        }
        actual = set(os.listdir(APPENDIX_DIR))
        assert actual == expected, f"unexpected appendix file(s): {actual ^ expected}"

    def test_there_is_exactly_one_appendix_script(self):
        """Requirement: the existing file was improved, not duplicated.

        SCOPED TO SQ1 on 2026-08-19. The glob ran over every `*appendix*.py` in
        src/, so it failed the moment ANOTHER research question grew an appendix
        stage — a fact about SQ3 that says nothing about whether SQ1's appendix
        was duplicated. It now checks SQ1's own numbering prefix, which is the
        claim the test was written to make.
        """
        candidates = [f for f in os.listdir(_SRC)
                      if f.endswith(".py") and f.startswith("09")
                      and re.search(r"appendix|benchmark", f, re.I)]
        assert candidates == ["09d_benchmark_appendix.py"], \
            f"expected one SQ1 appendix script, found {candidates}"


class TestPositionHeldWording:
    """09d's robustness reading says that the qualitative position held; the word
    09b reserves for its tolerance-and-reading criterion does not appear."""

    def _reading(self, any_flip: bool) -> str:
        app = _load("09d_benchmark_appendix.py", "_app_held")
        _, reading = app._conclusion_text(
            app.CONCLUSION_ABOVE_SENSITIVE, 0.0112, 0.0100, 0.0125, 3, any_flip, 18.4, 10.0)
        return reading

    def test_no_flip_reads_as_position_held(self):
        reading = self._reading(any_flip=False)
        assert reading == ("the qualitative position held across all 3 assessed checks, "
                           "the largest of which moves the estimate by 18.4%")
        assert "stable" not in reading

    def test_a_flip_still_reads_as_a_change(self):
        assert "changes under at least one assessed check" in self._reading(any_flip=True)


# =============================================================
# 12 - THE INPUT DECLARATION AND THE PRODUCER MANIFESTS
# =============================================================

class TestInputDeclaration:
    """stage_inputs() names every file the appendix reads and producer_manifests()
    the two manifests whose recorded digests those files are checked against.
    What the appendix hashes into its own manifest is unchanged."""

    def test_the_declaration_starts_with_the_hashed_tract_files_and_names_the_rest(self, tmp_path):
        app = _load("09d_benchmark_appendix.py", "_app_declared")
        base = str(tmp_path)
        proc = os.path.join(base, "processed")
        declared = app.stage_inputs(proc, base)
        hashed = [os.path.join(proc, app.FIAR_TRACT_FILENAME_TMPL.format(year=y))
                  for y in app.YEARS]              # what _load_and_validate hashes into /inputs
        paths = [i.path for i in declared]
        assert paths[:len(hashed)] == hashed
        assert set(paths[len(hashed):]) == (
            {os.path.join(base, app.PRIMARY_DIR, n) for n in app.REQUIRED_PRIMARY}
            | {os.path.join(base, app.ROBUSTNESS_DIR, n) for n in app.OPTIONAL_ROBUSTNESS}
            | {os.path.join(base, app.PRIMARY_MANIFEST_PATH)})
        assert ({os.path.basename(i.path) for i in declared if i.optional}
                == set(app.OPTIONAL_ROBUSTNESS))
        run = f"{app.PRIMARY_STAGE_SCRIPT} --income-basis {app.ANALYSIS_INCOME_BASIS}"
        assert {i.produced_by for i in declared if not i.optional} == {run}
        assert {i.produced_by for i in declared if i.optional} == {app.ROBUSTNESS_STAGE_SCRIPT}

    def test_it_names_09_and_09b_as_its_producers(self, tmp_path):
        app = _load("09d_benchmark_appendix.py", "_app_producers")
        base = str(tmp_path)
        assert app.producer_manifests(base) == [
            (os.path.join(base, app.PRIMARY_MANIFEST_PATH), app.PRIMARY_STAGE_SCRIPT),
            (os.path.join(base, app.ROBUSTNESS_MANIFEST_PATH), app.ROBUSTNESS_STAGE_SCRIPT)]
        paths = core.basis_paths(app.ANALYSIS_INCOME_BASIS)
        assert app.PRIMARY_MANIFEST_PATH == paths.primary_manifest
        assert app.ROBUSTNESS_MANIFEST_PATH == paths.robustness_manifest

    def test_the_robustness_manifest_reader_adds_the_primary_tables_09b_compared_against(self):
        app = _load("09d_benchmark_appendix.py", "_app_entries")
        manifest = {
            "script": "09b_SQ1_robustness.py",
            "inputs": [{"path": "data/processed/x.parquet", "sha256": "a" * 64}],
            "depends_on_primary": {"directory": "output/tables/sq1/primary",
                                   "sha256": {"01_sample_and_rr2_audit.csv": "b" * 64}},
        }
        assert app.robustness_manifest_entries(manifest, "m.json", "09b_SQ1_robustness.py") == [
            ("data/processed/x.parquet", "a" * 64),
            ("output/tables/sq1/primary/01_sample_and_rr2_audit.csv", "b" * 64)]

    def test_a_robustness_manifest_without_the_block_refuses(self):
        app = _load("09d_benchmark_appendix.py", "_app_entries_missing")
        with pytest.raises(RuntimeError, match="depends_on_primary"):
            app.robustness_manifest_entries(
                {"script": "09b_SQ1_robustness.py", "inputs": []}, "m.json",
                "09b_SQ1_robustness.py")


# =============================================================
# 13 - THE PRODUCER-INPUT CHECK IS WIRED INTO main()
# =============================================================

class _Sentinel(Exception):
    """Raised by the first real step after the guard: reaching it proves the
    guard let the run proceed."""


def _write_manifest_json(path: str, script: str, pairs, extra=None) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = {"script": script, "inputs": [{"path": p, "sha256": d} for p, d in pairs]}
    body.update(extra or {})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(body, fh)


def _touch(path: str, payload: bytes = b"x") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(payload)


class TestProducerGuardWiring:
    """main() validates the declaration and checks 09's manifest, and 09b's through
    robustness_manifest_entries when a robustness table is present, before the
    basis is even read; a changed primary table that 09b compared against is
    refused naming 09b; --force proceeds."""

    def test_main_checks_09_and_09b_before_reading_the_basis(self):
        tree = ast.parse(_source("09d_benchmark_appendix.py"))
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        src = ast.unparse(main)
        assert "core_io.validate_inputs(stage_inputs(proc_dir, base_dir), base_dir)" in src
        assert "producer_manifests(base_dir)" in src
        assert "entries=robustness_manifest_entries if from_robustness else None" in src
        assert src.index("assert_producer_inputs_current(") < src.index("set_basis_from_primary_manifest(")
        assert "producer_stale=producer_stale" in src
        wm = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "write_manifest")
        assert "stale_inputs=producer_stale or ()" in ast.unparse(wm)

    def _root(self, tmp_path, app, with_robustness=True):
        base = str(tmp_path)
        proc = os.path.join(base, "data", "processed")
        for i in app.stage_inputs(proc, base):
            if i.optional and not with_robustness:
                continue
            _touch(i.path)
        tract = os.path.join(proc, app.FIAR_TRACT_FILENAME_TMPL.format(year=app.YEARS[0]))
        audit = os.path.join(base, app.PRIMARY_DIR, app.PRIMARY_AUDIT)
        bench = os.path.join(base, app.PRIMARY_DIR, app.PRIMARY_BENCHMARK)
        matched = os.path.join(proc, "matched_tract_B19013_2023.parquet")
        _touch(matched)
        (primary_manifest, primary_script), (rob_manifest, rob_script) = app.producer_manifests(base)
        _write_manifest_json(primary_manifest, primary_script, [
            (core_io.project_relative(matched, base), core_io.sha256_file(matched))])
        if with_robustness:
            _write_manifest_json(rob_manifest, rob_script, [
                (core_io.project_relative(tract, base), core_io.sha256_file(tract))], extra={
                "depends_on_primary": {
                    "directory": app.PRIMARY_DIR.replace(os.sep, "/"),
                    "sha256": {app.PRIMARY_AUDIT: core_io.sha256_file(audit),
                               app.PRIMARY_BENCHMARK: core_io.sha256_file(bench)}}})
        return base, proc, audit, matched

    def _wire(self, monkeypatch, app, base, proc):
        import types
        out = types.SimpleNamespace(manifest=os.path.join(base, "m.json"), log_rel="log")
        monkeypatch.setattr(app, "_resolve_run_dirs", lambda output_dir: (
            base, proc, out, os.path.join(base, "appendix")))
        monkeypatch.setattr(core_io, "require_clean_working_tree", lambda *a, **k: {})

        def sentinel(*a, **k):
            raise _Sentinel()
        monkeypatch.setattr(app, "set_basis_from_primary_manifest", sentinel)

    def test_a_current_root_passes_and_the_run_proceeds(self, tmp_path, monkeypatch):
        app = _load("09d_benchmark_appendix.py", "_app_guard_pass")
        base, proc, _, _ = self._root(tmp_path, app)
        self._wire(monkeypatch, app, base, proc)
        with pytest.raises(_Sentinel):
            app.main()

    def test_a_primary_table_09b_compared_against_that_changed_is_refused_naming_09b(
            self, tmp_path, monkeypatch):
        app = _load("09d_benchmark_appendix.py", "_app_guard_refuse")
        base, proc, audit, _ = self._root(tmp_path, app)
        self._wire(monkeypatch, app, base, proc)
        _touch(audit, b"09 re-ran, 09b did not")
        with pytest.raises(RuntimeError) as exc:
            app.main()
        msg = str(exc.value)
        assert "09b_SQ1_robustness.py" in msg
        assert core_io.project_relative(audit, base) in msg
        assert "matched_tract" not in msg
        monkeypatch.setattr(app, "FORCE", True)
        with pytest.raises(_Sentinel):
            app.main()

    def test_a_changed_09_input_is_refused_naming_09(self, tmp_path, monkeypatch):
        app = _load("09d_benchmark_appendix.py", "_app_guard_refuse_09")
        base, proc, _, matched = self._root(tmp_path, app)
        self._wire(monkeypatch, app, base, proc)
        _touch(matched, b"07 re-ran, 09 did not")
        with pytest.raises(RuntimeError) as exc:
            app.main()
        assert "09_SQ1_national.py" in str(exc.value)
        assert core_io.project_relative(matched, base) in str(exc.value)

    def test_without_a_robustness_table_09bs_manifest_is_not_required(self, tmp_path, monkeypatch):
        app = _load("09d_benchmark_appendix.py", "_app_guard_no_rob")
        base, proc, _, _ = self._root(tmp_path, app, with_robustness=False)
        self._wire(monkeypatch, app, base, proc)
        assert not os.path.exists(app.producer_manifests(base)[1][0])
        with pytest.raises(_Sentinel):
            app.main()

    def test_a_robustness_table_without_its_manifest_is_refused(self, tmp_path, monkeypatch):
        app = _load("09d_benchmark_appendix.py", "_app_guard_rob_no_manifest")
        base, proc, _, _ = self._root(tmp_path, app, with_robustness=False)
        self._wire(monkeypatch, app, base, proc)
        _touch(os.path.join(base, app.ROBUSTNESS_DIR, app.ROB_NO_CONTENTS))
        with pytest.raises(FileNotFoundError) as exc:
            app.main()
        assert "09b_SQ1_robustness.py" in str(exc.value)
