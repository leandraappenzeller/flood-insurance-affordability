"""
tests/test_09b_upstream_alignment.py — the robustness battery reproduces the
FINAL Stage-07 geography, and changes only what each check says it changes
=========================================================================
WHAT THIS PROVES.

09b rebuilds the analysis sample through 07's own Step C and Step D so that a
robustness check differs from the primary analysis in exactly one declared way.
That only holds if the rebuild is handed the SAME geography inputs. It was not:
_rebuild_sample() called match_acs() without the Connecticut relationship file
and without the income basis, so every legacy CT-coded tract failed the ACS join
and left the rebuilt sample — 285 tracts and 13,690 policies in force in 2024.
ROB3's "min-10 vs min-25" difference therefore also contained the complete
removal of Connecticut, and ROB3b's "no rescue" sensitivity silently removed a
geography harmonisation that is not a rescue at all.

The tests below pin, against the live pipeline:

  1. PARITY. At the primary floor the rebuild reproduces the primary sample
     exactly — same tracts, same policies, same premiums, same income, same
     FIAR. That equality is what makes the min-25 run a one-factor check.
  2. ONE FACTOR. ROB3 differs from the primary rebuild in min_policies and in
     nothing else, and it keeps Connecticut and the exact-partition vintage
     rules.
  3. ROB3b CHANGES ONLY WHAT IT DECLARES: both rescue rules off, Connecticut
     harmonisation still on.
  4. ROB4 AUDITS THE THREE FINAL OUTCOMES, exhaustively and exclusively, against
     the authoritative topology and 07's own reason vocabulary — and fails
     loudly on a contradiction instead of modelling around it.
  5. ROB1b DOES NOT LOSE A LEGACY-KEY TRACT to a merge on the modern key, and
     reports the common support it actually rests on.

These tests WRITE NOTHING outside tmp_path.

RUN
---
  python -m pytest tests/test_09b_upstream_alignment.py -v
"""

from __future__ import annotations

import importlib.util
import inspect
import os
import sys

import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_geo  # noqa: E402

_RAW = os.path.join(_ROOT, "data", "raw")
_PROC = os.path.join(_ROOT, "data", "processed")
XWALK = os.path.join(_RAW, "tab20_tract20_tract10_natl.txt")
CTREL = os.path.join(_RAW, core_geo.CT_RELATIONSHIP_FILENAME)
NFIP = os.path.join(_PROC, "nfip_sfh_analysis.parquet")


def _load(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ROB = _load("09b_SQ1_robustness.py", "_align_rob")
MATCH = _load("07_acs_nfip_match.py", "_align_match")
ROB.set_income_basis("B19013")


def _main_source() -> str:
    """The source of main() AND of every part it is made of (CL-2 B12).

    The locks on main() read this, not inspect.getsource(ROB.main): main() is a
    sequencer now, and a lock that read only the sequencer would have stopped
    seeing a guarded statement the moment it moved into a part.
    TestMainPartsAreComplete keeps ROB._MAIN_PARTS honest."""
    return "\n".join(inspect.getsource(f) for f in ROB._MAIN_PARTS)


def _parts_source(parts: tuple) -> str:
    """The source of a decomposed function AND of every part it is made of. A lock that
    read only the entry point would stop seeing a guarded statement the moment it moved
    into a part (CL-2 B15)."""
    return "\n".join(inspect.getsource(f) for f in parts)


def _assert_block_is_listed(parts: tuple, entry) -> None:
    """Every function defined between the first and the last part is ON the parts list."""
    assert entry in parts
    lines = [inspect.getsourcelines(p)[1] for p in parts]
    first, last = min(lines), max(lines)
    in_block = {f.__name__ for _, f in inspect.getmembers(ROB, inspect.isfunction)
                if f.__module__ == ROB.__name__
                and first <= inspect.getsourcelines(f)[1] <= last}
    assert in_block == {p.__name__ for p in parts}, (
        f"functions defined among the parts of {entry.__name__} but not on its parts list: "
        f"{sorted(in_block - {p.__name__ for p in parts})}")


def _assert_every_part_is_reached(parts: tuple, entry) -> None:
    """No padding: each listed part is called, directly or through another part, from the
    entry point."""
    import ast
    import textwrap
    by_name = {p.__name__: p for p in parts}
    reached, todo = {entry.__name__}, [entry.__name__]
    while todo:
        tree = ast.parse(textwrap.dedent(inspect.getsource(by_name[todo.pop()])))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in by_name and node.func.id not in reached):
                reached.add(node.func.id)
                todo.append(node.func.id)
    assert reached == set(by_name), sorted(set(by_name) - reached)


needs_census = pytest.mark.skipif(
    not (os.path.exists(XWALK) and os.path.exists(CTREL)),
    reason="needs the two official Census files in data/raw; data/ is gitignored")
