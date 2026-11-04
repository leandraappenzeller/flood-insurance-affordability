"""Tests for the dynamic coverage-erosion indicators of 10_SQ2_indicators.

The indicators are CER (extensive), CDI (intensive coverage),
DII_building, DII_contents and DII_combined (intensive deductible) and CTU
(contents take-up). The tests also cover the crosswalk, income terciles
and the margin decomposition. Every expected value is computed by hand
from the test inputs and documented inline, so it does not depend on the
code under test.

Notes
-----
Synthetic data only. The module under test has a numeric file name, so
it is loaded by path.
"""

from __future__ import annotations

import importlib.util
import os
import tempfile

import duckdb
import numpy as np
import pandas as pd
import pytest

# =============================================================
# LOAD THE MODULE UNDER TEST (numeric filename -> importlib by path)
# =============================================================

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "src", "analysis", "10_SQ2_indicators.py")
_spec = importlib.util.spec_from_file_location("dyn_indicators", _SRC)
assert _spec is not None and _spec.loader is not None
dyn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dyn)

SUM_COLS = dyn.SUM_COLS


# =============================================================
# PANEL BUILDERS
# =============================================================

def _year_frame(*rows: dict) -> pd.DataFrame:
    """Build a harmonised per-year frame, one row per 2020 tract."""
    cols = ["fips11_2020", "state_fips", "year", "share_contents"] + SUM_COLS
    out = []
    for r in rows:
        base = {c: 0.0 for c in SUM_COLS}
        base.update(r)
        base.setdefault("fips11_2020", "12086010200")
        base["state_fips"] = base["fips11_2020"][:2]
        base["year"] = r.get("year", 2023)
        base["share_contents"] = (base["n_contents"] / base["n_policies"]
                                  if base["n_policies"] else np.nan)
        out.append(base)
    if not out:  # empty year: keep the schema so the outer join still has fips11_2020
        return pd.DataFrame({c: pd.Series(dtype="object" if c in ("fips11_2020", "state_fips")
                                          else "float64") for c in cols})
    return pd.DataFrame(out)[cols]


def _panel(y0_rows: list[dict], y1_rows: list[dict]) -> pd.DataFrame:
    """Build a two-year tract panel through the module's build_panel."""
    return dyn.build_panel(_year_frame(*y0_rows), _year_frame(*y1_rows))


def _national(panel: pd.DataFrame, mask=None):
    """Return the national ratio-of-sums indicator row."""
    if mask is None:
        mask = pd.Series([True] * len(panel), index=panel.index)
    return dyn.rollup_geo(panel, mask, "national").iloc[0]


# =============================================================
# TEST 1 & 2 — outer join preserves exits; CER sign
# =============================================================

class TestOuterJoinAndCER:
    """Check that the outer join keeps exits and that CER has the right sign.

    Tract 12->0 : exit, CER = (12-0)/12 = 1.0
    Tract 10->20: stable, CER = (10-20)/10 = -1.0
    """

    def test_exit_tract_cer_one_and_margin_exit(self) -> None:
        panel = _panel(
            [{"fips11_2020": "12086010200", "n_policies": 12}],
            [],  # no policies in Y1 -> outer join fills 0
        )
        assert (panel["margin"] == "exit").all()
        row = _national(panel)
        assert row["CER"] == pytest.approx(1.0)

    def test_growing_tract_cer_negative_and_stable(self) -> None:
        panel = _panel(
            [{"fips11_2020": "12086010200", "n_policies": 10}],
            [{"fips11_2020": "12086010200", "n_policies": 20}],
        )
        assert (panel["margin"] == "stable").all()
        row = _national(panel)
        assert row["CER"] == pytest.approx(-1.0)

    def test_entry_tract_classified_entry(self) -> None:
        panel = _panel(
            [],
            [{"fips11_2020": "12086010200", "n_policies": 15}],
        )
        assert (panel["margin"] == "entry").all()


# =============================================================
# TEST 3 — ratio-of-sums differs from equal-weight with one tiny tract
# =============================================================

