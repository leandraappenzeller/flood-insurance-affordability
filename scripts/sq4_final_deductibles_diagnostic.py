"""
scripts/sq4_final_deductibles_diagnostic.py
===========================================
SQ4 — CONTENTS + COMBINED DEDUCTIBLE FINAL MODEL DIAGNOSTIC.

DIAGNOSTIC ONLY. This script fits nothing that anyone may cite, writes nothing
outside its own two diagnostic directories, modifies neither 12_SQ4_equity.py
nor 12b_SQ4_robustness.py, creates no hypothesis, and promotes nothing. Final
retention and model selection are the author's.

THE TWO OUTCOMES
----------------
    A. contents deductible per contents-covered policy with a valid
       contents-deductible code          ded_c_sum_y1 / n_ded_c_y1
    B. combined building+contents deductible per policy with a valid
       building-deductible code          ded_k_sum_y1 / n_ded_b_y1

WHAT ACTUALLY DECIDES THESE TWO CASES
-------------------------------------
Neither turns on a coefficient. Outcome A turns on WHO IS IN ITS POPULATION:
the average is undefined wherever no contents-covered policy exists, and that
absence is itself socioeconomically patterned. Outcome B turns on whether it
carries information the already-approved building deductible does not.

So the script spends most of its effort on population accounting, on the
missing-code convention buried in the SQ2 aggregation, and on redundancy —
and comparatively little on model fitting, which is the easy part.

THE MISSING-CODE CONVENTION, STATED UP FRONT
--------------------------------------------
The executable SQ2 aggregation is

    ded_k_sum = SUM(ded_b + CASE WHEN has_contents THEN COALESCE(ded_c, 0)
                                 ELSE 0 END)

Two different situations end up as "+ 0" there, and they are not the same thing:

  * NO CONTENTS COVERAGE  -> a contents deductible does not exist. Zero is the
    correct contents component; there is no contract to have a deductible on.
  * CONTENTS COVERAGE BUT NO VALID CONTENTS CODE -> the contents deductible is
    UNKNOWN. Zero is a convention, not a measurement.

This script implements the STRICT-CODE alternative that drops the second group
from numerator AND denominator, and quantifies the difference, instead of
accepting the legacy convention because it is the legacy convention.

RUN
---
  <conda python_course python> scripts/sq4_final_deductibles_diagnostic.py
"""

from __future__ import annotations

import io
import os
import re
import sys

import duckdb
import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "src"))
import core_io                                                    # noqa: E402
import sq2_core                                                   # noqa: E402

eq = core_io.load_sibling("11_SQ3_equity.py", "_fd_eq")
si = core_io.load_sibling("10_SQ2_indicators.py", "_fd_si")

TAB = os.path.join(BASE, "output", "tables", "sq4", "diagnostics",
                   "final_deductibles")
FIG = os.path.join(BASE, "output", "figures", "diagnostics",
                   "sq4_final_deductibles")
PANEL = os.path.join(BASE, "data", "processed", "dyn_panel_tract.parquet")
NFIP = os.path.join(BASE, "data", "processed", si.NFIP_ANALYSIS_FILENAME)
XWALK = os.path.join(BASE, "data", "raw", si.CROSSWALK_FILENAME)

TAG = "DIAGNOSTIC — NOT A THESIS FIGURE"
N_DECILES = 10
_W = 88
_WRITTEN: list[str] = []

# The contents-deductible outcome and the two combined variants.
C_OUT = "contents_ded_per_coded"
K_A = "combined_ded_canonical"          # SQ2 convention
K_B = "combined_ded_strict_code"        # strict valid-code convention
B_OUT = "bd_per_policy"                 # the APPROVED building outcome

# Standard NFIP deductible amounts (10_SQ2_indicators.DEDUCTIBLE_MAP), for the
# heaping tables. A TRACT AVERAGE need not land on this grid — averaging several
# policies puts it between amounts — which is exactly why both the on-grid share
# and the top observed averages are reported.
STANDARD = (500.0, 750.0, 1000.0, 1250.0, 1500.0, 2000.0, 2500.0, 3000.0,
            4000.0, 5000.0, 10000.0)


def _save(df: pd.DataFrame, name: str) -> None:
    os.makedirs(TAB, exist_ok=True)
    p = os.path.join(TAB, name)
    df.to_csv(p, index=False)
    _WRITTEN.append(p)
    print(f"    wrote {name}  ({len(df)} rows)")


def _savefig(fig, name: str) -> None:
    os.makedirs(FIG, exist_ok=True)
    fig.text(0.5, 0.005, TAG, ha="center", fontsize=8, color="#B00020")
    p = os.path.join(FIG, name)
    fig.savefig(p, dpi=140, bbox_inches="tight")
    plt.close(fig)
    _WRITTEN.append(p)
    print(f"    wrote {name}")


def _h(title: str) -> None:
    print("\n" + "=" * _W)
    print(title)
    print("=" * _W)


def _bins(x: pd.Series, k: int = N_DECILES) -> np.ndarray:
    return (pd.qcut(x, k, labels=False, duplicates="drop") + 1).to_numpy()


def _desc(a: np.ndarray, label: str, scale: str) -> dict:
    return {
        "outcome": label, "scale": scale, "n": int(a.size),
        "mean": float(a.mean()), "median": float(np.median(a)),
        "sd": float(a.std(ddof=1)),
        "min": float(a.min()), "max": float(a.max()),
        "p1": float(np.percentile(a, 1)), "p5": float(np.percentile(a, 5)),
        "p25": float(np.percentile(a, 25)), "p75": float(np.percentile(a, 75)),
        "p95": float(np.percentile(a, 95)), "p99": float(np.percentile(a, 99)),
        "skewness": float(stats.skew(a)),
        "kurtosis_excess": float(stats.kurtosis(a)),
        "n_unique": int(pd.Series(a).nunique()),
        "n_at_or_below_zero": int((a <= 0).sum()),
    }


# ===========================================================================
# 0. DEFINITIONS, RECONSTRUCTED FROM EXECUTABLE SOURCE  (brief §2)
# ===========================================================================

def definition_audit() -> pd.DataFrame:
    """Read the aggregation SQL out of 10_SQ2_indicators.aggregate_year.

    Not out of its docstring and not out of anyone's summary — out of the
    function body that DuckDB actually executes. An estimand that rests on a
    comment is an estimand nobody has checked.
    """
    src = io.open(os.path.join(BASE, "src", "10_SQ2_indicators.py"),
                  encoding="utf-8").read()
    body = src[src.index("def aggregate_year("):src.index("def _load_crosswalk(")]
    q = body[body.index("query = f\"\"\""):body.index("FROM nfip")]

    has_c = "totalContentsInsuranceCoverage > 0"
    ded_case = ("CASE CAST(<code col> AS VARCHAR) WHEN ... THEN <usd> "
                "ELSE NULL END  -- any unmapped code or NULL -> NULL")

    def _expr(alias: str) -> str:
        """The SQL for one alias, with the f-string placeholders expanded.

        The query is an f-string, so its SOURCE carries `{has_c}` / `{ded_b}` /
        `{ded_c}` rather than what DuckDB sees. Each is expanded from the same
        module-level helper that builds it at run time, so the row shows the
        executed predicate and not a template."""
        m = re.search(rf"^\s*(.+?)\s+AS {alias},?\s*$", q, re.M)
        if not m:
            return "NOT FOUND"
        e = re.sub(r"\s+", " ", m.group(1)).strip()
        return (e.replace("{has_c}", has_c)
                 .replace("{ded_b}", "<building deductible CASE -> USD or NULL>")
                 .replace("{ded_c}", "<contents deductible CASE -> USD or NULL>"))
    rows = [
        {"quantity": "n_policies", "sql": _expr("n_policies"),
         "meaning": "every in-force policy in the tract"},
        {"quantity": "n_contents", "sql": _expr("n_contents"),
         "meaning": f"policies with {has_c} — i.e. a contents contract exists"},
        {"quantity": "n_ded_b", "sql": _expr("n_ded_b"),
         "meaning": "policies whose BUILDING deductible code maps to dollars"},
        {"quantity": "n_ded_c", "sql": _expr("n_ded_c"),
         "meaning": ("CONTENTS-COVERED policies whose CONTENTS deductible code "
                     "maps to dollars")},
        {"quantity": "ded_b_sum", "sql": _expr("ded_b_sum"),
         "meaning": ("NULL-skipping SUM: contributed only by policies with a "
                     "valid building code")},
        {"quantity": "ded_c_sum", "sql": _expr("ded_c_sum"),
         "meaning": ("NULL-skipping SUM over CONTENTS-COVERED policies: "
                     "contributed only by those with a valid contents code")},
        {"quantity": "ded_k_sum", "sql": _expr("ded_k_sum"),
         "meaning": ("building + contents-if-held. The whole term is NULL when "
                     "the BUILDING code is NULL, so the SUM skips those "
                     "policies entirely; a contents-covered policy with an "
                     "INVALID contents code contributes building + 0")},
    ]
    out = pd.DataFrame(rows)
    out["deductible_case_expression"] = ded_case
    out["source"] = "10_SQ2_indicators.aggregate_year (executable SQL)"
    out["read_from_docstring"] = False
    # The two canonical denominators this diagnostic uses, asserted against the
    # SQL rather than assumed from sq2_core's prose.
    assert "IS NOT NULL" in out.loc[out["quantity"] == "n_ded_b", "sql"].iloc[0]
    assert has_c in out.loc[out["quantity"] == "n_ded_c", "sql"].iloc[0]
    assert "COALESCE" in out.loc[out["quantity"] == "ded_k_sum", "sql"].iloc[0]
    return out


# ===========================================================================
# 1. FRAMES
# ===========================================================================