needs_pipeline = pytest.mark.skipif(
    not (os.path.exists(NFIP) and os.path.exists(XWALK) and os.path.exists(CTREL)
         and all(os.path.exists(os.path.join(_PROC, ROB.fiar_tract_filename(y)))
                 for y in ROB.YEARS)),
    reason="needs the canonical Stage-07/09 artefacts in data/processed")


# ---------------------------------------------------------------------------
# Rebuilds are expensive: build each variant once for the whole module.
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def con():
    import duckdb
    c = duckdb.connect()
    c.execute("SET memory_limit='3GB'")
    c.execute("SET threads=2")
    yield c
    c.close()


@pytest.fixture(scope="module")
def rebuilt(con):
    """The three samples the battery needs, all read-only."""
    out = {}
    out["primary_floor"] = ROB._rebuild_sample(
        con, NFIP, _PROC, _RAW, ROB.MIN_POLICIES_PER_TRACT, True, True)
    out["rob3"] = ROB._rebuild_sample(
        con, NFIP, _PROC, _RAW, ROB.ROB3_MIN_POLICIES, True, True)
    out["rob3b"] = ROB._rebuild_sample(
        con, NFIP, _PROC, _RAW, ROB.MIN_POLICIES_PER_TRACT, False, False)
    return out


@pytest.fixture(scope="module")
def primary():
    return {y: pd.read_parquet(os.path.join(_PROC, ROB.fiar_tract_filename(y)))
            for y in ROB.YEARS}


@pytest.fixture(scope="module")
def topology():
    return core_geo.classify_vintage_topology(XWALK, CTREL).set_index("legacy_fips11")


# ===========================================================================
# 1-6. ROB3
# ===========================================================================
@needs_pipeline
class TestRob3ReproducesTheFinalGeography:

    COMPARED = ("n_policies", "mean_premium", "median_premium", "median_hh_income")

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_the_primary_floor_rebuild_reproduces_the_primary_sample(
            self, rebuilt, primary, year):
        """Requirement 1. Without this equality ROB3's difference from the
        primary estimate is not attributable to the floor."""
        pri, rob = primary[year], rebuilt["primary_floor"][year]
        assert set(rob["fips11"]) == set(pri["fips11"]), (
            "the rebuilt tract set differs from the primary one; "
            f"missing {len(set(pri['fips11']) - set(rob['fips11']))}, "
            f"extra {len(set(rob['fips11']) - set(pri['fips11']))}")
        assert len(rob) == len(pri)
        # The index dtype differs only because one frame came back from parquet
        # (StringDtype) and the other was built in memory (object). The KEYS are
        # identical, which the set comparison above has already established.
        a = pri.assign(fips11=pri["fips11"].astype(str)).set_index("fips11").sort_index()
        b = rob.assign(fips11=rob["fips11"].astype(str)).set_index("fips11").sort_index()
        for col in self.COMPARED + (ROB.core.FIAR_DEF_CBO, ROB.core.FIAR_DEF_MEAN):
            pd.testing.assert_series_equal(
                a[col].astype(float), b[col].astype(float),
                check_names=False, rtol=1e-12, atol=0.0)

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_aggregate_parity(self, rebuilt, primary, year):
        pri, rob = primary[year], rebuilt["primary_floor"][year]
        assert int(rob["n_policies"].sum()) == int(pri["n_policies"].sum())

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_connecticut_survives_the_rebuild(self, rebuilt, primary, year):
        """Requirement 3. The defect this repair exists for: the rebuild used to
        contain no Connecticut tract at all."""
        pri, rob = primary[year], rebuilt["primary_floor"][year]
        ct_primary = set(pri.loc[pri["fips11"].str[:2] == "09", "fips11"])
        ct_rebuilt = set(rob.loc[rob["fips11"].str[:2] == "09", "fips11"])
        assert ct_primary, "the primary sample has no CT tract; the premise is gone"
        assert ct_rebuilt == ct_primary

    def test_the_rebuild_passes_every_geography_input(self):
        """Requirement 3, at the source: a missing keyword here is exactly how
        the harmonisation was lost, and a behavioural test on one year would not
        show which input went missing."""
        src = inspect.getsource(ROB._rebuild_sample)
        assert "ct_relationship_path=ct_relationship_path" in src, (
            "match_acs is called without the Connecticut relationship file, so "
            "every legacy CT-coded tract will fail the ACS join")
        assert "income_basis=BASIS.basis" in src, (
            "match_acs is called without the income basis, so 07's vintage gate "
            "cannot withhold reconstruction from a basis that may not have it")
        assert "crosswalk_path" in src and 'if vintage_rescue else ""' not in src, (
            "the crosswalk is withheld to disable the rescue; that also disables "
            "the CT harmonisation, which is not a rescue")

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_rob3_changes_the_floor_and_nothing_else(self, rebuilt, year):
        """Requirement 2. ROB3 removes tracts by the floor and does nothing else:
        no tract enters that the primary-floor rebuild does not have, every tract
        clearly above the stricter floor is kept, and the floor visibly bites.

        The exact retained set cannot be reconstructed from the MATCHED frames
        alone, and asserting that it can would be wrong rather than strict: the
        floor is applied to the Step A+B aggregate BEFORE the ACS match, so a
        tract may clear 25 in a year in which it never reaches a matched frame
        and still be retained by cross-year retention (06081606201 is exactly
        that case). What is asserted here holds under that rule."""
        base, rob = rebuilt["primary_floor"][year], rebuilt["rob3"][year]
        assert set(rob["fips11"]) <= set(base["fips11"]), "ROB3 invented a tract"
        # Upward closure: a tract at or above the stricter floor in any year it
        # is matched in cannot be dropped by a floor of 25.
        clears_any = set()
        for y in ROB.YEARS:
            b = rebuilt["primary_floor"][y]
            clears_any |= set(b.loc[b["n_policies"] >= ROB.ROB3_MIN_POLICIES, "fips11"])
        assert clears_any <= set(rob["fips11"]) | (clears_any - set(base["fips11"]))
        assert len(rob) < len(base), "the stricter floor removed nothing"

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_rob3_keeps_the_exact_partition_vintage_rules(
            self, rebuilt, topology, year):
        """Requirements 4 and 6. Every reconstructed tract in ROB3 is an exact
        partition with no shared successor, and carries the grouped-data method:
        a merge or many_to_many tract cannot be rescued inside ROB3."""
        rob = rebuilt["rob3"][year]
        rescued = rob[rob["income_vintage_rescued"]]
        assert len(rescued), "no vintage reconstruction happened; the test is vacuous"
        for fips in rescued["fips11"]:
            assert fips in topology.index
            assert (topology.loc[fips, "vintage_topology"]
                    in core_geo.EXACT_PARTITION_TOPOLOGIES)
            assert float(topology.loc[fips, "max_predecessors_per_successor"]) <= 1
        assert (rescued["income_rescue_method"]
                == MATCH.INCOME_RESCUE_METHOD_EXACT).all()

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_a_missing_successor_tract_is_not_reconstructed_in_rob3(
            self, rebuilt, year):
        """Requirement 5. A tract 07 refused for an incomplete successor set must
        not reappear as a ROB3 reconstruction."""
        unmatched = pd.read_csv(
            os.path.join(_PROC, ROB.unmatched_tracts_filename()), dtype={"fips11": str})
        unmatched["fips11"] = unmatched["fips11"].str.zfill(11)
        refused = set(unmatched.loc[
            (unmatched["year"] == year)
            & (unmatched["vintage_unrescued_reason"]
               == MATCH.UNRESCUED_MISSING_SUCCESSOR_ACS), "fips11"])
        assert refused, "no refusal in the canonical data; the test is vacuous"
        rob = rebuilt["rob3"][year]
        assert not (refused & set(rob.loc[rob["income_vintage_rescued"], "fips11"]))


