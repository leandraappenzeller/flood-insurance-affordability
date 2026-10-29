"""Tests for the dynamic coverage-erosion indicators of 10_SQ2_indicators.

The indicators are CER (extensive), CDI (intensive coverage),
DII_building, DII_contents and DII_combined (intensive deductible) and CTU
(contents take-up). The tests also cover the crosswalk, income terciles,
the margin decomposition with its W4 rate gaps and the flood-zone split
with its W5 extensions (see docs/decisions_sq4.md). Every expected value
is computed by hand from the test inputs and documented inline, so it
does not depend on the code under test.

Notes
-----
Synthetic data only, partly built with make_policy from conftest. The
module under test has a numeric file name, so it is loaded by path.
"""

from __future__ import annotations

import importlib.util
import os
import tempfile

import duckdb
import numpy as np
import pandas as pd
import pytest

# The conftest policy factory, so the zone fixtures are in force under the
# same snapshot definition as the rest of the suite.
from conftest import make_policy

# =============================================================
# LOAD THE MODULE UNDER TEST (numeric filename -> importlib by path)
# =============================================================

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "src", "10_SQ2_indicators.py")
_spec = importlib.util.spec_from_file_location("dyn_indicators", _SRC)
assert _spec is not None and _spec.loader is not None
dyn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dyn)

SUM_COLS = dyn.SUM_COLS


# =============================================================
# PANEL BUILDERS
# =============================================================

def _year_frame(*rows: dict) -> pd.DataFrame:
    """Build a harmonised per-year frame, one row per 2020 tract.

    Parameters
    ----------
    *rows : dict
        One dict per tract with fips11_2020 and the SUM_COLS to set; other
        sums default to 0, and state_fips comes from the fips prefix.

    Returns
    -------
    pandas.DataFrame
        The frame with every SUM_COLS column; an empty frame keeps the
        schema.
    """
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
    """Build a two-year tract panel through the module's build_panel.

    Parameters
    ----------
    y0_rows : list of dict
        Baseline-year rows, as for `_year_frame`.
    y1_rows : list of dict
        Follow-up-year rows, as for `_year_frame`.

    Returns
    -------
    pandas.DataFrame
        The panel that build_panel returns.
    """
    return dyn.build_panel(_year_frame(*y0_rows), _year_frame(*y1_rows))


def _zone_year_frame(*rows: dict) -> pd.DataFrame:
    """Build a harmonised per-year frame with ZONE_SUM_COLS.

    Like `_year_frame`, plus premium_sum, which the zone path allocates
    beside the coverage dollars for the E3 drift.

    Parameters
    ----------
    *rows : dict
        One dict per cell. A `zone` key is folded into the composite panel
        key, as _unit_panel_for(by_zone=True) does.

    Returns
    -------
    pandas.DataFrame
        The frame with every ZONE_SUM_COLS column.
    """
    cols = (["fips11_2020", "state_fips", "year", "share_contents"]
            + dyn.ZONE_SUM_COLS)
    out = []
    for r in rows:
        base = {c: 0.0 for c in dyn.ZONE_SUM_COLS}
        base.update({k: v for k, v in r.items() if k != "zone"})
        base.setdefault("fips11_2020", "12086010200")
        if "zone" in r:
            base["fips11_2020"] = base["fips11_2020"] + dyn.ZONE_KEY_SEP + r["zone"]
        base["state_fips"] = base["fips11_2020"][:2]
        base["year"] = r.get("year", 2023)
        base["share_contents"] = (base["n_contents"] / base["n_policies"]
                                  if base["n_policies"] else np.nan)
        out.append(base)
    if not out:
        return pd.DataFrame({c: pd.Series(dtype="object"
                                          if c in ("fips11_2020", "state_fips")
                                          else "float64") for c in cols})
    return pd.DataFrame(out)[cols]


def _zone_panel(y0_rows: list[dict], y1_rows: list[dict]) -> pd.DataFrame:
    """Build a zone panel the way _unit_panel_for(by_zone=True) does.

    The composite "<tract>|<zone>" key goes through the real build_panel
    with sum_cols=ZONE_SUM_COLS and is then split into fips11_2020 and
    zone, so the fixture runs the code path under test.

    Parameters
    ----------
    y0_rows : list of dict
        Baseline-year cells, as for `_zone_year_frame`.
    y1_rows : list of dict
        Follow-up-year cells, as for `_zone_year_frame`.

    Returns
    -------
    pandas.DataFrame
        The panel with fips11_2020, zone and county_fips columns.
    """
    panel = dyn.build_panel(_zone_year_frame(*y0_rows), _zone_year_frame(*y1_rows),
                            sum_cols=dyn.ZONE_SUM_COLS)
    key = panel["fips11_2020"].str.split(dyn.ZONE_KEY_SEP, n=1, expand=True)
    panel["fips11_2020"] = key[0]
    panel["zone"] = key[1]
    panel["county_fips"] = panel["fips11_2020"].str[:5]
    return panel