def strict_code_aggregate() -> pd.DataFrame:
    """The one quantity the SQ2 panel does NOT carry: the policies whose
    contents deductible the canonical convention COALESCEs to zero.

    Re-aggregated from the raw analysis parquet with the SAME in-force
    predicate, the SAME deductible CASE mapping and the SAME crosswalk
    harmonisation as the panel, then TIED OUT against the panel's own counts —
    so any drift in this reconstruction fails loudly instead of quietly
    producing a plausible strict-code variant of something else.
    """
    con = duckdb.connect()
    si._ensure_nfip_view(con, NFIP)
    ded_b = si._deductible_case_sql("buildingDeductibleCode")
    ded_c = si._deductible_case_sql("contentsDeductibleCode")
    has_c = "totalContentsInsuranceCoverage > 0"
    q = f"""
    SELECT censusTract AS fips11_raw,
           COUNT(*) AS n_policies,
           SUM(CASE WHEN {has_c} THEN 1 ELSE 0 END) AS n_contents,
           SUM(CASE WHEN ({ded_b}) IS NOT NULL THEN 1 ELSE 0 END) AS n_ded_b,
           SUM(CASE WHEN ({ded_b}) IS NOT NULL AND {has_c}
                     AND ({ded_c}) IS NULL THEN 1 ELSE 0 END) AS n_strict_excl,
           SUM(CASE WHEN ({ded_b}) IS NOT NULL AND {has_c}
                     AND ({ded_c}) IS NULL THEN ({ded_b}) ELSE 0 END)
               AS ded_b_strict_excl_sum,
           SUM(CASE WHEN {has_c} AND ({ded_c}) IS NULL THEN 1 ELSE 0 END)
               AS n_contents_no_code,
           {si.Y1} AS year
    FROM nfip WHERE {sq2_core.in_force_sql(si.Y1)}
    GROUP BY censusTract ORDER BY censusTract
    """
    df = con.execute(q).df()
    con.close()
    df["fips11"] = df["fips11_raw"].astype(str).str.split(".").str[0].str.zfill(11)
    df["state_fips"] = df["fips11"].str[:2]
    cols = ["n_policies", "n_contents", "n_ded_b", "n_strict_excl",
            "ded_b_strict_excl_sum", "n_contents_no_code"]
    harm, _c = si.crosswalk_harmonize(df, XWALK, si.XWALK_WEIGHT,
                                      si.VINTAGE_MODE, sum_cols=cols)
    g = si._collapse_to_2020_key(harm, sum_cols=cols)
    return g[["fips11_2020"] + cols].rename(columns={"fips11_2020": "fips"})


def build_frames() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(full NFIP-positive frame with every deductible column, tie-out report).

    Starts from D1 Part 2 so both candidate outcomes describe the same tracts as
    H6b, coverage per policy, the contents coverage share and the approved
    building deductible.
    """
    du, _info = eq.prepare_analysis_universe()
    _p1, p2, _val = eq.build_d1_samples(du)
    # p2 ALREADY carries n_policies_y1 / n_contents_y1 / n_ded_b_y1 and the
    # three deductible sums. Every column joined here is therefore either new
    # (n_ded_c_y1) or an explicitly PREFIXED cross-check copy — a plain merge
    # would silently produce _x/_y pairs and the tie-out below would compare a
    # column against itself.
    cols = (pd.read_parquet(
        PANEL, columns=["fips11_2020", "n_policies_y1", "n_contents_y1",
                        "n_ded_b_y1", "n_ded_c_y1"])
        .rename(columns={"fips11_2020": "fips",
                         "n_policies_y1": "chk_n_policies",
                         "n_contents_y1": "chk_n_contents",
                         "n_ded_b_y1": "chk_n_ded_b"}))
    d = p2.merge(cols, on="fips", how="left", validate="1:1")
    strict = strict_code_aggregate().rename(columns={
        "n_policies": "rag_n_policies", "n_contents": "rag_n_contents",
        "n_ded_b": "rag_n_ded_b"})
    d = d.merge(strict, on="fips", how="left", validate="1:1")
    overlap = [c for c in d.columns if c.endswith(("_x", "_y"))]
    if overlap:
        raise AssertionError(f"silent merge collision on {overlap}")

    tie = []
    for a, b, label in (
            ("n_policies_y1", "chk_n_policies", "policy count, 12 vs panel"),
            ("n_contents_y1", "chk_n_contents", "contents count, D1 join vs panel"),
            ("n_ded_b_y1", "chk_n_ded_b", "building-code count, D1 join vs panel"),
            ("n_policies_y1", "rag_n_policies", "policy count, 12 vs re-aggregation"),
            ("n_contents_y1", "rag_n_contents", "contents count, 12 vs re-aggregation"),
            ("n_ded_b_y1", "rag_n_ded_b", "building-code count, 12 vs re-aggregation")):
        gap = float((d[a].astype(float) - d[b].astype(float)).abs().max())
        tie.append({"check": label, "max_abs_diff": gap, "passed": gap < 1e-9})
        if gap >= 1e-9:
            raise AssertionError(f"tie-out failed: {label}, max diff {gap:.3e}")
    d = d.drop(columns=["chk_n_policies", "chk_n_contents", "chk_n_ded_b",
                        "rag_n_policies", "rag_n_contents", "rag_n_ded_b"])

    pol = d["n_policies_y1"].astype(float)
    ncn = d["n_contents_y1"].astype(float)
    ndc = d["n_ded_c_y1"].astype(float)
    ndb = d["n_ded_b_y1"].astype(float)

    # ---- outcome A: contents deductible per CODED CONTENTS policy ----------
    d["has_contents_policy"] = ncn > 0
    d["has_coded_contents"] = ndc > 0
    d[C_OUT] = np.where(ndc > 0,
                        d["ded_c_sum_y1"].astype(float) / ndc.replace(0, np.nan),
                        np.nan)
    # the NAIVE contents denominator, PROVENANCE ONLY
    d["contents_ded_naive"] = np.where(
        ncn > 0, d["ded_c_sum_y1"].astype(float) / ncn.replace(0, np.nan), np.nan)

    # ---- outcome B, variant A: the SQ2 canonical convention ---------------
    d["has_coded_building"] = ndb > 0
    d[K_A] = np.where(ndb > 0,
                      d["ded_k_sum_y1"].astype(float) / ndb.replace(0, np.nan),
                      np.nan)
    # ---- outcome B, variant B: STRICT CODE --------------------------------
    # Drop, from BOTH numerator and denominator, the policies that hold contents
    # coverage but whose contents deductible is unknown. Their contents
    # component is not zero; it is unobserved, and the canonical convention
    # records the unobserved value as zero.
    ndb_s = ndb - d["n_strict_excl"].astype(float)
    num_s = (d["ded_k_sum_y1"].astype(float)
             - d["ded_b_strict_excl_sum"].astype(float))
    d["n_ded_k_strict"] = ndb_s
    d[K_B] = np.where(ndb_s > 1e-9, num_s / ndb_s.replace(0, np.nan), np.nan)
    d["has_strict_combined"] = ndb_s > 1e-9
    # ---- the provenance-only naive combined -------------------------------
    d["combined_ded_naive"] = d["ded_k_sum_y1"].astype(float) / pol

    # ---- the APPROVED building deductible, for the redundancy section -----
    d[B_OUT] = np.where(ndb > 0,
                        d["ded_b_sum_y1"].astype(float) / ndb.replace(0, np.nan),
                        np.nan)

    for col in (C_OUT, K_A, K_B, B_OUT):
        v = d[col].dropna()
        if float(v.min()) <= 0:
            raise AssertionError(f"{col}: a defined tract average is not "
                                 f"positive; log() would be unsafe.")
    return d, pd.DataFrame(tie)


# ===========================================================================
# 2. CONTENTS — POPULATION FLOW AND SELECTION  (§4, §5, §23)
# ===========================================================================

def contents_population(d: pd.DataFrame, du_n: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(population flow, stage-by-stage profile).

    THREE MECHANISMS, KEPT APART. Calling all of this "missing data" would hide
    the only one that matters:
      A  no observed NFIP policy at all           -> already outside D1 Part 2
      B  NFIP policies but NO contents-covered policy
      C  a contents-covered policy exists but its deductible code is invalid
    B is a real feature of the tract's insurance market. C is a coding gap.
    """
    ncn = d["n_contents_y1"].astype(float)
    ndc = d["n_ded_c_y1"].astype(float)
    stages = [
        ("A_all_eligible_tracts", None, du_n),
        ("B_nfip_positive", d, len(d)),
        ("C_has_contents_covered_policy", d[d["has_contents_policy"]], None),
        ("D_has_valid_contents_code", d[d["has_coded_contents"]], None),
    ]
    rows = []
    for name, frame, forced in stages:
        if frame is None:
            rows.append({"stage": name, "n_tracts": forced,
                         "note": "the SQ4 eligible universe"})
            continue
        n = forced if forced is not None else len(frame)
        rows.append({
            "stage": name, "n_tracts": int(n),
            "n_counties": int(frame["county"].nunique()),
            "n_states": int(frame["state_fips"].nunique()),
            "policies": float(frame["n_policies_y1"].sum()),
            "contents_covered_policies": float(frame["n_contents_y1"].sum()),
            "valid_contents_code_policies": float(frame["n_ded_c_y1"].sum()),
            "mean_poverty": float(frame["poverty_pct"].mean()),
            "median_hh_income": float(frame["median_hh_income"].median()),
            "mean_flood_eal": float(frame["flood_eal"].mean()),
            "median_owner_occupied": float(frame["owner_occupied"].median()),
            "median_n_policies": float(frame["n_policies_y1"].median()),
            "mean_contents_coverage_share": float(
                (frame["n_contents_y1"] / frame["n_policies_y1"]).mean()),
            "note": "",
        })
    flow = pd.DataFrame(rows)
    flow["mechanism_B_no_contents_policy"] = int((ncn <= 0).sum())
    flow["mechanism_C_contents_but_no_valid_code"] = int(
        ((ncn > 0) & (ndc <= 0)).sum())
    flow["mechanism_C_policies_affected"] = float((ncn - ndc).sum())
    flow["mechanisms_conflated"] = False
    flow["final_estimation_sample"] = int(d["has_coded_contents"].sum())

    groups = [("no_contents_covered_policy", d[~d["has_contents_policy"]]),
              ("has_contents_covered_policy", d[d["has_contents_policy"]]),
              ("in_contents_estimation_sample", d[d["has_coded_contents"]])]
    prof = pd.DataFrame([{
        "group": g, "n": int(len(s)),
        "poverty_mean": float(s["poverty_pct"].mean()),
        "poverty_median": float(s["poverty_pct"].median()),
        "median_hh_income": float(s["median_hh_income"].median()),
        "flood_eal_mean": float(s["flood_eal"].mean()),
        "owner_occupied_median": float(s["owner_occupied"].median()),
        "n_policies_median": float(s["n_policies_y1"].median()),
        "n_policies_mean": float(s["n_policies_y1"].mean()),
        "contents_coverage_share_mean": float(
            (s["n_contents_y1"] / s["n_policies_y1"]).mean()),
        "n_states": int(s["state_fips"].nunique()),
        "top3_states": ", ".join(s["state_fips"].value_counts().head(3)
                                 .index.astype(str)),
        "share_of_all_policies": float(
            s["n_policies_y1"].sum() / d["n_policies_y1"].sum()),
    } for g, s in groups])
    return flow, prof