# ===========================================================================
# 7. ROB3b
# ===========================================================================
@needs_pipeline
class TestRob3bChangesOnlyItsTwoRules:

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_vintage_reconstruction_is_off(self, rebuilt, year):
        rob = rebuilt["rob3b"][year]
        assert int(rob["income_vintage_rescued"].sum()) == 0

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_connecticut_harmonisation_is_still_on(self, rebuilt, primary, year):
        """The point of the repair: 'no vintage rescue' must not silently mean
        'no Connecticut geography'."""
        rob = rebuilt["rob3b"][year]
        ct = rob.loc[rob["fips11"].str[:2] == "09", "fips11"]
        assert len(ct) > 0, (
            "ROB3b contains no Connecticut tract, so the rename was disabled "
            "along with the rescues")
        legacy = set(core_geo.CT_LEGACY_COUNTY_FIPS)
        assert not any(f[:5] in legacy for f in ct), (
            "ROB3b carries legacy CT county codes, so the keys were never "
            "harmonised to the planning-region geography")

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_it_is_the_primary_floor_sample_minus_the_two_rules(
            self, rebuilt, year):
        """It removes rows; it must never add or alter one."""
        base = rebuilt["primary_floor"][year]
        rob = rebuilt["rob3b"][year]
        assert set(rob["fips11"]) <= set(base["fips11"])
        a = base.set_index("fips11").loc[sorted(rob["fips11"])]
        b = rob.set_index("fips11").loc[sorted(rob["fips11"])]
        pd.testing.assert_series_equal(a["median_premium"].astype(float),
                                       b["median_premium"].astype(float),
                                       check_names=False)


