"""
The reconstructed SQ3 Equity stage — the properties that must hold.

WHAT THIS FILE PINS, and why each item is here rather than left to review:

  ACS            the two constructs added to production are IDENTITIES the
                 published tables satisfy, not assumptions. If B25032's owner
                 categories stop adding to its owner total, the variable ids no
                 longer mean what the loader's labels say and the housing-stock
                 control is summing the wrong things.
  LANDSCAPE      zero-policy tracts are the whole point of a market-presence
                 estimand, the three presence classes must partition the frame,
                 and a ratio above 1 must survive: clipping it would hide
                 evidence about the denominator's construct validity.
  H6a / H6b      exactly four primary tests each, Holm-corrected SEPARATELY,
                 county-clustered, State FE, and no forbidden covariate. A
                 family that can silently gain or lose a member is not a family.
  CHANGE SIGNS   positive is adverse for all four change metrics. A sign flip
                 would invert three published indicators without anything
                 saying so.
  H7             the cancellation identity, the strict inequalities, the
                 equality boundary, the open top category, zero-count brackets
                 and the MR denominator guard.
  CRS            the incidence groups partition the NFIP-positive tracts and
                 strength exists only where a positive class does.
  TERMINOLOGY    a thesis-facing primary output may not USE a retired term. It
                 may explain why the term is not used, which is what the caveat
                 markers allow.

Tests that need the canonical artefacts SKIP when they are absent rather than
fail: a missing output means the stage has not been run on this tree, which is
a different fact from a broken invariant.

UPDATED 2026-08-19. Four assertions here described the state of the two open
author decisions (H6b's model family and control vintage) and one of H7's. Those
decisions are made, so the assertions are INVERTED rather than deleted — what
each was protecting still matters, it just points the other way now. The
freeze's own invariants are in tests/test_sq3_equity_result_freeze.py.
"""

from __future__ import annotations

import glob
import os
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))

import sq3_equity_core as C           # noqa: E402
import sq3_levels_core as L           # noqa: E402
import sq3_changes_core as CH         # noqa: E402
import sq3_h7_core as H7              # noqa: E402
import sq3_race_core as R             # noqa: E402

_RAW = os.path.join(_ROOT, "data", "raw")
_PROC = os.path.join(_ROOT, "data", "processed")
_SQ3 = os.path.join(_ROOT, "output", "tables", "sq3")


def _table(*parts: str) -> pd.DataFrame:
    p = os.path.join(_SQ3, *parts)
    if not os.path.exists(p):
        pytest.skip(f"{os.path.join(*parts)} not on this tree — run the stage")
    return pd.read_csv(p)


@pytest.fixture(scope="module")
def frame() -> pd.DataFrame:
    for f in (f"acs_analysis_{C.YEAR}.parquet", "dyn_panel_tract.parquet",
              "nri_flood_index_tract.parquet", f"acs_race_{C.YEAR}.parquet"):
        if not os.path.exists(os.path.join(_PROC, f)):
            pytest.skip(f"{f} not on this tree")
    d = C.build_equity_frame()
    d, meta = C.add_presence_classes(d)
    d = C.add_eal_rank(d)
    d.attrs["presence_meta"] = meta
    return d


# ===========================================================================
# ACS — the two production constructs
# ===========================================================================
class TestAcsConstructs:
    """Identities, not tolerances. A failure here means the ids changed meaning."""

    B25032_OWNER = ["owner_occ_sfh_detached", "owner_occ_sfh_attached",
                    "owner_occ_2", "owner_occ_3_4", "owner_occ_5_9",
                    "owner_occ_10_19", "owner_occ_20_49", "owner_occ_50plus",
                    "owner_occ_mobile", "owner_occ_boat_rv"]
    B25118_BRACKETS = list(H7.B25118_COLS)

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_b25032_owner_categories_sum_to_the_owner_total(self, year):
        p = os.path.join(_RAW, f"acs_B25032_{year}.parquet")
        if not os.path.exists(p):
            pytest.skip("B25032 not downloaded on this tree")
        d = pd.read_parquet(p)
        gap = (d[self.B25032_OWNER].sum(axis=1)
               - d["owner_occ_structure_total"]).abs().max()
        assert gap == 0, (
            f"B25032 {year}: the ten owner structure categories do not add to "
            f"B25032_002E (max |diff| {gap}).")

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_b25032_owner_total_equals_b25003(self, year):
        a = os.path.join(_RAW, f"acs_B25032_{year}.parquet")
        b = os.path.join(_RAW, f"acs_B25003_{year}.parquet")
        if not (os.path.exists(a) and os.path.exists(b)):
            pytest.skip("tables not downloaded on this tree")
        da = pd.read_parquet(a, columns=["fips11", "owner_occ_structure_total"])
        db = pd.read_parquet(b, columns=["fips11", "owner_occupied"])
        m = da.merge(db, on="fips11", how="inner")
        assert len(m) == len(da)
        assert (m["owner_occ_structure_total"] - m["owner_occupied"]).abs().max() == 0

    def test_d2_is_detached_plus_attached_and_nothing_else(self, frame):
        """The audited construct, checked on the production frame."""
        gap = (frame["owner_occ_sfh"]
               - frame["owner_occ_sfh_detached"]
               - frame["owner_occ_sfh_attached"]).abs().max()
        assert gap == 0
        assert (frame["owner_occ_sfh"] >= 0).all()

    def test_b25118_bracket_order_is_a_contiguous_increasing_partition(self):
        lo, hi = H7.B25118_LO, H7.B25118_HI
        assert len(lo) == len(hi) == len(H7.B25118_COLS) == 11
        assert np.all(lo[1:] == hi[:-1]), "bracket edges are not contiguous"
        assert np.all(hi > lo), "a bracket does not increase"
        assert lo[0] == 0.0
        assert lo[-1] == 150_000.0, (
            "B25118's top category opens at $150,000; the H7 open-top caveat "
            "depends on that being true.")

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_b25118_brackets_sum_to_the_owner_subtotal(self, year):
        p = os.path.join(_RAW, f"acs_B25118_{year}.parquet")
        if not os.path.exists(p):
            pytest.skip("B25118 not downloaded on this tree")
        d = pd.read_parquet(p)
        gap = (d[self.B25118_BRACKETS].sum(axis=1) - d["owner_hh_total"]).abs().max()
        assert gap == 0

    def test_acs_analysis_carries_both_constructs(self):
        p = os.path.join(_PROC, f"acs_analysis_{C.YEAR}.parquet")
        if not os.path.exists(p):
            pytest.skip("acs_analysis not on this tree")
        cols = set(pd.read_parquet(p).columns)
        for c in ["owner_occ_sfh_detached", "owner_occ_sfh_attached",
                  "owner_hh_total"] + self.B25118_BRACKETS:
            assert c in cols, f"{c} missing from the analysis-ready ACS frame"