class TestRatioOfSumsVsEqualWeight:
    """Check that ratio-of-sums CDI differs from the equal-weight mean.

    Two tracts, one tiny. Coverage means:
      Tract A (large): 100 policies, cov 100*250000 -> Cbar_y0=250000;
                       Y1 cov 100*200000 -> Cbar_y1=200000; CDI_A = 0.20
      Tract B (tiny) : 1 policy, cov 1*100000 -> Cbar_y0=100000;
                       Y1 cov 1*10000 -> Cbar_y1=10000;  CDI_B = 0.90
    Equal-weight mean of tract CDIs = (0.20 + 0.90)/2 = 0.55.
    Ratio-of-sums CDI = 1 - (sumY1/PY1)/(sumY0/PY0)
      sumY0 = 25,100,000 over 101 -> 248514.85 ; sumY1 = 20,010,000 over 101 -> 198118.81
      CDI = 1 - 198118.81/248514.85 = 0.2028  (dominated by the large tract)
    The two must differ materially.
    """

    def _panel(self) -> pd.DataFrame:
        return _panel(
            [{"fips11_2020": "12086010200", "n_policies": 100, "cov_sum": 100 * 250_000},
             {"fips11_2020": "12086010300", "n_policies": 1,   "cov_sum": 1 * 100_000}],
            [{"fips11_2020": "12086010200", "n_policies": 100, "cov_sum": 100 * 200_000},
             {"fips11_2020": "12086010300", "n_policies": 1,   "cov_sum": 1 * 10_000}],
        )

    def test_ratio_of_sums_dominated_by_large_tract(self) -> None:
        ros = _national(self._panel())["CDI"]
        assert ros == pytest.approx(0.2028, abs=1e-3)

    def test_equal_weight_is_simple_mean_of_tract_ratios(self) -> None:
        panel = self._panel()
        mask = pd.Series([True] * len(panel), index=panel.index)
        tract = dyn.tract_level_indicators(panel, mask)
        eq = dyn._summ_stat(tract["CDI"].to_numpy(dtype=float), "mean")
        assert eq == pytest.approx(0.55, abs=1e-6)


# =============================================================
# TEST 4 — DII_building sign under DII_SIGN = +1
# =============================================================

class TestDIIBuildingSign:
    """Check that a building deductible increase gives a positive DII.

    All building deductibles '5' ($5,000) -> 'A' ($10,000).
      Db_y0 = 5000, Db_y1 = 10000
      DII_building = +1 * (10000-5000)/5000 = +1.0  (positive = deductible increase)
    """

    def test_building_deductible_increase_positive(self) -> None:
        n = 20
        panel = _panel(
            [{"fips11_2020": "12086010200", "n_policies": n,
              "ded_b_sum": n * 5_000, "n_ded_b": n}],
            [{"fips11_2020": "12086010200", "n_policies": n,
              "ded_b_sum": n * 10_000, "n_ded_b": n}],
        )
        assert dyn.DII_SIGN == 1
        assert _national(panel)["DII_building"] == pytest.approx(1.0)


# =============================================================
# TEST 5 — DII_contents uses contents holders only
# =============================================================

class TestDIIContentsConditional:
    """Check that DII_contents uses contents holders only.

    The contents holders' deductible stays at $2,000, so DII_contents must
    be 0 whatever the building deductibles of the other policies in the
    tract do.
      Dc_y0 = Dc_y1 = 2000 -> DII_contents = 0.
    """

    def test_non_contents_building_ded_does_not_move_dii_contents(self) -> None:
        panel = _panel(
            [{"fips11_2020": "12086010200", "n_policies": 100, "n_contents": 5,
              "ded_c_sum": 5 * 2_000, "n_ded_c": 5,
              "ded_b_sum": 100 * 1_000, "n_ded_b": 100}],
            [{"fips11_2020": "12086010200", "n_policies": 100, "n_contents": 5,
              "ded_c_sum": 5 * 2_000, "n_ded_c": 5,
              "ded_b_sum": 100 * 25_000, "n_ded_b": 100}],  # building ded exploded
        )
        row = _national(panel)
        assert row["DII_contents"] == pytest.approx(0.0, abs=1e-9)
        # The building DII did move.
        assert row["DII_building"] > 0


# =============================================================
# TEST 6 — DII_combined exposes the take-up confound
# =============================================================

