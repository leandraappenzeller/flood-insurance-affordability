"""Tests that the DII of H2 and H3 is the building deductible change.

H2 (10_SQ2_indicators) and H3 (10) conclude on the change in the mean building
deductible. The combined (building + contents) deductible falls when a
household drops its contents cover, which reads as less retained risk
although the household is worse insured; it stays as the 10b robustness
variant combined_deductible (DII only) and an H2 row with role
"robustness". The variant building_only keeps CDI_building and copies the
primary DII row.

Notes
-----
Synthetic data, with 10b._variant_estimate monkeypatched, except
TestH3PanelIsBuilding, which reads the DII H3 panel, 07b's unit panel and
the H3 summary and is skipped when they are absent or when the summary's
DII estimand is not the building deductible change.
"""

import importlib.util
import os
import sys
import types

import numpy as np
import pandas as pd
import pytest

import helpers  # noqa: E402
import sq2_core  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
sys.path[:0] = [SRC, ROOT]


def _load(filename: str, alias: str):
    """Load a stage module from src/ under an alias."""
    spec = importlib.util.spec_from_file_location(alias, helpers.src_file(filename))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


tr = _load("10_SQ2_threshold.py", "_tr_for_sq2_ded")
rob = _load("10b_SQ2_robustness.py", "_rob_for_sq2_ded")
ind = _load("10_SQ2_indicators.py", "_ind_for_sq2_ded")


# =============================================================
# 10: the DII column
# =============================================================

class TestDeductibleOutcomes:
    """Tests for the one function that defines DII and DII_combined in 10.

    The consumers of build_base_panel (10b, 10d, 10e, sq2_hls,
    sq2_segmented) read the column it writes.
    """

    @staticmethod
    def _frame() -> pd.DataFrame:
        return pd.DataFrame({
            "mean_deductible_building":    [1_000.0, 2_000.0, 1_250.0],
            "mean_deductible_building_y1": [1_250.0, 2_000.0, 1_000.0],
            "mean_deductible_combined":    [2_000.0, 3_000.0, 1_250.0],
            "mean_deductible_combined_y1": [1_250.0, 3_600.0, 2_250.0],
        })

    def test_dii_is_the_building_deductible_change(self) -> None:
        df = self._frame()
        tr.assign_deductible_outcomes(df)
        want = ((df["mean_deductible_building_y1"] - df["mean_deductible_building"])
                / df["mean_deductible_building"])
        assert np.allclose(df["DII"].to_numpy(), want.to_numpy(), rtol=0, atol=0)
        assert list(df["DII"]) == [0.25, 0.0, -0.2]

    def test_dii_combined_is_the_combined_deductible_change(self) -> None:
        df = self._frame()
        tr.assign_deductible_outcomes(df)
        assert list(df["DII_combined"]) == [-0.375, 0.2, 0.8]

    def test_dropping_contents_cover_lowers_combined_but_not_building(self) -> None:
        """Check the case behind the building-deductible DII.

        A policy keeps its building deductible and drops contents cover, so
        the combined mean falls while the building deductible is unchanged.
        """
        df = self._frame().iloc[[0]].copy()
        df["mean_deductible_building_y1"] = df["mean_deductible_building"]
        tr.assign_deductible_outcomes(df)
        assert df["DII"].iloc[0] == 0.0
        assert df["DII_combined"].iloc[0] < 0.0

    def test_no_dii_building_column_doubles_the_headline(self) -> None:
        df = self._frame()
        tr.assign_deductible_outcomes(df)
        assert "DII_building" not in df.columns


# =============================================================
# 10b: the robustness battery
# =============================================================

def _fake_estimate(calls: list):
    """Build a stand-in for 10b._variant_estimate."""
    values = {"CER": 1.0, "CDI": 2.0, "DII": 3.0, "CDI_building": 4.0,
              "DII_combined": 5.0}

    def estimate(tr_, df, outcome_col, q_col, mrf, n_boot, seed, fixed_tau=None,
                 control_cols=None, legacy_trim=None, cer_floor=None):
        calls.append(outcome_col)
        v = values[outcome_col] + (0.5 if fixed_tau is not None else 0.0)
        return {
            "outcome": outcome_col, "estimation_ok": True, "imposed_tau": fixed_tau is not None,
            "n_tracts": 100, "n_counties": 10, "tau_hat": 0.01 * v,
            "existence_p_raw": 0.01, "delta_beta_p_one_sided": 0.2,
            "beta_above_p_one_sided": 0.3, "beta_below": -v, "beta_above": v,
            "alpha_below": 0.0, "alpha_above": 0.1, "delta_beta": 2 * v,
            "delta_beta_se": 1.0, "fitted_below_at_tau": 0.0, "fitted_above_at_tau": 0.1,
            "estimated_level_discontinuity": 0.1, "weak_identification_hard": False,
        }
    return estimate