# ===========================================================================
# LANDSCAPE
# ===========================================================================
class TestLandscape:

    def test_zero_policy_tracts_are_retained(self, frame):
        """The whole point of a market-presence estimand."""
        n_zero = int((~frame["pop_nfip_positive"]).sum())
        assert n_zero > 0, (
            "no zero-policy tracts in the frame. A tract with no observed NFIP "
            "policy is an observation about the distribution of protection, "
            "not a missing value, and the presence margin cannot be estimated "
            "without them.")
        assert frame.loc[~frame["pop_nfip_positive"], "n_policies_y1"].max() == 0

    def test_presence_classes_partition_the_frame(self, frame):
        counts = frame["presence_class"].value_counts()
        assert int(counts.sum()) == len(frame)
        assert set(counts.index) <= {0, 1, 2, C.PRESENCE_UNDEFINED}
        # mutually exclusive by construction of a single integer column;
        # exhaustive is what the sum above checks.
        assert frame["presence_class"].isna().sum() == 0

    def test_the_cut_is_the_median_of_the_positive_ratio(self, frame):
        meta = frame.attrs["presence_meta"]
        pos = frame[frame["pop_nfip_positive"] & frame["pop_ratio_defined"]]
        assert meta["cut_value"] == pytest.approx(
            float(pos[C.RATIO_COL].median()), rel=0, abs=1e-12)
        lower = int((frame["presence_class"] == 1).sum())
        higher = int((frame["presence_class"] == 2).sum())
        # TIES AT THE CUT (C4-R, 2026-09-15). A median cut splits the positive
        # tracts into halves only up to the tracts sitting exactly ON the cut, which
        # must all go to one side, plus one for an odd count. The fixed bound of 2
        # ignored ties: on the run-B frame (d3b v2, author run 2026-09-15) the
        # split is 31,952 / 31,955 (|diff| 3) over 63,907 positive tracts with 22
        # at the cut value, i.e. well inside ties + 1. Both quantities are derived
        # here at runtime, never pinned.
        n_positive = len(pos)
        ties_at_cut = int((pos[C.RATIO_COL] == meta["cut_value"]).sum())
        assert lower + higher == n_positive, (
            f"classes 1 and 2 hold {lower + higher:,} tracts, the positive-ratio "
            f"population {n_positive:,}: the cut does not partition what it cuts.")
        assert abs(lower - higher) <= ties_at_cut + (n_positive % 2), (
            f"a median cut must split the positive tracts into halves up to the "
            f"{ties_at_cut} tie(s) at the cut (+{n_positive % 2} for an odd count); "
            f"lower {lower:,} vs higher {higher:,} means the cut is not the median "
            f"of what it claims.")

    def test_the_cut_is_not_fifty_percent(self, frame):
        meta = frame.attrs["presence_meta"]
        assert meta["cut_value"] < 0.5, (
            "50% is deliberately NOT the primary boundary: it sits between the "
            "98th and 99th percentile of this distribution and would select "
            "about 1.5% of tracts.")

    def test_ratios_above_one_are_retained_and_never_clipped(self, frame):
        n_gt1 = int(frame["ratio_gt_1"].fillna(False).sum())
        assert n_gt1 > 0, (
            "no tract exceeds a ratio of 1. Either the denominator changed or "
            "the ratio is being clipped; both would hide evidence about the "
            "denominator's construct validity.")
        assert float(frame[C.RATIO_COL].max()) > 1.0

    def test_the_ratio_is_undefined_not_zero_where_stock_is_zero(self, frame):
        undefined = frame[~frame["pop_ratio_defined"]]
        assert undefined[C.RATIO_COL].isna().all(), (
            "a tract with no owner-occupied single-family stock must have an "
            "UNDEFINED ratio, never 0.")
        assert (undefined["owner_occ_sfh"] == 0).all()

    def test_zero_policy_tracts_are_class_zero(self, frame):
        assert (frame.loc[~frame["pop_nfip_positive"], "presence_class"] == 0).all()

    def test_the_hotspot_screen_is_the_top_twenty_percent(self, frame):
        share = float(frame["high_flood_eal_top20"].mean())
        assert 0.19 < share < 0.21
        assert float(frame["high_flood_eal_top10"].mean()) < share


