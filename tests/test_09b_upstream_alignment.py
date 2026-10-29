"""Tests that 09b rebuilds its samples on 07's final geography.

09b rebuilds the analysis sample through 07's own Steps C and D, so that a
robustness check differs from the primary analysis in exactly one declared
way; that holds only if the rebuild gets the same geography inputs,
including the Connecticut relationship file and the income basis. The
tests check that the primary-floor rebuild reproduces the primary sample
exactly; that ROB3 changes only the floor and ROB3b only the two rescue
rules, both keeping Connecticut; that ROB4 audits the three final vintage
outcomes exhaustively against 07's vocabulary and fails on a
contradiction; and that ROB1b and ROB2 keep legacy-key tracts and the
primary geography.

Notes
-----
Most tests need the 07 and 09 artefacts in data/processed and are skipped
without them. The tests write nothing outside tmp_path.
"""

from __future__ import annotations

import inspect
import os
import sys

import pandas as pd
import pytest

import helpers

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
    """Load a stage module through helpers.load_stage.

    Parameters
    ----------
    filename : str
        File name of the stage in src/.
    alias : str
        Module name to load it under.

    Returns
    -------
    module
        The loaded stage module.
    """
    return helpers.load_stage(filename, alias)


ROB = _load("09b_SQ1_robustness.py", "_align_rob")
MATCH = _load("07_acs_nfip_match.py", "_align_match")
ROB.set_income_basis("B19013")


def _parts_source(parts: tuple) -> str:
    """Return the joined source of a decomposed function and all its parts.

    A check that read only the entry point would stop seeing a guarded
    statement once it moved into a part.

    Parameters
    ----------
    parts : tuple
        The functions that make up the decomposed function.

    Returns
    -------
    str
        Their source code, joined by newlines.
    """
    return "\n".join(inspect.getsource(f) for f in parts)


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
    """Open a DuckDB connection for the module and close it afterwards.

    Yields
    ------
    duckdb.DuckDBPyConnection
        Connection limited to 3 GB and 2 threads.
    """
    import duckdb
    c = duckdb.connect()
    c.execute("SET memory_limit='3GB'")
    c.execute("SET threads=2")
    yield c
    c.close()


@pytest.fixture(scope="module")
def rebuilt(con):
    """Rebuild the three samples the tests need, reading only.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Connection from the `con` fixture.

    Returns
    -------
    dict
        The rebuilt samples under "primary_floor", "rob3" (stricter floor)
        and "rob3b" (both rescue rules off), each as 09b returns it.
    """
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
    """Read 09's primary tract files.

    Returns
    -------
    dict
        One pandas.DataFrame per year, keyed by year.
    """
    return {y: pd.read_parquet(os.path.join(_PROC, ROB.fiar_tract_filename(y)))
            for y in ROB.YEARS}


@pytest.fixture(scope="module")
def topology():
    """Classify the vintage topology of the crosswalk.

    Returns
    -------
    pandas.DataFrame
        Topology table indexed by legacy_fips11.
    """
    return core_geo.classify_vintage_topology(XWALK, CTREL).set_index("legacy_fips11")