class TestDIICombinedConfound:
    """Check that DII_combined shows the contents take-up confound.

    Building deductible held at $1,000; all contents coverage dropped Y0->Y1.
      Dk_y0 = (1000 + 1000) = 2000 per policy ; Dk_y1 = 1000 per policy
      DII_combined = +1 * (1000-2000)/2000 = -0.5  (combined exposure fell)
      DII_building ~ 0 ; CTU = 1.0 - 0.0 = +1.0 (>0)
    """

    def test_combined_falls_while_building_flat_and_ctu_positive(self) -> None:
        n = 10
        panel = _panel(
            [{"fips11_2020": "12086010200", "n_policies": n, "n_contents": n,
              "ded_b_sum": n * 1_000, "n_ded_b": n,
              "ded_c_sum": n * 1_000, "n_ded_c": n,
              "ded_k_sum": n * (1_000 + 1_000)}],
            [{"fips11_2020": "12086010200", "n_policies": n, "n_contents": 0,
              "ded_b_sum": n * 1_000, "n_ded_b": n,
              "ded_c_sum": 0.0, "n_ded_c": 0,
              "ded_k_sum": n * 1_000}],
        )
        row = _national(panel)
        assert row["DII_combined"] == pytest.approx(-0.5)
        assert row["DII_building"] == pytest.approx(0.0, abs=1e-9)
        assert row["CTU"] == pytest.approx(1.0)


# =============================================================
# TEST 7 — crosswalk splits 60/40 and stable mode excludes it
# =============================================================

class TestCrosswalkAllocation:
    """Check the 60/40 crosswalk split and its exclusion in stable mode.

    One 2010-only tract (not in the 2020 universe) splits 60/40 into two
    2020 tracts. Counts must allocate 0.6 / 0.4; the direct-only (stable)
    subset must exclude it.
    """

    def _crosswalk_file(self) -> str:
        # 2010 tract 12086010200 -> 2020 tracts ...0201 (area 600) / ...0202 (area 400).
        # A separate 2020-valid tract present in both columns for the direct case.
        txt = (
            "GEOID_TRACT_20|GEOID_TRACT_10|AREALAND_PART\n"
            "12086010201|12086010200|600\n"
            "12086010202|12086010200|400\n"
            "12086019999|12086019999|1000\n"
        )
        fd, path = tempfile.mkstemp(suffix=".txt")
        with os.fdopen(fd, "w") as f:
            f.write(txt)
        return path

    def test_split_allocates_60_40(self) -> None:
        path = self._crosswalk_file()
        try:
            df_year = _year_frame(
                {"fips11_2020": "12086010200", "n_policies": 100, "cov_sum": 100_000.0},
            ).rename(columns={"fips11_2020": "fips11"})
            df_year["fips11"] = "12086010200"
            harm, counts = dyn.crosswalk_harmonize(df_year, path, "area", "crosswalk")
            by = harm.set_index("fips11_2020")["n_policies"]
            assert by["12086010201"] == pytest.approx(60.0)
            assert by["12086010202"] == pytest.approx(40.0)
            assert counts["split"] == 1
        finally:
            os.remove(path)

    def test_stable_mode_drops_split_tract(self) -> None:
        path = self._crosswalk_file()
        try:
            df_year = _year_frame(
                {"fips11_2020": "12086010200", "n_policies": 100},
            ).rename(columns={"fips11_2020": "fips11"})
            df_year["fips11"] = "12086010200"
            harm, counts = dyn.crosswalk_harmonize(df_year, path, "area", "stable")
            # 12086010200 is 2010-only -> not direct -> excluded under stable
            assert "12086010200" not in set(harm["fips11_2020"])
            assert len(harm) == 0
        finally:
            os.remove(path)

    def test_hu_weight_not_implemented(self) -> None:
        with pytest.raises(NotImplementedError):
            dyn.crosswalk_harmonize(
                _year_frame({"fips11_2020": "12086010200", "n_policies": 1}).rename(
                    columns={"fips11_2020": "fips11"}),
                "unused", "hu", "crosswalk")


# =============================================================
# TEST 8 — contents take-up drop lifts CDI_total above CDI_building
# =============================================================