# ===========================================================================
# COUNTING UNIT AND FLOOD-RISK IDENTITY
# ===========================================================================
class TestWiring:

    def test_the_counting_unit_is_the_point_in_time_snapshot(self, frame):
        """Designed to fail if a calendar-year-overlap count ever enters.

        An overlap-window count is strictly larger than a snapshot count for any
        tract with a mid-year cancellation or replacement, so equality with the
        canonical panel is not a formality.
        """
        res = C.assert_point_in_time_counting_unit(frame)
        assert res["max_abs_diff"] == 0.0
        assert "snapshot" in res["counting_unit"]

    def test_flood_eal_is_coastal_plus_inland(self):
        if not os.path.exists(os.path.join(_RAW, "NRI_Table_CensusTracts.csv")):
            pytest.skip("raw NRI table not on this tree")
        res = C.assert_flood_eal_identity()
        assert res["max_abs_diff"] <= 1e-6
        assert res["definition"] == C.NRI_DEFINITION

    def test_no_nri_risk_or_social_vulnerability_column_can_enter(self):
        with pytest.raises(AssertionError):
            C.assert_no_nri_risk_or_sovi(["poverty_pct", "SOVI_SCORE"])
        with pytest.raises(AssertionError):
            C.assert_no_nri_risk_or_sovi(["RISK_SCORE"])
        C.assert_no_nri_risk_or_sovi(list(C.PRIMARY_DESIGN))   # must not raise

    def test_log_pop_cannot_enter_a_primary_design(self, frame):
        with pytest.raises(AssertionError):
            C.design(frame.head(50), [C.FOCAL, "log_pop"], primary=True)
        for name in ("log_pop", "owner_share", "mortgage_share", "sfha_share"):
            assert name in C.EXCLUDED_FROM_PRIMARY
        assert "log_pop" not in C.PRIMARY_DESIGN


# ===========================================================================
# H6a / H6b — the two families
# ===========================================================================
class TestMultiplicity:

    def test_each_family_is_declared_at_exactly_four(self):
        assert C.H6A_FAMILY_SIZE == 4
        assert C.H6B_FAMILY_SIZE == 4
        assert len(C.H6A_MARGINS) == 4
        assert len(C.H6B_MARGINS) == 4
        assert C.H6A_FAMILY != C.H6B_FAMILY

    def test_a_family_of_the_wrong_size_is_refused(self):
        reg = C.MultiplicityRegistry()
        for i in range(3):
            reg.add(C.H6A_FAMILY, f"t{i}", f"o{i}", 0.01, C.PRIMARY_ASSOC, True)
        with pytest.raises(AssertionError, match="holds 3 tests, not 4"):
            reg.finalise()

    def test_nothing_outside_a_family_gets_an_adjusted_p(self):
        reg = C.MultiplicityRegistry()
        for i in range(4):
            reg.add(C.H6A_FAMILY, f"a{i}", f"o{i}", 0.01 * (i + 1),
                    C.PRIMARY_ASSOC, True)
        reg.add(C.NO_FAMILY, "crs", "crs_incidence", 0.001,
                C.SUPPORTING_ASSOC, False)
        out = reg.finalise()
        assert out.loc[out["multiplicity_family"] == C.NO_FAMILY, "p_holm"].isna().all()
        assert out.loc[out["multiplicity_family"] == C.H6A_FAMILY, "p_holm"].notna().all()

    def test_holm_is_monotone_and_capped(self):
        p = [0.001, 0.02, 0.03, 0.9]
        adj = C.holm(p)
        assert all(a >= b for a, b in zip(adj, p))
        assert all(0.0 <= a <= 1.0 for a in adj)
        order = np.argsort(p)
        seq = [adj[i] for i in order]
        assert all(x <= y + 1e-15 for x, y in zip(seq, seq[1:])), (
            "Holm adjusted p-values must be monotone in the sorted raw order")
        assert C.holm([]) == []

    def test_the_two_families_are_never_pooled(self):
        t = _table("synthesis", "multiplicity_registry.csv")
        fams = set(t["multiplicity_family"]) - {C.NO_FAMILY}
        assert fams == {C.H6A_FAMILY, C.H6B_FAMILY}
        for fam in fams:
            assert int((t["multiplicity_family"] == fam).sum()) == 4
        # a family of eight would show up as one family with eight members
        assert not any(int((t["multiplicity_family"] == f).sum()) == 8
                       for f in fams)