# ===========================================================================
# 8-13. ROB4
# ===========================================================================
@needs_pipeline
class TestRob4AuditsTheThreeFinalOutcomes:

    @pytest.fixture(scope="class")
    def audit(self, primary):
        return ROB.run_rob4_vintage_crosswalk(_PROC, _RAW, primary)

    def test_the_category_list_covers_every_final_outcome(self):
        """Requirement 8."""
        for label in (MATCH.VINTAGE_RESCUED, MATCH.VINTAGE_REQUIRES_ALLOCATION,
                      MATCH.VINTAGE_UNRESCUED):
            assert label in ROB.VINTAGE_CATEGORIES

    def test_the_accounting_is_exhaustive_and_exclusive(self, audit):
        """Requirement 9. No vintage candidate may vanish or be counted twice."""
        summary, tract, _ = audit
        assert not summary.empty
        for _, r in summary.iterrows():
            assert bool(r["accounting_balanced"]), r.to_dict()
            assert (int(r["n_rescued"]) + int(r["n_requires_allocation"])
                    + int(r["n_unrescued"]) + int(r["n_unresolved_vintage_label"])
                    == int(r["n_vintage_candidates"]))
            year_rows = tract[tract["year"] == int(r["year"])]
            assert year_rows["fips11"].is_unique

    def test_rescued_rows_have_exact_partition_topology(self, audit):
        """Requirement 10."""
        _, tract, _ = audit
        resc = tract[tract["category"] == MATCH.VINTAGE_RESCUED]
        assert len(resc)
        assert set(resc["vintage_topology_relationship_file"]) <= set(
            core_geo.EXACT_PARTITION_TOPOLOGIES)
        assert (resc["max_predecessors_per_successor"] <= 1).all()

    def test_allocation_rows_have_allocation_topology(self, audit):
        """Requirement 11."""
        _, tract, _ = audit
        alloc = tract[tract["category"] == MATCH.VINTAGE_REQUIRES_ALLOCATION]
        assert len(alloc)
        assert set(alloc["vintage_topology_relationship_file"]) <= {
            core_geo.TOPOLOGY_MERGE, core_geo.TOPOLOGY_MANY_TO_MANY}

    def test_allocation_rows_carry_no_data_gap_reason(self, audit):
        """Requirement 13. An exclusion by methodology must not be reported as a
        missing-data failure."""
        _, tract, _ = audit
        alloc = tract[tract["category"] == MATCH.VINTAGE_REQUIRES_ALLOCATION]
        assert (alloc["vintage_unrescued_reason"] == "").all()

    def test_unrescued_rows_carry_an_allowed_reason(self, audit):
        """Requirement 12, against 07's own vocabulary rather than a local copy."""
        _, tract, _ = audit
        allowed = {MATCH.UNRESCUED_MISSING_SUCCESSOR_ACS,
                   MATCH.UNRESCUED_DEGENERATE_BRACKETS,
                   MATCH.UNRESCUED_NO_RELATIONSHIP,
                   MATCH.UNRESCUED_BASIS_WITHHELD}
        unresc = tract[tract["category"] == MATCH.VINTAGE_UNRESCUED]
        assert len(unresc)
        assert set(unresc["vintage_unrescued_reason"]) <= allowed

    def test_the_canonical_classification_passes(self, audit):
        summary, _, warnings = audit
        assert summary["audit_pass"].all(), summary.to_dict("records")
        assert not warnings, warnings

    def test_a_contradiction_fails_the_audit_instead_of_being_modelled(
            self, tmp_path, primary, topology):
        """A rescued tract whose topology needs allocation must be reported as an
        audit failure - never absorbed into another sensitivity."""
        merge_ids = topology.index[
            topology["vintage_topology"] == core_geo.TOPOLOGY_MANY_TO_MANY]
        bad = sorted(merge_ids)[0]
        year = ROB.YEARS[-1]
        pd.DataFrame([{
            "year": year, "fips11": bad, "state_fips": bad[:2], "propertyState": "XX",
            "n_policies": 12, "category": MATCH.VINTAGE_RESCUED,
            "vintage_topology": core_geo.TOPOLOGY_MANY_TO_MANY,
            "n_successors": 2, "max_predecessors_per_successor": 2,
            "vintage_unrescued_reason": "",
        }]).to_csv(tmp_path / ROB.unmatched_tracts_filename(), index=False)
        summary, tract, warnings = ROB.run_rob4_vintage_crosswalk(
            str(tmp_path), _RAW, primary)
        assert not bool(summary["audit_pass"].iloc[0])
        assert "rescued_topology_not_exact_partition" in tract["violations"].iloc[0]
        assert any("AUDIT FAILURE" in w for w in warnings)

    def test_an_unrescued_row_without_a_reason_fails_the_audit(
            self, tmp_path, primary, topology):
        pure = topology.index[topology["vintage_topology"] == core_geo.TOPOLOGY_PURE_SPLIT]
        code = sorted(pure)[0]
        pd.DataFrame([{
            "year": ROB.YEARS[-1], "fips11": code, "state_fips": code[:2],
            "propertyState": "XX", "n_policies": 7,
            "category": MATCH.VINTAGE_UNRESCUED,
            "vintage_topology": core_geo.TOPOLOGY_PURE_SPLIT,
            "n_successors": 2, "max_predecessors_per_successor": 1,
            "vintage_unrescued_reason": "",
        }]).to_csv(tmp_path / ROB.unmatched_tracts_filename(), index=False)
        summary, tract, _ = ROB.run_rob4_vintage_crosswalk(str(tmp_path), _RAW, primary)
        assert not bool(summary["audit_pass"].iloc[0])
        assert "unrescued_without_allowed_reason" in tract["violations"].iloc[0]

    def test_rob4_produces_no_estimate(self, audit):
        """ROB4 must stay an audit: it may not emit a FIAR value."""
        summary, tract, _ = audit
        for frame in (summary, tract):
            assert not [c for c in frame.columns
                        if "fiar" in c.lower() or "cbo_analog" in c.lower()]