class TestContentsTakeupLink:
    """Check that dropped contents coverage lifts CDI_total above CDI_building.

    One tract holds one policy per year: in force on 2023-12-31 with
    $200,000 building and $50,000 contents, and on 2024-12-31 with the same
    building coverage and no contents. Both years go through aggregate_year
    under the "total" and the "building" scope.
      Total scope: Cbar_y0 = 250000, Cbar_y1 = 200000
        -> CDI_total = (250000-200000)/250000 = 0.20
      Building scope: Cbar unchanged at 200000 -> CDI_building = 0
    So CTU > 0 and CDI_total > CDI_building.
    """

    def _synthetic_parquet(self) -> str:
        common = {"censusTract": "12086010200",
                  "cancellationDateOfFloodPolicy": pd.NaT,
                  "totalBuildingInsuranceCoverage": 200_000,
                  "buildingDeductibleCode": "5", "contentsDeductibleCode": "5"}
        df = pd.DataFrame([
            {**common, "policyEffectiveDate": pd.Timestamp("2023-01-01"),
             "policyTerminationDate": pd.Timestamp("2024-01-01"),
             "totalContentsInsuranceCoverage": 50_000},
            {**common, "policyEffectiveDate": pd.Timestamp("2024-06-01"),
             "policyTerminationDate": pd.Timestamp("2025-06-01"),
             "totalContentsInsuranceCoverage": 0},
        ])
        fd, path = tempfile.mkstemp(suffix=".parquet")
        os.close(fd)
        df.to_parquet(path, index=False)
        return path

    def test_ctu_positive_and_cdi_total_exceeds_building(self) -> None:
        path = self._synthetic_parquet()
        con = duckdb.connect()
        try:
            def scope_panel(scope: str) -> pd.DataFrame:
                # The tract is a 2020 tract, so harmonisation is the identity.
                y0, y1 = (dyn.aggregate_year(con, path, y, scope, None)
                          .rename(columns={"fips11": "fips11_2020"})
                          for y in (2023, 2024))
                return dyn.build_panel(y0, y1)
            panel_total = scope_panel("total")
            panel_bldg = scope_panel("building")
        finally:
            con.close()
            os.remove(path)
        cdi_total    = _national(panel_total)["CDI"]
        cdi_building = _national(panel_bldg)["CDI"]
        ctu          = _national(panel_total)["CTU"]
        assert ctu > 0
        assert cdi_total == pytest.approx(0.20)
        assert cdi_building == pytest.approx(0.0, abs=1e-9)
        assert cdi_total > cdi_building


# =============================================================
# TEST 9 — CONTENTS_CAP clamps out-of-range contents coverage
# =============================================================

class TestContentsCap:
    """Check that CONTENTS_CAP clamps contents coverage above the cap.

    A contents value of $150,000 must be clamped to $100,000 when the guard is on.
      total (capped)   = 200000 + min(150000, 100000) = 300000
      total (uncapped) = 200000 + 150000              = 350000
    Verified end-to-end through aggregate_year() against a synthetic parquet.
    """

    def _synthetic_parquet(self) -> str:
        df = pd.DataFrame([{
            "censusTract": "12086010200",
            # One annual term spanning the 2023-12-31 snapshot. aggregate_year
            # filters through 07_acs_nfip_match.in_force_predicate, which needs
            # a term ending after the snapshot date and reads the cancellation
            # date, so that column must exist.
            "policyEffectiveDate": pd.Timestamp("2023-01-01"),
            "policyTerminationDate": pd.Timestamp("2024-01-01"),
            "cancellationDateOfFloodPolicy": pd.NaT,
            "totalBuildingInsuranceCoverage": 200_000,
            "totalContentsInsuranceCoverage": 150_000,
            "buildingDeductibleCode": "5",
            "contentsDeductibleCode": "5",
        }])
        fd, path = tempfile.mkstemp(suffix=".parquet")
        os.close(fd)
        df.to_parquet(path, index=False)
        return path

    def test_coverage_expr_uses_least_when_capped(self) -> None:
        expr = dyn._coverage_expr("total", 100_000)
        assert "LEAST" in expr
        expr_off = dyn._coverage_expr("total", None)
        assert "LEAST" not in expr_off

    def test_cap_clamps_contents_end_to_end(self) -> None:
        path = self._synthetic_parquet()
        con = duckdb.connect()
        try:
            capped   = dyn.aggregate_year(con, path, 2023, "total", 100_000)
            uncapped = dyn.aggregate_year(con, path, 2023, "total", None)
            assert float(capped["cov_sum"].iloc[0]) == pytest.approx(300_000)
            assert float(uncapped["cov_sum"].iloc[0]) == pytest.approx(350_000)
        finally:
            con.close()
            os.remove(path)