def contents_selection_by_poverty(d: pd.DataFrame) -> pd.DataFrame:
    """§4 — availability of the contents outcome across poverty deciles, split
    by WHICH mechanism removes the tract."""
    k = d.assign(poverty_decile=_bins(d["poverty_pct"]))
    rows = []
    for dec, s in k.groupby("poverty_decile", sort=True):
        ncn = s["n_contents_y1"].astype(float)
        ndc = s["n_ded_c_y1"].astype(float)
        rows.append({
            "poverty_decile": int(dec), "n_tracts": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "median_hh_income": float(s["median_hh_income"].median()),
            "share_outcome_available": float((ndc > 0).mean()),
            "share_mechanism_B_no_contents_policy": float((ncn <= 0).mean()),
            "share_mechanism_C_no_valid_code": float(
                ((ncn > 0) & (ndc <= 0)).mean()),
            "mean_contents_coverage_share": float((ncn / s["n_policies_y1"]).mean()),
            "mean_valid_code_share_among_contents": float(
                (ndc[ncn > 0] / ncn[ncn > 0]).mean()),
            "median_n_contents": float(ncn.median()),
            "median_n_policies": float(s["n_policies_y1"].median()),
        })
    out = pd.DataFrame(rows)
    av = out["share_outcome_available"]
    out["availability_span_across_deciles"] = float(av.max() - av.min())
    out["dominant_mechanism"] = np.where(
        out["share_mechanism_B_no_contents_policy"]
        > out["share_mechanism_C_no_valid_code"],
        "B: no contents-covered policy exists",
        "C: contents policy exists but the code is invalid")
    out["mechanisms_conflated"] = False
    return out


# ===========================================================================
# 3. DISTRIBUTIONS AND HEAPING  (§6, §7, §15, §25)
# ===========================================================================

def distribution(d: pd.DataFrame, col: str, label: str) -> pd.DataFrame:
    a = d[col].dropna().to_numpy(float)
    rows = [_desc(a, label, "raw dollars")]
    # log() and not log1p(): the minimum is a real contract amount above zero,
    # asserted in build_frames(), so no offset is needed and log1p would change
    # the quantity for nothing.
    rows.append(_desc(np.log(a), label, "log dollars"))
    out = pd.DataFrame(rows)
    out["log_safe_minimum_above_zero"] = bool(a.min() > 0)
    out["log1p_used"] = False
    return out


def common_values(d: pd.DataFrame, col: str, label: str) -> pd.DataFrame:
    a = d[col].dropna()
    rows = [{"outcome": label, "kind": "standard NFIP amount", "value": v,
             "n": int(np.isclose(a, v).sum()),
             "share": float(np.isclose(a, v).mean())} for v in STANDARD]
    top = a.round(6).value_counts().head(20)
    rows += [{"outcome": label, "kind": "top-20 observed tract average",
              "value": float(v), "n": int(c), "share": float(c) / len(a)}
             for v, c in top.items()]
    out = pd.DataFrame(rows)
    on_grid = float(np.isin(np.round(a.to_numpy(float), 6),
                            np.array(STANDARD)).mean())
    out["share_exactly_on_the_standard_grid"] = on_grid
    out["off_grid_note"] = (
        "a TRACT AVERAGE need not sit on the contract grid: averaging several "
        "policies written at different standard amounts lands between them, so "
        "an off-grid average is heaping one level down, not a data error")
    return out


def tiers(d: pd.DataFrame, col: str, edges: tuple, labels: tuple,
          label: str) -> pd.DataFrame:
    """DESCRIPTIVE bins. No ordinal, multinomial or categorical model."""
    k = d.dropna(subset=[col]).assign(poverty_decile=lambda f: _bins(f["poverty_pct"]))
    k["tier"] = pd.cut(k[col], bins=list(edges), labels=list(labels),
                       right=False, include_lowest=True)
    rows = []
    for dec, s in k.groupby("poverty_decile", sort=True):
        row = {"outcome": label, "poverty_decile": int(dec), "n": int(len(s)),
               "mean_poverty": float(s["poverty_pct"].mean()),
               "mean_deductible": float(s[col].mean()),
               "median_deductible": float(s[col].median())}
        vc = s["tier"].value_counts(normalize=True)
        for t in labels:
            row[f"share_{t}"] = float(vc.get(t, 0.0))
        rows.append(row)
    out = pd.DataFrame(rows)
    out["tier_edges"] = ", ".join(f"{e:,.0f}" if np.isfinite(e) else "inf"
                                  for e in edges)
    out["is_ordinal_model"] = False
    out["descriptive_only"] = True
    return out


# ===========================================================================
# 4. POVERTY RELATIONSHIP  (§8, §16)
# ===========================================================================

def poverty_profile(d: pd.DataFrame, col: str, label: str) -> pd.DataFrame:
    k = d.dropna(subset=[col]).assign(
        poverty_decile=lambda f: _bins(f["poverty_pct"]))
    rows = []
    for dec, s in k.groupby("poverty_decile", sort=True):
        rows.append({
            "outcome": label, "poverty_decile": int(dec), "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "mean_deductible": float(s[col].mean()),
            "median_deductible": float(s[col].median()),
            "p25": float(s[col].quantile(0.25)),
            "p75": float(s[col].quantile(0.75)),
            "median_n_contents": float(s["n_contents_y1"].median()),
            "median_n_ded_c": float(s["n_ded_c_y1"].median()),
            "median_n_ded_b": float(s["n_ded_b_y1"].median()),
            "median_n_policies": float(s["n_policies_y1"].median()),
            "mean_contents_coverage_share": float(
                (s["n_contents_y1"] / s["n_policies_y1"]).mean()),
        })
    out = pd.DataFrame(rows)
    m = out["mean_deductible"].to_numpy(float)
    md = out["median_deductible"].to_numpy(float)
    out["mean_monotone_increasing"] = bool(np.all(np.diff(m) > 0))
    out["mean_range"] = float(m.max() - m.min())
    out["mean_range_relative"] = float((m.max() - m.min()) / m.mean())
    out["median_range"] = float(md.max() - md.min())
    out["decile_of_maximum_mean"] = int(out["poverty_decile"].iloc[int(np.argmax(m))])
    return out