# ===========================================================================
# 14-17. ROB1b
# ===========================================================================
@needs_pipeline
class TestRob1bKeepsLegacyKeyTracts:

    @pytest.fixture(scope="class")
    def result(self, primary):
        cpi = ROB.core_io.load_cpi_u(_ROOT) if hasattr(ROB.core_io, "load_cpi_u") else None
        if cpi is None:
            import csv
            cpi = {}
            with open(os.path.join(_ROOT, ROB.core_io.CPI_U_REFERENCE_PATH),
                      encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    cpi[int(row["year"])] = float(row["cpi_u_annual_average"])
        warnings: list[str] = []
        df = ROB.run_rob1b_income_vintage_tract_level(_PROC, _RAW, primary, warnings, cpi)
        return df, warnings

    def test_a_vintage_rescued_legacy_key_tract_is_not_silently_lost(self, result):
        """Requirement 14. A merge on the modern key drops every reconstructed
        tract; the recovery path must put them back."""
        df, _ = result
        assert not df.empty
        r = df.iloc[0]
        assert int(r["n_tracts_recovered_exact_partition"]) > 0, (
            "no legacy-key tract was recovered, so the prior-vintage merge is "
            "still losing 07's reconstructed tracts")
        assert int(r["n_tracts_common_support"]) > int(r["n_tracts_direct_prior_match"])

    def test_the_recovery_uses_the_approved_exact_partition_function(self):
        """Requirement 15. Not a second estimator, and not an average of
        successor medians."""
        src = _parts_source(ROB._ROB1B_PARTS)
        assert "_MATCH.rescue_vintage_tracts" in src
        for banned in ("AREALAND", "np.average", "mean()", "weighted_avg"):
            assert banned not in src, f"ROB1b appears to reimplement a denominator: {banned}"

    def test_both_estimates_are_computed_on_the_same_rows(self, result):
        """Requirement 16. The reference is the current vintage on the common
        support, so the difference cannot absorb a composition change."""
        df, _ = result
        r = df.iloc[0]
        src = _parts_source(ROB._ROB1B_PARTS)
        assert 'inc_now = joined["median_hh_income"]' in src
        assert 'inc_prior_nominal = joined["income_prior_vintage"]' in src
        if not bool(r["coverage_complete"]):
            assert "common-support" in str(r["reference_estimate_scope"])

    def test_full_and_common_support_counts_are_reported_separately(self, result):
        """Requirement 17."""
        df, _ = result
        r = df.iloc[0]
        for col in ("n_tracts_primary_full", "n_tracts_common_support",
                    "share_primary_covered", "n_tracts_direct_prior_match",
                    "n_tracts_recovered_exact_partition",
                    "n_tracts_prior_income_unavailable"):
            assert col in df.columns
        assert (int(r["n_tracts_direct_prior_match"])
                + int(r["n_tracts_recovered_exact_partition"])
                == int(r["n_tracts_common_support"]))
        assert (int(r["n_tracts_common_support"])
                + int(r["n_tracts_prior_income_unavailable"])
                == int(r["n_tracts_primary_full"]))

    def test_incomplete_coverage_is_stated_not_claimed_away(self, result):
        """The check may say 'the SAME primary tracts' only when it is true."""
        df, warnings = result
        r = df.iloc[0]
        if not bool(r["coverage_complete"]):
            assert "SAME primary tracts" not in str(r["assumption_changed"])
            assert "common-support subset" in str(r["assumption_changed"])
            assert any("common-support" in w for w in warnings)


class TestRob1bPartsAreComplete:
    """The two ROB1b locks above read ROB._ROB1B_PARTS. They are only as strong as that
    list: a helper split out of the check and left off it would carry its statements out
    of both locks' sight (CL-1 B4 form)."""

    def test_every_function_defined_in_the_rob1b_block_is_a_part(self):
        _assert_block_is_listed(ROB._ROB1B_PARTS, ROB.run_rob1b_income_vintage_tract_level)

    def test_every_part_is_reached_from_the_rob1b_entry_point(self):
        _assert_every_part_is_reached(
            ROB._ROB1B_PARTS, ROB.run_rob1b_income_vintage_tract_level)


# ===========================================================================
# 18-20. INPUTS AND OUTPUT CONFINEMENT
# ===========================================================================
class TestInputAndOutputContract:

    def test_the_geography_files_are_declared_inputs(self):
        """Requirement 18."""
        declared = {os.path.basename(i.path)
                    for i in ROB.require_geography_inputs(_ROOT)}
        assert ROB.CROSSWALK_FILENAME in declared
        assert ROB.CT_RELATIONSHIP_FILENAME in declared
        for year in ROB.YEARS:
            assert ROB.ACS_ANALYSIS_FILENAME_TMPL.format(year=year) in declared
            assert ROB.acs_raw_income_filename(year) in declared

    def test_the_ct_filename_comes_from_core_geo(self):
        """Not restated here, so 07, 10 and this battery cannot drift apart."""
        assert ROB.CT_RELATIONSHIP_FILENAME == core_geo.CT_RELATIONSHIP_FILENAME

    def test_the_geography_files_are_hashed_into_the_manifest(self):
        src = _main_source()
        block = src[src.index("input_paths = "):]
        block = block[:block.index("inputs = {")]
        for token in ("CROSSWALK_FILENAME", "CT_RELATIONSHIP_FILENAME",
                      "ACS_ANALYSIS_FILENAME_TMPL", "acs_raw_income_filename"):
            assert token in block, f"{token} is read but not hashed into the manifest"

    def test_the_input_documentation_no_longer_calls_geography_optional(self):
        src = open(os.path.join(_SRC, "09b_SQ1_robustness.py"), encoding="utf-8").read()
        head = src[:src.index("OUTPUT  (robustness directory ONLY)")]
        assert "(optional)" not in head

    def test_primary_outputs_are_protected(self):
        """Requirement 19. The battery re-hashes the primary tree and refuses to
        continue if it moved."""
        assert hasattr(ROB, "assert_primary_unchanged")
        src = _main_source()
        assert "assert_primary_unchanged(primary)" in src

    def test_nothing_is_written_outside_the_robustness_directory(self):
        """Requirement 20."""
        src = inspect.getsource(ROB.assert_robustness_only)
        assert "robustness" in src
        with pytest.raises(Exception):
            ROB.assert_robustness_only(["output/tables/sq1/primary/02_fiar_distribution.csv"])


class TestMainPartsAreComplete:
    """The two locks above read ROB._MAIN_PARTS through _main_source(). They are
    only as strong as that list: a helper split out of main() and left off it
    would carry its statements out of both locks' sight (CL-1 B4 form)."""

    def test_every_function_defined_in_the_main_block_is_a_part(self):
        parts = ROB._MAIN_PARTS
        assert ROB.main in parts
        lines = [inspect.getsourcelines(p)[1] for p in parts]
        first, last = min(lines), max(lines)
        in_block = {f.__name__ for _, f in inspect.getmembers(ROB, inspect.isfunction)
                    if f.__module__ == ROB.__name__
                    and first <= inspect.getsourcelines(f)[1] <= last}
        assert in_block == {p.__name__ for p in parts}, (
            "functions defined among main()'s parts but not listed in _MAIN_PARTS: "
            f"{sorted(in_block - {p.__name__ for p in parts})}")

    def test_every_part_is_reached_from_main(self):
        """No padding: each listed part is called, directly or through another
        part, from main()."""
        import ast
        import textwrap
        by_name = {p.__name__: p for p in ROB._MAIN_PARTS}
        reached, todo = {"main"}, ["main"]
        while todo:
            tree = ast.parse(textwrap.dedent(inspect.getsource(by_name[todo.pop()])))
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id in by_name and node.func.id not in reached):
                    reached.add(node.func.id)
                    todo.append(node.func.id)
        assert reached == set(by_name), sorted(set(by_name) - reached)


