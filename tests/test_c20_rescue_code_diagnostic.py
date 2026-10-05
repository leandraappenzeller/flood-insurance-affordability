"""test_c20_rescue_code_diagnostic.py - the C20 rescue diagnostic

COVERS    scripts/c20_rescue_code_diagnostic.py; core_geo
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  C20

scripts/c20_rescue_code_diagnostic.py measures how policies move from retired
2010 tract codes to their 2020 successors. Two things decide every number it
writes, and each is checked here on synthetic inputs in tmp_path:

  1. which codes are rescue codes (a 2010 code that is not also a 2020 code),
     read from a relationship file in the Census layout;
  2. the unit totals: a code's loss against its successors' gain, the +/-5 %
     match, full exit, and the T1 pooling of CDI/DII means by non-null counts.

RUN
---
  python -m pytest tests/test_c20_rescue_code_diagnostic.py -v
"""

from __future__ import annotations

import importlib.util
import os
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "src"))

import core_geo  # noqa: E402


def _load():
    path = os.path.join(REPO_ROOT, "scripts", "c20_rescue_code_diagnostic.py")
    spec = importlib.util.spec_from_file_location("_c20_diag_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


C20 = _load()

# 2010 A splits into 2020 B and C (A retired); D keeps its code; E is renamed F.
A, B, C, D, E, F, Z = ("01001000100", "01001000201", "01001000202",
                       "01001000300", "01001000400", "01001000401", "01001999999")


def test_rescue_classification_from_a_relationship_file(tmp_path):
    rel_rows = [  # GEOID_TRACT_20, GEOID_TRACT_10, AREALAND_TRACT_10, AREALAND_PART
        (B, A, 100, 60), (C, A, 100, 40), (D, D, 50, 50), (F, E, 70, 70)]
    path = tmp_path / "rel.txt"
    path.write_text(
        "GEOID_TRACT_20|GEOID_TRACT_10|AREALAND_TRACT_10|AREALAND_PART\n"
        + "".join(f"{a}|{b}|{c}|{d}\n" for a, b, c, d in rel_rows), encoding="utf-8")

    rel = core_geo._load_relationship(str(path))
    codes20, rescue = C20.code_sets(rel)
    assert rescue == {A, E}

    classes = C20.classify_codes([D, B, A, E, Z], codes20, rescue)
    assert classes.tolist() == [C20.CLASS_VALID, C20.CLASS_VALID, C20.CLASS_RESCUE,
                                C20.CLASS_RESCUE, C20.CLASS_UNMATCHED]

    topo = core_geo.classify_vintage_topology(str(path))
    succ = C20.successor_lists(topo)
    assert succ[A] == [B, C] and succ[E] == [F]
    look = topo.set_index("legacy_fips11")["vintage_topology"]
    assert look[A] == core_geo.TOPOLOGY_PURE_SPLIT
    assert look[E] == core_geo.TOPOLOGY_ONE_TO_ONE


def test_unit_totals_match_rule_and_pooled_means():
    succ = {A: [B, C], E: [F]}
    n0 = pd.Series({A: 10.0, C: 5.0, E: 20.0, F: 0.0})
    n1 = pd.Series({B: 6.0, C: 9.0, E: 18.0, F: 0.0})
    t = C20.rescue_unit_table({A, E}, succ, n0, n1).set_index("rescue_fips11")

    # A: loses all 10, successors gain 10 -> matched, full exit, unit unchanged.
    a = t.loc[A]
    assert (a["loss_at_code"], a["gain_at_successors"]) == (10.0, 10.0)
    assert (a["n_unit_2023"], a["n_unit_2024"]) == (15.0, 15.0)
    assert bool(a["loss_matched_pm5"]) and bool(a["full_exit"])
    assert a["cer_code"] == 1.0 and a["cer_unit"] == 0.0
    # E: loses 2, successor gains 0 -> |0 - 2| = 2 > 0.05 * 20 = 1, not matched.
    e = t.loc[E]
    assert not bool(e["loss_matched_pm5"]) and not bool(e["full_exit"])
    assert e["cer_code"] == pytest.approx(0.1)

    # Pooled means weight by NON-NULL counts: B has 4 policies but only 2 mapped
    # deductibles, so its deductible mean counts twice, not four times.
    agg0 = pd.DataFrame({"n_policies": [10.0, 5.0], "mean_coverage": [100.0, 200.0],
                         "mean_deductible": [1000.0, 2000.0],
                         "n_coverage_nonnull": [10, 5], "n_deductible_nonnull": [10, 5]},
                        index=[A, C])
    agg1 = pd.DataFrame({"n_policies": [4.0, 11.0], "mean_coverage": [150.0, 150.0],
                         "mean_deductible": [4000.0, 1000.0],
                         "n_coverage_nonnull": [4, 11], "n_deductible_nonnull": [2, 11]},
                        index=[B, C])
    p0 = C20.pool_unit(agg0, [A, B, C])
    p1 = C20.pool_unit(agg1, [A, B, C])
    assert p0["n"] == 15.0 and p1["n"] == 15.0
    assert p0["cov"] == pytest.approx((10 * 100 + 5 * 200) / 15)
    assert p1["ded"] == pytest.approx((2 * 4000 + 11 * 1000) / 13)
    out = C20.unit_outcomes(p0, p1)
    assert out["CER"] == 0.0
    assert out["CDI"] == pytest.approx((p0["cov"] - 150.0) / p0["cov"])
    assert out["DII"] == pytest.approx((p1["ded"] - p0["ded"]) / p0["ded"])
    # A unit with no policy left has CER 1 and no intensive-margin value.
    gone = C20.unit_outcomes(p0, {"n": 0.0, "cov": np.nan, "ded": np.nan})
    assert gone["CER"] == 1.0 and np.isnan(gone["CDI"]) and np.isnan(gone["DII"])


def test_components_and_successor_flags(tmp_path):
    # 2010 P and Q merge into 2020 X (P -> X <- Q); 2010 R is renamed 2020 Y;
    # S is an unchanged tract (2010 and 2020 code S) that no rescue code touches.
    P, Q, R, X, Y, S = ("02001000100", "02001000200", "02001000300",
                        "02001000400", "02001000500", "02001000600")
    path = tmp_path / "rel.txt"
    path.write_text(
        "GEOID_TRACT_20|GEOID_TRACT_10|AREALAND_TRACT_10|AREALAND_PART\n"
        f"{X}|{P}|10|10\n{X}|{Q}|20|20\n{Y}|{R}|30|30\n{S}|{S}|40|40\n",
        encoding="utf-8")
    rel = core_geo._load_relationship(str(path))
    n0 = pd.Series({P: 8.0, Q: 4.0, X: 1.0, R: 6.0, Y: 2.0, S: 5.0})
    n1 = pd.Series({P: 0.0, Q: 1.0, X: 10.0, R: 0.0, Y: 7.0, S: 5.0})

    comps = C20.connected_components(rel)
    assert comps[P] == [[P, Q], [X]]            # the chain is ONE component
    assert comps[S] == [[S], [S]]
    topo = core_geo.classify_vintage_topology(str(path)).set_index("legacy_fips11")
    k = C20.component_table(comps, n0, n1, topo["vintage_topology"],
                            panel_codes={X, Y, S}, panel_rescue=set()).set_index("component_id")
    kp = k.loc[P]
    assert (kp["n_codes_2010"], kp["n_tracts_2020"], kp["n_panel_tracts"]) == (2, 1, 1)
    assert (kp["policies_2023"], kp["policies_2024"]) == (13.0, 11.0)
    assert kp["cer"] == pytest.approx(2 / 13)
    assert kp["dominant_topology"] == core_geo.TOPOLOGY_MERGE
    assert kp["codes_2010"] == f"{P};{Q}"
    assert k.loc[S, "policies_2023"] == 5.0      # a code on both sides counts once
    assert (kp["state_fips"], kp["n_states"], kp["states"]) == ("02", 1, "02")

    # A boundary-correction row links a 2010 code in state 47 to a 2020 tract in
    # state 01: the chain stays one component, labelled with both states.
    V, W, Z = "01083020101", "47103000100", "01083020102"
    path2 = tmp_path / "rel2.txt"
    path2.write_text(
        "GEOID_TRACT_20|GEOID_TRACT_10|AREALAND_TRACT_10|AREALAND_PART\n"
        f"{Z}|{V}|10|10\n{Z}|{W}|20|1\n", encoding="utf-8")
    rel2 = core_geo._load_relationship(str(path2))
    comps2 = C20.connected_components(rel2)
    assert comps2 == {V: [[V, W], [Z]]}
    topo2 = core_geo.classify_vintage_topology(str(path2)).set_index("legacy_fips11")
    k2 = C20.component_table(comps2, pd.Series({V: 3.0, W: 2.0}), pd.Series({Z: 4.0}),
                             topo2["vintage_topology"], panel_codes={Z},
                             panel_rescue=set()).set_index("component_id")
    assert (k2.loc[V, "state_fips"], k2.loc[V, "n_states"], k2.loc[V, "states"]) == (
        "01", 2, "01;47")
    assert (k2.loc[V, "policies_2023"], k2.loc[V, "policies_2024"]) == (5.0, 4.0)

    # Y's only predecessor R is a non-panel rescue code -> flag (ii).
    _, rescue = C20.code_sets(rel)
    succ = C20.successor_lists(topo.reset_index())
    flags = C20.successor_flags({X, Y, S}, [], sorted(rescue), succ,
                                n0.sub(n1, fill_value=0.0)).set_index("fips11")
    assert flags.loc[Y, "flag"] == C20.FLAG_NONPANEL
    assert flags.loc[Y, "pred_loss_nonpanel"] == 6.0
    assert flags.loc[X, "n_pred_nonpanel_rescue"] == 2
    assert flags.loc[S, "flag"] == C20.FLAG_NEITHER
