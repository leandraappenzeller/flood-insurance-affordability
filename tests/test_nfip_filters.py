"""
tests/test_nfip_filters.py — Quality filter tests (Filters 1–11)
=================================================================
Tests the filter logic from 03_nfip_filters_applied.py.

Constants are defined locally but mirror the pipeline script exactly.
If a threshold changes in 03_nfip_filters_applied.py, update it here too.

Each filter class follows the same three-test pattern:
  - valid input is retained
  - the specific exclusion criterion removes the row
  - null / edge values are handled correctly
Scope
-----
This file covers Filters 1–11 only (loaded variables, pandas-based logic).
Filters 12–25 (from 01_nfip_explore.py) operate on variables that are not
loaded into nfip_sfh_primary.parquet. They are applied via a DuckDB join on
the raw parquet and require the real fixture files to test. 
They are covered in tests/test_integration.py (TestFilterPipelineIntegration).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pandas as pd

from conftest import make_policy

# =============================================================
# CONSTANTS — mirror 03_nfip_filters_applied.py exactly
# =============================================================
POLICY_EFFECTIVE_DATE_MIN_YEAR: int = 2022   # earliest valid policyEffectiveDate year
MAX_POLICY_DURATION_DAYS:       int = 366    # leap year tolerance
NFIP_MAX_BUILDING_COVERAGE:     int = 250_000
MOBILE_HOME_FLOOR_CODE:         int = 5
ANALYSIS_YEAR_MIN:              int = 2023
ANALYSIS_YEAR_MAX:              int = 2024


# =============================================================
# HELPER
# =============================================================

def _apply(df: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:  # type: ignore[type-arg]
    return df[mask].reset_index(drop=True)


# ==================================================================
# FILTER 1 — policyEffectiveDate
# ==================================================================
class TestFilterEffectiveDate:
    """policyEffectiveDate must be >= 2022 (policies in force during 2023/2024)."""

    def test_2023_retained(self) -> None:
        df = pd.DataFrame([make_policy(policyEffectiveDate=pd.Timestamp("2023-06-01"))])
        assert len(_apply(df, df["policyEffectiveDate"].dt.year >= POLICY_EFFECTIVE_DATE_MIN_YEAR)) == 1

    def test_2022_retained(self) -> None:
        """2022 policies can be in force during 2023 — must not be removed."""
        df = pd.DataFrame([make_policy(policyEffectiveDate=pd.Timestamp("2022-06-01"))])
        assert len(_apply(df, df["policyEffectiveDate"].dt.year >= POLICY_EFFECTIVE_DATE_MIN_YEAR)) == 1

    def test_2021_removed(self) -> None:
        df = pd.DataFrame([make_policy(policyEffectiveDate=pd.Timestamp("2021-11-15"))])
        assert len(_apply(df, df["policyEffectiveDate"].dt.year >= POLICY_EFFECTIVE_DATE_MIN_YEAR)) == 0


# ==================================================================
# FILTER 2 — policy duration
# ==================================================================
class TestFilterPolicyDuration:

    def _mask(self, df: pd.DataFrame) -> pd.Series:  # type: ignore[type-arg]
        valid = df["policyTerminationDate"].notnull()
        dur   = (df["policyTerminationDate"] - df["policyEffectiveDate"]).dt.days
        return ~(valid & (dur > MAX_POLICY_DURATION_DAYS))

    def test_annual_retained(self) -> None:
        start = pd.Timestamp("2023-01-01")
        df = pd.DataFrame([make_policy(
            policyEffectiveDate=start,
            policyTerminationDate=start + timedelta(days=365),
        )])
        assert len(_apply(df, self._mask(df))) == 1

    def test_overlong_removed(self) -> None:
        start = pd.Timestamp("2023-01-01")
        df = pd.DataFrame([make_policy(
            policyEffectiveDate=start,
            policyTerminationDate=start + timedelta(days=400),
        )])
        assert len(_apply(df, self._mask(df))) == 0

    def test_null_termination_retained(self) -> None:
        df = pd.DataFrame([make_policy(policyTerminationDate=pd.NaT)])
        assert len(_apply(df, self._mask(df))) == 1

    def test_boundary_exactly_max_retained(self) -> None:
        start = pd.Timestamp("2023-01-01")
        df = pd.DataFrame([make_policy(
            policyEffectiveDate=start,
            policyTerminationDate=start + timedelta(days=MAX_POLICY_DURATION_DAYS),
        )])
        assert len(_apply(df, self._mask(df))) == 1


# ==================================================================
# FILTER 3 — censusTract
# ==================================================================
class TestFilterCensusTract:

    def test_valid_retained(self) -> None:
        df = pd.DataFrame([make_policy(censusTract="12086010200")])
        assert len(_apply(df, df["censusTract"].notnull())) == 1

    def test_null_removed(self) -> None:
        df = pd.DataFrame([make_policy(censusTract=None)])
        assert len(_apply(df, df["censusTract"].notnull())) == 0


# ==================================================================
# FILTER 4 — nfipRatedCommunityNumber
# ==================================================================
class TestFilterCommunityNumber:

    def test_valid_retained(self) -> None:
        df = pd.DataFrame([make_policy(nfipRatedCommunityNumber="120176")])
        assert len(_apply(df, df["nfipRatedCommunityNumber"].notnull())) == 1

    def test_null_removed(self) -> None:
        df = pd.DataFrame([make_policy(nfipRatedCommunityNumber=None)])
        assert len(_apply(df, df["nfipRatedCommunityNumber"].notnull())) == 0


# ==================================================================
# FILTER 5 — policyCost
# ==================================================================
class TestFilterPolicyCost:

    def test_positive_retained(self) -> None:
        df = pd.DataFrame([make_policy(policyCost=500.0)])
        assert len(_apply(df, df["policyCost"] > 0)) == 1

    def test_zero_removed(self) -> None:
        df = pd.DataFrame([make_policy(policyCost=0.0)])
        assert len(_apply(df, df["policyCost"] > 0)) == 0

    def test_negative_removed(self) -> None:
        df = pd.DataFrame([make_policy(policyCost=-1.0)])
        assert len(_apply(df, df["policyCost"] > 0)) == 0


# ==================================================================
# FILTER 6 — totalBuildingInsuranceCoverage
# ==================================================================
class TestFilterBuildingCoverage:

    def _mask(self, df: pd.DataFrame) -> pd.Series:  # type: ignore[type-arg]
        return df["totalBuildingInsuranceCoverage"] <= NFIP_MAX_BUILDING_COVERAGE

    def test_at_maximum_retained(self) -> None:
        df = pd.DataFrame([make_policy(totalBuildingInsuranceCoverage=float(NFIP_MAX_BUILDING_COVERAGE))])
        assert len(_apply(df, self._mask(df))) == 1

    def test_above_maximum_removed(self) -> None:
        df = pd.DataFrame([make_policy(totalBuildingInsuranceCoverage=float(NFIP_MAX_BUILDING_COVERAGE + 1))])
        assert len(_apply(df, self._mask(df))) == 0


# ==================================================================
# FILTER 7 — buildingDeductibleCode
# ==================================================================
class TestFilterDeductibleCode:

    def _mask(self, df: pd.DataFrame) -> pd.Series:  # type: ignore[type-arg]
        return (df["buildingDeductibleCode"] != "H") | df["buildingDeductibleCode"].isnull()

    def test_valid_retained(self) -> None:
        df = pd.DataFrame([make_policy(buildingDeductibleCode="1")])
        assert len(_apply(df, self._mask(df))) == 1

    def test_code_h_removed(self) -> None:
        df = pd.DataFrame([make_policy(buildingDeductibleCode="H")])
        assert len(_apply(df, self._mask(df))) == 0

    def test_null_retained(self) -> None:
        df = pd.DataFrame([make_policy(buildingDeductibleCode=None)])
        assert len(_apply(df, self._mask(df))) == 1


# ==================================================================
# FILTER 8 — ratedFloodZone
# ==================================================================
class TestFilterFloodZone:

    def _mask(self, df: pd.DataFrame) -> pd.Series:  # type: ignore[type-arg]
        return ~(df["ratedFloodZone"].isnull() & df["floodZoneCurrent"].isnull())

    def test_valid_retained(self) -> None:
        df = pd.DataFrame([make_policy(ratedFloodZone="AE", floodZoneCurrent="AE")])
        assert len(_apply(df, self._mask(df))) == 1

    def test_both_null_removed(self) -> None:
        df = pd.DataFrame([make_policy(ratedFloodZone=None, floodZoneCurrent=None)])
        assert len(_apply(df, self._mask(df))) == 0

    def test_null_rated_with_fallback_retained(self) -> None:
        df = pd.DataFrame([make_policy(ratedFloodZone=None, floodZoneCurrent="X")])
        assert len(_apply(df, self._mask(df))) == 1


# ==================================================================
# FILTER 9 — subsidizedRateType
# ==================================================================
class TestFilterSubsidizedRateType:

    def _mask(self, df: pd.DataFrame) -> pd.Series:  # type: ignore[type-arg]
        return (df["subsidizedRateType"] != "E") | df["subsidizedRateType"].isnull()

    def test_valid_retained(self) -> None:
        df = pd.DataFrame([make_policy(subsidizedRateType="F")])
        assert len(_apply(df, self._mask(df))) == 1

    def test_code_e_removed(self) -> None:
        df = pd.DataFrame([make_policy(subsidizedRateType="E")])
        assert len(_apply(df, self._mask(df))) == 0

    def test_null_retained(self) -> None:
        df = pd.DataFrame([make_policy(subsidizedRateType=None)])
        assert len(_apply(df, self._mask(df))) == 1


# ==================================================================
# FILTER 10 — rateMethod
# ==================================================================
class TestFilterRateMethod:

    def _mask(self, df: pd.DataFrame) -> pd.Series:  # type: ignore[type-arg]
        return (df["rateMethod"] != "I") | df["rateMethod"].isnull()

    def test_rating_engine_retained(self) -> None:
        df = pd.DataFrame([make_policy(rateMethod="RatingEngine")])
        assert len(_apply(df, self._mask(df))) == 1

    def test_code_i_removed(self) -> None:
        df = pd.DataFrame([make_policy(rateMethod="I")])
        assert len(_apply(df, self._mask(df))) == 0

    def test_null_retained(self) -> None:
        df = pd.DataFrame([make_policy(rateMethod=None)])
        assert len(_apply(df, self._mask(df))) == 1


# ==================================================================
# FILTER 11 — disasterAssistanceCoverageRequiredCode
# ==================================================================
class TestFilterDisasterAssistanceCode:

    def _mask(self, df: pd.DataFrame) -> pd.Series:  # type: ignore[type-arg]
        return (
            (df["disasterAssistanceCoverageRequiredCode"] != 3) |
            df["disasterAssistanceCoverageRequiredCode"].isnull()
        )

    def test_code_0_retained(self) -> None:
        df = pd.DataFrame([make_policy(disasterAssistanceCoverageRequiredCode=0)])
        assert len(_apply(df, self._mask(df))) == 1

    def test_code_3_removed(self) -> None:
        df = pd.DataFrame([make_policy(disasterAssistanceCoverageRequiredCode=3)])
        assert len(_apply(df, self._mask(df))) == 0

    def test_null_retained(self) -> None:
        df = pd.DataFrame([make_policy(disasterAssistanceCoverageRequiredCode=None)])
        assert len(_apply(df, self._mask(df))) == 1


# ==================================================================
# INTEGRATION — full sequential pipeline (Filters 1–11)
# ==================================================================
class TestFilterPipelineIntegration:
    """
    One record triggers each of the 11 filters; one clean record
    must survive the entire pipeline unchanged.
    """

    def _run(self, policies: list[dict[str, Any]]) -> pd.DataFrame:
        df = pd.DataFrame(policies)
        df["policyEffectiveDate"]   = pd.to_datetime(df["policyEffectiveDate"])
        df["policyTerminationDate"] = pd.to_datetime(df["policyTerminationDate"])

        valid = df["policyTerminationDate"].notnull()
        dur   = (df["policyTerminationDate"] - df["policyEffectiveDate"]).dt.days

        filters: list[pd.Series] = [  # type: ignore[type-arg]
            df["policyEffectiveDate"].dt.year >= POLICY_EFFECTIVE_DATE_MIN_YEAR,
            ~(valid & (dur > MAX_POLICY_DURATION_DAYS)),
            df["censusTract"].notnull(),
            df["nfipRatedCommunityNumber"].notnull(),
            df["policyCost"] > 0,
            df["totalBuildingInsuranceCoverage"] <= NFIP_MAX_BUILDING_COVERAGE,
            (df["buildingDeductibleCode"] != "H") | df["buildingDeductibleCode"].isnull(),
            ~(df["ratedFloodZone"].isnull() & df["floodZoneCurrent"].isnull()),
            (df["subsidizedRateType"] != "E") | df["subsidizedRateType"].isnull(),
            (df["rateMethod"] != "I") | df["rateMethod"].isnull(),
            (df["disasterAssistanceCoverageRequiredCode"] != 3) |
            df["disasterAssistanceCoverageRequiredCode"].isnull(),
        ]
        for mask in filters:
            df = df[mask].reset_index(drop=True)
        return df

    def test_clean_record_survives(self) -> None:
        assert len(self._run([make_policy()])) == 1

    def test_each_bad_record_removed(self) -> None:
        bad: list[dict[str, Any]] = [
            make_policy(id="f01", policyEffectiveDate="2021-06-01"),
            make_policy(id="f02", policyEffectiveDate="2023-01-01",
                        policyTerminationDate="2024-06-01"),
            make_policy(id="f03", censusTract=None),
            make_policy(id="f04", nfipRatedCommunityNumber=None),
            make_policy(id="f05", policyCost=0.0),
            make_policy(id="f06",
                        totalBuildingInsuranceCoverage=float(NFIP_MAX_BUILDING_COVERAGE + 1)),
            make_policy(id="f07", buildingDeductibleCode="H"),
            make_policy(id="f08", ratedFloodZone=None, floodZoneCurrent=None),
            make_policy(id="f09", subsidizedRateType="E"),
            make_policy(id="f10", rateMethod="I"),
            make_policy(id="f11", disasterAssistanceCoverageRequiredCode=3),
        ]
        result = self._run(bad + [make_policy(id="good")])
        assert len(result) == 1
        assert result.iloc[0]["id"] == "good"

    def test_attrition_monotonically_decreasing(self) -> None:
        policies: list[dict[str, Any]] = [make_policy(id=f"p{i}") for i in range(10)]
        policies.append(make_policy(id="bad", policyCost=0.0))
        df = pd.DataFrame(policies)
        df["policyEffectiveDate"]   = pd.to_datetime(df["policyEffectiveDate"])
        df["policyTerminationDate"] = pd.to_datetime(df["policyTerminationDate"])

        counts: list[int] = [len(df)]
        for mask in [
            df["policyEffectiveDate"].dt.year >= POLICY_EFFECTIVE_DATE_MIN_YEAR,
            df["policyCost"] > 0,
            df["censusTract"].notnull(),
        ]:
            df = df[mask].reset_index(drop=True)
            counts.append(len(df))

        assert all(counts[i] >= counts[i + 1] for i in range(len(counts) - 1))