def within_state(d: pd.DataFrame, col: str, label: str,
                 national_range: float | None = None
                 ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """DESCRIPTIVE within-State view: State means removed from BOTH variables.

    No slope read off this is reported as a model result — Frisch-Waugh would
    license that only if the other covariates were partialled out too.
    """
    r = d.dropna(subset=[col]).copy()
    for c in ("poverty_pct", col):
        r[f"res_{c}"] = (r[c] - r.groupby("state_fips")[c].transform("mean")
                         + r[c].mean())
    r["res_decile"] = _bins(r["res_poverty_pct"])
    out = (r.groupby("res_decile", sort=True)
           .agg(n=("res_poverty_pct", "size"),
                mean_res_poverty=("res_poverty_pct", "mean"),
                mean_res_deductible=(f"res_{col}", "mean"),
                median_res_deductible=(f"res_{col}", "median"),
                mean_raw_poverty=("poverty_pct", "mean"),
                mean_raw_deductible=(col, "mean"),
                median_raw_deductible=(col, "median"))
           .reset_index())
    out.insert(0, "outcome", label)
    m = out["mean_res_deductible"].to_numpy(float)
    md = out["median_res_deductible"].to_numpy(float)
    out["within_state_mean_range"] = float(m.max() - m.min())
    out["within_state_median_range"] = float(md.max() - md.min())
    out["within_state_mean_monotone"] = bool(np.all(np.diff(m) > 0))
    # The comparison denominator is the NATIONAL RAW-DECILE mean range from
    # poverty_profile(), passed in. It is NOT the range of raw means grouped by
    # residual decile (also carried, as raw_mean_over_residual_deciles_range):
    # that is a different grouping and comparing against it answers no question
    # anyone asked.
    raw = out["mean_raw_deductible"].to_numpy(float)
    out["raw_mean_over_residual_deciles_range"] = float(raw.max() - raw.min())
    nat = float(national_range) if national_range else float(np.nan)
    out["national_raw_decile_mean_range"] = nat
    # How much of the NATIONAL decile spread survives removing State means. Near
    # zero says the national gradient is between-State composition; near or above
    # one says it is a genuine within-State gradient.
    out["within_state_share_of_national_range"] = float(
        (m.max() - m.min()) / nat) if nat and np.isfinite(nat) else np.nan
    out["descriptive_only"] = True
    return out, r


# ===========================================================================
# 5. MODELS  (§9, §18, §21)
# ===========================================================================

_BANNED = tuple(eq.D1_EXCLUDED_FROM_PRIMARY) + (
    "median_hh_income", "FIAR_median", "median_premium", "cov_sum_y1",
    "cov_per_policy", "n_ded_b_y1", "n_ded_c_y1", "n_contents_y1",
    "share_contents_y1", "contents_takeup", B_OUT)


def _guard(names: list[str], extra_ok: tuple = ()) -> None:
    base = [n for n in names if not n.startswith("state_")
            and n != "poverty_sq" and not n.startswith("pov_d_")]
    if base[:1] != ["const"]:
        raise AssertionError(f"unexpected design head: {base[:3]}")
    stray = [c for c in _BANNED if c in names and c not in extra_ok]
    if stray:
        raise AssertionError(f"forbidden control(s): {stray}")


def fit(d: pd.DataFrame, col: str, log: bool, label: str, spec: str,
        cols: list[str] | None = None) -> dict:
    """One county-clustered OLS on D1's B1 controls. Raw or log dollars."""
    k = d.dropna(subset=[col]).reset_index(drop=True)
    y_raw = k[col].to_numpy(float)
    y = np.log(y_raw) if log else y_raw
    county = k["county"].to_numpy()
    use = list(cols or eq.D1_PRIMARY)
    X, names = eq._d1_design(k, use)
    _guard(names)
    tidy = eq.ols(y, X, names, cluster=county)
    i = names.index("poverty_pct")
    r = tidy.iloc[i]
    dof = int(tidy.attrs["df_t"])
    tcrit = float(stats.t.ppf(0.975, dof))
    b, se = float(r["coef"]), float(r["se"])
    lo, hi = b - tcrit * se, b + tcrit * se
    n, kk = X.shape
    beta = np.asarray(tidy.attrs["beta"], float)
    fitted = X @ beta
    resid = y - fitted
    r2 = float(tidy.attrs["r2"])
    mean_raw = float(y_raw.mean())

    # Breusch-Pagan and RESET, reported and NOT used as selection rules.
    bp = float(stats.chi2.sf(
        n * float(eq.ols(resid ** 2, X, names)
                  .attrs["r2"]), kk - 1))
    Xr = np.column_stack([X, fitted ** 2, fitted ** 3])
    rss0 = float(resid @ resid)
    br = np.linalg.lstsq(Xr, y, rcond=None)[0]
    e1 = y - Xr @ br
    rss1 = float(e1 @ e1)
    reset_f = ((rss0 - rss1) / 2) / (rss1 / (n - kk - 2))
    reset_p = float(stats.f.sf(reset_f, 2, n - kk - 2))

    # Influence: leverage-based Cook's D, and a drop-the-top-25 refit. NOTHING
    # is removed from any candidate — the refit is a sensitivity.
    XtXi = np.linalg.pinv(X.T @ X)
    lev = np.einsum("ij,jk,ik->i", X, XtXi, X)
    s2 = rss0 / (n - kk)
    cook = (resid ** 2 / (kk * s2)) * lev / np.clip((1 - lev) ** 2, 1e-12, None)
    drop = np.argsort(cook)[-25:]
    keep = np.ones(n, bool)
    keep[drop] = False
    b2 = float(eq.ols(y[keep], X[keep], names,
                      cluster=county[keep]).iloc[i]["coef"])

    row = {
        "outcome": label, "spec": spec,
        "scale": "log dollars" if log else "raw dollars",
        "transform": "log()" if log else "none (raw dollars)",
        "log1p_used": False, "poverty_form": "linear",
        "weighting": "equal tract", "min_policy_floor": "none",
        "observations_removed": 0,
        "controls": " + ".join(use[1:]) + " + State FE",
        "inference": "county-clustered",
        "n": n, "n_counties": int(pd.unique(county).size),
        "n_states": int(k["state_fips"].nunique()), "k": kk,
        "poverty_coef": b, "se_cluster": se, "t_cluster": float(r["t"]),
        "p_cluster": float(r["p"]), "dof_cluster": dof,
        "ci_lo_per_pp": lo, "ci_hi_per_pp": hi,
        "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - kk),
        "mean_outcome_dollars": mean_raw,
        "resid_skew": float(stats.skew(resid)),
        "bp_p": bp, "reset_p": reset_p,
        "max_cooks_d": float(cook.max()),
        "n_cooks_d_above_1": int((cook > 1).sum()),
        "pct_change_drop_top25": 100.0 * (b2 - b) / abs(b) if b else np.nan,
        "removal_policy": "NO observation is removed from any candidate",
        "normality_note": "residual normality is NOT a selection criterion here",
    }
    if log:
        row.update({
            "pct_per_1pp": 100.0 * (np.exp(b) - 1.0),
            "pct_per_10pp": 100.0 * (np.exp(10.0 * b) - 1.0),
            "pct_per_10pp_ci_lo": 100.0 * (np.exp(10.0 * lo) - 1.0),
            "pct_per_10pp_ci_hi": 100.0 * (np.exp(10.0 * hi) - 1.0),
            "interpretation_formula": "100*(exp(10*beta) - 1), exact",
            "approx_dollars_per_10pp_at_mean": mean_raw * (np.exp(10.0 * b) - 1.0),
            "dollars_per_1pp": np.nan, "dollars_per_10pp": np.nan,
            "ci_lo_per_10pp": np.nan, "ci_hi_per_10pp": np.nan,
            "fitted_min_dollars": float(np.exp(fitted.min())),
            "fitted_max_dollars": float(np.exp(fitted.max())),
            "n_fitted_below_zero_dollars": 0,
        })
    else:
        row.update({
            "dollars_per_1pp": b, "dollars_per_10pp": 10.0 * b,
            "ci_lo_per_10pp": 10.0 * lo, "ci_hi_per_10pp": 10.0 * hi,
            "interpretation_formula": "10*beta, dollars per +10 pp poverty",
            "pct_per_1pp": np.nan, "pct_per_10pp": np.nan,
            "pct_per_10pp_ci_lo": np.nan, "pct_per_10pp_ci_hi": np.nan,
            "fitted_min_dollars": float(fitted.min()),
            "fitted_max_dollars": float(fitted.max()),
            "n_fitted_below_zero_dollars": int((fitted < 0).sum()),
        })
    row["fitted"] = fitted
    row["resid"] = resid
    return row


def _strip(row: dict) -> dict:
    return {k: v for k, v in row.items() if k not in ("fitted", "resid")}


def functional_form(d: pd.DataFrame, col: str, label: str) -> pd.DataFrame:
    """DESCRIPTIVE comparison of linear / quadratic / decile-factor poverty.

    NO threshold, NO segmented regression, NO spline. The flexible fits exist to
    say whether the linear term misses something, not to become the model.
    """
    k = d.dropna(subset=[col]).reset_index(drop=True)
    k["poverty_sq"] = k["poverty_pct"] ** 2
    dec = _bins(k["poverty_pct"])
    for j in range(2, N_DECILES + 1):
        k[f"pov_d_{j}"] = (dec == j).astype(float)
    dcols = [f"pov_d_{j}" for j in range(2, N_DECILES + 1)]
    prof = poverty_profile(d, col, label)
    spread = float(prof["mean_deductible"].max() - prof["mean_deductible"].min())

    rows = []
    for form, use in (("linear", list(eq.D1_PRIMARY)),
                      ("quadratic", list(eq.D1_PRIMARY) + ["poverty_sq"]),
                      ("decile", [c for c in eq.D1_PRIMARY
                                  if c != "poverty_pct"] + dcols)):
        for log in (False, True):
            y_raw = k[col].to_numpy(float)
            y = np.log(y_raw) if log else y_raw
            X, names = eq._d1_design(k, use)
            _guard(names)
            tidy = eq.ols(y, X, names, cluster=k["county"].to_numpy())
            n, kk = X.shape
            r2 = float(tidy.attrs["r2"])
            fitted = X @ np.asarray(tidy.attrs["beta"], float)
            fit_d = np.exp(fitted) if log else fitted
            base = np.full(n, np.nan)
            if form == "linear":
                base = fit_d.copy()
            rows.append({
                "outcome": label, "form": form,
                "scale": "log" if log else "raw",
                "n": n, "k": kk, "r2": r2,
                "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - kk),
                "mean_fitted_dollars": float(fit_d.mean()),
                "_fit": fit_d,
                "decile_mean_spread_dollars": spread,
            })
    out = pd.DataFrame(rows)
    for scale in ("raw", "log"):
        lin = out[(out["scale"] == scale) & (out["form"] == "linear")]["_fit"].iloc[0]
        out.loc[out["scale"] == scale, "max_gap_vs_linear_dollars"] = [
            float(np.abs(f - lin).max()) for f in
            out[out["scale"] == scale]["_fit"]]
    out = out.drop(columns=["_fit"])
    out["no_cutoff_applied"] = True
    out["note"] = ("descriptive only; NO numeric departure cutoff decides the "
                   "functional form, and no segmented, threshold or spline "
                   "model is fitted")
    return out


def flood_eal_nested(d: pd.DataFrame, specs: list[tuple[str, str]]) -> pd.DataFrame:
    """§21 — what the modelled flood expected annual loss control does.

    M0: poverty + log_owner_occ + State FE
    M1: M0 + flood_eal
    Same sample within each outcome, county-clustered, DIAGNOSTIC ONLY. Neither
    is a candidate and neither removes flood_eal from the approved architecture.

    FLOOD_EALT is a MODELLED EXPECTED ANNUAL LOSS in dollars. It is not a pure
    hazard measure, not a flood probability and not physical exposure alone: an
    EAL-dollar figure combines hazard with exposed value and vulnerability, so
    conditioning on it removes some of the socioeconomic content it shares with
    poverty. That is the whole reason this comparison exists.
    """
    rows = []
    for col, label in specs:
        for scale, log in (("raw", False), ("log", True)):
            m0 = fit(d, col, log, label, "M0_no_flood_eal",
                     cols=["poverty_pct", "log_owner_occ"])
            m1 = fit(d, col, log, label, "M1_with_flood_eal")
            k = d.dropna(subset=[col])
            b0, b1 = m0["poverty_coef"], m1["poverty_coef"]
            X, names = eq._d1_design(k.reset_index(drop=True), eq.D1_PRIMARY)
            t1 = eq.ols(np.log(k[col].to_numpy(float)) if log
                        else k[col].to_numpy(float), X, names,
                        cluster=k["county"].to_numpy())
            fe = t1.iloc[names.index("flood_eal")]
            rows.append({
                "outcome": label, "scale": scale,
                "n_M0": m0["n"], "n_M1": m1["n"],
                "same_sample": bool(m0["n"] == m1["n"]),
                "poverty_coef_M0": b0, "se_M0": m0["se_cluster"],
                "p_M0": m0["p_cluster"],
                "ci_lo_M0": m0["ci_lo_per_pp"], "ci_hi_M0": m0["ci_hi_per_pp"],
                "poverty_coef_M1": b1, "se_M1": m1["se_cluster"],
                "p_M1": m1["p_cluster"],
                "ci_lo_M1": m1["ci_lo_per_pp"], "ci_hi_M1": m1["ci_hi_per_pp"],
                "abs_change": b1 - b0,
                "pct_change": 100.0 * (b1 - b0) / abs(b0) if b0 else np.nan,
                "sign_changed": bool(np.sign(b0) != np.sign(b1)),
                "ci_width_M0": m0["ci_hi_per_pp"] - m0["ci_lo_per_pp"],
                "ci_width_M1": m1["ci_hi_per_pp"] - m1["ci_lo_per_pp"],
                "flood_eal_coef_M1": float(fe["coef"]),
                "flood_eal_se_M1": float(fe["se"]),
                "flood_eal_p_M1": float(fe["p"]),
                "r2_M0": m0["r2"], "r2_M1": m1["r2"],
                "corr_poverty_flood_eal": float(
                    np.corrcoef(k["poverty_pct"], k["flood_eal"])[0, 1]),
                "flood_eal_measure": (
                    "modeled flood expected annual loss (FEMA NRI FLOOD_EALT, "
                    "log1p dollars)"),
                "flood_eal_is_pure_hazard": False,
                "flood_eal_interpretation": (
                    "an EAL-dollar measure combines hazard with exposed value "
                    "and vulnerability; it is NOT a flood probability and NOT "
                    "physical exposure alone. M0 reads as the broader "
                    "socioeconomic disparity; M1 as the disparity conditional "
                    "on modeled flood expected annual loss"),
                "diagnostic_only": True,
                "removes_flood_eal_from_architecture": False,
            })
    return pd.DataFrame(rows)


# ===========================================================================
# 6. COMBINED — MISSING-CODE AUDIT AND REDUNDANCY  (§13, §14, §17)
# ===========================================================================

def missing_contents_code_audit(d: pd.DataFrame) -> pd.DataFrame:
    """§13/§14 — the policies the canonical convention records as $0 contents.

    Two situations reach "+ 0" in ded_k_sum and only one of them is a fact:
      structural  no contents contract exists -> a zero contents component
      unknown     a contents contract exists but its deductible is unobserved
    Only the second is audited here, because only the second is a convention.
    """
    x = d["n_strict_excl"].astype(float)
    ndb = d["n_ded_b_y1"].astype(float)
    aff = d[x > 1e-9]
    oth = d[(x <= 1e-9) & d["has_coded_building"]]
    diff = (d[K_A] - d[K_B]).abs()
    rows = [{
        "row": "magnitude",
        "n_policies_contents_covered_without_valid_contents_code":
            float(d["n_contents_no_code"].sum()),
        "n_policies_in_the_strict_exclusion_set": float(x.sum()),
        "note_on_the_two_counts": (
            "identical here: every contents-covered policy with an invalid "
            "contents code also carries a VALID building code, so all of them "
            "are inside the combined outcome's population"),
        "share_of_combined_population_policies": float(x.sum() / ndb.sum()),
        "n_tracts_affected": int(len(aff)),
        "share_of_tracts_affected": float(len(aff) / d["has_coded_building"].sum()),
        "mean_building_deductible_among_them": float(
            d["ded_b_strict_excl_sum"].sum() / x.sum()) if x.sum() else np.nan,
        "max_abs_tract_average_change_A_to_B": float(diff.max()),
        "median_abs_tract_average_change_among_affected": float(
            diff[x > 1e-9].median()),
        "structural_zero_treated_as_zero": True,
        "unknown_treated_as_zero_in_variant_A": True,
        "unknown_treated_as_zero_in_variant_B": False,
    }]
    for g, s in (("affected_tracts", aff), ("unaffected_tracts", oth)):
        rows.append({
            "row": f"profile_{g}", "n_tracts_affected": int(len(s)),
            "poverty_mean": float(s["poverty_pct"].mean()),
            "poverty_median": float(s["poverty_pct"].median()),
            "median_hh_income": float(s["median_hh_income"].median()),
            "n_policies_median": float(s["n_policies_y1"].median()),
            "n_states": int(s["state_fips"].nunique()),
        })
    out = pd.DataFrame(rows)
    out["convention_is_legacy_sq2_not_an_sq4_estimand_decision"] = True
    out["sq2_comparability_outweighs_measurement_validity"] = False
    return out


def variant_comparison(d: pd.DataFrame) -> pd.DataFrame:
    """§13 — the three definitions side by side. Only A and B are candidates."""
    rows = []
    for spec, col, denom, status in (
            ("A_sq2_canonical", K_A, "n_ded_b_y1", "PLAUSIBLE CANDIDATE"),
            ("B_strict_valid_code", K_B, "n_ded_b_y1 - strict exclusions",
             "PLAUSIBLE CANDIDATE"),
            ("C_naive_policy_count", "combined_ded_naive", "n_policies_y1",
             "PROVENANCE ONLY — NOT a candidate")):
        a = d[col].dropna()
        r = fit(d, col, False, "combined", spec)
        rows.append({
            "spec": spec, "denominator": denom, "status": status,
            "is_a_candidate": status.startswith("PLAUSIBLE"),
            "n_tracts": int(a.size), "mean": float(a.mean()),
            "median": float(a.median()), "min": float(a.min()),
            "max": float(a.max()),
            "n_zero_outcomes": int((a <= 0).sum()),
            "poverty_coef": r["poverty_coef"], "se_cluster": r["se_cluster"],
            "p_cluster": r["p_cluster"],
            "dollars_per_10pp": r["dollars_per_10pp"], "r2": r["r2"],
        })
    out = pd.DataFrame(rows)
    base = float(out.loc[out["spec"] == "A_sq2_canonical", "poverty_coef"].iloc[0])
    out["pct_coef_difference_vs_A"] = 100.0 * (out["poverty_coef"] - base) / abs(base)
    out["naive_recommended"] = False
    out["note"] = ("C exists only to show what the SQ4 companion column "
                   "cov-style denominator would do; it is never recommended")
    return out


def redundancy(d: pd.DataFrame) -> pd.DataFrame:
    """§17 — MANDATORY. Does the combined outcome add anything to the approved
    building deductible, or is it building plus a near-constant offset?"""
    k = d.dropna(subset=[K_A, B_OUT])
    a, b = k[K_A].to_numpy(float), k[B_OUT].to_numpy(float)
    diff = a - b
    rows = [{
        "row": "overall", "n": int(a.size),
        "pearson_r": float(np.corrcoef(a, b)[0, 1]),
        "spearman_rho": float(pd.Series(a).corr(pd.Series(b), method="spearman")),
        # The strict variant is defined on ONE tract fewer, so it needs its own
        # complete-case pair; correlating it against b directly returns NaN.
        "pearson_r_strict_variant": float(np.corrcoef(
            *k.dropna(subset=[K_B])[[K_B, B_OUT]].to_numpy(float).T)[0, 1]),
        "mean_combined": float(a.mean()), "mean_building": float(b.mean()),
        "mean_difference": float(diff.mean()),
        "median_difference": float(np.median(diff)),
        "sd_difference": float(diff.std(ddof=1)),
        "share_combined_equals_building": float(np.isclose(a, b).mean()),
        "share_difference_within_100_of_median": float(
            (np.abs(diff - np.median(diff)) <= 100).mean()),
        "var_combined": float(a.var(ddof=1)),
        "var_building": float(b.var(ddof=1)),
        "var_contents_component": float(diff.var(ddof=1)),
        "share_of_combined_variance_from_building": float(
            b.var(ddof=1) / a.var(ddof=1)),
        "r2_of_combined_on_building_alone": float(np.corrcoef(a, b)[0, 1] ** 2),
    }]
    g = k.assign(poverty_decile=lambda f: _bins(f["poverty_pct"]))
    for dec, s in g.groupby("poverty_decile", sort=True):
        aa, bb = s[K_A].to_numpy(float), s[B_OUT].to_numpy(float)
        rows.append({
            "row": f"poverty_decile_{int(dec)}", "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "mean_building": float(bb.mean()), "mean_combined": float(aa.mean()),
            "mean_difference": float((aa - bb).mean()),
            "median_difference": float(np.median(aa - bb)),
            "share_combined_equals_building": float(np.isclose(aa, bb).mean()),
            "mean_contents_coverage_share": float(
                (s["n_contents_y1"] / s["n_policies_y1"]).mean()),
        })
    return pd.DataFrame(rows)


# ===========================================================================
# 7. FIGURES
# ===========================================================================

def figures(d: pd.DataFrame, prof_c, ws_c, prof_k, ws_k, mods: dict) -> None:
    for col, label, stem in ((C_OUT, "contents deductible", "contents"),
                             (K_A, "combined deductible", "combined")):
        a = d[col].dropna().to_numpy(float)
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        ax[0].hist(a, bins=80, color="#4C72B0")
        ax[0].set_title(f"{label} per policy ($)")
        ax[0].set_xlabel("$")
        ax[1].hist(np.log(a), bins=80, color="#55A868")
        ax[1].set_title(f"log {label}")
        ax[1].set_xlabel("log $")
        fig.suptitle(f"{label}: raw vs log (n={a.size:,})")
        _savefig(fig, f"{stem}_deductible_distribution.png")

        prof = prof_c if stem == "contents" else prof_k
        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        ax.plot(prof["mean_poverty"], prof["mean_deductible"], "o-",
                label="mean", color="#4C72B0")
        ax.plot(prof["mean_poverty"], prof["median_deductible"], "s--",
                label="median", color="#C44E52")
        ax.set_xlabel("tract poverty rate (%), decile means")
        ax.set_ylabel("$")
        ax.set_title(f"{label} across poverty deciles")
        ax.legend()
        _savefig(fig, f"{stem}_deductible_poverty.png")

        ws = ws_c if stem == "contents" else ws_k
        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        ax.plot(ws["mean_res_poverty"], ws["mean_res_deductible"], "o-",
                label="within-State mean", color="#8172B2")
        ax.plot(prof["mean_poverty"], prof["mean_deductible"], "^--",
                label="raw national mean", color="#CCB974")
        ax.set_xlabel("poverty rate (%), decile means")
        ax.set_ylabel("$")
        ax.set_title(f"{label}: raw vs within-State")
        ax.legend()
        _savefig(fig, f"{stem}_deductible_within_state.png")

        raw, log = mods[f"{stem}_raw"], mods[f"{stem}_log"]
        fig, ax = plt.subplots(2, 2, figsize=(11, 8))
        for j, (m, nm) in enumerate(((raw, "raw"), (log, "log"))):
            ax[j, 0].scatter(m["fitted"], m["resid"], s=1, alpha=0.12,
                             color="#4C72B0")
            ax[j, 0].axhline(0, color="k", lw=0.7)
            ax[j, 0].set_title(f"{nm}: residual vs fitted")
            stats.probplot(m["resid"], plot=ax[j, 1])
            ax[j, 1].set_title(f"{nm}: normal QQ")
        fig.suptitle(f"{label}: model diagnostics")
        fig.tight_layout()
        _savefig(fig, f"{stem}_deductible_model_diagnostics.png")

    k = d.dropna(subset=[K_A, B_OUT])
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.5))
    ax[0].scatter(k[B_OUT], k[K_A], s=1, alpha=0.08, color="#4C72B0")
    lim = [0, float(max(k[K_A].max(), k[B_OUT].max()))]
    ax[0].plot(lim, lim, "k--", lw=0.8, label="45°")
    ax[0].set_xlabel("building deductible ($)")
    ax[0].set_ylabel("combined deductible ($)")
    ax[0].set_title("combined vs building, by tract")
    ax[0].legend()
    ax[1].hist((k[K_A] - k[B_OUT]).to_numpy(float), bins=80, color="#C44E52")
    ax[1].set_title("combined − building ($)")
    fig.suptitle("Redundancy of the combined deductible with the approved "
                 "building deductible")
    _savefig(fig, "combined_vs_building.png")