# =============================================================
# TEST 10 — deductible code mapping is faithful
# =============================================================

class TestDeductibleMapping:
    """Check the deductible code to dollar mapping.

    The DuckDB CASE expression maps codes to dollars per
    nfip_universes.DEDUCTIBLE_USD and yields NULL for an unknown code, which
    SUM and AVG then ignore.
    """

    def test_case_maps_known_codes_and_nulls_unknown(self) -> None:
        con = duckdb.connect()
        expr = dyn._deductible_case_sql("code")
        con.execute("CREATE TABLE t(code VARCHAR)")
        con.execute("INSERT INTO t VALUES ('5'), ('A'), ('F'), ('Z'), (NULL)")
        got = con.execute(f"SELECT code, {expr} AS amt FROM t ORDER BY code NULLS LAST").df()
        amt = dict(zip(got["code"].fillna("NULL"), got["amt"], strict=True))
        assert amt["5"] == 5_000
        assert amt["A"] == 10_000
        assert amt["F"] == 1_250
        assert pd.isna(amt["Z"])   # unknown code -> NULL
        assert pd.isna(amt["NULL"])
        con.close()


# =============================================================
# TEST 11 — weighted quantiles (income-tercile cut points)
# =============================================================

class TestWeightedQuantiles:
    """Check the midpoint weighted quantiles behind the tercile cuts.

    _weighted_quantiles uses midpoint cumulative-weight positions
    pos_i = (cumsum(w)_i - 0.5*w_i) / sum(w).

    Equal weights, values [0, 10]:
      cum = [1, 2], total = 2 -> pos = [0.25, 0.75].
      q=0.5 interpolates between (0.25->0) and (0.75->10): 0->10 at frac 0.5 => 5.0.
    Weighted 3:1 toward the low value, values [0, 10]:
      cum = [3, 4], total = 4 -> pos = [0.375, 0.875].
      q=0.5: frac = (0.5-0.375)/0.5 = 0.25 => 2.5  (median pulled down by the weight).
    """

    def test_equal_weight_median_is_midpoint(self) -> None:
        got = dyn._weighted_quantiles(np.array([0.0, 10.0]), np.array([1.0, 1.0]), [0.5])
        assert got[0] == pytest.approx(5.0)

    def test_weight_pulls_quantile_toward_heavy_value(self) -> None:
        got = dyn._weighted_quantiles(np.array([0.0, 10.0]), np.array([3.0, 1.0]), [0.5])
        assert got[0] == pytest.approx(2.5)

    def test_out_of_range_levels_clamp_to_extremes(self) -> None:
        got = dyn._weighted_quantiles(np.array([0.0, 10.0]), np.array([1.0, 1.0]), [0.0, 1.0])
        assert got[0] == pytest.approx(0.0)   # below first midpoint -> left value
        assert got[1] == pytest.approx(10.0)  # above last midpoint  -> right value

    def test_empty_input_returns_nan_levels(self) -> None:
        got = dyn._weighted_quantiles(np.array([]), np.array([]), [1 / 3, 2 / 3])
        assert got.shape == (2,)
        assert np.isnan(got).all()

    def test_nan_and_nonpositive_weights_dropped(self) -> None:
        # The NaN value and the zero-weight entry must not affect the result;
        # what remains is [0, 10] with equal weights -> median 5.0.
        vals = np.array([0.0, np.nan, 10.0, 999.0])
        wts  = np.array([1.0, 5.0,    1.0,  0.0])
        got = dyn._weighted_quantiles(vals, wts, [0.5])
        assert got[0] == pytest.approx(5.0)

    def test_levels_are_a_fraction_not_a_percent(self) -> None:
        # This function takes levels as a fraction in [0, 1]; the project's other
        # implementation, core_stats.weighted_quantiles, takes a percent. 50 and 0.5
        # must give different answers, so a change of convention fails here
        # rather than moving an income-tercile cut.
        vals = np.array([0.0, 10.0, 20.0, 30.0])
        wts  = np.array([1.0, 1.0, 1.0, 1.0])
        as_fraction = dyn._weighted_quantiles(vals, wts, [0.5])[0]
        as_percent  = dyn._weighted_quantiles(vals, wts, [50.0])[0]
        assert as_fraction != as_percent
        assert as_fraction == pytest.approx(15.0)   # 0.5 -> the median
        # 50 does not raise but clamps to the maximum (np.interp has no
        # out-of-grid error), so the confusion would be silent.
        assert as_percent == pytest.approx(float(vals.max()))