# ===========================================================================
# ROB2 — the fixed reference set T must be a tract SELECTION inside the
# primary geography, never a geography of its own
# ===========================================================================
# ROB2 used to join the no-contents subsample to the raw ACS table on the NFIP
# key, with no Connecticut harmonisation and nothing that could see a retired
# 2010 GEOID. Both kinds of tract therefore failed that join and left T for a
# reason that had nothing to do with contents coverage: 120 CT + 87 legacy-key
# tracts in 2023, 115 CT + 2 in 2024.
@needs_pipeline
class TestRob2UsesThePrimaryGeography:

    @pytest.fixture(scope="class")
    def rob2(self, con):
        """ROB2's own output frame, computed once. Reads only."""
        return ROB.run_rob2_no_contents(con, NFIP, _RAW, {
            y: pd.read_parquet(os.path.join(_PROC, ROB.fiar_tract_filename(y)))
            for y in ROB.YEARS})

    @pytest.fixture(scope="class")
    def rebuilt_T(self, con, primary):
        """T and the two frames ROB2 forms it from, rebuilt the way ROB2 does."""
        import contextlib
        import io as _io
        out = {}
        for year in ROB.YEARS:
            with contextlib.redirect_stdout(_io.StringIO()):
                sub = MATCH.aggregate_year(con, NFIP, year, building_only=True)
            sub["fips11"] = sub["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
            raw_keys = list(sub["fips11"])
            sub = sub[sub["n_policies"] >= ROB.MIN_POLICIES_PER_TRACT].copy()
            harmonised, report = core_geo.harmonize_ct_tracts(
                sub["fips11"], XWALK, CTREL)
            sub = sub.assign(fips11=harmonised)
            full = primary[year]
            merged = sub.merge(full[["fips11", "median_hh_income"]],
                               on="fips11", how="inner")
            T = sorted(set(merged["fips11"]) & set(full["fips11"]))
            out[year] = {
                "raw_keys": raw_keys, "sub": merged, "full": full, "T": T,
                "report": report,
            }
        return out

    # --- 1-3. Connecticut ---------------------------------------------------
    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_connecticut_is_in_the_reference_set(self, rebuilt_T, year):
        """Requirement 1. The defect: T contained no Connecticut tract at all."""
        T = rebuilt_T[year]["T"]
        assert sum(1 for f in T if f[:2] == "09") > 0, (
            "T has no Connecticut tract, so CT is still being excluded by an "
            "identifier mismatch rather than by the contents-coverage rule")

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_no_legacy_ct_key_reaches_the_join(self, rebuilt_T, year):
        """Requirement 2. A legacy county-coded key cannot match the modern
        universe, so its presence would mean the rename never ran."""
        legacy = set(core_geo.CT_LEGACY_COUNTY_FIPS)
        d = rebuilt_T[year]
        assert not any(f[:5] in legacy for f in d["sub"]["fips11"])
        assert not any(f[:5] in legacy for f in d["T"])

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_non_ct_keys_are_untouched_by_the_rename(self, rebuilt_T, year):
        """Requirement 3. The rename is national in reach but Connecticut in
        effect; 49 states and DC must pass through unchanged."""
        d = rebuilt_T[year]
        assert d["report"]["n_non_ct"] > 0, "no non-CT row was seen; test is vacuous"
        before = [f for f in d["raw_keys"] if f[:5] not in core_geo.CT_LEGACY_COUNTY_FIPS]
        after, _ = core_geo.harmonize_ct_tracts(pd.Series(before), XWALK, CTREL)
        assert list(after) == before

    # --- 4-6. The decomposition --------------------------------------------
    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_rob2a_and_rob2b_use_identical_T(self, rob2, rebuilt_T, year):
        """Requirement 4. If the two sides differed by one tract, the within-T
        difference would no longer isolate policy composition."""
        rows = rob2[(rob2["year"] == year)
                    & (rob2["robustness_id"].isin(["ROB2a", "ROB2b"]))]
        assert len(rows) == 2
        assert rows["n_tracts"].nunique() == 1
        assert rows["n_tracts_reference_set"].nunique() == 1
        assert int(rows["n_tracts"].iloc[0]) == len(rebuilt_T[year]["T"])

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_rob2b_equals_primary_restricted_to_T(self, rob2, rebuilt_T, year):
        """Requirement 5, the key identity. ROB2b must be the primary all-policy
        measure on T and nothing else; any drift means ROB2 changed something
        besides tract selection."""
        d = rebuilt_T[year]
        indep = d["full"][d["full"]["fips11"].isin(set(d["T"]))]
        expected = ROB.equal_weighted_median(
            indep[ROB.core.FIAR_DEF_CBO].to_numpy(dtype=float))
        got = float(rob2[(rob2["year"] == year)
                         & (rob2["robustness_id"] == "ROB2b")]["estimate"].iloc[0])
        assert got == pytest.approx(expected, rel=1e-12, abs=0.0)
        assert len(indep) == len(d["T"])

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_the_only_difference_is_the_policy_restriction(self, rebuilt_T, year):
        """Requirement 6. Same tracts, same denominator; only which policies
        enter the tract statistics differs."""
        d = rebuilt_T[year]
        T = d["T"]
        sub_T = d["sub"][d["sub"]["fips11"].isin(T)].set_index("fips11").loc[T]
        full_T = d["full"][d["full"]["fips11"].isin(T)].set_index("fips11").loc[T]
        # The denominator is the SAME number on both sides, by construction.
        assert (sub_T["median_hh_income"].astype(float)
                - full_T["median_hh_income"].astype(float)).abs().max() == 0.0
        # The subsample can only ever hold a subset of the policies.
        assert (sub_T["n_policies"].to_numpy(dtype=float)
                <= full_T["n_policies"].to_numpy(dtype=float)).all()
        assert sub_T["n_policies"].sum() < full_T["n_policies"].sum()

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_no_tract_enters_that_the_primary_sample_does_not_have(
            self, rebuilt_T, year):
        d = rebuilt_T[year]
        assert set(d["T"]) <= set(d["full"]["fips11"])

    # --- 7-9. Vintage geography --------------------------------------------
    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_legacy_key_tracts_carry_the_approved_reconstruction(
            self, rebuilt_T, topology, year):
        """Requirement 7. ROB2 does not reconstruct anything itself: a legacy-key
        tract in T has 07's denominator, so it must satisfy 07's rules."""
        d = rebuilt_T[year]
        full = d["full"].set_index("fips11")
        in_T = [f for f in d["T"] if bool(full.loc[f, "income_vintage_rescued"])]
        assert in_T, "no reconstructed tract reached T; the test is vacuous"
        for fips in in_T:
            assert (topology.loc[fips, "vintage_topology"]
                    in core_geo.EXACT_PARTITION_TOPOLOGIES)
            assert float(topology.loc[fips, "max_predecessors_per_successor"]) <= 1
            assert (full.loc[fips, "income_rescue_method"]
                    == MATCH.INCOME_RESCUE_METHOD_EXACT)

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_merge_and_many_to_many_are_never_reconstructed(
            self, rebuilt_T, topology, year):
        """Requirement 8. An allocation-requiring tract has no denominator in the
        primary frame, so it cannot enter T through the merge."""
        d = rebuilt_T[year]
        needs_allocation = set(topology.index[topology["vintage_topology"].isin(
            [core_geo.TOPOLOGY_MERGE, core_geo.TOPOLOGY_MANY_TO_MANY])])
        full = d["full"].set_index("fips11")
        offenders = [f for f in d["T"]
                     if f in needs_allocation and bool(full.loc[f, "income_vintage_rescued"])]
        assert not offenders, offenders[:5]

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_a_refused_tract_is_not_partially_reconstructed(self, rebuilt_T, year):
        """Requirement 9. A tract 07 refused for an incomplete successor set has
        no income at all, so it cannot appear in T with one."""
        unmatched = pd.read_csv(os.path.join(_PROC, ROB.unmatched_tracts_filename()),
                                dtype={"fips11": str})
        unmatched["fips11"] = unmatched["fips11"].str.zfill(11)
        refused = set(unmatched.loc[
            (unmatched["year"] == year)
            & (unmatched["category"] == MATCH.VINTAGE_UNRESCUED), "fips11"])
        assert refused, "no refusal in the canonical data; the test is vacuous"
        assert not (refused & set(rebuilt_T[year]["T"]))

    # --- 10. Nothing statistical moved -------------------------------------
    def test_rob2_does_not_run_its_own_acs_join_or_vintage_logic(self):
        """The denominator comes from the primary frame, which is what keeps the
        geography identical by construction instead of by coincidence."""
        src = _parts_source(ROB._ROB2_PARTS)
        assert "core_geo.harmonize_ct_tracts" in src
        assert 'full[["fips11", "median_hh_income"]]' in src
        assert "ACS_ANALYSIS_FILENAME_TMPL" not in src, (
            "ROB2 opened a second, independent ACS join; that is how the "
            "geography drifted from the primary one in the first place")
        for banned in ("rescue_vintage_tracts", "AREALAND", "classify_vintage_topology"):
            assert banned not in src, (
                f"ROB2 reimplements vintage geography ({banned}); it must take "
                "07's result rather than redo it")

    def test_the_output_roles_are_unchanged(self, rob2):
        """Requirement 10. Same four rows per year, same kinds, same intervals."""
        for year in ROB.YEARS:
            rows = rob2[rob2["year"] == year]
            assert set(rows["robustness_id"]) == {
                "ROB2a", "ROB2b", "ROB2a-ROB2b", "ROB2b-primary"}
            assert set(rows["row_kind"]) == {"estimate", "difference"}
            diffs = rows[rows["row_kind"] == "difference"]
            assert diffs["difference_ci_low"].notna().all()
            assert diffs["difference_ci_high"].notna().all()
            assert rows["n_tracts_reference_set"].nunique() == 1

    def test_the_statistical_machinery_is_untouched(self):
        src = _parts_source(ROB._ROB2_PARTS)
        for token in ("county_block_bootstrap", "N_BOOT", "RANDOM_SEED",
                      "percentile_ci", "equal_weighted_median",
                      "MIN_VALID_DRAW_SHARE"):
            assert token in src, f"{token} disappeared from ROB2"
        assert "building_only=True" in src, "the contents-coverage definition moved"


class TestRob2PartsAreComplete:
    """The two ROB2 locks above read ROB._ROB2_PARTS. They are only as strong as that list
    (CL-1 B4 form)."""

    def test_every_function_defined_in_the_rob2_block_is_a_part(self):
        _assert_block_is_listed(ROB._ROB2_PARTS, ROB.run_rob2_no_contents)

    def test_every_part_is_reached_from_the_rob2_entry_point(self):
        _assert_every_part_is_reached(ROB._ROB2_PARTS, ROB.run_rob2_no_contents)