def _national(panel: pd.DataFrame, mask=None):
    """Return the national ratio-of-sums indicator row.

    Parameters
    ----------
    panel : pandas.DataFrame
        Tract panel.
    mask : pandas.Series or None, optional
        Rows to include; all rows when None.

    Returns
    -------
    pandas.Series
        The single row of rollup_geo at the national level.
    """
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

    def test_two_estimands_differ(self) -> None:
        panel = self._panel()
        ros = _national(panel)["CDI"]
        tract = dyn.tract_level_indicators(panel, pd.Series([True] * len(panel)))
        eq = dyn._summ_stat(tract["CDI"].to_numpy(dtype=float), "mean")
        assert abs(ros - eq) > 0.3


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

    A tract drops all contents coverage Y0->Y1.
      Total scope: Cbar_y0 = 250000 (200k bldg + 50k contents), Cbar_y1 = 200000
        -> CDI_total = (250000-200000)/250000 = 0.20
      Building scope: Cbar unchanged at 200000 -> CDI_building = 0
    So CTU > 0 and CDI_total > CDI_building.
    """

    def test_ctu_positive_and_cdi_total_exceeds_building(self) -> None:
        n = 10
        panel_total = _panel(
            [{"fips11_2020": "12086010200", "n_policies": n, "n_contents": n,
              "cov_sum": n * (200_000 + 50_000)}],
            [{"fips11_2020": "12086010200", "n_policies": n, "n_contents": 0,
              "cov_sum": n * 200_000}],
        )
        panel_bldg = _panel(
            [{"fips11_2020": "12086010200", "n_policies": n, "n_contents": n,
              "cov_sum": n * 200_000}],
            [{"fips11_2020": "12086010200", "n_policies": n, "n_contents": 0,
              "cov_sum": n * 200_000}],
        )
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
        import duckdb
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
        import duckdb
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
        # two implementations (core_stats.weighted_quantiles and
        # 10_SQ2_threshold.policy_weighted_quantiles) take a percent. 50 and 0.5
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
    """Build the tract income frame that assign_income_groups reads.

    Parameters
    ----------
    mapping : dict
        Maps fips11_2020 to median household income.

    Returns
    -------
    pandas.DataFrame
        Columns fips11_2020 and median_hh_income.
    """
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
        # 10_SQ2_threshold._national_income_tercile_cuts). They must be used as
        # given, not re-derived from the local reference sample, and the info
        # dict must record the canonical source.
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
        # Boundary rule as in sq2._income_tercile_masks: <= is inclusive.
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

    def test_mwu_row_present_and_low_vs_high_significant_direction(self) -> None:
        panel, group, mask, info = self._panel_group_mask()
        res = dyn.income_group_tests(panel, mask, mask, group, info, n_boot=50, seed=0)
        mwu = res[(res["indicator"] == "CER") & (res["group"] == "low_vs_high_MWU")]
        assert len(mwu) == 1
        assert np.isfinite(float(mwu["mwu_p"].iloc[0]))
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
# Margin decomposition per income tercile (SQ4 H8a)
# =============================================================

class TestDecompositionByIncomeGroup:
    """Check the margin decomposition per income tercile against hand values.

    Four tracts, one per county, each with 10 baseline policies (so all four clear
    MIN_POLICIES under the CER/baseline rule) and $1,000,000 of baseline coverage —
    a baseline mean of $100,000 per policy everywhere. Every expected value below is
    hand-computed from those inputs.

      A  low       Y1: 5 policies, $500,000   -> Cbar1 100,000 (unchanged mean)
                   extensive = (10-5)*100,000 = 500,000   intensive = 5*0       = 0
                   total = 500,000            -> extensive_share = 1.0
      B  high      Y1: 10 policies, $500,000  -> Cbar1  50,000 (mean halved)
                   extensive = 0              intensive = 10*(100,000-50,000) = 500,000
                   total = 500,000            -> extensive_share = 0.0
      C  medium    Y1: 8 policies, $800,000   -> Cbar1 100,000
                   extensive = 2*100,000 = 200,000   intensive = 0   total = 200,000
      D  unknown   Y1: 10 policies, $900,000  -> Cbar1  90,000
                   extensive = 0   intensive = 10*10,000 = 100,000   total = 100,000

      ALL          extensive = 700,000  intensive = 600,000  total = 1,300,000

    The fixture is H8a-shaped: the low tercile loses policies outright (share
    1.0) and the high tercile only thins (share 0.0), so the headline gap is
    exactly +1.0 and a sign or pairing error is plain to see.
    """

    _A, _B, _C, _D = ("01001000100", "01003000100", "01005000100", "01007000100")

    def _fixture(self) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
        rows0 = [{"fips11_2020": f, "n_policies": 10, "cov_sum": 1_000_000.0}
                 for f in (self._A, self._B, self._C, self._D)]
        rows1 = [
            {"fips11_2020": self._A, "n_policies": 5,  "cov_sum": 500_000.0},
            {"fips11_2020": self._B, "n_policies": 10, "cov_sum": 500_000.0},
            {"fips11_2020": self._C, "n_policies": 8,  "cov_sum": 800_000.0},
            {"fips11_2020": self._D, "n_policies": 10, "cov_sum": 900_000.0},
        ]
        panel = _panel(rows0, rows1)
        label = {self._A: "low", self._B: "high", self._C: "medium", self._D: "unknown"}
        group = pd.Series([label[f] for f in panel["fips11_2020"]], index=panel.index)
        mask = dyn.sample_mask(panel, dyn.PANEL_CER, dyn.MIN_POLICIES)
        assert bool(mask.all()), "fixture must keep all four tracts in the CER sample"
        return panel, group, mask

    def _by_group(self) -> dict[str, pd.Series]:
        panel, group, mask = self._fixture()
        out = dyn.decomposition_by_income_group(panel, group, mask)
        return {r["group"]: r for _, r in out.iterrows()}

    def test_hand_computed_components_per_group(self) -> None:
        g = self._by_group()
        assert g["low"]["extensive_component"] == pytest.approx(500_000.0)
        assert g["low"]["intensive_component"] == pytest.approx(0.0)
        assert g["high"]["extensive_component"] == pytest.approx(0.0)
        assert g["high"]["intensive_component"] == pytest.approx(500_000.0)
        assert g["medium"]["extensive_component"] == pytest.approx(200_000.0)
        assert g["unknown"]["intensive_component"] == pytest.approx(100_000.0)

    def test_hand_computed_shares(self) -> None:
        g = self._by_group()
        assert g["low"]["extensive_share"] == pytest.approx(1.0)
        assert g["high"]["extensive_share"] == pytest.approx(0.0)
        assert g["ALL"]["extensive_share"] == pytest.approx(700_000.0 / 1_300_000.0)

    def test_all_row_is_the_step5_decomposition_itself(self) -> None:
        """Check that the ALL row equals margin_decomposition exactly.

        The tercile split then cannot move the headline number that
        dyn_distribution stores.
        """
        panel, group, mask = self._fixture()
        headline = dyn.margin_decomposition(panel, mask)
        all_row = self._by_group()["ALL"]
        for key, value in headline.items():
            assert all_row[key] == pytest.approx(value, rel=0, abs=0), key

    def test_dollar_components_are_exactly_additive(self) -> None:
        """Check low + medium + high + unknown == ALL for the dollar columns."""
        g = self._by_group()
        parts = ["low", "medium", "high", "unknown"]
        for key in ("extensive_component", "intensive_component", "total_coverage_change"):
            assert sum(g[p][key] for p in parts) == pytest.approx(g["ALL"][key], rel=1e-12)

    def test_extensive_plus_intensive_equals_total_in_every_group(self) -> None:
        g = self._by_group()
        for name, row in g.items():
            assert (row["extensive_component"] + row["intensive_component"]
                    == pytest.approx(row["total_coverage_change"], rel=1e-12)), name

    def test_shares_combine_by_dollar_weight_not_by_plain_sum(self) -> None:
        """Check that a dollar-weighted average of shares recovers ALL's share.

        Summing the shares is the obvious mistake: here they sum to 2.0 while
        ALL's share is about 0.538.
        """
        g = self._by_group()
        parts = ["low", "medium", "high", "unknown"]
        weighted = sum(g[p]["extensive_share"] * g[p]["total_coverage_change"]
                       for p in parts) / g["ALL"]["total_coverage_change"]
        assert weighted == pytest.approx(g["ALL"]["extensive_share"], rel=1e-12)
        assert sum(g[p]["extensive_share"] for p in parts) != pytest.approx(
            g["ALL"]["extensive_share"])

    def test_group_rows_present_and_labelled(self) -> None:
        panel, group, mask = self._fixture()
        out = dyn.decomposition_by_income_group(panel, group, mask)
        assert list(out["group"]) == ["ALL", "low", "medium", "high", "unknown"]
        assert set(out["row_kind"]) == {"group_decomposition"}
        assert list(out["n_tracts"]) == [4, 1, 1, 1, 1]


class TestDecompositionGapBootstrap:
    """Check the H8a gap extensive_share(low) - extensive_share(high) and CI."""

    def _fixture(self) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
        return TestDecompositionByIncomeGroup()._fixture()

    def test_point_estimate_is_hand_computed_gap(self) -> None:
        panel, group, mask = self._fixture()
        row = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=50, seed=0).iloc[0]
        # low is purely extensive (1.0), high purely intensive (0.0) -> gap = +1.0
        assert row["point"] == pytest.approx(1.0)

    def test_point_matches_the_group_rows_it_is_reported_beside(self) -> None:
        """Check that the gap agrees with the group rows in the same CSV."""
        panel, group, mask = self._fixture()
        groups = dyn.decomposition_by_income_group(panel, group, mask).set_index("group")
        gap = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=25, seed=0).iloc[0]
        expected = (groups.loc["low", "extensive_share"]
                    - groups.loc["high", "extensive_share"])
        assert gap["point"] == pytest.approx(expected, rel=1e-12)

    def test_diagnostics_are_reported(self) -> None:
        panel, group, mask = self._fixture()
        row = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=50, seed=0).iloc[0]
        assert row["row_kind"] == "low_minus_high_gap"
        assert row["n_counties_total"] == 4       # one county per fixture tract
        assert row["eff_clusters"] == 2           # only low and high contribute
        assert 0 < int(row["n_boot"]) <= 50       # non-finite draws are dropped, not counted
        assert row["ci_lo"] <= row["point"] <= row["ci_hi"]

    def test_deterministic_under_fixed_seed(self) -> None:
        panel, group, mask = self._fixture()
        a = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=40, seed=7)
        b = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=40, seed=7)
        pd.testing.assert_frame_equal(a, b)

    def test_gap_reverses_when_the_terciles_swap(self) -> None:
        """Check that swapping the low and high labels flips the gap to -1.0."""
        panel, group, mask = self._fixture()
        swapped = group.replace({"low": "high", "high": "low"})
        row = dyn.decomposition_gap_bootstrap(panel, swapped, mask, n_boot=25, seed=0).iloc[0]
        assert row["point"] == pytest.approx(-1.0)


# =============================================================
# W4 (post hoc) — baseline-normalised rate gaps, on the same draws
# =============================================================

class TestW4BaselineNormalisedRates:
    """Check the post hoc W4 rate gaps on the H8a fixture.

    Every expected value is hand-computed from the same four tracts (each 10
    baseline policies and $1,000,000 baseline coverage, so
    baseline_coverage = $1,000,000 per tract):

      A  low       ext = 500,000  int =       0  -> ext_rate +0.5  cushion  0.0
      B  high      ext =       0  int = 500,000  -> ext_rate  0.0  cushion -0.5
      C  medium    ext = 200,000  int =       0  -> ext_rate +0.2  cushion  0.0
      D  unknown   ext =       0  int = 100,000  -> ext_rate  0.0  cushion -0.1
      ALL          ext = 700,000  int = 600,000  baseline 4,000,000
                                                 -> ext_rate 0.175 cushion -0.15

    ext_rate(low) - ext_rate(high)         = 0.5 - 0.0  = +0.5
    cushion_rate(low) - cushion_rate(high) = 0.0 - (-0.5) = +0.5
    """

    def _fixture(self) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
        return TestDecompositionByIncomeGroup()._fixture()

    def _by_group(self) -> dict[str, pd.Series]:
        panel, group, mask = self._fixture()
        out = dyn.decomposition_by_income_group(panel, group, mask)
        return {r["group"]: r for _, r in out.iterrows()}

    def test_baseline_denominator_is_hand_computed(self) -> None:
        g = self._by_group()
        for name in ("low", "medium", "high", "unknown"):
            assert g[name]["baseline_coverage"] == pytest.approx(1_000_000.0)
        assert g["ALL"]["baseline_coverage"] == pytest.approx(4_000_000.0)

    def test_rates_are_hand_computed(self) -> None:
        g = self._by_group()
        assert g["low"]["ext_rate"] == pytest.approx(0.5)
        assert g["low"]["cushion_rate"] == pytest.approx(0.0)
        assert g["high"]["ext_rate"] == pytest.approx(0.0)
        assert g["high"]["cushion_rate"] == pytest.approx(-0.5)
        assert g["medium"]["ext_rate"] == pytest.approx(0.2)
        assert g["unknown"]["cushion_rate"] == pytest.approx(-0.1)
        assert g["ALL"]["ext_rate"] == pytest.approx(0.175)
        assert g["ALL"]["cushion_rate"] == pytest.approx(-0.15)

    def test_denominator_is_strictly_positive_in_every_group(self) -> None:
        """Check that the denominator, a sum of P0*Cbar0 terms, is positive."""
        g = self._by_group()
        for name, row in g.items():
            assert row["baseline_coverage"] > 0.0, name

    def test_denominator_is_additive_across_groups(self) -> None:
        g = self._by_group()
        parts = ["low", "medium", "high", "unknown"]
        assert sum(g[p]["baseline_coverage"] for p in parts) == pytest.approx(
            g["ALL"]["baseline_coverage"], rel=1e-12)

    def test_baseline_weighted_average_of_rates_recovers_all(self) -> None:
        """Check that the rates, unlike the shares, combine by baseline weight."""
        g = self._by_group()
        parts = ["low", "medium", "high", "unknown"]
        for rate in ("ext_rate", "cushion_rate"):
            weighted = sum(g[p][rate] * g[p]["baseline_coverage"]
                           for p in parts) / g["ALL"]["baseline_coverage"]
            assert weighted == pytest.approx(g["ALL"][rate], rel=1e-12)

    def test_denominator_zero_gives_nan_not_a_fabricated_rate(self) -> None:
        panel = _panel([{"fips11_2020": "01001000100", "n_policies": 10,
                         "cov_sum": 0.0}],
                       [{"fips11_2020": "01001000100", "n_policies": 5,
                         "cov_sum": 0.0}])
        d = dyn._decomposition_from_rows(np.array([0]),
                                         panel["n_policies_y0"].to_numpy(float),
                                         panel["n_policies_y1"].to_numpy(float),
                                         panel["cov_sum_y0"].to_numpy(float),
                                         panel["cov_sum_y1"].to_numpy(float))
        assert d["baseline_coverage"] == 0.0
        assert np.isnan(d["ext_rate"]) and np.isnan(d["cushion_rate"])

    def test_three_statistic_rows_with_the_selection_labels(self) -> None:
        panel, group, mask = self._fixture()
        out = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=30, seed=0)
        assert list(out["row_kind"]) == ["low_minus_high_gap",
                                         "low_minus_high_rate_gap",
                                         "low_minus_high_rate_gap"]
        assert list(out["statistic"]) == [
            "extensive_share(low) - extensive_share(high)",
            "ext_rate(low) - ext_rate(high)",
            "cushion_rate(low) - cushion_rate(high)"]
        assert out["selection"].iloc[0] == dyn.PREREGISTERED_SELECTION
        assert set(out["selection"].iloc[1:]) == {dyn.POST_HOC_SELECTION}
        assert dyn.POST_HOC_SELECTION == (
            "post hoc, chosen after the preregistered share-gap CI proved "
            "uninformative")

    def test_rate_gap_points_are_hand_computed(self) -> None:
        panel, group, mask = self._fixture()
        out = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=30, seed=0)
        by_stat = out.set_index("statistic")["point"]
        assert by_stat["ext_rate(low) - ext_rate(high)"] == pytest.approx(0.5)
        assert by_stat["cushion_rate(low) - cushion_rate(high)"] == pytest.approx(0.5)

    def test_rate_gap_points_match_the_group_rows_beside_them(self) -> None:
        panel, group, mask = self._fixture()
        g = dyn.decomposition_by_income_group(panel, group, mask).set_index("group")
        out = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=20, seed=0)
        by_stat = out.set_index("statistic")["point"]
        assert by_stat["ext_rate(low) - ext_rate(high)"] == pytest.approx(
            g.loc["low", "ext_rate"] - g.loc["high", "ext_rate"], rel=1e-12)
        assert by_stat["cushion_rate(low) - cushion_rate(high)"] == pytest.approx(
            g.loc["low", "cushion_rate"] - g.loc["high", "cushion_rate"], rel=1e-12)

    def test_share_gap_row_is_bit_stable_through_the_refactor(self) -> None:
        """Check the preregistered share gap bit for bit against plain arithmetic.

        The share gap and its bootstrap are written out literally here and
        compared with `==`, not approx, so a change of draw sequence or
        summation order from the extra rate statistics fails.
        """
        panel, group, mask = self._fixture()
        P0 = panel["n_policies_y0"].to_numpy(dtype=float)
        P1 = panel["n_policies_y1"].to_numpy(dtype=float)
        S0 = panel["cov_sum_y0"].to_numpy(dtype=float)
        S1 = panel["cov_sum_y1"].to_numpy(dtype=float)
        in_low = (mask & (group == "low")).to_numpy()
        in_high = (mask & (group == "high")).to_numpy()

        def share(rows: np.ndarray) -> float:
            p0, p1, s0, s1 = P0[rows], P1[rows], S0[rows], S1[rows]
            cbar0 = np.divide(s0, p0, out=np.zeros_like(s0), where=p0 > 0)
            extensive = float(np.sum((p0 - p1) * cbar0))
            total = float(np.sum(s0) - np.sum(s1))
            return extensive / total if total else float("nan")

        def gap(rl: np.ndarray, rh: np.ndarray) -> float:
            return share(rl) - share(rh)

        uniq, county_to_rows = dyn.rows_by_group(panel["county_fips"].to_numpy())
        rng = np.random.default_rng(11)
        n_boot = 40
        expected = np.empty(n_boot)
        for b in range(n_boot):
            drawn = uniq[rng.integers(len(uniq), size=len(uniq))]
            rws = np.concatenate([county_to_rows[c] for c in drawn])
            expected[b] = gap(rws[in_low[rws]], rws[in_high[rws]])
        fin = expected[np.isfinite(expected)]

        got = dyn.decomposition_gap_bootstrap(panel, group, mask,
                                              n_boot=n_boot, seed=11).iloc[0]
        assert got["point"] == gap(np.flatnonzero(in_low), np.flatnonzero(in_high))
        assert got["ci_lo"] == float(np.percentile(fin, 2.5))
        assert got["ci_hi"] == float(np.percentile(fin, 97.5))
        assert got["boot_se"] == float(fin.std())
        assert int(got["n_boot"]) == len(fin)

    def test_all_three_statistics_use_one_draw_sequence(self) -> None:
        """Check that the same seed reproduces every row exactly.

        A second generator or call would break the claim that all three
        statistics use identical resamples.
        """
        panel, group, mask = self._fixture()
        a = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=35, seed=5)
        b = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=35, seed=5)
        pd.testing.assert_frame_equal(a, b)

    def test_every_row_reports_the_same_draw_and_cluster_counts(self) -> None:
        """Check that every row reports the same draw and cluster counts."""
        panel, group, mask = self._fixture()
        out = dyn.decomposition_gap_bootstrap(panel, group, mask, n_boot=30, seed=0)
        assert out["n_counties_total"].nunique() == 1
        assert out["eff_clusters"].nunique() == 1


# =============================================================
# Flood-zone split (SQ4 H8c; docs/decisions_sq4.md)
# =============================================================

class TestZoneClassification:
    """Check the SFHA rule through the SQL the pipeline runs."""

    def test_sfha_classification_of_zone_codes(self) -> None:
        codes = ["A", "AE", "AH", "AO", "A99", "V", "VE", "X", "C", "D"]
        expected = {
            "A": dyn.ZONE_SFHA, "AE": dyn.ZONE_SFHA, "AH": dyn.ZONE_SFHA,
            "AO": dyn.ZONE_SFHA, "A99": dyn.ZONE_SFHA, "V": dyn.ZONE_SFHA,
            "VE": dyn.ZONE_SFHA,
            "X": dyn.ZONE_NON_SFHA, "C": dyn.ZONE_NON_SFHA, "D": dyn.ZONE_NON_SFHA,
        }
        con = duckdb.connect()
        con.register("t", pd.DataFrame({"ratedFloodZone": codes}))
        got = con.execute(
            f"SELECT ratedFloodZone AS z, {dyn.zone_expr_sql()} AS zone FROM t").df()
        assert dict(zip(got["z"], got["zone"], strict=True)) == expected

    def test_only_two_zone_labels_exist(self) -> None:
        assert dyn.ZONES == [dyn.ZONE_SFHA, dyn.ZONE_NON_SFHA]


class TestZoneAggregates:
    """Check that the zone aggregates partition the tract aggregates.

    Splitting by zone may move rows between groups but must not create or
    destroy a policy, a coverage dollar or a deductible dollar. Tract A
    holds 2 SFHA (AE) and 3 non-SFHA (X) policies, tract B 1 SFHA (VE)
    policy; the conftest factory's default term (2023-01-01 -> 2024-01-01)
    is in force on 2023-12-31.
    """

    _TA, _TB = "12086010200", "12086010300"

    def _nfip_path(self, tmp_path: str, zones_a_sfha: int = 2, zones_a_x: int = 3,
                   null_zone: bool = False) -> str:
        rows = []
        for i in range(zones_a_sfha):
            rows.append(make_policy(id=f"a_sfha_{i}", censusTract=self._TA,
                                    ratedFloodZone="AE"))
        for i in range(zones_a_x):
            rows.append(make_policy(id=f"a_x_{i}", censusTract=self._TA,
                                    ratedFloodZone="X"))
        rows.append(make_policy(id="b_sfha", censusTract=self._TB, ratedFloodZone="VE"))
        if null_zone:
            rows.append(make_policy(id="null_zone", censusTract=self._TB,
                                    ratedFloodZone=None))
        path = os.path.join(tmp_path, "nfip_zone_fixture.parquet")
        pd.DataFrame(rows).to_parquet(path, index=False)
        return path

    def test_zone_rows_partition_the_tract_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self._nfip_path(tmp)
            by_tract = dyn.aggregate_year(duckdb.connect(), path, 2023, "total", None)
            by_zone = dyn.aggregate_year(duckdb.connect(), path, 2023, "total", None,
                                         by_zone=True)
        summed = by_zone.groupby("fips11", as_index=False)[SUM_COLS].sum()
        # The index dtype is not under test (groupby yields StringDtype where
        # set_index yields object); the claim is that no quantity is created or lost.
        expected = by_tract.set_index(by_tract["fips11"].astype(str))[SUM_COLS].sort_index()
        got = summed.set_index(summed["fips11"].astype(str))[SUM_COLS].sort_index()
        pd.testing.assert_frame_equal(got, expected, check_like=True,
                                      check_index_type=False)

    def test_zone_split_places_each_policy_in_the_right_zone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self._nfip_path(tmp)
            by_zone = dyn.aggregate_year(duckdb.connect(), path, 2023, "total", None,
                                         by_zone=True)
        counts = {(r["fips11"], r["zone"]): r["n_policies"] for _, r in by_zone.iterrows()}
        assert counts[(self._TA, dyn.ZONE_SFHA)] == 2       # the two AE policies
        assert counts[(self._TA, dyn.ZONE_NON_SFHA)] == 3   # the three X policies
        assert counts[(self._TB, dyn.ZONE_SFHA)] == 1       # the one VE policy
        assert (self._TB, dyn.ZONE_NON_SFHA) not in counts  # no empty cell invented

    def test_by_zone_false_is_unchanged_by_the_new_parameter(self) -> None:
        """Check that by_zone=False equals the default call."""
        with tempfile.TemporaryDirectory() as tmp:
            path = self._nfip_path(tmp)
            a = dyn.aggregate_year(duckdb.connect(), path, 2023, "total", None)
            b = dyn.aggregate_year(duckdb.connect(), path, 2023, "total", None,
                                   by_zone=False)
        pd.testing.assert_frame_equal(a, b)
        assert "zone" not in a.columns

    def test_null_zone_hard_assert_fires(self) -> None:
        """Check that a NULL zone stops the run instead of counting as non-SFHA."""
        with tempfile.TemporaryDirectory() as tmp:
            path = self._nfip_path(tmp, null_zone=True)
            con = duckdb.connect()
            with pytest.raises(ValueError, match="is NULL for"):
                dyn.aggregate_year(con, path, 2023, "total", None, by_zone=True)

    def test_null_assert_returns_zero_when_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self._nfip_path(tmp)
            con = duckdb.connect()
            dyn._ensure_nfip_view(con, path)
            # Reached through dyn, so the test passes the in-force predicate
            # that the module itself uses (sq2_core's).
            assert dyn.assert_no_null_zone(
                con, 2023, dyn.sq2_core.in_force_sql(2023)) == 0

    def test_null_zone_would_otherwise_be_counted_as_non_sfha(self) -> None:
        """Check that the CASE ELSE branch would absorb a NULL zone.

        This is the failure the NULL guard prevents, so the guard stays even
        though the CASE looks total.
        """
        con = duckdb.connect()
        con.register("t", pd.DataFrame({"ratedFloodZone": [None]}))
        got = con.execute(f"SELECT {dyn.zone_expr_sql()} AS zone FROM t").df()
        assert got["zone"].iloc[0] == dyn.ZONE_NON_SFHA


# =============================================================
# W5 zone extensions (E1 matrix, composition, E3 drift)
# =============================================================

class TestZonePremiumSchemaExtension:
    """Check that premium_sum exists on the zone path only."""

    def _nfip_path(self, tmp_path: str) -> str:
        rows = [
            make_policy(id="a1", censusTract="12086010200", ratedFloodZone="AE",
                        policyCost=1_000.0),
            make_policy(id="a2", censusTract="12086010200", ratedFloodZone="AE",
                        policyCost=3_000.0),
            make_policy(id="a3", censusTract="12086010200", ratedFloodZone="X",
                        policyCost=500.0),
        ]
        path = os.path.join(tmp_path, "nfip_premium_fixture.parquet")
        pd.DataFrame(rows).to_parquet(path, index=False)
        return path

    def test_premium_sum_is_the_hand_computed_policycost_sum(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self._nfip_path(tmp)
            by_zone = dyn.aggregate_year(duckdb.connect(), path, 2023, "total", None,
                                         by_zone=True)
        prem = {r["zone"]: r["premium_sum"] for _, r in by_zone.iterrows()}
        assert prem[dyn.ZONE_SFHA] == pytest.approx(4_000.0)      # 1,000 + 3,000
        assert prem[dyn.ZONE_NON_SFHA] == pytest.approx(500.0)

    def test_the_tract_path_does_not_gain_the_column(self) -> None:
        """Check that the tract path and SUM_COLS lack premium_sum."""
        with tempfile.TemporaryDirectory() as tmp:
            path = self._nfip_path(tmp)
            by_tract = dyn.aggregate_year(duckdb.connect(), path, 2023, "total", None)
        assert "premium_sum" not in by_tract.columns
        assert "premium_sum" not in dyn.SUM_COLS
        assert dyn.ZONE_SUM_COLS == dyn.SUM_COLS + ["premium_sum"]

    def test_old_columns_are_byte_stable_when_the_extra_column_travels(self) -> None:
        """Check that carrying premium_sum leaves every other column equal.

        The same input goes through build_panel with SUM_COLS and with
        ZONE_SUM_COLS; the shared columns must be equal, not merely close.
        """
        rows0 = [{"fips11_2020": "01001000100", "n_policies": 10.0,
                  "cov_sum": 1_000_000.0, "premium_sum": 10_000.0}]
        rows1 = [{"fips11_2020": "01001000100", "n_policies": 8.0,
                  "cov_sum": 900_000.0, "premium_sum": 9_000.0}]
        wide0, wide1 = _zone_year_frame(*rows0), _zone_year_frame(*rows1)
        with_extra = dyn.build_panel(wide0, wide1, sum_cols=dyn.ZONE_SUM_COLS)
        without = dyn.build_panel(wide0[[c for c in wide0.columns
                                         if c != "premium_sum"]],
                                  wide1[[c for c in wide1.columns
                                         if c != "premium_sum"]])
        shared = [c for c in without.columns if c in with_extra.columns]
        pd.testing.assert_frame_equal(with_extra[shared], without[shared])
        assert "premium_sum_y0" in with_extra.columns
        assert "premium_sum_y1" in with_extra.columns

    def test_an_exiting_cell_gets_zero_premium_not_nan(self) -> None:
        panel = _zone_panel(
            [{"fips11_2020": "01001000100", "zone": dyn.ZONE_SFHA,
              "n_policies": 10.0, "cov_sum": 1_000_000.0, "premium_sum": 10_000.0}],
            [])
        assert panel["premium_sum_y1"].iloc[0] == 0.0
        assert panel["margin"].iloc[0] == "exit"


class TestW5ZoneExtensions:
    """Check E1, composition and E3 on a hand-built eight-cell fixture.

    Four tracts, each holding one SFHA and one non-SFHA cell. Canonical cuts
    ($30,000 / $80,000) put one tract in each tercile:

      T1 income  20,000 -> low        T3 income 100,000 -> high
      T2 income  60,000 -> medium     T4 no ACS match   -> unknown

    Every cell is 10 baseline policies / $1,000,000 coverage / $10,000 premium,
    stable into Y1, except:
      * every SFHA cell's premium rises to $11,000  (mean premium 1,000 -> 1,100)
      * T4's non-SFHA cell has only 4 policies, $400,000, $4,000 -> $4,400, so it
        fails the pipeline floor of 10 and passes the floor-1 sensitivity.

    Hand-computed consequences, used throughout:
      pipeline CER cells   SFHA 4, non-SFHA 3          floor-1  SFHA 4, non-SFHA 4
      both-zones tracts    pipeline 3 (T1-T3)          floor-1  4
      drift SFHA           1,100/1,000 - 1  = +0.10    (both floors)
      drift non-SFHA       pipeline 0.0; floor-1 34,400/34,000 - 1 = +0.01176470588
    """

    _T = {"low": "01001000100", "medium": "01003000100",
          "high": "01005000100", "unknown": "01007000100"}
    _CUTS = (30_000.0, 80_000.0)

    def _income_df(self) -> pd.DataFrame:
        return pd.DataFrame({
            "fips11_2020": [self._T["low"], self._T["medium"], self._T["high"]],
            "median_hh_income": [20_000.0, 60_000.0, 100_000.0],
        })

    def _panel(self) -> pd.DataFrame:
        rows0, rows1 = [], []
        for terc, fips in self._T.items():
            thin = (terc == "unknown")
            rows0.append({"fips11_2020": fips, "zone": dyn.ZONE_SFHA,
                          "n_policies": 10.0, "cov_sum": 1_000_000.0,
                          "premium_sum": 10_000.0})
            rows1.append({"fips11_2020": fips, "zone": dyn.ZONE_SFHA,
                          "n_policies": 10.0, "cov_sum": 1_000_000.0,
                          "premium_sum": 11_000.0})
            rows0.append({"fips11_2020": fips, "zone": dyn.ZONE_NON_SFHA,
                          "n_policies": 4.0 if thin else 10.0,
                          "cov_sum": 400_000.0 if thin else 1_000_000.0,
                          "premium_sum": 4_000.0 if thin else 10_000.0})
            rows1.append({"fips11_2020": fips, "zone": dyn.ZONE_NON_SFHA,
                          "n_policies": 4.0 if thin else 10.0,
                          "cov_sum": 400_000.0 if thin else 1_000_000.0,
                          "premium_sum": 4_400.0 if thin else 10_000.0})
        return _zone_panel(rows0, rows1)

    def _ext(self) -> dict:
        return dyn.zone_extensions(self._panel(), self._income_df(), self._CUTS)

    # ---- E1 cell assembly + summability ----

    def test_e1_cells_carry_one_row_per_zone_and_tercile(self) -> None:
        rows = self._ext()["rows"]
        primary = rows[(rows["row_kind"] == "zone_tercile")
                       & (rows["floor"] == dyn.FLOOR_PIPELINE)
                       & (rows["tercile_basis"] == dyn.TERCILE_BASIS_CANONICAL)]
        got = {(r["zone"], r["tercile"]) for _, r in primary.iterrows()}
        assert (dyn.ZONE_SFHA, "low") in got
        assert (dyn.ZONE_SFHA, "unknown") in got
        # the thin non-SFHA cell is T4's, so non-SFHA has no 'unknown' row here
        assert (dyn.ZONE_NON_SFHA, "unknown") not in got
        assert len(primary) == 7          # 4 SFHA + 3 non-SFHA cells

    def test_e1_cells_are_the_hand_computed_policy_counts(self) -> None:
        rows = self._ext()["rows"]
        primary = rows[(rows["row_kind"] == "zone_tercile")
                       & (rows["floor"] == dyn.FLOOR_PIPELINE)
                       & (rows["tercile_basis"] == dyn.TERCILE_BASIS_CANONICAL)]
        by = primary.set_index(["zone", "tercile"])
        assert by.loc[(dyn.ZONE_SFHA, "low"), "P_y0_cer"] == pytest.approx(10.0)
        assert by.loc[(dyn.ZONE_SFHA, "low"), "n_cells_cer"] == 1
        assert by.loc[(dyn.ZONE_NON_SFHA, "high"), "P_y0_cer"] == pytest.approx(10.0)

    def test_e1_rows_sum_to_the_zone_row_they_sit_under(self) -> None:
        """Check the E1 summability through its own checker."""
        panel = self._panel()
        m_cer = dyn.sample_mask(panel, dyn.PANEL_CER, dyn.MIN_POLICIES)
        m_cdi = dyn.sample_mask(panel, dyn.PANEL_CDIDII, dyn.MIN_POLICIES)
        zone_rows = dyn.zone_contrast(panel, m_cer, m_cdi)
        labels, cuts = dyn._zone_income_labels(panel, self._income_df(), m_cer,
                                               dyn.TERCILE_BASIS_CANONICAL, self._CUTS)
        matrix = dyn.zone_tercile_matrix(panel, labels, m_cer, m_cdi,
                                         dyn.TERCILE_BASIS_CANONICAL,
                                         dyn.FLOOR_PIPELINE, dyn.MIN_POLICIES, cuts)
        worst = dyn.assert_zone_tercile_summability(matrix, zone_rows)
        assert max(worst.values()) == pytest.approx(0.0, abs=1e-12)
        # The sums equal the zone totals, stated independently.
        assert matrix.groupby("zone")["P_y0_cer"].sum()[dyn.ZONE_SFHA] == \
            pytest.approx(40.0)
        assert matrix.groupby("zone")["P_y0_cer"].sum()[dyn.ZONE_NON_SFHA] == \
            pytest.approx(30.0)

    def test_summability_failure_raises_rather_than_reporting(self) -> None:
        """Check that a matrix missing part of its zone row raises."""
        panel = self._panel()
        m_cer = dyn.sample_mask(panel, dyn.PANEL_CER, dyn.MIN_POLICIES)
        m_cdi = dyn.sample_mask(panel, dyn.PANEL_CDIDII, dyn.MIN_POLICIES)
        zone_rows = dyn.zone_contrast(panel, m_cer, m_cdi)
        labels, cuts = dyn._zone_income_labels(panel, self._income_df(), m_cer,
                                               dyn.TERCILE_BASIS_CANONICAL, self._CUTS)
        matrix = dyn.zone_tercile_matrix(panel, labels, m_cer, m_cdi,
                                         dyn.TERCILE_BASIS_CANONICAL,
                                         dyn.FLOOR_PIPELINE, dyn.MIN_POLICIES, cuts)
        dropped = matrix[matrix["tercile"] != "low"]      # lose a whole tercile
        with pytest.raises(AssertionError, match="E1 summability FAILED"):
            dyn.assert_zone_tercile_summability(dropped, zone_rows)

    # ---- floors ----

    def test_both_floors_coexist_as_separate_rows(self) -> None:
        rows = self._ext()["rows"]
        assert set(rows["floor"]) == {dyn.FLOOR_PIPELINE, dyn.FLOOR_ONE}
        for kind in ("zone_tercile", "composition", "premium_drift"):
            floors = set(rows.loc[rows["row_kind"] == kind, "floor"])
            assert floors == {dyn.FLOOR_PIPELINE, dyn.FLOOR_ONE}, kind

    def test_floor_one_admits_the_cell_the_pipeline_floor_excludes(self) -> None:
        rows = self._ext()["rows"]
        sel = ((rows["row_kind"] == "zone_tercile")
               & (rows["tercile_basis"] == dyn.TERCILE_BASIS_CANONICAL)
               & (rows["zone"] == dyn.ZONE_NON_SFHA))
        cells = rows[sel].groupby("floor")["n_cells_cer"].sum()
        assert cells[dyn.FLOOR_PIPELINE] == 3
        assert cells[dyn.FLOOR_ONE] == 4          # T4's four-policy cell joins

    def test_the_pipeline_zone_rows_are_not_duplicated(self) -> None:
        """Check that zone rows appear only for the floor-1 sensitivity.

        The caller writes the H8c zone rows at the pipeline floor.
        """
        rows = self._ext()["rows"]
        zone_rows = rows[rows["row_kind"] == "zone"]
        assert set(zone_rows["floor"]) == {dyn.FLOOR_ONE}

    # ---- terciles ----

    def test_both_cut_bases_are_present_and_labelled(self) -> None:
        rows = self._ext()["rows"]
        bases = set(rows.loc[rows["row_kind"] == "zone_tercile", "tercile_basis"])
        assert bases == {dyn.TERCILE_BASIS_CANONICAL, dyn.TERCILE_BASIS_ZONE_INTERNAL}

    def test_canonical_rows_carry_the_canonical_cut_points(self) -> None:
        rows = self._ext()["rows"]
        canon = rows[(rows["row_kind"] == "zone_tercile")
                     & (rows["tercile_basis"] == dyn.TERCILE_BASIS_CANONICAL)]
        assert set(canon["tercile_cut_lo"]) == {30_000.0}
        assert set(canon["tercile_cut_hi"]) == {80_000.0}

    def test_zone_internal_rows_also_partition_the_cells(self) -> None:
        rows = self._ext()["rows"]
        internal = rows[(rows["row_kind"] == "zone_tercile")
                        & (rows["floor"] == dyn.FLOOR_PIPELINE)
                        & (rows["tercile_basis"] == dyn.TERCILE_BASIS_ZONE_INTERNAL)]
        assert internal.groupby("zone")["n_cells_cer"].sum()[dyn.ZONE_SFHA] == 4

    def test_an_unknown_basis_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="tercile basis must be"):
            dyn._zone_income_labels(self._panel(), self._income_df(),
                                    pd.Series([True] * 8), "quartiles", self._CUTS)

    # ---- composition ----

    def test_composition_shares_sum_to_one_per_zone(self) -> None:
        rows = self._ext()["rows"]
        comp = rows[rows["row_kind"] == "composition"]
        for (zone, floor), part in comp.groupby(["zone", "floor"]):
            assert part["share_policies_y0"].sum() == pytest.approx(1.0), (zone, floor)
            assert part["share_cells"].sum() == pytest.approx(1.0), (zone, floor)

    def test_composition_shares_are_hand_computed(self) -> None:
        rows = self._ext()["rows"]
        comp = rows[(rows["row_kind"] == "composition")
                    & (rows["floor"] == dyn.FLOOR_PIPELINE)].set_index(["zone", "tercile"])
        # SFHA: four equal cells, one per tercile
        assert comp.loc[(dyn.ZONE_SFHA, "low"), "share_policies_y0"] == pytest.approx(0.25)
        assert comp.loc[(dyn.ZONE_SFHA, "unknown"), "share_cells"] == pytest.approx(0.25)
        # non-SFHA at the pipeline floor: three equal cells, no unknown
        assert comp.loc[(dyn.ZONE_NON_SFHA, "low"), "share_policies_y0"] == \
            pytest.approx(1.0 / 3.0)
        assert comp.loc[(dyn.ZONE_NON_SFHA, "unknown"), "share_policies_y0"] == \
            pytest.approx(0.0)

    def test_composition_always_uses_canonical_cuts(self) -> None:
        """Check that composition uses canonical cuts only.

        Zone-internal cuts cannot answer who is in the zone.
        """
        rows = self._ext()["rows"]
        comp = rows[rows["row_kind"] == "composition"]
        assert set(comp["tercile_basis"]) == {dyn.TERCILE_BASIS_CANONICAL}
        assert "zone-internal cuts" in comp["composition_note"].iloc[0]

    # ---- E3 drift ----

    def test_drift_formula_on_the_fixture(self) -> None:
        rows = self._ext()["rows"]
        d = rows[(rows["row_kind"] == "premium_drift")
                 & (rows["floor"] == dyn.FLOOR_PIPELINE)
                 & (rows["subset"] == "national")
                 & (rows["tercile"] == "ALL")].set_index("zone")
        assert d.loc[dyn.ZONE_SFHA, "mean_premium_y0"] == pytest.approx(1_000.0)
        assert d.loc[dyn.ZONE_SFHA, "mean_premium_y1"] == pytest.approx(1_100.0)
        assert d.loc[dyn.ZONE_SFHA, "premium_drift"] == pytest.approx(0.10)
        assert d.loc[dyn.ZONE_NON_SFHA, "premium_drift"] == pytest.approx(0.0)

    def test_drift_at_floor_one_picks_up_the_thin_cell(self) -> None:
        rows = self._ext()["rows"]
        d = rows[(rows["row_kind"] == "premium_drift")
                 & (rows["floor"] == dyn.FLOOR_ONE)
                 & (rows["subset"] == "national")
                 & (rows["tercile"] == "ALL")].set_index("zone")
        assert d.loc[dyn.ZONE_NON_SFHA, "premium_drift"] == pytest.approx(
            34_400.0 / 34_000.0 - 1.0)

    def test_drift_is_reported_per_tercile_and_for_both_zones_subset(self) -> None:
        rows = self._ext()["rows"]
        d = rows[rows["row_kind"] == "premium_drift"]
        assert set(d["subset"]) == {"national", "both_zones"}
        terciles = set(d.loc[d["subset"] == "national", "tercile"])
        assert terciles == {"ALL", "low", "medium", "high", "unknown"}

    def test_both_zones_drift_uses_only_tracts_present_in_both_zones(self) -> None:
        rows = self._ext()["rows"]
        d = rows[(rows["row_kind"] == "premium_drift")
                 & (rows["subset"] == "both_zones")
                 & (rows["floor"] == dyn.FLOOR_PIPELINE)].set_index("zone")
        # T4's non-SFHA cell fails the pipeline floor, so T4 is not a both-zones
        # tract: three SFHA cells, 30 policies, not four and 40.
        assert d.loc[dyn.ZONE_SFHA, "n_cells_cer"] == 3
        assert d.loc[dyn.ZONE_SFHA, "P_y0_cer"] == pytest.approx(30.0)

    def test_both_zone_tracts_counts_are_hand_computed(self) -> None:
        panel = self._panel()
        pipeline = dyn.both_zone_tracts(
            panel, dyn.sample_mask(panel, dyn.PANEL_CER, dyn.MIN_POLICIES))
        floor1 = dyn.both_zone_tracts(
            panel, dyn.sample_mask(panel, dyn.PANEL_CER, dyn.MIN_POLICIES_FLOOR_ONE))
        assert len(pipeline) == 3 and self._T["unknown"] not in pipeline
        assert len(floor1) == 4

    def test_every_drift_row_carries_the_caveat_verbatim(self) -> None:
        rows = self._ext()["rows"]
        d = rows[rows["row_kind"] == "premium_drift"]
        assert set(d["caveat"]) == {dyn.E3_CAVEAT}
        assert dyn.E3_CAVEAT == (
            "aggregate drift confounds price and composition; a continuing-policy "
            "drift would require policy-level factory work and is noted as a "
            "possible later extension.")

    def test_an_empty_year_gives_nan_drift_not_minus_one(self) -> None:
        panel = _zone_panel(
            [{"fips11_2020": "01001000100", "zone": dyn.ZONE_SFHA,
              "n_policies": 10.0, "cov_sum": 1_000_000.0, "premium_sum": 10_000.0}],
            [])
        row = dyn._drift_row(panel, zone=dyn.ZONE_SFHA)
        assert np.isnan(row["mean_premium_y1"])
        assert np.isnan(row["premium_drift"])
