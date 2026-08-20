"""
The SQ3 Equity baseline-vintage consistency patch (2026-08-20).

THE RULE
--------
Every tract-level protection-CHANGE model measures its time-varying contextual
covariates at the START of the change interval:

    X(Y0)  ->  change in Y over (Y0 -> Y1)

For the frozen 2023->2024 analyses that means 2023 controls. H6b already
followed it; this patch brought the two SUPPORTING change blocks into line —
the racial/ethnic R1/R2 change models and the mandatory-purchase appendix.

WHAT THIS FILE GUARDS
---------------------
The rule is easy to state and easy to over-apply, and over-applying it is the
more expensive mistake, because it would quietly re-vintage analyses that are
correct as they stand. So the guards run in both directions:

  * the CHANGE models must be on 2023 baseline controls;
  * the 2024 LEVEL analyses must NOT be — they describe 2024 protection and
    legitimately use 2024 characteristics, including 2024 composition;
  * the modelled expected annual flood loss must not be re-vintaged at all. It
    is a fixed modelled context, not an annual series, so a "2023 EAL" would be
    a quantity FEMA does not publish.

And because re-vintaging can silently move a SAMPLE — a tract can have a 2024
covariate and no 2023 one — the drift receipt is checked too: no model may gain
tracts, and every model must end up on the frozen H6b primary tract set, up to
a restriction it already had before the patch.

Tests needing canonical artefacts SKIP when they are absent: a missing output
means the stage has not been run on this tree, which is a different fact from a
broken invariant.
"""

from __future__ import annotations

import os
import sys

import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))

import sq3_equity_core as C          # noqa: E402
import sq3_changes_core as CH        # noqa: E402
import sq3_race_core as R            # noqa: E402

_SQ3 = os.path.join(_ROOT, "output", "tables", "sq3")
_PATCH = os.path.join(_ROOT, "output", "tables", "diagnostics",
                      "equity_baseline_vintage_patch")
PATCH_DATE = "2026-08-20"


def _table(*parts: str) -> pd.DataFrame:
    p = os.path.join(_SQ3, *parts)
    if not os.path.exists(p):
        pytest.skip(f"{'/'.join(parts)} not on this tree")
    return pd.read_csv(p)


def _receipt(name: str) -> pd.DataFrame:
    p = os.path.join(_PATCH, name)
    if not os.path.exists(p):
        pytest.skip(f"{name} not on this tree")
    return pd.read_csv(p)


class TestTheRuleItself:
    """The selector that decides how a baseline column is spelled."""

    def test_the_timing_constant_is_the_baseline_year(self):
        assert C.CHANGE_ANALYSIS_CONTROL_TIMING == "BASELINE_YEAR"
        assert CH.PRIMARY_VINTAGE == "2023_baseline"

    def test_a_time_varying_column_takes_the_baseline_suffix(self):
        assert C.baseline_name("poverty_pct") == "poverty_pct_2023"
        assert C.baseline_name("log_owner_occ_sfh") == "log_owner_occ_sfh_2023"

    def test_the_selector_is_idempotent(self):
        """Applying it twice must not produce poverty_pct_2023_2023."""
        once = C.baseline_name("poverty_pct")
        assert C.baseline_name(once) == once

    def test_an_unknown_timing_raises_rather_than_guessing(self):
        with pytest.raises(ValueError):
            C.baseline_name("poverty_pct", timing="WHATEVER")


class TestTheContrastUnitSurvivesTheRename:
    """A units rule that reads the END of a column name breaks on a rename.

    This is not hypothetical: re-vintaging the composition columns to
    `*_share_2023` made `endswith("_share")` false, and every race contrast was
    reported a hundred times too large — the exact inflation the function's own
    docstring warns about. The unit belongs to the quantity, not to the year.
    """

    def test_a_share_keeps_its_share_unit_at_any_vintage(self):
        assert C.contrast_units("hispanic_share") == 0.10
        assert C.contrast_units("hispanic_share_2023") == 0.10
        assert C.contrast_units("hispanic_share_2024") == 0.10

    def test_a_percent_variable_keeps_its_percent_unit(self):
        assert C.contrast_units("poverty_pct") == 10.0
        assert C.contrast_units("poverty_pct_2023") == 10.0

    def test_the_crs_block_uses_the_same_rule(self):
        h9 = __import__("sq3_h9_core")
        for name in ("hispanic_share", "hispanic_share_2023", "poverty_pct",
                     "poverty_pct_2023"):
            assert h9.contrast_units(name) == C.contrast_units(name), name

    def test_the_reported_race_contrast_is_on_the_share_scale(self):
        """The estimates themselves, not just the helper.

        A +10 pp composition contrast on a change margin measured in percentage
        points cannot plausibly run to double digits; before the fix these ran
        to -16. The bound is deliberately loose — it is a scale check, not a
        result check.
        """
        t = _table("race", "03_change_extension_r1_r2.csv")
        assert t["effect"].abs().max() < 5.0
        assert (t["contrast_units"] == 0.10).all()