# ===========================================================================
# ROB3
# ===========================================================================
@needs_pipeline
class TestRob3ReproducesTheFinalGeography:

    COMPARED = ("n_policies", "mean_premium", "median_premium", "median_hh_income")

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_the_primary_floor_rebuild_reproduces_the_primary_sample(
            self, rebuilt, primary, year):
        """Check the parity that makes ROB3's difference due to the floor alone."""
        pri, rob = primary[year], rebuilt["primary_floor"][year]
        assert set(rob["fips11"]) == set(pri["fips11"]), (
            "the rebuilt tract set differs from the primary one; "
            f"missing {len(set(pri['fips11']) - set(rob['fips11']))}, "
            f"extra {len(set(rob['fips11']) - set(pri['fips11']))}")
        assert len(rob) == len(pri)
        # The index dtype differs only because one frame came from parquet
        # (StringDtype) and the other was built in memory (object); the set
        # comparison above has shown that the keys are identical.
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
        """Check that the rebuild keeps exactly the primary Connecticut tracts."""
        pri, rob = primary[year], rebuilt["primary_floor"][year]
        ct_primary = set(pri.loc[pri["fips11"].str[:2] == "09", "fips11"])
        ct_rebuilt = set(rob.loc[rob["fips11"].str[:2] == "09", "fips11"])
        assert ct_primary, "the primary sample has no CT tract; the premise is gone"
        assert ct_rebuilt == ct_primary


    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_rob3_changes_the_floor_and_nothing_else(self, rebuilt, year):
        """Check that ROB3 removes tracts by the floor and does nothing else.

        No tract enters that the primary-floor rebuild lacks, every tract
        above the stricter floor is kept, and the floor removes some. The
        exact retained set cannot be derived from the matched frames: the
        floor applies to the Step A+B aggregate before the ACS match, so a
        tract may clear 25 in a year in which it never reaches a matched
        frame and still be kept by cross-year retention (e.g. 06081606201).
        """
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
        """Check that ROB3 rescues only exact partitions, by the exact method.

        A merge or many_to_many tract cannot be rescued inside ROB3.
        """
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
        """Check that a tract 07 refused does not reappear as rescued in ROB3."""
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
# ROB3b
# ===========================================================================
@needs_pipeline
class TestRob3bChangesOnlyItsTwoRules:

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_vintage_reconstruction_is_off(self, rebuilt, year):
        rob = rebuilt["rob3b"][year]
        assert int(rob["income_vintage_rescued"].sum()) == 0

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_connecticut_harmonisation_is_still_on(self, rebuilt, primary, year):
        """Check that 'no vintage rescue' does not also drop Connecticut."""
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
        """Check that ROB3b removes rows but never adds or alters one."""
        base = rebuilt["primary_floor"][year]
        rob = rebuilt["rob3b"][year]
        assert set(rob["fips11"]) <= set(base["fips11"])
        a = base.set_index("fips11").loc[sorted(rob["fips11"])]
        b = rob.set_index("fips11").loc[sorted(rob["fips11"])]
        pd.testing.assert_series_equal(a["median_premium"].astype(float),
                                       b["median_premium"].astype(float),
                                       check_names=False)


# ===========================================================================
# ROB4
# ===========================================================================
@needs_pipeline
class TestRob4AuditsTheThreeFinalOutcomes:

    @pytest.fixture(scope="class")
    @classmethod
    def audit(cls, primary):
        return ROB.run_rob4_vintage_crosswalk(_PROC, _RAW, primary)

    def test_the_category_list_covers_every_final_outcome(self):
        for label in (MATCH.VINTAGE_RESCUED, MATCH.VINTAGE_REQUIRES_ALLOCATION,
                      MATCH.VINTAGE_UNRESCUED):
            assert label in ROB.VINTAGE_CATEGORIES

    def test_the_accounting_is_exhaustive_and_exclusive(self, audit):
        """Check that no vintage candidate vanishes or is counted twice."""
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
        _, tract, _ = audit
        resc = tract[tract["category"] == MATCH.VINTAGE_RESCUED]
        assert len(resc)
        assert set(resc["vintage_topology_relationship_file"]) <= set(
            core_geo.EXACT_PARTITION_TOPOLOGIES)
        assert (resc["max_predecessors_per_successor"] <= 1).all()

    def test_allocation_rows_have_allocation_topology(self, audit):
        _, tract, _ = audit
        alloc = tract[tract["category"] == MATCH.VINTAGE_REQUIRES_ALLOCATION]
        assert len(alloc)
        assert set(alloc["vintage_topology_relationship_file"]) <= {
            core_geo.TOPOLOGY_MERGE, core_geo.TOPOLOGY_MANY_TO_MANY}

    def test_allocation_rows_carry_no_data_gap_reason(self, audit):
        """Check that an exclusion by method is not reported as missing data."""
        _, tract, _ = audit
        alloc = tract[tract["category"] == MATCH.VINTAGE_REQUIRES_ALLOCATION]
        assert (alloc["vintage_unrescued_reason"] == "").all()

    def test_unrescued_rows_carry_an_allowed_reason(self, audit):
        """Check the reasons against 07's own vocabulary, not a local copy."""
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
        """Check that a rescued tract needing allocation fails the audit."""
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
        """Check that ROB4 stays an audit and emits no FIAR value."""
        summary, tract, _ = audit
        for frame in (summary, tract):
            assert not [c for c in frame.columns
                        if "fiar" in c.lower() or "cbo_analog" in c.lower()]


