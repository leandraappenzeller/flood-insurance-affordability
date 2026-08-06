"""
tests/test_integration.py — End-to-end integration test
=========================================================
Verifies that the central figure of the thesis is reproducible
end-to-end on the test sample dataset.

Skipped automatically if fixture files are not present.
Run:
    pytest tests/test_integration.py -v -m integration
"""

from __future__ import annotations

import os

import matplotlib  # type: ignore[import-untyped]
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # type: ignore[import-untyped]
import pandas as pd
import pytest

pytestmark = pytest.mark.integration  # type: ignore[attr-defined]


# =============================================================
# PIPELINE HELPERS (mirror 06_fiar.py and 11_figures.py logic)
# =============================================================

def compute_fiar(df_nfip: pd.DataFrame, df_acs: pd.DataFrame,
                 year: int) -> pd.DataFrame:
    """Tract-level FIAR computation (mirrors 07_acs_nfip_match.py in-force logic)."""
    yr_start = pd.Timestamp(f"{year}-01-01")
    yr_end   = pd.Timestamp(f"{year}-12-31")
    nfip_yr = df_nfip[
        (pd.to_datetime(df_nfip["policyEffectiveDate"])   <= yr_end) &
        (pd.to_datetime(df_nfip["policyTerminationDate"]) >= yr_start)
    ].copy()
    acs_yr = df_acs[["fips11", "median_hh_income"]].copy()
    tract_agg = (
        nfip_yr
        .groupby("censusTract")
        .agg(mean_premium=("policyCost", "mean"),
             n_policies=("policyCost", "count"))
        .reset_index()
        .rename(columns={"censusTract": "fips11"})
    )
    merged = tract_agg.merge(acs_yr, on="fips11", how="left")
    merged["fiar"] = merged["mean_premium"] / merged["median_hh_income"]
    merged["analysis_year"] = year
    return merged


def compute_pdi(fiar_2023: pd.DataFrame, fiar_2024: pd.DataFrame) -> pd.DataFrame:
    """PDI = FIAR_2024 / FIAR_2023 (mirrors 07_indicators.py)."""
    merged = fiar_2023[["fips11", "fiar"]].merge(
        fiar_2024[["fips11", "fiar"]],
        on="fips11",
        suffixes=("_2023", "_2024"),
        how="inner",
    )
    merged["pdi"] = merged["fiar_2024"] / merged["fiar_2023"]
    return merged


def make_central_figure(fiar_2023: pd.DataFrame, fiar_2024: pd.DataFrame,
                        output_path: str) -> None:
    """FIAR distribution plot (mirrors 11_figures.py)."""
    fig, ax = plt.subplots(figsize=(8, 5))  # type: ignore[misc]
    valid_2023 = fiar_2023["fiar"].dropna()
    valid_2024 = fiar_2024["fiar"].dropna()
    ax.hist(valid_2023, bins=40, alpha=0.6, label="2023", color="#1f77b4", density=True)  # type: ignore[misc]
    ax.hist(valid_2024, bins=40, alpha=0.6, label="2024", color="#ff7f0e", density=True)  # type: ignore[misc]
    ax.set_xlabel("FIAR (mean SFH premium / median household income)")  # type: ignore[misc]
    ax.set_ylabel("Density")  # type: ignore[misc]
    ax.set_title("FIAR Distribution: 2023 vs. 2024 (Test Sample)")  # type: ignore[misc]
    ax.legend()  # type: ignore[misc]
    fig.tight_layout()  # type: ignore[misc]
    fig.savefig(output_path, dpi=150)  # type: ignore[misc]
    plt.close(fig)  # type: ignore[misc]


# =============================================================
# INTEGRATION TEST
# =============================================================

class TestEndToEndReproducibility:
    """Full pipeline: test sample → FIAR → PDI → central figure."""

    @pytest.fixture(scope="class")  # type: ignore[misc]
    def fiar_results(self, nfip_sample: pd.DataFrame,
                     acs_sample: dict[str, dict[int, pd.DataFrame]]) -> dict[str, pd.DataFrame]:
        """Compute FIAR for both years. Class-scoped: runs once per class."""
        return {
            "2023": compute_fiar(nfip_sample, acs_sample["B19013"][2023], 2023),
            "2024": compute_fiar(nfip_sample, acs_sample["B19013"][2024], 2024),
        }

    def test_fiar_has_required_columns(self, fiar_results: dict[str, pd.DataFrame]) -> None:
        for year in ["2023", "2024"]:
            for col in ["fips11", "mean_premium", "median_hh_income", "fiar", "n_policies"]:
                assert col in fiar_results[year].columns, \
                    f"Missing column '{col}' in FIAR output for {year}"

    def test_fiar_has_valid_rows(self, fiar_results: dict[str, pd.DataFrame]) -> None:
        for year in ["2023", "2024"]:
            assert fiar_results[year]["fiar"].notna().sum() > 0, \
                f"No valid FIAR values for {year}"

    def test_pdi_computable(self, fiar_results: dict[str, pd.DataFrame]) -> None:
        pdi = compute_pdi(fiar_results["2023"], fiar_results["2024"])
        assert "pdi" in pdi.columns
        assert pdi["pdi"].notna().sum() > 0

    def test_pdi_positive(self, fiar_results: dict[str, pd.DataFrame]) -> None:
        pdi = compute_pdi(fiar_results["2023"], fiar_results["2024"])
        assert (pdi["pdi"].dropna() > 0).all()

    def test_central_figure_written_to_disk(self, fiar_results: dict[str, pd.DataFrame],
                                            tmp_path: object) -> None:
        output_path = str(tmp_path) + "/fiar_distribution.png"  # type: ignore[operator]
        make_central_figure(fiar_results["2023"], fiar_results["2024"], output_path)
        assert os.path.exists(output_path), "Plot file was not created"

    def test_central_figure_is_valid_png(self, fiar_results: dict[str, pd.DataFrame],
                                         tmp_path: object) -> None:
        output_path = str(tmp_path) + "/fiar_distribution.png"  # type: ignore[operator]
        make_central_figure(fiar_results["2023"], fiar_results["2024"], output_path)
        assert os.path.getsize(output_path) > 1_000, \
            "PNG file is suspiciously small — plot may be empty"
        with open(output_path, "rb") as f:
            header = f.read(8)
        assert header == b"\x89PNG\r\n\x1a\n", "Output file does not have a valid PNG header"

    def test_no_tract_duplication(self, nfip_sample: pd.DataFrame,
                                  fiar_results: dict[str, pd.DataFrame]) -> None:
        """Aggregation must not create more tracts than exist in the input."""
        n_input  = nfip_sample["censusTract"].nunique()
        n_output = len(fiar_results["2023"])
        assert n_output <= n_input, \
            "FIAR output has more tracts than NFIP input — aggregation error"