class TestTheFixedContextIsNotRevintaged:
    """The over-application guard, at the level of the columns themselves."""

    def test_flood_eal_is_declared_fixed(self):
        assert "flood_eal" in C.FIXED_CONTEXT_COLUMNS

    def test_the_selector_refuses_to_give_it_a_vintage(self):
        assert C.baseline_name("flood_eal") == "flood_eal"

    def test_no_vintage_tuple_contains_a_vintaged_eal(self):
        for vintage, cols in CH.VINTAGES.items():
            assert "flood_eal_2023" not in cols, vintage
            assert "flood_eal_2024" not in cols, vintage

    def test_the_baseline_vintage_still_carries_the_unvintaged_eal(self):
        """Fixed does not mean absent: the control is still in the design."""
        assert "flood_eal" in CH.VINTAGES[CH.PRIMARY_VINTAGE]


class TestTheChangeModelsMoved:
    """The three change blocks all read the same baseline rule."""

    def test_h6b_is_on_the_baseline_vintage(self):
        t = _table("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
        assert (t["control_vintage"] == CH.PRIMARY_VINTAGE).all()

    def test_the_race_change_models_are_on_the_baseline_vintage(self):
        assert R.RACE_CONTROL_VINTAGE == CH.PRIMARY_VINTAGE
        t = _table("race", "03_change_extension_r1_r2.csv")
        assert (t["control_vintage"] == CH.PRIMARY_VINTAGE).all()
        assert (t["control_timing"] == "BASELINE_YEAR").all()

    def test_the_race_change_models_use_baseline_composition(self):
        """Composition is time-varying too, so it moves with the controls."""
        assert R.CHANGE_COMPOSITION_VINTAGE == "2023"
        t = _table("race", "03_change_extension_r1_r2.csv")
        assert (t["composition_vintage"].astype(str) == "2023").all()
        assert t["composition_variable"].str.endswith("_2023").all()

    def test_the_mandatory_purchase_appendix_is_on_the_baseline_vintage(self):
        p = os.path.join(_SQ3, "appendix", "mandatory_purchase",
                         "a02_mandatory_purchase_change_associations.csv")
        if not os.path.exists(p):
            pytest.skip("mandatory-purchase appendix not on this tree")
        t = pd.read_csv(p)
        assert (t["control_vintage"] == CH.PRIMARY_VINTAGE).all()
        assert (t["control_timing"] == "BASELINE_YEAR").all()


class TestTheLevelAnalysesDidNotMove:
    """The over-broad-regression guard. This is the half that is easy to lose.

    A patch that re-vintages "the race module" rather than "the race CHANGE
    models" would pass every test above and still be wrong.
    """

    def test_the_level_composition_vintage_is_still_2024(self):
        assert R.LEVEL_COMPOSITION_VINTAGE == "2024"

    def test_the_two_vintages_name_different_columns(self):
        assert not any(c.endswith("_2023") for c in R.race_cols("2024"))
        assert all(c.endswith("_2023") for c in R.race_cols("2023"))
        assert not R.reference_col("2024").endswith("_2023")

    def test_the_2024_race_level_table_uses_2024_composition(self):
        t = _table("race", "02_levels_by_composition_2024.csv")
        assert (t["composition_vintage"].astype(str) == "2024").all()

    def test_the_2024_race_risk_context_uses_2024_composition(self):
        t = _table("race", "01_risk_context_by_composition_2024.csv")
        assert (t["composition_vintage"].astype(str) == "2024").all()

    def test_h6a_levels_still_use_contemporaneous_controls(self):
        t = _table("h6a_levels", "01_h6a_primary_margins_2024.csv")
        for ctrl in t["controls"]:
            assert "poverty_pct_2023" not in ctrl
            assert "log_owner_occ_sfh_2023" not in ctrl


class TestTheTimingRegistry:
    """One table that says, per model, which timing it uses and why."""

    def test_the_registry_exists_and_covers_both_kinds(self):
        t = _table("synthesis", "change_model_timing_registry.csv")
        assert {"CHANGE", "CROSS_SECTION"} <= set(t["analysis_kind"])
        assert "BASELINE_YEAR" in set(t["control_timing"])

    def test_every_primary_change_model_is_on_the_baseline(self):
        """The retained endpoint SENSITIVITY is the one deliberate exception."""
        t = _table("synthesis", "change_model_timing_registry.csv")
        ch = t[(t["analysis_kind"] == "CHANGE")
               & ~t["control_timing"].str.contains("sensitivity")]
        assert len(ch) >= 3          # H6b, race R1/R2, mandatory-purchase
        assert (ch["control_timing"] == "BASELINE_YEAR").all()

    def test_no_cross_section_is_on_the_baseline(self):
        """The over-application guard, stated as data rather than as prose."""
        t = _table("synthesis", "change_model_timing_registry.csv")
        lv = t[t["analysis_kind"] == "CROSS_SECTION"]
        assert len(lv) > 0
        assert (lv["control_timing"] == "CONTEMPORANEOUS").all()
        assert not lv["SES_vintage"].str.contains("2023").any()


class TestNoSampleDriftWasAccepted:
    """§20: a sample may shrink for a stated data reason, never silently."""

    def test_no_model_gained_tracts(self):
        t = _receipt("06_sample_drift_receipt.csv")
        assert (t["n_gained"] == 0).all()

    def test_every_model_lands_on_the_h6b_primary_tract_set(self):
        t = _receipt("06_sample_drift_receipt.csv")
        assert t["aligned_with_h6b_primary"].all()
        assert t["subset_of_h6b_primary"].all()

    def test_every_dropped_tract_is_missing_a_2023_covariate(self):
        """No tract may drop for a reason the receipt cannot name."""
        t = _receipt("06_sample_drift_receipt.csv")
        assert (t["missing_none_of_these"] == 0).all()
        assert ((t["n_lost"] == 0) | (t["missing_poverty_2023"] > 0)).all()


class TestNothingElseMoved:
    """§23: the patch is narrow, and the receipt has to show it."""

    def test_the_diff_receipt_has_no_failure_and_nothing_unverified(self):
        t = _receipt("04_numerical_diff_receipt.csv")
        bad = t[t["validation"].astype(str).str.contains("FAIL|UNVERIFIED")]
        assert len(bad) == 0, bad[["block", "model", "validation"]].to_string()

    def test_every_must_not_move_file_is_unchanged_or_metadata_only(self):
        t = _receipt("04_numerical_diff_receipt.csv")
        mnm = t[~t["expected_to_change"].astype(bool)]
        assert len(mnm) > 0
        ok = mnm["validation"].astype(str).str.startswith(
            ("unchanged", "HASH MOVED, METADATA ONLY"))
        assert ok.all(), mnm[~ok][["model", "validation"]].to_string()

    def test_no_supporting_result_changed_its_direction(self):
        """The vintage correction moved magnitudes; it flipped no sign."""
        t = _receipt("05_changed_supporting_results_summary.csv")
        assert not t["direction_changed"].any()

    def test_the_receipt_covers_both_affected_blocks(self):
        """The race block once vanished from this receipt through a key
        mismatch. A silent gap in a completeness receipt is worse than a
        failure, so the coverage is asserted rather than assumed."""
        t = _receipt("05_changed_supporting_results_summary.csv")
        assert {"RACE_CHANGE", "MANDATORY_APPENDIX"} == set(t["block"])

    def test_any_changed_reading_sits_outside_every_verdict(self):
        """Reading changes are ALLOWED — and must not touch a decision.

        Whether an interval covers zero can move when the controls are
        correctly re-timed, and pretending otherwise would be the significance-
        driven thinking this stage refuses. What must hold is that no such
        movement occurs where a verdict or a multiplicity family depends on it.
        Both affected blocks issue no verdict and declare no family, so any
        movement is descriptive.
        """
        t = _receipt("05_changed_supporting_results_summary.csv")
        moved = t[t["reading_changed"].astype(bool)]
        assert set(moved["block"]) <= {"RACE_CHANGE", "MANDATORY_APPENDIX"}
        for name, table in (("race", ("race",
                                      "03_change_extension_r1_r2.csv")),):
            d = _table(*table)
            assert (d["holm_family"] == C.NO_FAMILY).all(), name
            assert d["verdict"].str.startswith("NOT ISSUED").all(), name