# =============================================================
# TEST 12 — income-group assignment
# =============================================================

def _income_df(mapping: dict[str, float]) -> pd.DataFrame:
    """Build the tract income frame that assign_income_groups reads."""
    return pd.DataFrame({"fips11_2020": list(mapping.keys()),
                         "median_hh_income": list(mapping.values())})


class TestAssignIncomeGroups:
    """Check the policy-weighted income tercile assignment.

    Three tracts, one in-force policy each (equal policy weight), incomes 30k/60k/90k.
    Policy-weighted terciles land at 45k and 75k (hand-computed via the midpoint rule),
    so each tract falls in its own group: 30->low, 60->medium, 90->high.
    """

    _FA, _FB, _FC = "01001000100", "01003000100", "01005000100"

    def _panel(self) -> pd.DataFrame:
        rows0 = [{"fips11_2020": f, "n_policies": 10} for f in (self._FA, self._FB, self._FC)]
        rows1 = [{"fips11_2020": f, "n_policies": 10} for f in (self._FA, self._FB, self._FC)]
        return _panel(rows0, rows1)

    def test_equal_weight_terciles_split_each_tract(self) -> None:
        panel = self._panel()
        inc = _income_df({self._FA: 30_000, self._FB: 60_000, self._FC: 90_000})
        ref = pd.Series([True] * len(panel), index=panel.index)
        group, info = dyn.assign_income_groups(panel, inc, ref)
        by_fips = dict(zip(panel["fips11_2020"], group, strict=True))
        assert by_fips[self._FA] == "low"
        assert by_fips[self._FB] == "medium"
        assert by_fips[self._FC] == "high"
        assert info["income_cut_low_medium"] == pytest.approx(45_000.0)
        assert info["income_cut_medium_high"] == pytest.approx(75_000.0)
        assert (info["n_tracts_low"], info["n_tracts_medium"], info["n_tracts_high"]) == (1, 1, 1)

    def test_policy_weight_lowers_low_cut(self) -> None:
        # Heap the baseline policies onto the lowest-income tract: the first third of the
        # policy mass is now reached at a lower income, so the low/medium cut must drop
        # below the equal-weight 45k.
        panel = self._panel()
        panel.loc[panel["fips11_2020"] == self._FA, "n_policies_y0"] = 100.0
        inc = _income_df({self._FA: 30_000, self._FB: 60_000, self._FC: 90_000})
        ref = pd.Series([True] * len(panel), index=panel.index)
        _, info = dyn.assign_income_groups(panel, inc, ref)
        assert info["income_cut_low_medium"] < 45_000.0

    def test_unmatched_income_labelled_unknown_and_excluded(self) -> None:
        panel = self._panel()
        # Drop the middle tract's income -> it must become "unknown" and not count in ref.
        inc = _income_df({self._FA: 30_000, self._FC: 90_000})
        ref = pd.Series([True] * len(panel), index=panel.index)
        group, info = dyn.assign_income_groups(panel, inc, ref)
        by_fips = dict(zip(panel["fips11_2020"], group, strict=True))
        assert by_fips[self._FB] == "unknown"
        assert info["n_unmatched_in_ref"] == 1
        assert info["n_tracts_low"] + info["n_tracts_medium"] + info["n_tracts_high"] == 2

    def test_explicit_canonical_cuts_used_verbatim(self) -> None:
        # The pipeline passes the canonical national cut points (from
        # core_stats.national_income_tercile_cuts, via _canonical_income_cuts).
        # They must be used as given, not re-derived from the local reference
        # sample, and the info dict must record the canonical source.
        panel = self._panel()
        inc = _income_df({self._FA: 30_000, self._FB: 60_000, self._FC: 90_000})
        ref = pd.Series([True] * len(panel), index=panel.index)
        group, info = dyn.assign_income_groups(panel, inc, ref, cuts=(59_000.0, 61_000.0))
        by_fips = dict(zip(panel["fips11_2020"], group, strict=True))
        # The local cuts would be 45k/75k; the explicit cuts move the bands:
        # 30->low, 60->medium (59k < 60k <= 61k), 90->high.
        assert by_fips[self._FA] == "low"
        assert by_fips[self._FB] == "medium"
        assert by_fips[self._FC] == "high"
        assert info["income_cut_low_medium"] == pytest.approx(59_000.0)
        assert info["income_cut_medium_high"] == pytest.approx(61_000.0)
        assert info["income_cut_source"].startswith("canonical national")
        # Boundary rule of core_stats.national_income_tercile_cuts: <= is inclusive.
        group2, _ = dyn.assign_income_groups(panel, inc, ref, cuts=(60_000.0, 61_000.0))
        assert dict(zip(panel["fips11_2020"], group2, strict=True))[self._FB] == "low"

    def test_local_fallback_labelled_non_canonical(self) -> None:
        panel = self._panel()
        inc = _income_df({self._FA: 30_000, self._FB: 60_000, self._FC: 90_000})
        ref = pd.Series([True] * len(panel), index=panel.index)
        _, info = dyn.assign_income_groups(panel, inc, ref, cuts=None)
        assert "NON-canonical" in info["income_cut_source"]