@pytest.fixture
def battery(monkeypatch):
    """Run the 10b robustness battery with the stand-in estimator.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Fixture used to replace _variant_estimate.

    Returns
    -------
    frame : pandas.DataFrame
        Result of run_robustness.
    calls : list of str
        Outcome columns estimated, in call order.
    """
    calls: list = []
    monkeypatch.setattr(rob, "_variant_estimate", _fake_estimate(calls))
    frame = rob.run_robustness(tr, pd.DataFrame(), n_boot=9, seed=1)
    return frame, calls


class TestRobustnessBattery:

    def test_cer_no_floor_variant_runs_cer_only_on_its_own_frame(self, monkeypatch) -> None:
        seen: list = []
        fake = _fake_estimate([])

        def estimate(*args, **kwargs):
            seen.append((args[2], kwargs.get("cer_floor")))
            return fake(*args, **kwargs)
        monkeypatch.setattr(rob, "_variant_estimate", estimate)
        frame = rob.run_robustness(tr, pd.DataFrame(), n_boot=9, seed=1,
                                   df_no_floor=pd.DataFrame())
        rows = frame[frame["variant"] == rob.CER_NO_FLOOR_VARIANT]
        assert list(rows["outcome"]) == ["CER"]
        assert ("CER", tr.CER_NO_FLOOR) in seen

    def test_combined_deductible_is_dii_only(self, battery) -> None:
        frame, _ = battery
        rows = frame[frame["variant"] == "combined_deductible"]
        assert list(rows["outcome"]) == ["DII"]
        assert list(rows["estimated_column"]) == ["DII_combined"]

    def test_building_only_keeps_cdi_building(self, battery) -> None:
        frame, _ = battery
        rows = frame[frame["variant"] == "building_only"].set_index("outcome")
        assert list(rows.index) == ["CER", "CDI", "DII"]
        assert rows.loc["CDI", "estimated_column"] == "CDI_building"

    def test_building_only_dii_is_the_primary_row_copied(self, battery) -> None:
        frame, _ = battery
        prim = frame[(frame["variant"] == "primary") & (frame["outcome"] == "DII")].iloc[0]
        copy = frame[(frame["variant"] == "building_only")
                     & (frame["outcome"] == "DII")].iloc[0]
        same = [c for c in frame.columns if c not in ("variant", "variant_description")]
        assert prim[same].equals(copy[same])
        assert copy["estimated_column"] == "DII"
        assert not copy["verdict_changed_vs_primary"]
        assert "identical to the primary" in copy["variant_description"]
        assert "copied, not re-estimated" in copy["variant_description"]

    def test_the_headline_dii_column_is_estimated_once_per_variant(self, battery) -> None:
        """Check that building_only does not estimate DII again.

        No variant estimates a DII_building column, because there is none.
        """
        _, calls = battery
        assert "DII_building" not in calls
        # primary, choi, two floors, legacy trim, imposed: six DII estimates
        assert calls.count("DII") == 6
        assert calls.count("DII_combined") == 1

    def test_the_variant_order_and_row_count(self, battery) -> None:
        frame, _ = battery
        assert list(dict.fromkeys(frame["variant"])) == [
            "primary", "choi_fiar", "regime_floor_0.025", "regime_floor_0.10",
            "trim_0.15_legacy", "imposed_cer_tau", "building_only", "combined_deductible"]
        assert len(frame) == 7 * 3 + 1


# =============================================================
# 10_SQ2_indicators: H2
# =============================================================