class TestH6aArtefact:

    @pytest.fixture(scope="class")
    def levels(self):
        return _table("h6a_levels", f"01_h6a_primary_margins_{C.YEAR}.csv")

    def test_exactly_four_primary_margins(self, levels):
        assert len(levels) == 4
        assert list(levels["test_id"]) == [t for t, _o in C.H6A_MARGINS]
        assert list(levels["outcome"]) == [o for _t, o in C.H6A_MARGINS]

    def test_every_required_reporting_column_is_present(self, levels):
        required = ["outcome", "estimand", "population", "n_tracts",
                    "n_counties", "model_family", "poverty_scale", "effect",
                    "effect_unit", "cluster_se", "ci_low", "ci_high", "p_raw",
                    "p_holm", "holm_family", "direction_expected", "state_fe",
                    "controls", "control_vintage"]
        missing = [c for c in required if c not in levels.columns]
        assert not missing, f"missing required result columns: {missing}"

    def test_effects_are_scaled_to_ten_percentage_points(self, levels):
        assert (levels["poverty_scale"] == L.POVERTY_SCALE).all()
        assert not levels["effect_unit"].str.contains("log-odds", case=False).any()

    def test_inference_and_fixed_effects(self, levels):
        assert (levels["inference"] == "county-clustered").all()
        assert levels["state_fe"].all()
        assert (levels["n_counties"] > 1000).all()

    def test_the_populations_are_the_declared_ones(self, levels):
        by = dict(zip(levels["outcome"], levels["n_tracts"]))
        assert by["any_nfip_2024"] > by[L.CPP_OUTCOME], (
            "the presence margin runs on ALL eligible tracts and must be the "
            "largest sample; if it is not, zero-policy tracts have been lost.")
        assert by[L.CPP_OUTCOME] == by[L.CCS_OUTCOME]
        assert by[L.BD_OUTCOME] <= by[L.CPP_OUTCOME], (
            "the building-deductible sample is the NFIP-positive tracts with a "
            "defined denominator, so it cannot exceed them.")

    def test_no_forbidden_covariate_in_the_controls(self, levels):
        for ctrl in levels["controls"]:
            for bad in C.EXCLUDED_FROM_PRIMARY:
                assert bad not in ctrl, f"{bad} in a primary control string"

    def test_the_building_deductible_is_a_primary_margin(self, levels):
        r = levels[levels["outcome"] == L.BD_OUTCOME].iloc[0]
        assert r["test_id"] == "H6a-4"
        assert bool(r["primary"])

    def test_the_building_deductible_expectation_is_two_sided(self, levels):
        r = levels[levels["outcome"] == L.BD_OUTCOME].iloc[0]
        assert "TWO-SIDED" in r["direction_expected"]

    def test_none_of_the_four_is_labelled_confirmatory(self, levels):
        assert not levels["confirmatory"].any()


class TestSupportingLevels:

    def test_the_combined_deductible_is_supporting_not_primary(self):
        t = _table("h6a_levels", "supporting",
                   f"07_combined_deductible_per_policy_{C.YEAR}.csv")
        assert len(t) == 1
        assert t["holm_family"].iloc[0] == C.NO_FAMILY
        assert not bool(t["primary"].iloc[0])
        assert "STRICT VALID-CODE" in t["strict_rule"].iloc[0]

    def test_the_strict_rule_keeps_no_contents_and_excludes_unknown(self):
        rule = L.CD_STRICT_RULE
        assert "contributes a contents component of zero" in rule
        assert "unknown is not zero" in rule

    def test_the_contract_term_pass_ties_out_to_the_sq2_panel(self):
        t = _table("h6a_levels", "supporting",
                   f"09_contract_term_tie_out_{C.YEAR}.csv")
        assert len(t) == 3
        assert t["passed"].all()
        assert (t["max_abs_diff"] == 0).all()

    def test_the_building_only_identity_is_verified_not_assumed(self):
        t = _table("h6a_levels", "supporting",
                   f"04_contents_composition_identity_audit_{C.YEAR}.csv")
        assert bool(t["passed"].iloc[0])
        assert float(t["max_abs_violation"].iloc[0]) == 0.0
        assert int(t["n_negative_building_only"].iloc[0]) == 0

    def test_the_contents_deductible_promotes_no_coefficient(self):
        t = _table("h6a_levels", "supporting",
                   f"05_contents_deductible_poverty_profile_{C.YEAR}.csv")
        assert (t["status"] == C.DESCRIPTIVE).all()
        for c in ("effect", "p_raw", "coef", "beta"):
            assert c not in t.columns, (
                f"the contents deductible must promote no coefficient; found "
                f"{c!r}")