# =============================================================
# TEST 13 — income-group comparison: gradient + consistency
# =============================================================

class TestIncomeGroupTests:
    """Check the income-group comparison of income_group_tests.

    Six tracts in six counties: three "low" that each shed half their
    policies (CER = (10-5)/10 = 0.5) and three "high" that each shed a tenth
    (CER = (10-9)/10 = 0.1). The function must recover a low>high CER
    gradient, report each group's pooled aggregate exactly as a direct
    rollup on the same masked subset, and be deterministic under a seed.
    """

    _LOW  = ["01001000100", "01003000100", "01005000100"]
    _HIGH = ["02001000100", "02003000100", "02005000100"]

    def _panel_group_mask(self):
        rows0 = [{"fips11_2020": f, "n_policies": 10} for f in self._LOW + self._HIGH]
        rows1 = ([{"fips11_2020": f, "n_policies": 5}  for f in self._LOW]
                 + [{"fips11_2020": f, "n_policies": 9} for f in self._HIGH])
        panel = _panel(rows0, rows1)
        group = pd.Series(
            ["low" if f in self._LOW else "high" for f in panel["fips11_2020"]],
            index=panel.index,
        )
        mask = pd.Series([True] * len(panel), index=panel.index)
        info = {"income_cut_low_medium": 50_000.0, "income_cut_medium_high": 100_000.0}
        return panel, group, mask, info

    def test_recovers_low_greater_than_high_cer_gradient(self) -> None:
        panel, group, mask, info = self._panel_group_mask()
        res = dyn.income_group_tests(panel, mask, mask, group, info, n_boot=50, seed=0)
        cer = res[res["indicator"] == "CER"].set_index("group")
        assert cer.loc["low", "pooled_aggregate"] == pytest.approx(0.5)
        assert cer.loc["high", "pooled_aggregate"] == pytest.approx(0.1)
        assert cer.loc["low", "pooled_aggregate"] > cer.loc["high", "pooled_aggregate"]
        assert cer.loc["low", "county_median"] == pytest.approx(0.5)

    def test_pooled_aggregate_matches_direct_rollup(self) -> None:
        # The pooled aggregate must equal a plain rollup on the masked subset, so
        # the split cannot diverge from the headline indicator formulas.
        panel, group, mask, info = self._panel_group_mask()
        res = dyn.income_group_tests(panel, mask, mask, group, info, n_boot=50, seed=0)
        for grp in ("low", "high"):
            direct = dyn.rollup_geo(panel, mask & (group == grp), "national")["CER"].iloc[0]
            got = res[(res["indicator"] == "CER") & (res["group"]
                                                     == grp)]["pooled_aggregate"].iloc[0]
            assert got == pytest.approx(float(direct))

    def test_mwu_row_puts_low_above_high_with_raw_p_below_alpha(self) -> None:
        # Every low county (CER 0.5) lies above every high county (CER 0.1), so
        # U of the low group is 3 x 3 = 9, the maximum, and the two-sided normal
        # p (about 0.025) is below 0.05.
        panel, group, mask, info = self._panel_group_mask()
        res = dyn.income_group_tests(panel, mask, mask, group, info, n_boot=50, seed=0)
        mwu = res[(res["indicator"] == "CER") & (res["group"] == "low_vs_high_MWU")]
        assert len(mwu) == 1
        assert float(mwu["mwu_U"].iloc[0]) == 9.0
        assert float(mwu["mwu_p"].iloc[0]) < 0.05
        assert np.isfinite(float(mwu["mwu_p_holm"].iloc[0]))

    def test_all_six_indicators_have_three_group_rows(self) -> None:
        panel, group, mask, info = self._panel_group_mask()
        res = dyn.income_group_tests(panel, mask, mask, group, info, n_boot=50, seed=0)
        for ind in dyn.INDICATORS:
            grp_rows = res[(res["indicator"] == ind) & res["group"].isin(dyn.INCOME_GROUPS)]
            assert set(grp_rows["group"]) == set(dyn.INCOME_GROUPS)

    def test_deterministic_under_fixed_seed(self) -> None:
        panel, group, mask, info = self._panel_group_mask()
        a = dyn.income_group_tests(panel, mask, mask, group, info, n_boot=50, seed=7)
        b = dyn.income_group_tests(panel, mask, mask, group, info, n_boot=50, seed=7)
        pd.testing.assert_frame_equal(a, b)


