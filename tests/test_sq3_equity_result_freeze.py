"""
The 2026-08-19 SQ3 Equity RESULT FREEZE — the properties the three author
decisions must have, and the invariance they must not break.

THE THREE DECISIONS
-------------------
  H6B_MODEL_FAMILY     linear associational specification, author approved
  H6B_CONTROL_VINTAGE  2023 baseline
  H7_INFERENCE         structured descriptive measurement analysis; no test

WHAT THIS FILE IS FOR
---------------------
A freeze is a claim that a specific set of numbers is now the reference state.
That claim is only worth something if two things are pinned: that the frozen
choices are the ones actually implemented, and that freezing them moved nothing
they were not supposed to move. Both halves are here.

The invariance half is deliberately paranoid about the direction of the risk.
The danger is not that someone changes H6a on purpose; it is that a shared
constant — the control vintage — is read by a block nobody was thinking about,
and four unrelated models quietly refit. That is exactly what would have
happened to the racial/ethnic block and to the mandatory-purchase appendix had
they not been pinned, so both pins are tested.

Tests needing canonical artefacts SKIP when they are absent: a missing output
means the stage has not been run on this tree, which is a different fact from a
broken invariant.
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

import sq3_equity_core as C          # noqa: E402
import sq3_changes_core as CH        # noqa: E402
import sq3_h7_core as H7             # noqa: E402
import sq3_race_core as R            # noqa: E402

_SQ3 = os.path.join(_ROOT, "output", "tables", "sq3")
FREEZE_DATE = "2026-08-19"


def _flat(df: pd.DataFrame) -> str:
    """Every cell of a frame as one lower-cased string.

    `.astype(str)` leaves NaN as a float under pandas 3, so joining the raw
    array raises. Mapping each cell through str() is the honest fix; dropping
    the NaNs would quietly stop searching part of the table.
    """
    return " ".join(str(v) for v in df.to_numpy().ravel()).lower()


def _table(*parts: str) -> pd.DataFrame:
    p = os.path.join(_SQ3, *parts)
    if not os.path.exists(p):
        pytest.skip(f"{'/'.join(parts)} not on this tree — run the stage")
    return pd.read_csv(p)


# ===========================================================================
# DECISION 1 — the H6b model family
# ===========================================================================
class TestH6bModelFamilyIsFrozen:

    def test_the_status_no_longer_names_an_open_decision(self):
        assert "REQUIRES_AUTHOR_FREEZE" not in CH.PRIMARY_SPEC_STATUS
        assert "WORKING SPECIFICATION" not in CH.PRIMARY_SPEC_STATUS
        assert CH.PRIMARY_SPEC_STATUS.startswith("AUTHOR APPROVED")

    def test_the_primary_table_carries_the_frozen_status(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        assert (t["status"] == CH.PRIMARY_SPEC_STATUS).all()
        assert (t["freeze_date"] == FREEZE_DATE).all()

    def test_the_model_family_is_linear_associational_ols(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        for fam in t["model_family"]:
            assert "OLS" in fam and "linear" in fam.lower()
        for bad in ("fractional", "logit", "glm", "quantile", "poisson",
                    "negative binomial", "tobit"):
            assert not t["model_family"].str.contains(bad, case=False).any(), (
                f"a {bad} model appears in the frozen H6b family; the frozen "
                f"choice is the linear associational specification.")

    def test_the_outcome_is_untransformed_and_untrimmed(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        assert (t["weighting"] == "equal tract").all()
        assert (t["poverty_form"] == "linear").all()
        for f in t["outcome_formula"]:
            for bad in ("log", "winsor", "trim", "clip"):
                assert bad not in f.lower(), (
                    f"the frozen change outcome formula {f!r} carries a "
                    f"transformation; the estimands were frozen unchanged.")

    def test_the_estimands_and_sign_conventions_are_unchanged(self):
        want = {
            "CER": "(P_2023 - P_2024) / P_2023",
            "CDI": "(Cbar_2023 - Cbar_2024) / Cbar_2023",
            "CTU": "share_contents_2023 - share_contents_2024",
            "DII_building": "(Db_2024 - Db_2023) / Db_2023",
        }
        for outcome, formula in want.items():
            assert CH.CHANGE_SPECS[outcome]["formula"] == formula
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        for r in t.itertuples():
            assert r.positive_means, "every margin must say what positive means"


# ===========================================================================
# DECISION 2 — the control vintage
# ===========================================================================
class TestH6bControlVintageIsBaseline:

    def test_the_primary_vintage_constant_is_the_baseline(self):
        assert CH.PRIMARY_VINTAGE == "2023_baseline"
        assert CH.SENSITIVITY_VINTAGE == "2024_contemporaneous"
        assert CH.PRIMARY_VINTAGE != CH.SENSITIVITY_VINTAGE

    def test_the_focal_variable_is_the_baseline_poverty_rate(self):
        assert CH.FOCAL_BY_VINTAGE[CH.PRIMARY_VINTAGE] == "poverty_pct_2023"

    def test_every_time_varying_control_is_taken_at_the_baseline(self):
        cols = CH.VINTAGES[CH.PRIMARY_VINTAGE]
        assert "poverty_pct_2023" in cols
        assert "log_owner_occ_sfh_2023" in cols
        assert C.FOCAL not in cols, (
            "the 2024 contemporaneous poverty rate must not appear in the "
            "frozen primary design.")
        assert "log_owner_occ_sfh" not in cols

    def test_flood_eal_is_not_re_vintaged(self):
        """FEMA expected annual loss is a fixed context, not an annual series."""
        assert "flood_eal" in CH.VINTAGES[CH.PRIMARY_VINTAGE]
        assert "flood_eal_2023" not in CH.VINTAGES[CH.PRIMARY_VINTAGE]

    def test_no_contemporaneous_control_enters_the_canonical_result(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        assert (t["control_vintage"] == CH.PRIMARY_VINTAGE).all()
        assert (t["control_vintage_role"] == "PRIMARY").all()
        for ctrl in t["controls"]:
            assert "poverty_pct_2023" in ctrl
            # the bare 2024 names must not appear as separate tokens
            tokens = {tok.strip() for tok in ctrl.replace("+", " ").split()}
            assert C.FOCAL not in tokens
            assert "log_owner_occ_sfh" not in tokens

    def test_the_coefficients_table_is_on_the_baseline_too(self):
        t = _table("h6b_changes", "02_h6b_primary_coefficients.csv")
        assert (t["control_vintage"] == CH.PRIMARY_VINTAGE).all()
        assert "poverty_pct_2023" in set(t["term"])
        assert C.FOCAL not in set(t["term"])

    def test_the_vintage_registry_records_the_frozen_choice(self):
        t = _table("synthesis", "h6b_control_vintage_freeze.csv")
        assert len(t) == 4 * len(CH.VINTAGES[CH.PRIMARY_VINTAGE])
        assert (t["decision_id"] == "H6B_CONTROL_VINTAGE").all()
        assert (t["frozen_choice"] == "2023 BASELINE").all()
        assert (t["decision_date"] == FREEZE_DATE).all()
        tv = t[t["time_varying"]]
        assert (tv["primary_vintage"] == "2023 baseline").all()
        fixed = t[~t["time_varying"]]
        assert (fixed["control"] == "flood_eal").all()
        assert fixed["reason"].str.contains("not an annual series").all()

    def test_the_contemporaneous_fit_is_retained_as_a_sensitivity(self):
        t = _table("h6b_changes", "supporting",
                   "01_h6b_contemporaneous_control_sensitivity.csv")
        assert len(t) == 4
        assert (t["control_vintage"] == CH.SENSITIVITY_VINTAGE).all()
        assert (t["control_vintage_role"] == "SENSITIVITY").all()
        assert not t["enters_holm_family"].any()
        assert not t["enters_synthesis"].any()
        assert not t["enters_primary_figure"].any()
        assert (t["holm_family"] == C.NO_FAMILY).all()

    def test_the_sensitivity_is_not_called_an_alternative_primary(self):
        t = _table("h6b_changes", "supporting",
                   "01_h6b_contemporaneous_control_sensitivity.csv")
        for note in t["role"]:
            assert "NOT an alternative primary" in note
        assert CH.SENSITIVITY_LABEL == "contemporaneous-control sensitivity"

    def test_the_stale_pre_freeze_diagnostic_is_gone(self):
        stale = os.path.join(_SQ3, "h6b_changes",
                             "03_h6b_baseline_vintage_diagnostic.csv")
        assert not os.path.exists(stale), (
            "the pre-freeze file that held the baseline fit as a DIAGNOSTIC is "
            "still on disk. It now describes the primary, under a name that "
            "says it does not.")


class TestFreezeValidationReceipts:

    def test_the_baseline_promotion_reproduced_the_stored_candidate(self):
        t = _table("h6b_changes", "05_h6b_baseline_freeze_validation.csv")
        assert len(t) == 4
        assert (t["control_vintage"] == CH.PRIMARY_VINTAGE).all()
        bad = t[~t["match"].isin(["PASS", "NO STORED CANDIDATE — first run on this tree"])]
        assert bad.empty, bad.to_string(index=False)

    def test_the_sensitivity_reproduced_too(self):
        t = _table("h6b_changes", "supporting",
                   "02_h6b_contemporaneous_sensitivity_validation.csv")
        assert len(t) == 4
        bad = t[~t["match"].isin(["PASS", "NO STORED CANDIDATE — first run on this tree"])]
        assert bad.empty, bad.to_string(index=False)

    def test_the_control_vintage_did_not_change_the_sample(self):
        t = _table("h6b_changes", "06_h6b_sample_invariance.csv")
        assert len(t) == 4
        assert t["same_fips"].all(), (
            "changing the control vintage altered which tracts are analysed; "
            "the comparison would then be of populations, not specifications.")
        assert t["same_n"].all()
        assert t["same_counties"].all()
        assert (t["n_only_in_2023"] == 0).all()
        assert (t["n_only_in_2024"] == 0).all()


class TestH6bInferenceStructure:

    def test_state_fe_and_county_clustering_survive(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        assert t["state_fe"].all()
        assert (t["inference"] == "county-clustered").all()
        assert (t["n_counties"] > 1000).all()

    def test_the_holm_family_holds_exactly_four_baseline_tests(self):
        m = _table("synthesis", "multiplicity_registry.csv")
        fam = m[m["multiplicity_family"] == C.H6B_FAMILY]
        assert len(fam) == 4
        assert set(fam["outcome"]) == {o for _t, o in C.H6B_MARGINS}
        assert fam["p_holm"].notna().all()

    def test_the_sensitivity_is_absent_from_the_multiplicity_registry(self):
        m = _table("synthesis", "multiplicity_registry.csv")
        assert "contemporaneous" not in _flat(m)

    def test_the_holm_p_values_come_from_the_baseline_fits(self):
        prim = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        m = _table("synthesis", "multiplicity_registry.csv")
        fam = m[m["multiplicity_family"] == C.H6B_FAMILY].set_index("test_id")
        for r in prim.itertuples():
            assert float(fam.loc[r.test_id, "p_raw"]) == pytest.approx(
                float(r.p_raw), rel=0, abs=1e-15)

    def test_the_tests_remain_two_sided(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        assert not t.astype(str).apply(
            lambda s: s.str.contains("one-sided", case=False)).any().any()

    def test_only_the_four_change_margins_are_in_the_family(self):
        m = _table("synthesis", "multiplicity_registry.csv")
        fam = m[m["multiplicity_family"] == C.H6B_FAMILY]
        assert len(fam) == 4 == fam["outcome"].nunique()


class TestH6bInterpretation:

    def test_no_omnibus_verdict_is_issued(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        assert t["umbrella_verdict"].str.startswith("NOT ISSUED").all()
        for v in t["umbrella_verdict"]:
            assert "prespecified" in v

    def test_every_margin_is_classified(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        allowed = {CH.CATEGORY_EXPECTED, CH.CATEGORY_OPPOSITE, CH.CATEGORY_NONE,
                   CH.CATEGORY_TWO_SIDED_POS, CH.CATEGORY_TWO_SIDED_NEG}
        assert set(t["interpretation_category"]) <= allowed
        assert t["interpretation"].notna().all()

    def test_dii_building_is_never_compared_against_a_direction(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        r = t[t["outcome"] == "DII_building"].iloc[0]
        assert "TWO-SIDED" in r["direction_expected"]
        assert bool(r["expectation_was_two_sided"])
        assert r["interpretation_category"] not in (CH.CATEGORY_EXPECTED,
                                                    CH.CATEGORY_OPPOSITE)

    def test_cdi_is_not_relabelled_to_match_the_expectation(self):
        """The hard guard: an opposite-direction result stays opposite.

        If CDI's frozen association is negative with an interval excluding
        zero, the only honest category is opposite-direction. A future change
        that quietly reclassified it — or transformed the outcome to make it
        agree — would be caught here.
        """
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        r = t[t["outcome"] == "CDI"].iloc[0]
        expects_positive = CH.CHANGE_SPECS["CDI"]["direction_expected"].startswith(
            "positive")
        assert expects_positive
        excludes_zero = (r["ci_low"] > 0) or (r["ci_high"] < 0)
        if excludes_zero and r["effect"] < 0:
            assert r["interpretation_category"] == CH.CATEGORY_OPPOSITE
            assert "OPPOSITE" in r["interpretation"]
            # The sentence must DISOWN the over-readings, not merely avoid the
            # words: "it is not evidence of better protection ... resilience"
            # is the wording that protects the reader, and a test banning those
            # words outright would have forced it to be deleted.
            txt = r["interpretation"].lower()
            assert "not evidence of" in txt
            head = txt.split("not evidence of")[0]
            for over_reading in ("better protection", "improved coverage",
                                 "resilience", "catch-up"):
                assert over_reading in txt, (
                    f"the CDI interpretation no longer disowns "
                    f"{over_reading!r}; an opposite-direction result invites "
                    f"exactly that reading, so the artefact has to say it is "
                    f"unavailable.")
                assert over_reading not in head, (
                    f"the CDI interpretation CLAIMS {over_reading!r} before "
                    f"disowning anything.")

    def test_a_null_result_is_not_called_no_effect(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        null_rows = t[t["interpretation_category"] == CH.CATEGORY_NONE]
        for txt in null_rows["interpretation"]:
            assert "no effect" not in txt.lower()
            assert "covers zero" in txt.lower() or "interval" in txt.lower()

    def test_no_causal_rr2_language(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        joined = _flat(t)
        for banned in ("rr2.0 caused", "reform increased", "reform decreased",
                       "risk-based pricing caused"):
            assert banned not in joined
        assert "fully implemented" in joined


# ===========================================================================
# DECISION 3 — H7
# ===========================================================================
class TestH7IsFrozenDescriptive:

    def test_the_status_is_no_longer_provisional(self):
        assert H7.STATUS == "STRUCTURED_MEASUREMENT"
        assert H7.STATUS != "PROVISIONAL_MEASUREMENT"
        assert H7.MEASUREMENT_STATUS == "FROZEN"
        assert C.STRUCTURED_MEAS in C.ANALYSIS_STATUSES

    def test_inference_and_multiplicity_are_none(self):
        assert H7.INFERENCE == "NONE"
        assert H7.MULTIPLICITY_FAMILY == "NONE"
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        assert (t["inference"] == "NONE").all()
        assert (t["multiplicity_family"] == "NONE").all()
        assert not t["verdict_allowed"].any()

    def test_no_inferential_column_enters_the_primary_grid(self):
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        H7.assert_no_inference(t, "h7_primary_grid_b25118")

    def test_the_guard_bites_on_a_real_violation(self):
        bad = pd.DataFrame({"burden_level": [0.01], "p_value": [0.03]})
        with pytest.raises(AssertionError, match="inferential column"):
            H7.assert_no_inference(bad, "synthetic")
        boot = pd.DataFrame({"burden_level": [0.01], "n_boot": [2000]})
        with pytest.raises(AssertionError):
            H7.assert_no_inference(boot, "synthetic")

    def test_the_guard_does_not_bite_on_the_measurement_bounds(self):
        t = _table("h7_measurement", "h7_interpolation_bounds.csv")
        H7.assert_no_inference(t, "h7_interpolation_bounds")   # must not raise

    def test_h7_is_absent_from_every_multiplicity_family(self):
        """Checked on the IDENTIFYING columns, not the whole frame.

        The registry's explanatory note legitimately names H7 — it is the
        sentence saying H7 sits outside both families — so a whole-frame search
        would flag the very text that documents the property.
        """
        m = _table("synthesis", "multiplicity_registry.csv")
        ids = m[["test_id", "outcome"]].astype(str).apply(lambda c: c.str.lower())
        for col in ids.columns:
            assert not ids[col].str.contains("h7|burden|mr", regex=True).any(), (
                f"an H7 quantity appears in the multiplicity registry's {col}")
        assert set(m["multiplicity_family"]) <= {C.H6A_FAMILY, C.H6B_FAMILY,
                                                 C.NO_FAMILY}

    def test_no_verdict(self):
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        assert t["verdict"].str.startswith("NOT ISSUED").all()

    def test_the_bounds_are_labelled_measurement_not_confidence(self):
        t = _table("h7_measurement", "h7_interpolation_bounds.csv")
        note = t["bounds_are_not_confidence_intervals"].iloc[0]
        assert "not statistical confidence" in note.lower()

    def test_the_methods_note_is_carried(self):
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        note = t["methods_note"].iloc[0]
        assert "methods professor" in note
        assert "without changing these" in note or "frozen" in note.lower()

    def test_the_universes_and_grid_are_unchanged(self):
        assert H7.BURDEN_GRID == (0.005, 0.01, 0.02, 0.03, 0.04, 0.05)
        a = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        b = _table("h7_measurement", "h7_sensitivity_grid_b19001.csv")
        assert (a["universe_role"] == "PRIMARY").all()
        assert (a["income_universe"] == "B25118").all()
        assert (b["universe_role"] == "SENSITIVITY").all()
        assert (b["income_universe"] == "B19001").all()

    def test_the_grid_is_never_called_a_threshold(self):
        """The grid levels are REFERENCE LEVELS, and the artefact says so.

        The caveat necessarily contains the words it disowns — "not normative
        affordability thresholds" — so this asserts the DISCLAIMER is present
        and that the affirmative phrasing is the reference-level one, rather
        than banning a string the caveat has to use.
        """
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        joined = _flat(t)
        assert "reference level" in joined
        assert "not normative affordability threshold" in joined
        for claim in ("official affordability threshold",
                      "fema affordability threshold"):
            assert claim not in joined

    def test_the_core_quantities_are_all_present(self):
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        for c in ("H_implied_burden_share", "T_tract_median_rule_share",
                  "U_overlooked_share", "O_overclassified_share",
                  "D_total_disagreement", "MR_miss_rate",
                  "OR_overclassification_rate", "net_delta_H_minus_T"):
            assert c in t.columns

    def test_the_net_delta_stays_diagnostic(self):
        t = _table("h7_measurement", "h7_primary_grid_b25118.csv")
        assert "DIAGNOSTIC" in t["net_delta_role"].iloc[0]


# ===========================================================================
# INVARIANCE — the freeze must not have moved anything else
# ===========================================================================
class TestFrozenBlocksDidNotMove:

    #: Validation targets from the reconstruction, used ONLY to detect drift.
    #: They are not read by any analysis path.
    #:
    #: RE-PINNED at the one re-freeze (C4-R, 2026-09-15), MEASURED from `effect`
    #: in output/tables/sq3/h6a_levels/01_h6a_primary_margins_2024.csv at 1d99e59
    #: (last written in a4caef4, run A; re-written byte-identically by run B,
    #: 05ce105, sq3_equity_manifest executed_utc 2026-09-15T05:34:44Z), rounded to
    #: 6 dp. Full precision: -3.801548937188303, -19337.35861848385,
    #: -3.949359942819108, 95.80730802024392. Pre-re-pull pins were -3.780651,
    #: -19360.320036, -3.954471, 95.925305: the 2026-08-25 OpenFEMA re-pull moved
    #: them, the freeze did not.
    H6A_TARGETS = {
        "any_nfip_2024": -3.801549,
        "coverage_per_policy": -19337.358618,
        "contents_coverage_share": -3.949360,
        "building_deductible_per_policy": 95.807308,
    }

    def test_h6a_effects_are_unchanged(self):
        t = _table("h6a_levels", "01_h6a_primary_margins_2024.csv").set_index("outcome")
        for outcome, target in self.H6A_TARGETS.items():
            got = float(t.loc[outcome, "effect"])
            assert got == pytest.approx(target, rel=0, abs=1e-5), (
                f"H6a {outcome} moved: {got} vs the pre-freeze {target}. The "
                f"freeze must not touch the 2024 level margins.")

    def test_h6a_still_holds_four_tests_in_its_own_family(self):
        m = _table("synthesis", "multiplicity_registry.csv")
        fam = m[m["multiplicity_family"] == C.H6A_FAMILY]
        assert len(fam) == 4

    def test_h6a_still_uses_contemporaneous_controls(self):
        """The 2023-baseline decision was about H6b ONLY."""
        t = _table("h6a_levels", "01_h6a_primary_margins_2024.csv")
        for ctrl in t["controls"]:
            assert "poverty_pct" in ctrl
            assert "poverty_pct_2023" not in ctrl
            assert "log_owner_occ_sfh_2023" not in ctrl

    def test_the_race_change_block_now_follows_the_baseline_rule(self):
        """SUPERSEDED 2026-08-20 by the baseline-vintage consistency patch.

        At the freeze this asserted the opposite — that the race block stayed
        on 2024 contemporaneous controls — because flipping a shared constant
        would have silently refitted eight models under a decision taken about
        a different block. The author has since made that alignment explicitly,
        so the pin has served its purpose and the assertion is inverted rather
        than deleted: the record of why it existed is the docstring.
        """
        assert R.RACE_CONTROL_VINTAGE == CH.PRIMARY_VINTAGE
        t = _table("race", "03_change_extension_r1_r2.csv")
        assert (t["control_vintage"] == CH.PRIMARY_VINTAGE).all()
        assert (t["control_timing"] == C.CHANGE_ANALYSIS_CONTROL_TIMING).all()

    def test_the_race_block_still_declares_no_family_and_no_verdict(self):
        t = _table("race", "03_change_extension_r1_r2.csv")
        assert (t["holm_family"] == C.NO_FAMILY).all()
        assert t["verdict"].str.startswith("NOT ISSUED").all()
        assert (t["status"] == C.SUPPORTING_ASSOC).all()

    def test_the_mandatory_purchase_appendix_follows_the_baseline_rule(self):
        """SUPERSEDED 2026-08-20, for the same reason as the race block above.

        What must NOT change is everything else about the appendix: it is still
        outside every multiplicity family and still issues no verdict. The
        vintage moved; the appendix's standing did not.
        """
        p = os.path.join(_SQ3, "appendix", "mandatory_purchase",
                         "a02_mandatory_purchase_change_associations.csv")
        if not os.path.exists(p):
            pytest.skip("mandatory-purchase appendix not on this tree")
        t = pd.read_csv(p)
        assert (t["control_vintage"] == CH.PRIMARY_VINTAGE).all()
        assert (t["control_timing"] == C.CHANGE_ANALYSIS_CONTROL_TIMING).all()
        assert (t["holm_family"] == C.NO_FAMILY).all()
        assert t["verdict"].str.startswith("NOT ISSUED").all()

    def test_the_crs_primary_estimates_are_unchanged(self):
        # RE-PINNED at the one re-freeze (C4-R, 2026-09-15), MEASURED from
        # `estimate` in output/tables/sq3/crs/20_crs_summary_2024.csv as written
        # by run B (05ce105): -2.590791866268503 and -0.0482178591470117, rounded
        # to 6 dp. Pre-re-pull pins: -2.821001 and -0.048049.
        t = _table("crs", "20_crs_summary_2024.csv").set_index("crs_question")
        assert float(t.loc["CRS incidence", "estimate"]) == pytest.approx(
            -2.590792, rel=0, abs=1e-5)
        assert float(t.loc["CRS strength", "estimate"]) == pytest.approx(
            -0.048218, rel=0, abs=1e-5)

    def test_the_crs_dominant_community_pick_is_deterministic(self):
        """A frozen reference state has to be reproducible.

        The dominant rated community was picked by sorting on (fips, n_policies)
        alone, so a tie was broken by DuckDB's non-deterministic aggregation
        order and the cluster COUNT moved between identical runs. The tie is now
        broken by the community number.
        """
        import inspect
        import sq3_h9_core as H9
        src = inspect.getsource(H9.community_dependence_diagnostic)
        assert '["fips", "n", "cid"]' in src, (
            "the dominant-community sort no longer breaks ties on the community "
            "number, so the cluster partition can vary between identical runs.")
        assert 'kind="mergesort"' in src

    def test_the_h7_grid_numbers_did_not_move(self):
        """Only H7's STATUS changed. Spot-checked against the audited values."""
        t = _table("h7_measurement", "h7_sensitivity_grid_b19001.csv").set_index(
            "burden_level")
        # the B19001 grid reproduces the measurement audit exactly
        assert float(t.loc[0.005, "H_implied_burden_share"]) == pytest.approx(
            0.7707, abs=5e-4)
        assert float(t.loc[0.02, "U_overlooked_share"]) == pytest.approx(
            0.1957, abs=5e-4)
        assert float(t.loc[0.05, "MR_miss_rate"]) == pytest.approx(
            0.9864, abs=5e-4)