# ===========================================================================
# ROB1b
# ===========================================================================
@needs_pipeline
class TestRob1bKeepsLegacyKeyTracts:

    @pytest.fixture(scope="class")
    @classmethod
    def result(cls, primary):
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
        """Check that the recovery path restores rescued legacy-key tracts.

        A merge on the modern key alone would drop every reconstructed tract.
        """
        df, _ = result
        assert not df.empty
        r = df.iloc[0]
        assert int(r["n_tracts_recovered_exact_partition"]) > 0, (
            "no legacy-key tract was recovered, so the prior-vintage merge is "
            "still losing 07's reconstructed tracts")
        assert int(r["n_tracts_common_support"]) > int(r["n_tracts_direct_prior_match"])


    def test_both_estimates_are_computed_on_the_same_rows(self, result):
        """Check that both vintages are compared on the common support.

        The difference therefore cannot absorb a composition change.
        """
        df, _ = result
        r = df.iloc[0]
        src = _parts_source(ROB._ROB1B_PARTS)
        assert 'inc_now = joined["median_hh_income"]' in src
        assert 'inc_prior_nominal = joined["income_prior_vintage"]' in src
        if not bool(r["coverage_complete"]):
            assert "common-support" in str(r["reference_estimate_scope"])

    def test_full_and_common_support_counts_are_reported_separately(self, result):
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
        """Check that 'the SAME primary tracts' is claimed only when true."""
        df, warnings = result
        r = df.iloc[0]
        if not bool(r["coverage_complete"]):
            assert "SAME primary tracts" not in str(r["assumption_changed"])
            assert "common-support subset" in str(r["assumption_changed"])
            assert any("common-support" in w for w in warnings)


# ===========================================================================
# INPUTS AND OUTPUT CONFINEMENT
# ===========================================================================
class TestInputAndOutputContract:

    def test_the_geography_files_are_declared_inputs(self):
        declared = {os.path.basename(i.path)
                    for i in ROB.require_geography_inputs(_ROOT)}
        assert ROB.CROSSWALK_FILENAME in declared
        assert ROB.CT_RELATIONSHIP_FILENAME in declared
        for year in ROB.YEARS:
            assert ROB.ACS_ANALYSIS_FILENAME_TMPL.format(year=year) in declared
            assert ROB.acs_raw_income_filename(year) in declared

    def test_the_ct_filename_comes_from_core_geo(self):
        """Check that 09b takes the CT file name from core_geo, as 07 and 10 do."""
        assert ROB.CT_RELATIONSHIP_FILENAME == core_geo.CT_RELATIONSHIP_FILENAME


    def test_nothing_is_written_outside_the_robustness_directory(self):
        src = inspect.getsource(ROB.assert_robustness_only)
        assert "robustness" in src
        with pytest.raises(RuntimeError):
            ROB.assert_robustness_only(["output/tables/sq1/primary/02_fiar_distribution.csv"])