class TestH2CombinedRow:

    @staticmethod
    def _tr_stub():
        def prepare_outcome_sample(df, outcome, q_col):
            sub = df[np.isfinite(df[outcome].to_numpy(dtype=float))].copy()
            return sub, {}
        return types.SimpleNamespace(
            H3_ALPHA=tr.H3_ALPHA, MULTIPLICITY_CORRECTION=tr.MULTIPLICITY_CORRECTION,
            prepare_outcome_sample=prepare_outcome_sample,
            _plus_one_bootstrap_p=tr._plus_one_bootstrap_p,
            outcome_ratio_to_pp=tr.outcome_ratio_to_pp)

    @staticmethod
    def _panel() -> pd.DataFrame:
        rng = np.random.default_rng(7)
        n = 400
        return pd.DataFrame({
            "CER": rng.normal(0.01, 0.05, n), "CDI": rng.normal(-0.01, 0.05, n),
            "DII": rng.normal(0.02, 0.05, n), "CTU": rng.normal(0.0, 0.05, n),
            "DII_combined": rng.normal(-0.02, 0.05, n),
            "weight": rng.integers(10, 50, n).astype(float),
            "cluster": [f"c{i % 40}" for i in range(n)],
            "q": rng.uniform(0, 0.03, n)})

    def test_the_family_is_unchanged_and_the_combined_row_is_robustness(self) -> None:
        assert sq2_core.H2_FAMILY == ["CER", "CDI", "DII"]
        assert sq2_core.H2_ROBUSTNESS == ["DII_combined"]
        h2 = ind.h2_year_change(self._tr_stub(), self._panel(), "q", 99, 3, "final")
        assert list(h2["outcome"]) == ["CER", "CDI", "DII", "CTU", "DII_combined"]
        assert list(h2["role"]) == ["confirmatory"] * 3 + ["descriptive", "robustness"]

    def test_the_cer_no_floor_row_is_a_labelled_robustness_row(self) -> None:
        # Decision 2026-11-03: the sensitivity row reads CER from its own
        # frame under its own label, so the confirmatory CER row stays unique.
        stub = self._tr_stub()
        floors: list = []

        def prepare(df, outcome, q_col, cer_floor=None):
            floors.append(cer_floor)
            return df[np.isfinite(df[outcome].to_numpy(dtype=float))].copy(), {}
        stub.prepare_outcome_sample = prepare
        stub.CER_NO_FLOOR = 1
        h2 = ind.h2_year_change(stub, self._panel(), "q", 99, 3, "final", self._panel())
        assert list(h2["outcome"]).count("CER") == 1
        row = h2[h2["outcome"] == sq2_core.H2_CER_NO_FLOOR].iloc[0]
        assert row["role"] == "robustness"
        assert floors[-1] == 1

    def test_the_robustness_row_takes_a_verdict_by_the_same_rule(self) -> None:
        h2 = ind.h2_year_change(self._tr_stub(), self._panel(), "q", 99, 3, "final")
        row = h2[h2["outcome"] == "DII_combined"].iloc[0]
        assert row["verdict"] == sq2_core.assign_h2_verdict(row["p_two_raw"], row["mean_change"],
                                                       tr.H3_ALPHA)
        assert row["verdict"] == sq2_core.H2_VERDICT_CONTRADICTED       # mean -0.02, n 400
        assert h2[h2["outcome"] == "CTU"].iloc[0]["verdict"] == sq2_core.H2_VERDICT_DESCRIPTIVE


# =============================================================
# the artefact itself, once 10 has run
# =============================================================

class TestH3PanelIsBuilding:
    """Check the written DII panel against 07b's building deductible change.

    The test is skipped while the summary's DII realised_estimand does not
    name the building deductible; re-running 10 writes artefacts that do.
    """

    def test_panel_outcome_equals_the_building_change(self) -> None:
        y0, y1 = tr.OUTCOME_YEARS
        proc = os.path.join(ROOT, "data", "processed")
        summary = os.path.join(ROOT, "output", "tables", "sq2", "primary",
                               "threshold_h3_summary.csv")
        panel_p = os.path.join(proc, "threshold_h3_panel_DII_FIAR_bivariate.parquet")
        unit_p = os.path.join(proc, f"unit_panel_{y0}_{y1}.parquet")
        if not all(os.path.exists(p) for p in (summary, panel_p, unit_p)):
            pytest.skip("the H3 artefacts or 07b's unit panel are not on disk")
        s = pd.read_csv(summary)
        est = s.loc[s["outcome"] == "DII", "realised_estimand"].iloc[0]
        if "building deductible" not in est:
            pytest.skip("the summary's DII estimand is not the building deductible; "
                        "re-run 10")
        panel = pd.read_parquet(panel_p, columns=["unit_id", "outcome_value"])
        up = pd.read_parquet(unit_p, columns=["unit_id", "mean_deductible_building_y0",
                                              "mean_deductible_building_y1"])
        m = panel.merge(up, on="unit_id", how="left", validate="1:1")
        want = ((m["mean_deductible_building_y1"] - m["mean_deductible_building_y0"])
                / m["mean_deductible_building_y0"])
        assert len(m) == len(panel)
        assert np.array_equal(m["outcome_value"].to_numpy(), want.to_numpy())