# ===========================================================================
# REGISTRIES AND THE DECISION RECORD
# ===========================================================================
class TestRegistriesRecordTheFreeze:

    def test_the_decision_record_holds_exactly_three_decisions(self):
        t = _table("synthesis", "author_freeze_decisions.csv")
        assert len(t) == 3
        assert set(t["decision"]) == {"H6B_MODEL_FAMILY", "H6B_CONTROL_VINTAGE",
                                      "H7_INFERENCE"}
        assert (t["decision_date"] == FREEZE_DATE).all()
        assert (t["status"] == "FROZEN").all()
        assert not t["author_decision_open"].any()
        assert t["rationale"].str.len().min() > 40

    def test_the_model_family_rationale_disclaims_result_driven_selection(self):
        t = _table("synthesis", "author_freeze_decisions.csv").set_index("decision")
        r = t.loc["H6B_MODEL_FAMILY", "rationale"].lower()
        assert "not" in r and ("significance" in r or "direction" in r)

    def test_the_analysis_registry_no_longer_blocks_the_h6b_verdict(self):
        t = _table("synthesis", "analysis_registry.csv")
        chg = t[t["multiplicity_family"] == C.H6B_FAMILY]
        assert len(chg) == 4
        assert chg["verdict_allowed"].all()
        blocked = chg["verdict_blocked_reason"].fillna("").astype(str)
        assert (blocked.str.strip() == "").all()

    def test_the_analysis_registry_records_h7_as_frozen_measurement(self):
        t = _table("synthesis", "analysis_registry.csv")
        h7 = t[t["analysis"].str.contains("H7", na=False)]
        assert len(h7) >= 1
        assert (h7["status"] == C.STRUCTURED_MEAS).all()
        assert (h7["inference"] == "NONE").all()
        assert not h7["verdict_allowed"].any()
        assert h7["note"].str.contains("author_decision_open = False").all()

    def test_no_registry_row_still_names_a_resolved_decision(self):
        for name in ("analysis_registry.csv", "multiplicity_registry.csv",
                     "control_registry.csv"):
            t = _table("synthesis", name)
            joined = _flat(t)
            assert "requires_author_freeze" not in joined, name
            assert "provisional_measurement" not in joined, name

    def test_the_forward_rule_for_a_future_pair_is_documented(self):
        t = _table("synthesis", "h6b_control_vintage_freeze.csv")
        rule = t["future_pair_rule"].iloc[0]
        assert "Y0" in rule and "2022" in rule
        assert CH.FUTURE_PAIR_RULE == rule