class TestH6bArtefact:

    @pytest.fixture(scope="class")
    def changes(self):
        return _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")

    def test_exactly_four_change_margins(self, changes):
        assert len(changes) == 4
        assert list(changes["outcome"]) == [o for _t, o in C.H6B_MARGINS]

    def test_the_specification_is_author_approved(self, changes):
        """UPDATED at the 2026-08-19 freeze.

        This asserted the pre-freeze state — that the specification was a
        working one awaiting an author decision. That decision is made, so the
        assertion is inverted rather than deleted: the property still worth
        pinning is that the status names an APPROVED specification and not an
        open question. The freeze's own invariants live in
        tests/test_sq3_equity_result_freeze.py.
        """
        assert (changes["status"] == CH.PRIMARY_SPEC_STATUS).all()
        assert "REQUIRES_AUTHOR_FREEZE" not in CH.PRIMARY_SPEC_STATUS

    def test_no_omnibus_verdict_is_issued(self, changes):
        """Still true after the freeze, and for the original reason.

        Freezing the specification did NOT create an omnibus decision rule.
        None was prespecified, so the four margins are classified individually
        and no single "H6b supported" statement exists.
        """
        assert changes["umbrella_verdict"].str.startswith("NOT ISSUED").all()
        assert changes["interpretation_category"].notna().all()

    def test_the_control_vintage_is_frozen_at_the_baseline(self, changes):
        """UPDATED at the 2026-08-19 freeze.

        This asserted the vintage was flagged OPEN. It is now decided — 2023
        baseline — so what is pinned is the decision and the retention of the
        comparison that informed it. Both vintages are still fitted and
        reported; only one of them is primary.
        """
        assert (changes["control_vintage"] == CH.PRIMARY_VINTAGE).all()
        assert "REQUIRES_AUTHOR_DECISION" not in CH.VINTAGE_STATUS
        v = _table("h6b_changes", "04_h6b_control_vintage_comparison.csv")
        assert len(v) == 4
        assert (v["decision_id"] == "H6B_CONTROL_VINTAGE").all()
        assert (v["frozen_choice"] == "2023 baseline").all()
        assert v["effect_2023_baseline"].notna().all()
        assert v["effect_2024_contemporaneous"].notna().all()

    def test_the_period_is_not_described_as_a_transition(self, changes):
        for note in changes["period_note"]:
            assert "not a transition" in note.lower() or "NOT a transition" in note
            assert "fully implemented" in note

    def test_the_two_change_panels_are_not_forced_together(self, changes):
        cer = changes[changes["outcome"] == "CER"].iloc[0]
        cdi = changes[changes["outcome"] == "CDI"].iloc[0]
        assert cer["n_tracts"] != cdi["n_tracts"], (
            "the erosion panel retains exits and the intensive panel is "
            "balanced; forcing them onto one intersection would discard the "
            "tracts whose policy book vanished.")


# ===========================================================================
# CHANGE-METRIC SIGN CONVENTIONS
# ===========================================================================
class TestChangeMetricSigns:
    """Positive is ADVERSE for all four. A flip would invert three published
    indicators with nothing to say so."""

    @pytest.fixture(scope="class")
    def d(self, frame):
        return CH.build_change_frame(frame)

    def test_positive_cer_means_policy_erosion(self, d):
        sub = d[d["pop_cer"] & d["CER"].notna()]
        lost = sub[sub["P_y1"] < sub["P_y0"]]
        gained = sub[sub["P_y1"] > sub["P_y0"]]
        assert (lost["CER"] > 0).all(), "a tract that lost policies must have CER > 0"
        assert (gained["CER"] < 0).all(), "a tract that gained policies must have CER < 0"

    def test_a_tract_whose_book_vanished_has_cer_of_one(self, d):
        gone = d[d["pop_cer"] & (d["P_y0"] > 0) & (d["P_y1"] == 0)]
        if gone.empty:
            pytest.skip("no complete exits in this panel")
        assert np.allclose(gone["CER"].to_numpy(float), 1.0)

    def test_positive_cdi_means_coverage_declined(self, d):
        sub = d[d["pop_cdidii"] & d["CDI"].notna()].copy()
        c0 = sub["cov_sum_y0"] / sub["n_policies_y0"]
        c1 = sub["cov_sum_y1"] / sub["n_policies_y1"]
        assert (sub.loc[c1 < c0, "CDI"] > 0).all()
        assert (sub.loc[c1 > c0, "CDI"] < 0).all()

    def test_positive_ctu_means_the_contents_share_fell(self, d):
        sub = d[d["pop_cdidii"] & d["CTU"].notna()]
        s0 = sub["n_contents_y0"] / sub["n_policies_y0"]
        s1 = sub["n_contents_y1"] / sub["n_policies_y1"]
        assert np.allclose(sub["CTU"].to_numpy(float),
                           (s0 - s1).to_numpy(float), atol=1e-9)
        assert (sub.loc[s1 < s0, "CTU"] > 0).all()

    def test_positive_dii_building_means_the_deductible_rose(self, d):
        sub = d[d["pop_cdidii"] & d["DII_building"].notna()].copy()
        b0 = sub["ded_b_sum_y0"] / sub["n_ded_b_y0"]
        b1 = sub["ded_b_sum_y1"] / sub["n_ded_b_y1"]
        ok = b0.notna() & b1.notna() & (b0 > 0)
        assert (sub.loc[ok & (b1 > b0), "DII_building"] > 0).all()
        assert (sub.loc[ok & (b1 < b0), "DII_building"] < 0).all()

    def test_the_metrics_come_from_the_canonical_sq2_definitions(self):
        import inspect
        src = inspect.getsource(CH.build_change_frame)
        assert "sq2_core.ratio_of_sums_indicators" in src, (
            "the change metrics must be computed by the canonical SQ2 function, "
            "not redefined here.")