# =============================================================
# Margin decomposition (step E)
# =============================================================

class TestMarginDecomposition:
    """Check the extensive / intensive split of the coverage change by hand.

    Four tracts, each with 10 baseline policies (so all four clear
    MIN_POLICIES under the CER rule) and $1,000,000 of baseline coverage,
    a baseline mean of $100,000 per policy:

      A  Y1: 5 policies, $500,000   extensive = 5 * 100,000 = 500,000, intensive 0
      B  Y1: 10 policies, $500,000  extensive 0, intensive = 10 * 50,000 = 500,000
      C  Y1: 8 policies, $800,000   extensive = 2 * 100,000 = 200,000, intensive 0
      D  Y1: 10 policies, $900,000  extensive 0, intensive = 10 * 10,000 = 100,000

      total: extensive 700,000 + intensive 600,000 = 1,300,000
    """

    def test_hand_computed_components_and_shares(self) -> None:
        tracts = ("01001000100", "01003000100", "01005000100", "01007000100")
        rows0 = [{"fips11_2020": f, "n_policies": 10, "cov_sum": 1_000_000.0}
                 for f in tracts]
        rows1 = [{"fips11_2020": f, "n_policies": n, "cov_sum": c}
                 for f, n, c in zip(tracts, (5, 10, 8, 10),
                                    (500_000.0, 500_000.0, 800_000.0, 900_000.0),
                                    strict=True)]
        panel = _panel(rows0, rows1)
        mask = dyn.sample_mask(panel, dyn.PANEL_CER, dyn.MIN_POLICIES)
        assert bool(mask.all()), "fixture must keep all four tracts in the CER sample"
        d = dyn.margin_decomposition(panel, mask)
        assert d["extensive_component"] == pytest.approx(700_000.0)
        assert d["intensive_component"] == pytest.approx(600_000.0)
        assert d["total_coverage_change"] == pytest.approx(1_300_000.0)
        assert d["extensive_share"] == pytest.approx(700_000.0 / 1_300_000.0)
        assert d["intensive_share"] == pytest.approx(600_000.0 / 1_300_000.0)