# ===========================================================================
# 8. RECOMMENDATIONS  (§11, §20, §26, §27, §28)
# ===========================================================================

def incremental_matrix(mods: dict, prof_c, prof_k, red) -> pd.DataFrame:
    """§26 — the five financial-protection outcomes side by side.

    The three approved rows quote the ALREADY-APPROVED results; nothing is
    refitted for them here.
    """
    r = red[red["row"] == "overall"].iloc[0]
    rows = [
        {"outcome": "coverage per policy", "status": "APPROVED (2026-08-13)",
         "population": "NFIP-positive tracts (n = 64,015)",
         "estimand": "cov_sum_y1 / n_policies_y1",
         "model": "raw-dollar OLS", "poverty_association_per_10pp": "-$18,791",
         "major_limitation": ("~19% of tracts sit exactly at the $350,000 "
                              "statutory ceiling"),
         "unique_contribution": "HOW MUCH protection a policy buys",
         "refitted_here": False},
        {"outcome": "contents coverage share", "status": "APPROVED (2026-08-13)",
         "population": "NFIP-positive tracts (n = 64,015)",
         "estimand": "n_contents_y1 / n_policies_y1",
         "model": "fractional logit (APE)",
         "poverty_association_per_10pp": "-3.7 pp of share",
         "major_limitation": "large 0/1 masses in very small books",
         "unique_contribution": "WHICH coverage components are carried",
         "refitted_here": False},
        {"outcome": "building deductible per policy",
         "status": "APPROVED (2026-08-13)",
         "population": "tracts with a valid building code (n = 63,956)",
         "estimand": "ded_b_sum_y1 / n_ded_b_y1",
         "model": "raw-dollar OLS", "poverty_association_per_10pp": "+$87",
         "major_limitation": ("upper-poverty plateau and a slight top-decile "
                              "reversal; heaped on standard amounts"),
         "unique_contribution": "RETAINED exposure on the building contract",
         "refitted_here": False},
    ]
    cr, cl = mods["contents_raw"], mods["contents_log"]
    kr, kl = mods["combined_raw"], mods["combined_log"]
    rows.append({
        "outcome": "contents deductible per coded contents policy",
        "status": "CANDIDATE — this diagnostic",
        "population": f"tracts with a coded contents policy (n = {cr['n']:,})",
        "estimand": "ded_c_sum_y1 / n_ded_c_y1",
        "model": "raw-dollar OLS candidate",
        "poverty_association_per_10pp": f"{cr['dollars_per_10pp']:+,.1f} $ "
                                        f"(log {cl['pct_per_10pp']:+.2f}%)",
        "major_limitation": (
            "the population itself is selected: outcome availability falls from "
            "98.8% to 93.1% across poverty deciles, almost entirely because "
            "high-poverty tracts more often contain NO contents-covered policy"),
        "unique_contribution": (
            "retained exposure on the CONTENTS contract — conditional on "
            "holding one, which the contents coverage share already models"),
        "refitted_here": True})
    rows.append({
        "outcome": "combined deductible per coded building policy",
        "status": "CANDIDATE — this diagnostic",
        "population": f"tracts with a valid building code (n = {kr['n']:,})",
        "estimand": "ded_k_sum_y1 / n_ded_b_y1",
        "model": "raw-dollar OLS candidate",
        "poverty_association_per_10pp": f"{kr['dollars_per_10pp']:+,.1f} $ "
                                        f"(log {kl['pct_per_10pp']:+.2f}%)",
        "major_limitation": (
            f"Pearson r = {float(r['pearson_r']):.3f} and Spearman rho = "
            f"{float(r['spearman_rho']):.3f} with the approved building "
            f"deductible on the SAME tracts; the contents component treats an "
            f"unknown contents deductible as $0"),
        "unique_contribution": (
            "total retained exposure across both contract components"),
        "refitted_here": True})
    out = pd.DataFrame(rows)
    out["approved_results_refitted"] = False
    return out