class TestSynthesisReflectsTheFreeze:

    def test_the_synthesis_reads_the_frozen_baseline_values(self):
        syn = _table("synthesis", "01_equity_synthesis.csv")
        prim = _table("h6b_changes",
                      "01_h6b_primary_margins_2023_2024.csv").set_index("outcome")
        assert len(syn) == 4
        for r in syn.itertuples():
            assert float(r.change_gradient_per_10pp_poverty) == pytest.approx(
                float(prim.loc[r.change_outcome_2023_2024, "effect"]),
                rel=0, abs=1e-12)
        assert (syn["change_control_vintage"] == CH.PRIMARY_VINTAGE).all()

    def test_the_synthesis_carries_an_interpretation_category_per_margin(self):
        syn = _table("synthesis", "01_equity_synthesis.csv")
        allowed = {CH.CATEGORY_EXPECTED, CH.CATEGORY_OPPOSITE, CH.CATEGORY_NONE,
                   CH.CATEGORY_TWO_SIDED_POS, CH.CATEGORY_TWO_SIDED_NEG}
        assert set(syn["change_interpretation_category"]) <= allowed

    def test_the_synthesis_still_scores_nothing(self):
        syn = _table("synthesis", "01_equity_synthesis.csv")
        assert "no composite index is constructed" in syn["synthesis_rule"].iloc[0]
        for bad in ("equity_index", "composite", "score", "weighted_score",
                    "mean_p", "average_p"):
            assert bad not in syn.columns

    def test_the_synthesis_warns_against_reading_null_as_no_effect(self):
        syn = _table("synthesis", "01_equity_synthesis.csv")
        assert "not evidence of no effect" in syn["non_significance_wording"].iloc[0].lower() \
            or "NOT evidence of no effect" in syn["non_significance_wording"].iloc[0]


class TestNoRetiredTerminologyReturned:

    @pytest.mark.parametrize("group", ["landscape", "h6a_levels", "h6b_changes",
                                       "race", "h7_measurement", "synthesis",
                                       "crs"])
    def test_no_canonical_output_uses_a_retired_term(self, group):
        files = sorted(glob.glob(os.path.join(_SQ3, group, "**", "*.csv"),
                                 recursive=True))
        if not files:
            pytest.skip(f"{group}/ not on this tree")
        for f in files:
            C.assert_terminology(pd.read_csv(f), os.path.relpath(f, _ROOT))

    @pytest.mark.parametrize("group", ["h6b_changes", "h7_measurement",
                                       "synthesis"])
    def test_no_output_still_says_working_specification_or_provisional(self, group):
        files = sorted(glob.glob(os.path.join(_SQ3, group, "**", "*.csv"),
                                 recursive=True))
        if not files:
            pytest.skip(f"{group}/ not on this tree")
        for f in files:
            joined = _flat(pd.read_csv(f))
            for banned in ("requires_author_freeze", "provisional_measurement"):
                assert banned not in joined, f"{banned} still in {f}"