# ===========================================================================
# H7
# ===========================================================================
class TestH7Measurement:

    def test_the_interpolator_reproduces_hand_computed_tracts(self):
        for case in H7._synthetic_cases():
            got = float(H7.mass_below(case["counts"][None, :], H7.B25118_LO,
                                      H7.B25118_HI,
                                      np.array([case["y_star"]]))[0])
            assert got == pytest.approx(case["expected_mass"], abs=1e-9), (
                f"case {case['case']} ({case['desc']}): interpolator gave "
                f"{got}, hand computation gives {case['expected_mass']}")

    def test_the_equality_boundary_is_strict(self):
        """A median sitting EXACTLY at Y* is not counted as burdened.

        The case an implementation is most likely to get wrong, and the one the
        measurement audit's own expected values got wrong before correction.
        """
        f = [c for c in H7._synthetic_cases() if c["case"] == "F"][0]
        assert f["median_income"] == f["y_star"]
        assert float(f["median_income"] < f["y_star"]) == f["expected_T"] == 0.0

    def test_mass_exactly_at_the_cutoff_is_excluded(self):
        counts = np.zeros((1, len(H7.B25118_COLS)))
        counts[0, 1] = 100.0                      # the $5,000-$9,999 bracket
        below = H7.mass_below(counts, H7.B25118_LO, H7.B25118_HI,
                              np.array([5000.0]))
        assert float(below[0]) == 0.0, (
            "a household at the bracket's lower edge equals the cutoff and must "
            "not be counted below it.")

    def test_zero_count_brackets_contribute_nothing(self):
        counts = np.zeros((1, len(H7.B25118_COLS)))
        counts[0, 5] = 80.0
        got = float(H7.mass_below(counts, H7.B25118_LO, H7.B25118_HI,
                                  np.array([30_000.0]))[0])
        assert got == pytest.approx(40.0)

    def test_the_open_top_category_is_interpolated_to_the_declared_edge(self):
        counts = np.zeros((1, len(H7.B25118_COLS)))
        counts[0, -1] = 100.0
        mid = 0.5 * (H7.B25118_LO[-1] + H7.B25118_HI[-1])
        got = float(H7.mass_below(counts, H7.B25118_LO, H7.B25118_HI,
                                  np.array([mid]))[0])
        assert got == pytest.approx(50.0)
        assert H7.B25118_TOP_EDGE == 300_000.0, (
            "the open top is closed at the same $300,000 B19001's is, so the "
            "two universes share one open-bracket convention.")

    def test_the_cancellation_identity_holds_at_every_grid_point(self):
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        assert len(t) == len(H7.BURDEN_GRID)
        assert float(t["cancellation_identity_abs_error"].max()) < 1e-9
        assert np.allclose(t["H_implied_burden_share"] - t["T_tract_median_rule_share"],
                           t["U_overlooked_share"] - t["O_overclassified_share"],
                           atol=1e-9)

    def test_the_miss_rate_denominator_is_guarded(self):
        r = H7.decompose(np.zeros(3), np.ones(3), np.ones(3))
        assert np.isnan(r["MR_miss_rate"]), (
            "MR must be NaN when H is zero rather than dividing by an empty set")
        r2 = H7.decompose(np.ones(3), np.zeros(3), np.ones(3))
        assert np.isnan(r2["OR_overclassification_rate"])

    def test_the_net_delta_is_not_the_headline(self):
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        assert "DIAGNOSTIC" in t["net_delta_role"].iloc[0]
        for col in ("U_overlooked_share", "O_overclassified_share",
                    "MR_miss_rate", "D_total_disagreement"):
            assert col in t.columns

    def test_the_sign_of_the_net_delta_changes_inside_the_grid(self):
        """The measured reason a single-level directional claim is indefensible."""
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        assert t["net_delta_H_minus_T"].min() < 0 < t["net_delta_H_minus_T"].max()

    def test_both_universes_are_reported_with_their_roles(self):
        a = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        b = _table("h7_measurement", "h7_sensitivity_grid_b19001.csv")
        assert (a["universe_role"] == "PRIMARY").all()
        assert (b["universe_role"] == "SENSITIVITY").all()
        assert (a["income_universe"] == "B25118").all()
        assert (b["income_universe"] == "B19001").all()

    def test_the_interpolation_bounds_bracket_the_point_estimate(self):
        t = _table("h7_measurement", "h7_interpolation_bounds.csv")
        assert (t["H_lower"] <= t["H_linear"] + 1e-12).all()
        assert (t["H_linear"] <= t["H_upper"] + 1e-12).all()
        b25 = t[t["income_universe"] == "B25118"].sort_values("burden_level")
        assert float(b25["H_bound_width"].iloc[0]) > float(b25["H_bound_width"].iloc[-1]), (
            "the 0.5% level must carry the widest band under B25118: its open "
            "top category opens at $150,000 and the implied cutoff falls inside "
            "it for most owner-occupied units there.")

    def test_h7_issues_no_verdict(self):
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        assert (t["status"] == C.PROVISIONAL_MEAS).all()
        assert t["verdict"].str.startswith("NOT ISSUED").all()
        for bad in ("supported", "not supported"):
            assert not t.astype(str).apply(
                lambda s: s.str.lower().str.fullmatch(bad).fillna(False)).any().any()

    def test_the_join_reaches_every_fiar_tract(self):
        t = _table("h7_measurement", "h7_b25118_join_audit.csv")
        by = dict(zip(t["item"], t["value"]))
        assert by["unjoined"] == 0
        assert by["Connecticut joined"] == by["Connecticut tracts"]

    def test_all_implementation_checks_pass(self):
        t = _table("h7_measurement", "h7_implementation_checks.csv")
        bad = t[t["result"] != "PASS"]
        assert bad.empty, bad[["section", "check", "detail"]].to_string(index=False)