def recommendations(mods, sel, prof_c, ws_c, prof_k, ws_k, red, ff_c, ff_k,
                    aud) -> pd.DataFrame:
    """The agent's reading. AUTHOR DECISION in every case."""
    cr, cl = mods["contents_raw"], mods["contents_log"]
    kr, kl = mods["combined_raw"], mods["combined_log"]
    r = red[red["row"] == "overall"].iloc[0]
    ws_share_c = float(ws_c["within_state_share_of_national_range"].iloc[0])
    ws_share_k = float(ws_k["within_state_share_of_national_range"].iloc[0])
    ws_med_c = float(ws_c["within_state_median_range"].iloc[0])
    at_1000 = float(mods["_contents_share_at_1000"])
    mean_level_c = float(prof_c["mean_deductible"].mean())
    span = float(sel["availability_span_across_deciles"].iloc[0])
    med_range_c = float(prof_c["median_range"].iloc[0])
    pearson = float(r["pearson_r"])

    # ---- CONTENTS ---------------------------------------------------------
    # THE RULE, SPELLED OUT — and deliberately not a significance test.
    #
    # An earlier version branched on "the within-State gradient is weak". The
    # data contradict that: about 91% of the national decile range survives
    # State demeaning, so the gradient is genuinely within-State and both the
    # raw and log coefficients are clearly signed. Keeping that branch would
    # have produced the right recommendation from a false premise.
    #
    # What the data actually say is narrower, and it is what decides:
    #   * HALF the tracts sit at exactly $1,000 and that share does not move
    #     across the poverty distribution, so the tract MEDIAN is immovable
    #     (a $42 national range, $10 within-State, against a $1,410 level).
    #     The mean gradient is therefore entirely an upper-tail phenomenon,
    #     which a single linear coefficient reports as if it were a shift in
    #     the typical contract.
    #   * the conditioning population is itself patterned by poverty, and the
    #     patterning runs almost entirely through mechanism B — whether a
    #     contents-covered policy exists at all — which is exactly what the
    #     already-approved CONTENTS COVERAGE SHARE models directly and without
    #     conditioning on anything.
    # Neither fact is fatal on its own. Together they say: report the shape,
    # do not promote a coefficient.
    c_selection_patterned = span > 0.03
    c_median_immovable = med_range_c < 0.05 * mean_level_c
    c_floor_dominates = at_1000 > 0.40
    if c_median_immovable and c_floor_dominates:
        c_model = "D. NO MODEL SHOULD BE PROMOTED"
        c_role = ("B. APPENDIX / DESCRIPTIVE" if not c_selection_patterned
                  else "B. APPENDIX / DESCRIPTIVE")
    elif c_selection_patterned:
        c_model, c_role = "A. RAW-DOLLAR OLS", "B. APPENDIX / DESCRIPTIVE"
    else:
        c_model, c_role = "A. RAW-DOLLAR OLS", "A. MAIN SUPPORTING OUTCOME"

    # ---- COMBINED ---------------------------------------------------------
    # Redundancy first. A correlation this high with an ALREADY-APPROVED
    # outcome on the SAME tracts is a reason to stop, not a reason to report
    # both and let the reader notice.
    k_redundant = pearson > 0.85
    # THE ESTIMAND QUESTION, ANSWERED ON MEASUREMENT VALIDITY.
    #
    # An earlier version picked the SQ2 convention whenever the affected share
    # was tiny. That inverts the argument: a small share means the CHOICE COSTS
    # NOTHING, not that recording an unknown contents deductible as $0 is
    # correct. Variant B is the valid one; the share only decides whether the
    # difference is material, which is reported beside it.
    k_share = float(aud.loc[aud["row"] == "magnitude",
                            "share_of_combined_population_policies"].iloc[0])
    k_estimand = ("B. strict valid-code convention (the difference from A is "
                  "immaterial here, which is why adopting the valid one is "
                  "free — not why the legacy one is right)")
    if k_redundant:
        k_model, k_role = "D. NO MODEL", "C. DROP AS REDUNDANT"
    else:
        k_model, k_role = "A. RAW-DOLLAR OLS", "B. APPENDIX"

    return pd.DataFrame([
        {"outcome": "contents deductible per coded contents policy",
         "estimand_recommendation": "ded_c_sum_y1 / n_ded_c_y1",
         "model_recommendation": c_model, "role_recommendation": c_role,
         "availability_span_across_poverty_deciles": span,
         "within_state_share_of_national_range": ws_share_c,
         "median_range_across_deciles": med_range_c,
         "raw_dollars_per_10pp": cr["dollars_per_10pp"],
         "log_pct_per_10pp": cl["pct_per_10pp"],
         "raw_p": cr["p_cluster"], "log_p": cl["p_cluster"],
         "share_at_exactly_1000": at_1000,
         "within_state_median_range": ws_med_c,
         "mean_level": mean_level_c,
         "primary_reason": (
             f"{100*at_1000:.0f}% of tracts sit at exactly $1,000 and that "
             f"share does not move across the poverty distribution, so the "
             f"tract median is immovable (${med_range_c:,.0f} nationally, "
             f"${ws_med_c:,.0f} within-State, against a ${mean_level_c:,.0f} "
             f"level) and the mean gradient is an upper-tail phenomenon. The "
             f"gradient itself is real and survives State demeaning "
             f"({100*ws_share_c:.0f}% of the national decile range), so this "
             f"is not a significance problem. Separately, the conditioning "
             f"population is patterned by poverty — availability falls "
             f"{100*span:.1f} pp across deciles — almost entirely because "
             f"high-poverty tracts more often contain NO contents-covered "
             f"policy, which the approved contents coverage share already "
             f"measures directly"),
         "is_agent_recommendation_only": True, "author_decides": True},
        {"outcome": "combined deductible per coded building policy",
         "estimand_recommendation": k_estimand,
         "model_recommendation": k_model, "role_recommendation": k_role,
         "pearson_r_with_building": pearson,
         "spearman_rho_with_building": float(r["spearman_rho"]),
         "share_of_combined_variance_from_building": float(
             r["share_of_combined_variance_from_building"]),
         "median_difference_from_building": float(r["median_difference"]),
         "within_state_share_of_national_range": ws_share_k,
         "raw_dollars_per_10pp": kr["dollars_per_10pp"],
         "log_pct_per_10pp": kl["pct_per_10pp"],
         "raw_p": kr["p_cluster"], "log_p": kl["p_cluster"],
         "primary_reason": (
             f"it is the approved building deductible plus a contents "
             f"component: Pearson r = {pearson:.3f}, Spearman rho = "
             f"{float(r['spearman_rho']):.3f} on the SAME tracts, and the "
             f"tract-level difference is pinned at a median of "
             f"${float(r['median_difference']):,.0f}. It tells the same equity "
             f"story with an extra measurement convention attached"),
         "is_agent_recommendation_only": True, "author_decides": True},
    ])