# ===========================================================================
# ROB2: the reference set T is a tract selection inside the primary geography
# ===========================================================================
# A join of the no-contents subsample to the raw ACS table on the NFIP key,
# without Connecticut harmonisation or vintage rescue, would drop CT and
# retired 2010 GEOID tracts from T for a reason unrelated to contents
# coverage.
@needs_pipeline
class TestRob2UsesThePrimaryGeography:

    @pytest.fixture(scope="class")
    @classmethod
    def rob2(cls, con):
        """Compute ROB2's own output frame once, reading only."""
        return ROB.run_rob2_no_contents(con, NFIP, _RAW, {
            y: pd.read_parquet(os.path.join(_PROC, ROB.fiar_tract_filename(y)))
            for y in ROB.YEARS})

    @pytest.fixture(scope="class")
    @classmethod
    def rebuilt_T(cls, con, primary):
        """Rebuild T and its two source frames the way ROB2 does."""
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

    # --- Connecticut ---------------------------------------------------------
    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_connecticut_is_in_the_reference_set(self, rebuilt_T, year):
        T = rebuilt_T[year]["T"]
        assert sum(1 for f in T if f[:2] == "09") > 0, (
            "T has no Connecticut tract, so CT is still being excluded by an "
            "identifier mismatch rather than by the contents-coverage rule")

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_no_legacy_ct_key_reaches_the_join(self, rebuilt_T, year):
        """Check that the CT rename ran before the join.

        A legacy county-coded key cannot match the modern universe.
        """
        legacy = set(core_geo.CT_LEGACY_COUNTY_FIPS)
        d = rebuilt_T[year]
        assert not any(f[:5] in legacy for f in d["sub"]["fips11"])
        assert not any(f[:5] in legacy for f in d["T"])

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_non_ct_keys_are_untouched_by_the_rename(self, rebuilt_T, year):
        """Check that the rename leaves the 49 other states and DC unchanged."""
        d = rebuilt_T[year]
        assert d["report"]["n_non_ct"] > 0, "no non-CT row was seen; test is vacuous"
        before = [f for f in d["raw_keys"] if f[:5] not in core_geo.CT_LEGACY_COUNTY_FIPS]
        after, _ = core_geo.harmonize_ct_tracts(pd.Series(before), XWALK, CTREL)
        assert list(after) == before

    # --- The decomposition ---------------------------------------------------
    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_rob2a_and_rob2b_use_identical_T(self, rob2, rebuilt_T, year):
        """Check that ROB2a and ROB2b rest on the same tracts.

        Otherwise the within-T difference would not isolate policy
        composition.
        """
        rows = rob2[(rob2["year"] == year)
                    & (rob2["robustness_id"].isin(["ROB2a", "ROB2b"]))]
        assert len(rows) == 2
        assert rows["n_tracts"].nunique() == 1
        assert rows["n_tracts_reference_set"].nunique() == 1
        assert int(rows["n_tracts"].iloc[0]) == len(rebuilt_T[year]["T"])

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_rob2b_equals_primary_restricted_to_T(self, rob2, rebuilt_T, year):
        """Check that ROB2b is the primary all-policy measure on T.

        Any drift would mean ROB2 changed something besides tract selection.
        """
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
        """Check that only the policies in the tract statistics differ.

        Tracts and denominator are the same on both sides.
        """
        d = rebuilt_T[year]
        T = d["T"]
        sub_T = d["sub"][d["sub"]["fips11"].isin(T)].set_index("fips11").loc[T]
        full_T = d["full"][d["full"]["fips11"].isin(T)].set_index("fips11").loc[T]
        # The denominator is the same on both sides by construction.
        assert (sub_T["median_hh_income"].astype(float)
                - full_T["median_hh_income"].astype(float)).abs().max() == 0.0
        # The subsample holds a subset of the policies.
        assert (sub_T["n_policies"].to_numpy(dtype=float)
                <= full_T["n_policies"].to_numpy(dtype=float)).all()
        assert sub_T["n_policies"].sum() < full_T["n_policies"].sum()

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_no_tract_enters_that_the_primary_sample_does_not_have(
            self, rebuilt_T, year):
        d = rebuilt_T[year]
        assert set(d["T"]) <= set(d["full"]["fips11"])

    # --- Vintage geography ---------------------------------------------------
    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_legacy_key_tracts_carry_the_approved_reconstruction(
            self, rebuilt_T, topology, year):
        """Check that a legacy-key tract in T satisfies 07's rescue rules.

        ROB2 reconstructs nothing itself; such a tract has 07's denominator.
        """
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
        """Check that no allocation-requiring tract enters T as rescued.

        Such a tract has no denominator in the primary frame.
        """
        d = rebuilt_T[year]
        needs_allocation = set(topology.index[topology["vintage_topology"].isin(
            [core_geo.TOPOLOGY_MERGE, core_geo.TOPOLOGY_MANY_TO_MANY])])
        full = d["full"].set_index("fips11")
        offenders = [f for f in d["T"]
                     if f in needs_allocation and bool(full.loc[f, "income_vintage_rescued"])]
        assert not offenders, offenders[:5]

    @pytest.mark.parametrize("year", list(ROB.YEARS))
    def test_a_refused_tract_is_not_partially_reconstructed(self, rebuilt_T, year):
        """Check that a tract 07 refused, which has no income, is not in T."""
        unmatched = pd.read_csv(os.path.join(_PROC, ROB.unmatched_tracts_filename()),
                                dtype={"fips11": str})
        unmatched["fips11"] = unmatched["fips11"].str.zfill(11)
        refused = set(unmatched.loc[
            (unmatched["year"] == year)
            & (unmatched["category"] == MATCH.VINTAGE_UNRESCUED), "fips11"])
        assert refused, "no refusal in the canonical data; the test is vacuous"
        assert not (refused & set(rebuilt_T[year]["T"]))


    def test_the_output_roles_are_unchanged(self, rob2):
        """Check the four rows per year, their kinds and their intervals."""
        for year in ROB.YEARS:
            rows = rob2[rob2["year"] == year]
            assert set(rows["robustness_id"]) == {
                "ROB2a", "ROB2b", "ROB2a-ROB2b", "ROB2b-primary"}
            assert set(rows["row_kind"]) == {"estimate", "difference"}
            diffs = rows[rows["row_kind"] == "difference"]
            assert diffs["difference_ci_low"].notna().all()
            assert diffs["difference_ci_high"].notna().all()
            assert rows["n_tracts_reference_set"].nunique() == 1