# ===========================================================================
# CRS
# ===========================================================================
class TestCrsContext:

    def test_the_incidence_groups_partition_the_nfip_positive_tracts(self):
        t = _table("landscape", f"10_crs_landscape_{C.YEAR}.csv")
        if "crs_incidence_group" not in t.columns:
            pytest.skip("CRS landscape not available on this tree")
        groups = set(t["crs_incidence_group"])
        assert groups == {"0% recorded positive CRS classification",
                          "mixed (>0% and <100%)",
                          "100% recorded positive CRS classification"}
        assert float(t["share_of_nfip_positive_tracts"].sum()) == pytest.approx(1.0, abs=1e-9)

    def test_the_zero_group_is_not_called_a_non_crs_tract(self):
        t = _table("landscape", f"10_crs_landscape_{C.YEAR}.csv")
        if "zero_group_wording" not in t.columns:
            pytest.skip("CRS landscape not available on this tree")
        w = t["zero_group_wording"].iloc[0]
        assert "NO RECORDED POSITIVE CRS CLASSIFICATION" in w
        assert "not established to be outside" in w

    def test_strength_is_conditional_and_never_scored_zero(self):
        t = _table("crs", f"04_crs_tract_measures_{C.YEAR}.csv")
        none_pos = t[t["n_positive_crs_policies"] == 0]
        assert none_pos["crs_strength_mean"].isna().all(), (
            "a tract with no recorded positive CRS class has NO strength value; "
            "scoring it zero would put 'no classification' and 'the weakest "
            "classification' in the same cell.")

    def test_the_crs_stage_issues_no_hypothesis_verdict(self):
        t = _table("crs", f"20_crs_summary_{C.YEAR}.csv")
        assert (t["verdict"].astype(str).str.startswith("NOT ISSUED")).all()
        assert "crs_question" in t.columns
        assert "hypothesis" not in t.columns
        vals = set(t["crs_question"])
        assert vals == {"CRS incidence", "CRS strength"}

    def test_crs_is_outside_both_multiplicity_families(self):
        t = _table("synthesis", "multiplicity_registry.csv")
        assert not t["outcome"].astype(str).str.contains("crs", case=False).any()


# ===========================================================================
# RACE
# ===========================================================================
class TestRaceExtension:

    def test_white_non_hispanic_is_the_omitted_reference(self):
        """The reference is the White non-Hispanic share AT THIS BLOCK'S VINTAGE.

        The change models take composition at the 2023 baseline (the 2026-08-20
        consistency patch), so the columns carry the baseline suffix. What the
        test is actually about is unchanged: exactly the four included shares
        appear and the reference is omitted, whichever vintage names them.
        """
        t = _table("race", "03_change_extension_r1_r2.csv")
        cols = set(R.race_cols(R.CHANGE_COMPOSITION_VINTAGE))
        assert R.reference_col(R.CHANGE_COMPOSITION_VINTAGE) not in \
            set(t["composition_variable"])
        assert set(t["composition_variable"]) == cols
        assert t["reference_category"].str.contains("White").all()

    def test_only_r1_and_r2_are_fitted(self):
        t = _table("race", "03_change_extension_r1_r2.csv")
        assert set(t["spec"]) == {R.SPEC_R1, R.SPEC_R2}

    def test_no_poverty_by_race_interaction_is_fitted(self):
        t = _table("race", "05_change_extension_coefficients.csv")
        for term in t["term"].astype(str):
            assert ":" not in term and " x " not in term.lower(), (
                f"interaction term {term!r} in the race extension; the design "
                f"fits no poverty x composition interaction.")

    def test_r1_contains_no_poverty_and_r2_does(self):
        t = _table("race", "03_change_extension_r1_r2.csv")
        r1 = t[t["spec"] == R.SPEC_R1]["controls"].iloc[0]
        r2 = t[t["spec"] == R.SPEC_R2]["controls"].iloc[0]
        assert C.FOCAL not in r1
        assert C.FOCAL in r2

    def test_the_block_is_supporting_and_declares_no_family(self):
        t = _table("race", "03_change_extension_r1_r2.csv")
        assert (t["status"] == C.SUPPORTING_ASSOC).all()
        assert (t["holm_family"] == C.NO_FAMILY).all()
        assert t["verdict"].str.startswith("NOT ISSUED").all()

    def test_the_ecological_note_travels_with_every_row(self):
        t = _table("race", "03_change_extension_r1_r2.csv")
        assert t["ecological_note"].str.contains("not individual race").all()