# ===========================================================================
# GUARD
# ===========================================================================

def assert_diagnostic_only() -> None:
    """Nothing may have been written outside the two diagnostic trees."""
    allowed = (os.path.abspath(TAB), os.path.abspath(FIG))
    for p in _WRITTEN:
        if not os.path.abspath(p).startswith(allowed):
            raise AssertionError(f"DIAGNOSTIC-ONLY VIOLATION: wrote {p}")
    for stage in ("11_SQ3_equity.py", "11b_SQ3_robustness.py"):
        src = io.open(os.path.join(BASE, "src", stage), encoding="utf-8").read()
        for banned in ("final_deductibles", "contents_ded_per_coded",
                       "combined_ded_strict_code"):
            if banned in src:
                raise AssertionError(
                    f"DIAGNOSTIC-ONLY VIOLATION: {stage} references {banned}")
    print("\n  assert_diagnostic_only: OK — no primary or robustness source "
          "touched, no canonical output written.")


# ===========================================================================
# MAIN
# ===========================================================================

def main() -> None:
    os.makedirs(TAB, exist_ok=True)
    os.makedirs(FIG, exist_ok=True)

    _h("0. DEFINITIONS, FROM EXECUTABLE SOURCE")
    defs = definition_audit()
    for _, r in defs.iterrows():
        print(f"  {r['quantity']:<12s} {r['sql']}")
    print("\n  The two canonical denominators follow from the SQL, not from a "
          "docstring:")
    print("    contents  ded_c_sum / n_ded_c   (contents-covered AND coded)")
    print("    combined  ded_k_sum / n_ded_b   (ded_k_sum is NULL exactly when "
          "the building code is)")

    _h("1. FRAMES AND TIE-OUT")
    d, tie = build_frames()
    for _, r in tie.iterrows():
        print(f"  {r['check']:<44s} max|diff| {r['max_abs_diff']:.2e}  "
              f"{'OK' if r['passed'] else 'FAIL'}")
    du_n = len(eq.prepare_analysis_universe()[0])
    print(f"  eligible universe {du_n:,} | NFIP-positive (D1 Part 2) {len(d):,}")

    _h("2. CONTENTS — POPULATION, SELECTION")
    flow, prof_stage = contents_population(d, du_n)
    sel = contents_selection_by_poverty(d)
    f0 = flow.iloc[0]
    print(f"  A all eligible tracts                    {int(f0['n_tracts']):>7,}")
    for _, r in flow.iloc[1:].iterrows():
        print(f"  {r['stage']:<40s} {int(r['n_tracts']):>7,}   "
              f"policies {r['policies']:>12,.0f}")
    print(f"\n  mechanism B (no contents-covered policy):  "
          f"{int(f0['mechanism_B_no_contents_policy']):,} tracts")
    print(f"  mechanism C (contents policy, invalid code): "
          f"{int(f0['mechanism_C_contents_but_no_valid_code'])} tracts, "
          f"{f0['mechanism_C_policies_affected']:.0f} policies")
    print("  These are NOT the same thing and are never summed.\n")
    print(f"  {'dec':>4} {'pov %':>7} {'available':>10} {'B: no cont.':>12} "
          f"{'C: no code':>11} {'cont. share':>12}")
    for _, r in sel.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {r['mean_poverty']:>7.2f} "
              f"{100*r['share_outcome_available']:>9.1f}% "
              f"{100*r['share_mechanism_B_no_contents_policy']:>11.1f}% "
              f"{100*r['share_mechanism_C_no_valid_code']:>10.2f}% "
              f"{100*r['mean_contents_coverage_share']:>11.1f}%")
    print(f"  availability span across deciles: "
          f"{100*float(sel['availability_span_across_deciles'].iloc[0]):.1f} pp")

    _h("3. CONTENTS — DISTRIBUTION, HEAPING, POVERTY")
    dist_c = distribution(d, C_OUT, "contents deductible")
    cv_c = common_values(d, C_OUT, "contents deductible")
    prof_c = poverty_profile(d, C_OUT, "contents deductible")
    ws_c, _r = within_state(d, C_OUT, "contents deductible",
                            national_range=float(prof_c["mean_range"].iloc[0]))
    r0 = dist_c.iloc[0]
    print(f"  n {int(r0['n']):,}  mean ${r0['mean']:,.0f}  median "
          f"${r0['median']:,.0f}  sd ${r0['sd']:,.0f}")
    print(f"  p1 ${r0['p1']:,.0f}  p25 ${r0['p25']:,.0f}  p75 "
          f"${r0['p75']:,.0f}  p99 ${r0['p99']:,.0f}  max ${r0['max']:,.0f}")
    print(f"  skew {r0['skewness']:+.3f}  excess kurt "
          f"{r0['kurtosis_excess']:+.3f}  unique {int(r0['n_unique']):,}")
    print(f"  log: skew {dist_c.iloc[1]['skewness']:+.3f}  kurt "
          f"{dist_c.iloc[1]['kurtosis_excess']:+.3f}")
    at1k = cv_c[(cv_c["kind"] == "standard NFIP amount")
                & (cv_c["value"] == 1000.0)].iloc[0]
    print(f"  EXACTLY $1,000: {int(at1k['n']):,} tracts "
          f"({100*at1k['share']:.1f}%)   on the standard grid: "
          f"{100*float(cv_c['share_exactly_on_the_standard_grid'].iloc[0]):.1f}%")
    print(f"\n  {'dec':>4} {'pov %':>7} {'mean':>9} {'median':>9} {'p25':>9} "
          f"{'p75':>9} {'med n_ded_c':>12}")
    for _, r in prof_c.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {r['mean_poverty']:>7.2f} "
              f"{r['mean_deductible']:>9,.0f} {r['median_deductible']:>9,.0f} "
              f"{r['p25']:>9,.0f} {r['p75']:>9,.0f} "
              f"{r['median_n_ded_c']:>12,.0f}")
    print(f"  mean range ${float(prof_c['mean_range'].iloc[0]):,.0f}   "
          f"MEDIAN range ${float(prof_c['median_range'].iloc[0]):,.0f}")
    print(f"\n  WITHIN-STATE: mean range "
          f"${float(ws_c['within_state_mean_range'].iloc[0]):,.0f} vs the "
          f"NATIONAL raw-decile range "
          f"${float(ws_c['national_raw_decile_mean_range'].iloc[0]):,.0f} — "
          f"{100*float(ws_c['within_state_share_of_national_range'].iloc[0]):.0f}%"
          f" survives State demeaning")
    print(f"  MEDIAN within-State range "
          f"${float(ws_c['within_state_median_range'].iloc[0]):,.0f} vs "
          f"national ${float(prof_c['median_range'].iloc[0]):,.0f} — the mean "
          f"moves, the median does not")
    for _, r in ws_c.iterrows():
        print(f"    d{int(r['res_decile']):<2} res-pov "
              f"{r['mean_res_poverty']:>6.2f}  mean "
              f"${r['mean_res_deductible']:>8,.0f}  median "
              f"${r['median_res_deductible']:>8,.0f}")

    _h("4. CONTENTS — MODEL CANDIDATES")
    mods = {"contents_raw": fit(d, C_OUT, False, "contents deductible", "raw"),
            "contents_log": fit(d, C_OUT, True, "contents deductible", "log"),
            "_contents_share_at_1000": float(at1k["share"])}
    for nm in ("contents_raw", "contents_log"):
        m = mods[nm]
        eff = (f"{m['dollars_per_10pp']:+,.2f} $" if m["scale"].startswith("raw")
               else f"{m['pct_per_10pp']:+.3f} %")
        print(f"  {m['scale']:<12s} beta {m['poverty_coef']:+.6f} "
              f"(SE {m['se_cluster']:.6f}, p {m['p_cluster']:.3g})  "
              f"+10pp {eff}  R2 {m['r2']:.4f}")
        print(f"               resid skew {m['resid_skew']:+.2f}  BP p "
              f"{m['bp_p']:.2g}  RESET p {m['reset_p']:.2g}  maxCook "
              f"{m['max_cooks_d']:.4f}  drop25 "
              f"{m['pct_change_drop_top25']:+.2f}%")
    ff_c = functional_form(d, C_OUT, "contents deductible")
    print("\n  functional form (descriptive; no cutoff decides anything):")
    for _, r in ff_c.iterrows():
        print(f"    {r['scale']:<4s} {r['form']:<10s} adjR2 {r['adj_r2']:.4f}  "
              f"max gap vs linear ${r['max_gap_vs_linear_dollars']:,.0f}  "
              f"(decile spread ${r['decile_mean_spread_dollars']:,.0f})")

    _h("5. COMBINED — ESTIMAND, MISSING-CODE CONVENTION, VARIANTS")
    aud = missing_contents_code_audit(d)
    a0 = aud.iloc[0]
    print(f"  policies with contents coverage but NO valid contents code: "
          f"{a0['n_policies_contents_covered_without_valid_contents_code']:.0f}")
    print(f"  of which inside the combined population: "
          f"{a0['n_policies_in_the_strict_exclusion_set']:.0f} "
          f"({1e6*float(a0['share_of_combined_population_policies']):.1f} per "
          f"million policies), in "
          f"{int(a0['n_tracts_affected'])} tracts")
    print(f"  their mean building deductible: "
          f"${a0['mean_building_deductible_among_them']:,.0f}")
    print(f"  max change to a tract average, A -> B: "
          f"${a0['max_abs_tract_average_change_A_to_B']:,.0f}")
    print("  STRUCTURAL zero (no contents contract) is a fact; UNKNOWN treated")
    print("  as zero (variant A) is a LEGACY SQ2 CONVENTION, not an estimand")
    print("  decision SQ4 has made. Variant B drops those policies instead.")
    var = variant_comparison(d)
    print(f"\n  {'spec':<22} {'n':>7} {'mean':>9} {'median':>9} "
          f"{'$/+10pp':>10} {'vs A':>8}  status")
    for _, r in var.iterrows():
        print(f"  {r['spec']:<22} {int(r['n_tracts']):>7,} "
              f"{r['mean']:>9,.0f} {r['median']:>9,.0f} "
              f"{r['dollars_per_10pp']:>+10,.1f} "
              f"{r['pct_coef_difference_vs_A']:>+7.2f}%  {r['status']}")

    _h("6. COMBINED — DISTRIBUTION, POVERTY, REDUNDANCY")
    dist_k = pd.concat([distribution(d, K_A, "combined deductible (A)"),
                        distribution(d, K_B, "combined deductible (B strict)")],
                       ignore_index=True)
    cv_k = common_values(d, K_A, "combined deductible")
    prof_k = poverty_profile(d, K_A, "combined deductible")
    ws_k, _r2 = within_state(d, K_A, "combined deductible",
                             national_range=float(prof_k["mean_range"].iloc[0]))
    k0 = dist_k.iloc[0]
    print(f"  A  n {int(k0['n']):,}  mean ${k0['mean']:,.0f}  median "
          f"${k0['median']:,.0f}  p99 ${k0['p99']:,.0f}  max "
          f"${k0['max']:,.0f}  skew {k0['skewness']:+.3f}")
    kb = dist_k[dist_k["outcome"].str.contains("strict")
                & (dist_k["scale"] == "raw dollars")].iloc[0]
    print(f"  B  n {int(kb['n']):,}  mean ${kb['mean']:,.0f}  median "
          f"${kb['median']:,.0f}  max ${kb['max']:,.0f}  skew "
          f"{kb['skewness']:+.3f}")
    print(f"\n  {'dec':>4} {'pov %':>7} {'mean':>9} {'median':>9} "
          f"{'cont.share':>11}")
    for _, r in prof_k.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {r['mean_poverty']:>7.2f} "
              f"{r['mean_deductible']:>9,.0f} {r['median_deductible']:>9,.0f} "
              f"{100*r['mean_contents_coverage_share']:>10.1f}%")
    print(f"  mean monotone increasing: "
          f"{bool(prof_k['mean_monotone_increasing'].iloc[0])}   max at decile "
          f"{int(prof_k['decile_of_maximum_mean'].iloc[0])}")
    print(f"  WITHIN-STATE mean range "
          f"${float(ws_k['within_state_mean_range'].iloc[0]):,.0f} vs the "
          f"NATIONAL raw-decile range "
          f"${float(ws_k['national_raw_decile_mean_range'].iloc[0]):,.0f} "
          f"({100*float(ws_k['within_state_share_of_national_range'].iloc[0]):.0f}%)")

    red = redundancy(d)
    r0k = red.iloc[0]
    print(f"\n  REDUNDANCY vs the APPROVED building deductible (same tracts):")
    print(f"    Pearson r {float(r0k['pearson_r']):.4f}   Spearman rho "
          f"{float(r0k['spearman_rho']):.4f}")
    print(f"    combined == building exactly: "
          f"{100*float(r0k['share_combined_equals_building']):.2f}% of tracts")
    print(f"    difference: mean ${float(r0k['mean_difference']):,.0f}  median "
          f"${float(r0k['median_difference']):,.0f}  sd "
          f"${float(r0k['sd_difference']):,.0f}")
    print(f"    building alone explains "
          f"{100*float(r0k['r2_of_combined_on_building_alone']):.1f}% of the "
          f"combined outcome's variation")
    print(f"\n  {'dec':>4} {'mean bldg':>10} {'mean comb':>10} {'diff':>9} "
          f"{'med diff':>9} {'equal':>7}")
    for _, r in red.iloc[1:].iterrows():
        print(f"  {r['row'].split('_')[-1]:>4} {r['mean_building']:>10,.0f} "
              f"{r['mean_combined']:>10,.0f} {r['mean_difference']:>9,.0f} "
              f"{r['median_difference']:>9,.0f} "
              f"{100*r['share_combined_equals_building']:>6.1f}%")

    _h("7. COMBINED — MODEL CANDIDATES")
    mods["combined_raw"] = fit(d, K_A, False, "combined deductible", "raw_A")
    mods["combined_log"] = fit(d, K_A, True, "combined deductible", "log_A")
    mods["combined_raw_B"] = fit(d, K_B, False, "combined deductible", "raw_B")
    mods["combined_log_B"] = fit(d, K_B, True, "combined deductible", "log_B")
    for nm in ("combined_raw", "combined_log", "combined_raw_B",
               "combined_log_B"):
        m = mods[nm]
        eff = (f"{m['dollars_per_10pp']:+,.2f} $" if m["scale"].startswith("raw")
               else f"{m['pct_per_10pp']:+.3f} %")
        print(f"  {m['spec']:<8s} {m['scale']:<12s} beta "
              f"{m['poverty_coef']:+.6f} (SE {m['se_cluster']:.6f}, p "
              f"{m['p_cluster']:.3g})  +10pp {eff}  R2 {m['r2']:.4f}")
    print(f"  APPROVED building deductible, for comparison: +$87.0 per +10 pp")
    ff_k = functional_form(d, K_A, "combined deductible")
    print("\n  functional form (descriptive):")
    for _, r in ff_k.iterrows():
        print(f"    {r['scale']:<4s} {r['form']:<10s} adjR2 {r['adj_r2']:.4f}  "
              f"max gap vs linear ${r['max_gap_vs_linear_dollars']:,.0f}  "
              f"(decile spread ${r['decile_mean_spread_dollars']:,.0f})")

    _h("8. FLOOD EAL — NESTED CONTROL COMPARISON (DIAGNOSTIC ONLY)")
    fe = flood_eal_nested(d, [(C_OUT, "contents deductible"),
                              (K_A, "combined deductible"),
                              (B_OUT, "building deductible (approved)")])
    print("  FLOOD_EALT is a MODELED FLOOD EXPECTED ANNUAL LOSS in dollars —")
    print("  not a pure hazard measure, not a flood probability, not physical")
    print("  exposure alone. It carries exposed value and vulnerability too.")
    print(f"\n  {'outcome':<32} {'scale':<5} {'beta M0':>12} {'beta M1':>12} "
          f"{'change':>9} {'sign flip':>10}")
    for _, r in fe.iterrows():
        print(f"  {r['outcome']:<32} {r['scale']:<5} "
              f"{r['poverty_coef_M0']:>12.6f} {r['poverty_coef_M1']:>12.6f} "
              f"{r['pct_change']:>+8.1f}% {str(bool(r['sign_changed'])):>10}")
    print(f"  corr(poverty, flood_eal) = "
          f"{float(fe['corr_poverty_flood_eal'].iloc[0]):+.4f}")

    _h("9. TIERS, MATRIX, RECOMMENDATIONS")
    # Bins chosen AFTER inspecting the actual distributions, not before.
    c_edges = (0., 1000.001, 1500., 2000., 2500., 5000., np.inf)
    c_labels = ("<=1000", "1000-1499", "1500-1999", "2000-2499", "2500-4999",
                ">=5000")
    k_edges = (0., 2000., 3000., 4000., 5000., 10000., np.inf)
    k_labels = ("<2000", "2000-2999", "3000-3999", "4000-4999", "5000-9999",
                ">=10000")
    tier_c = tiers(d, C_OUT, c_edges, c_labels, "contents deductible")
    tier_k = tiers(d, K_A, k_edges, k_labels, "combined deductible")
    print("  contents tiers by poverty decile:")
    print("  " + f"{'dec':>4} " + " ".join(f"{l:>10}" for l in c_labels))
    for _, r in tier_c.iterrows():
        print("  " + f"{int(r['poverty_decile']):>4} "
              + " ".join(f"{100*r[f'share_{l}']:>9.1f}%" for l in c_labels))
    print("  combined tiers by poverty decile:")
    print("  " + f"{'dec':>4} " + " ".join(f"{l:>10}" for l in k_labels))
    for _, r in tier_k.iterrows():
        print("  " + f"{int(r['poverty_decile']):>4} "
              + " ".join(f"{100*r[f'share_{l}']:>9.1f}%" for l in k_labels))

    mat = incremental_matrix(mods, prof_c, prof_k, red)
    rec = recommendations(mods, sel, prof_c, ws_c, prof_k, ws_k, red, ff_c,
                          ff_k, aud)
    print("\n  AGENT RECOMMENDATIONS (author decides):")
    for _, r in rec.iterrows():
        print(f"    {r['outcome']}")
        print(f"      model {r['model_recommendation']}")
        print(f"      role  {r['role_recommendation']}")
        for line in eq._wrap(str(r["primary_reason"]), 68):
            print(f"        {line}")

    _h("10. WRITING")
    _save(defs, "01_contents_estimand_audit.csv")
    _save(flow, "02_contents_population_flow.csv")
    _save(prof_stage, "02b_contents_stage_profiles.csv")
    _save(sel, "03_contents_selection_by_poverty.csv")
    _save(dist_c, "04_contents_distribution.csv")
    _save(cv_c, "05_contents_common_values.csv")
    _save(prof_c, "06_contents_poverty_deciles.csv")
    _save(ws_c, "07_contents_within_state.csv")
    _save(pd.DataFrame([_strip(mods["contents_raw"])]),
          "08_contents_raw_model.csv")
    _save(pd.DataFrame([_strip(mods["contents_log"])]),
          "09_contents_log_model.csv")
    _save(ff_c, "10_contents_functional_form.csv")
    _save(defs.assign(applies_to="combined"), "11_combined_estimand_audit.csv")
    _save(aud, "12_combined_missing_contents_code_audit.csv")
    _save(var, "13_combined_variant_comparison.csv")
    _save(dist_k, "14_combined_distribution.csv")
    _save(prof_k, "15_combined_poverty_deciles.csv")
    _save(ws_k, "16_combined_within_state.csv")
    _save(red, "17_combined_building_redundancy.csv")
    _save(pd.DataFrame([_strip(mods["combined_raw"]),
                        _strip(mods["combined_raw_B"])]),
          "18_combined_raw_model.csv")
    _save(pd.DataFrame([_strip(mods["combined_log"]),
                        _strip(mods["combined_log_B"])]),
          "19_combined_log_model.csv")
    _save(ff_k, "20_combined_functional_form.csv")
    _save(fe, "21_flood_eal_nested_comparison.csv")
    _save(mat, "22_incremental_information_matrix.csv")
    _save(rec, "23_final_recommendations.csv")
    _save(pd.concat([tier_c, tier_k], ignore_index=True),
          "24_deductible_tiers.csv")
    _save(cv_k, "25_combined_common_values.csv")
    _save(tie, "26_reaggregation_tie_out.csv")

    figures(d, prof_c, ws_c, prof_k, ws_k, mods)
    assert_diagnostic_only()
    print(f"\n  {len(_WRITTEN)} artefacts under "
          f"{os.path.relpath(TAB, BASE)} and {os.path.relpath(FIG, BASE)}")


if __name__ == "__main__":
    main()