# ===========================================================================
# REGISTRIES AND TERMINOLOGY
# ===========================================================================
class TestRegistries:

    def test_every_block_has_a_declared_status(self):
        t = _table("synthesis", "analysis_registry.csv")
        assert set(t["status"]) <= C.ANALYSIS_STATUSES
        assert len(t) > 10

    def test_only_the_two_declared_families_may_carry_a_verdict(self):
        """UPDATED at the 2026-08-19 freeze.

        Before the freeze only H6a could carry a verdict, because H6b's
        specification was unapproved. Both primary families may now — and the
        property still worth pinning is the one that was always the point:
        NOTHING ELSE may. CRS, race, H7 and the appendices remain outside.
        """
        t = _table("synthesis", "analysis_registry.csv")
        allowed = t[t["verdict_allowed"]]
        assert set(allowed["multiplicity_family"]) == {C.H6A_FAMILY, C.H6B_FAMILY}
        assert (allowed["status"] == C.PRIMARY_ASSOC).all()
        assert len(allowed) == 8, (
            "exactly the four level margins and the four change margins may "
            "carry a verdict")

    def test_the_change_family_is_no_longer_blocked(self):
        """UPDATED at the 2026-08-19 freeze.

        The block existed because the specification awaited an author decision.
        It is made, so the blocking reason must be GONE rather than merely
        ignored — a stale reason left in the registry would tell a reader the
        analysis is still provisional.
        """
        t = _table("synthesis", "analysis_registry.csv")
        chg = t[t["multiplicity_family"] == C.H6B_FAMILY]
        assert len(chg) == 4
        assert chg["verdict_allowed"].all()
        blocked = chg["verdict_blocked_reason"].fillna("").astype(str)
        assert (blocked.str.strip() == "").all()
        assert chg["note"].str.contains("AUTHOR APPROVED").all()

    def test_the_sample_registry_records_attrition_for_every_margin(self):
        t = _table("synthesis", "sample_registry.csv")
        for _tid, outcome in list(C.H6A_MARGINS) + list(C.H6B_MARGINS):
            assert (t["outcome"] == outcome).any(), f"no attrition rows for {outcome}"

    def test_the_control_registry_names_log_pop_as_excluded(self):
        t = _table("synthesis", "control_registry.csv")
        r = t[t["variable"] == "log_pop"].iloc[0]
        assert bool(r["excluded_from_primary"])
        assert not bool(r["in_primary_design"])

    def test_the_synthesis_makes_no_composite_index(self):
        t = _table("synthesis", "01_equity_synthesis.csv")
        assert len(t) == 4
        assert "no composite index is constructed" in t["synthesis_rule"].iloc[0]
        for bad in ("equity_index", "composite", "score", "weighted_score"):
            assert bad not in t.columns


class TestTerminology:
    """A thesis-facing primary output may not USE a retired term.

    It MAY explain why the term is not used — that is what the caveat markers
    allow, and it is why the rule is 'uses' rather than 'mentions': the
    reconstruction wants the caveats written down, not suppressed.
    """

    THESIS_FACING = ("landscape", "h6a_levels", "h6b_changes", "race",
                     "h7_measurement", "synthesis", "crs")

    def test_the_guard_catches_a_retired_term(self):
        bad = pd.DataFrame({"label": ["NFIP take-up rate by tract"]})
        with pytest.raises(AssertionError, match="retired vocabulary"):
            C.assert_terminology(bad, "synthetic")

    def test_the_guard_allows_an_explanatory_caveat(self):
        ok = pd.DataFrame({"note": [C.RATIO_NOT_A_RATE]})
        C.assert_terminology(ok, "synthetic")           # must not raise

    def test_the_guard_catches_a_retired_column_name(self):
        bad = pd.DataFrame({"contents_takeup": [0.5]})
        with pytest.raises(AssertionError, match="retired vocabulary"):
            C.assert_terminology(bad, "synthetic")

    @pytest.mark.parametrize("group", THESIS_FACING)
    def test_no_canonical_output_uses_a_retired_term(self, group):
        files = sorted(glob.glob(os.path.join(_SQ3, group, "**", "*.csv"),
                                 recursive=True))
        if not files:
            pytest.skip(f"{group}/ not on this tree")
        for f in files:
            C.assert_terminology(pd.read_csv(f), os.path.relpath(f, _ROOT))

    def test_the_prohibited_list_covers_the_named_terms(self):
        phrases = {p for p, _r in C.PROHIBITED_TERMS}
        for term in ("flood exposure", "contents take-up", "nfip penetration",
                     "nfip take-up"):
            assert term in phrases
