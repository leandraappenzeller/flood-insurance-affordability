"""
C20 step 1 - rescue-code diagnostic (MEASUREMENT ONLY; nothing here changes a result)
====================================================================================
What it measures: how NFIP policies recorded under retired 2010 tract codes
("rescue codes") move to those codes' 2020 successors between the two
snapshots, and how much that moves 09c's change outcomes CER, CDI and DII.
No constant, filter or artefact of any stage is touched; 09c and 10 are
imported and called as they stand, and no stage's main() runs.

SNAPSHOTS. 2023-12-31 and 2024-12-31 (09c.OUTCOME_YEARS at
config.IN_FORCE_SNAPSHOT_MONTH_DAY). "In force" is
07_acs_nfip_match.in_force_predicate and nothing else: this script reaches it
only through 09c (aggregate_year_outcomes, and 09c._in_force_sql for the one
count query below). No in-force condition is written here.

INPUTS
  data/processed/nfip_sfh_analysis.parquet        (03) censusTract,
                                                  totalBuildingInsuranceCoverage,
                                                  totalContentsInsuranceCoverage,
                                                  buildingDeductibleCode
  data/processed/fiar_tract_B19013_2023.parquet   (09) fips11, n_policies,
                                                  propertyState,
                                                  income_vintage_rescued,
                                                  vintage_topology
  data/raw/tab20_tract20_tract10_natl.txt         Census 2020<->2010 tract
                                                  relationship (07
                                                  CROSSWALK_FILENAME):
                                                  GEOID_TRACT_10, GEOID_TRACT_20,
                                                  AREALAND_TRACT_10, AREALAND_PART
  data/raw/acs22_cousub22_tract22_st09.txt        Connecticut rename (core_geo)
  output/tables/sq1/primary/response/fiar_response_gradient.csv
                                                  (09c, committed) n_tracts and
                                                  n_policies of the CER rows: the
                                                  rebuilt panel must match them
  data/processed/threshold_h3_panel_{stem}.parquet (10) fips11, 12 cells

DEFINITIONS, none of them new
  rescue code   a GEOID_TRACT_10 not in the set of GEOID_TRACT_20 after the
                Connecticut rename (the rule of 11b.rescue_successors); policy
                codes are CT-renamed first (09c._harmonise_ct_key)
  code classes  valid_2020 (a GEOID_TRACT_20), rescue_2010 (above), unmatched
                (in neither set, including a missing or malformed code)
  relation type core_geo.classify_vintage_topology; the relationship file
                itself carries no relation-type flag
  outcomes      09c.build_link_panel, called as it stands
  unit (T1)     a panel rescue code with an exact-partition topology plus ALL
                its 2020 successors, policies summed over every member code
                whether or not the successor is itself a panel tract. CDI and
                DII pool 09c's per-code means (aggregate_year_outcomes) with each
                member's count of non-null values, so the unit mean equals 09c's
                AVG over the pooled policies. The unit FIAR is LEFT OPEN.
  loss matched  |gain at the successors - loss at the code| <= 5 % of the
                code's 2023 count

WRITES output/tables/sq1/diagnostics/c20_rescue/ (six CSV + one manifest) and
output/figures/diagnostics/c20_rescue_units.png. Reads nothing it writes.

RUN   python scripts/c20_rescue_code_diagnostic.py [--allow-dirty]
"""
from __future__ import annotations

import argparse
import os
import sys
import time

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, BASE_DIR)

SCRIPT = "scripts/c20_rescue_code_diagnostic.py"
OUT_TABLES = os.path.join(BASE_DIR, "output", "tables", "sq1", "diagnostics", "c20_rescue")
OUT_FIGS = os.path.join(BASE_DIR, "output", "figures", "diagnostics")
FIG_NAME = "c20_rescue_units.png"
MANIFEST_NAME = "c20_rescue_manifest.json"
GRADIENT_PATH = os.path.join(BASE_DIR, "output", "tables", "sq1", "primary", "response",
                             "fiar_response_gradient.csv")

MATCH_TOLERANCE = 0.05
CLASS_VALID, CLASS_RESCUE, CLASS_UNMATCHED = "valid_2020", "rescue_2010", "unmatched"
OUTCOMES = ("CER", "CDI", "DII")


# =============================================================
# PURE HELPERS (tested in tests/test_c20_rescue_code_diagnostic.py)
# =============================================================

def code_sets(rel: pd.DataFrame) -> tuple[set[str], set[str]]:
    """(2020 codes, retired 2010 codes) from a relationship frame whose
    GEOID_TRACT_20 is already CT-renamed."""
    codes20 = set(rel["GEOID_TRACT_20"].dropna())
    return codes20, set(rel["GEOID_TRACT_10"].dropna()) - codes20


def classify_codes(codes, codes20: set[str], rescue: set[str]) -> pd.Series:
    """One class per code: valid_2020, rescue_2010 or unmatched."""
    s = pd.Series(list(codes), dtype=object)
    out = pd.Series(CLASS_UNMATCHED, index=s.index, dtype=object)
    out[s.isin(rescue)] = CLASS_RESCUE
    out[s.isin(codes20)] = CLASS_VALID
    return out


def successor_lists(topo: pd.DataFrame) -> dict[str, list[str]]:
    """legacy code -> its 2020 successors, from classify_vintage_topology."""
    return {k: [x for x in str(v).split(", ") if x]
            for k, v in zip(topo["legacy_fips11"], topo["successors"])}


def rescue_unit_table(rescue_codes, succ: dict[str, list[str]],
                      n0: pd.Series, n1: pd.Series) -> pd.DataFrame:
    """Part B: one row per rescue code with its own and its successors' counts.

    *n0*/*n1* map code -> in-force policies in the earlier/later snapshot; a code
    absent from them holds none."""
    rows = []
    for code in sorted(rescue_codes):
        ss = succ.get(code, [])
        c0, c1 = float(n0.get(code, 0.0)), float(n1.get(code, 0.0))
        s0 = float(sum(n0.get(x, 0.0) for x in ss))
        s1 = float(sum(n1.get(x, 0.0) for x in ss))
        loss, gain = c0 - c1, s1 - s0
        u0, u1 = c0 + s0, c1 + s1
        rows.append({
            "rescue_fips11": code, "successors": ", ".join(ss),
            "n_code_2023": c0, "n_code_2024": c1,
            "n_successors_2023": s0, "n_successors_2024": s1,
            "n_unit_2023": u0, "n_unit_2024": u1,
            "loss_at_code": loss, "gain_at_successors": gain,
            "loss_matched_pm5": (abs(gain - loss) <= MATCH_TOLERANCE * c0) if c0 > 0 else np.nan,
            "full_exit": bool(c0 > 0 and c1 == 0),
            "cer_code": (c0 - c1) / c0 if c0 > 0 else np.nan,
            "cer_unit": (u0 - u1) / u0 if u0 > 0 else np.nan,
        })
    return pd.DataFrame(rows)


def pool_unit(agg: pd.DataFrame, members: list[str]) -> dict[str, float]:
    """Unit totals of one snapshot: policies summed, coverage and deductible means
    pooled with each member's non-null count. *agg* is indexed by fips11 and
    carries n_policies, mean_coverage, mean_deductible, n_coverage_nonnull,
    n_deductible_nonnull (09c.aggregate_year_outcomes plus the count query)."""
    sub = agg.reindex(members)
    n = float(sub["n_policies"].fillna(0).sum())
    out = {"n": n}
    for mean_col, cnt_col, key in (("mean_coverage", "n_coverage_nonnull", "cov"),
                                   ("mean_deductible", "n_deductible_nonnull", "ded")):
        w = sub[cnt_col].fillna(0).to_numpy(float)
        m = sub[mean_col].to_numpy(float)
        ok = (w > 0) & np.isfinite(m)
        out[key] = float((w[ok] * m[ok]).sum() / w[ok].sum()) if ok.any() else np.nan
    return out


def unit_outcomes(p0: dict[str, float], p1: dict[str, float]) -> dict[str, float]:
    """CER/CDI/DII of a unit, oriented as 09c:898-900 (CDI/DII survivors only)."""
    cer = (p0["n"] - p1["n"]) / p0["n"] if p0["n"] > 0 else np.nan
    surv = p1["n"] > 0
    cdi = (p0["cov"] - p1["cov"]) / p0["cov"] if surv and p0["cov"] else np.nan
    dii = (p1["ded"] - p0["ded"]) / p0["ded"] if surv and p0["ded"] else np.nan
    return {"CER": cer, "CDI": cdi, "DII": dii}


def distribution(values, weights) -> dict[str, float]:
    """n, mean, median, p10, p90 over finite values; mean_policy_weighted."""
    v = np.asarray(values, float)
    w = np.asarray(weights, float)
    ok = np.isfinite(v)
    v, w = v[ok], w[ok]
    if not len(v):
        return {"n": 0, "mean": np.nan, "median": np.nan, "p10": np.nan,
                "p90": np.nan, "mean_policy_weighted": np.nan}
    return {"n": int(len(v)), "mean": float(v.mean()), "median": float(np.median(v)),
            "p10": float(np.percentile(v, 10)), "p90": float(np.percentile(v, 90)),
            "mean_policy_weighted": float((v * w).sum() / w.sum()) if w.sum() > 0 else np.nan}


# =============================================================
# DATA STEPS
# =============================================================

def _nonnull_counts(con, c09, nfip_path: str, year: int) -> pd.DataFrame:
    """Per code: in-force policies with a non-null coverage sum and with a mapped
    building deductible - the weights under which 09c's AVGs pool exactly. The
    in-force condition and the deductible CASE are 09c's own."""
    p = nfip_path.replace("'", "''")
    q = f"""
    SELECT censusTract AS fips11,
           COUNT(totalBuildingInsuranceCoverage)            AS n_coverage_nonnull,
           COUNT({c09._building_deductible_case_sql()})    AS n_deductible_nonnull
    FROM read_parquet('{p}')
    WHERE {c09._in_force_sql(year)}
    GROUP BY censusTract
    """
    df = con.execute(q).df()
    # Key normalisation as 09c.aggregate_year_outcomes does it (09c:756).
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    return df


def _aggregate(con, c09, nfip_path: str, year: int, xw: str, ctrel: str) -> pd.DataFrame:
    agg = c09.aggregate_year_outcomes(con, nfip_path, year)
    cnt = _nonnull_counts(con, c09, nfip_path, year)
    merged = agg.merge(cnt, on="fips11", how="left", validate="one_to_one")
    return c09._harmonise_ct_key(merged, year, xw, ctrel).set_index("fips11")


def _figure(units: pd.DataFrame, path: str, y0: int, y1: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import labels as GL

    fig, ax = plt.subplots(figsize=(8.5, 7.5))
    other = units[~units["in_part_c"]]
    core = units[units["in_part_c"]]
    ax.scatter(other["loss_at_code"], other["gain_at_successors"], s=18,
               color="tab:orange", alpha=0.7, zorder=3,
               label=f"other retired codes (n = {len(other):,})")
    ax.scatter(core["loss_at_code"], core["gain_at_successors"], s=18,
               color="tab:blue", alpha=0.7, zorder=4,
               label=f"panel codes with exact-partition successors (n = {len(core):,})")
    lo = float(np.nanmin(units[["loss_at_code", "gain_at_successors"]].to_numpy()))
    hi = float(np.nanmax(units[["loss_at_code", "gain_at_successors"]].to_numpy()))
    ax.plot([lo, hi], [lo, hi], color="0.4", linestyle="--", linewidth=1,
            label="gain equals loss")
    pol = GL.label("policies_in_force", False)
    ax.set_xlabel(f"{GL.cap(pol)} lost at the retired 2010 code, "
                  f"{GL.period(y0, y1)} (policies)")
    ax.set_ylabel(f"{GL.cap(pol)} gained at its 2020 successors, "
                  f"{GL.period(y0, y1)} (policies)")
    ax.set_title("Retired 2010 Tract Codes: Policies Lost at the Code and "
                 "Gained at its Successors")
    ax.legend(loc="upper left", fontsize=9)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(allow_dirty: bool = False) -> None:
    import duckdb
    import core_geo
    import core_io

    started = time.time()
    core_io.require_primary_run(SCRIPT)
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty, SCRIPT)
    c09 = core_io.load_sibling("09c_FIAR_response_link.py", "_c20_09c")
    th = core_io.load_sibling("10_SQ2_threshold.py", "_c20_10")
    y0, y1 = c09.OUTCOME_YEARS

    proc = os.path.join(BASE_DIR, c09.PROCESSED_DATA_DIR)
    raw = os.path.join(BASE_DIR, c09.RAW_DATA_DIR)
    nfip = os.path.join(proc, c09.NFIP_ANALYSIS_FILENAME)
    fiar_path = os.path.join(proc, c09.FIAR_TRACT_FILENAME_TMPL.format(year=y0))
    xw = os.path.join(raw, c09.CROSSWALK_FILENAME)
    ctrel = os.path.join(raw, c09.CT_RELATIONSHIP_FILENAME)
    inputs = [nfip, fiar_path, xw, ctrel, GRADIENT_PATH]
    missing = [p for p in inputs if not os.path.exists(p)]
    if missing:
        raise FileNotFoundError(f"missing input(s): {missing}")

    print(f"Snapshots {c09._MATCH.in_force_snapshot_date(y0)} and "
          f"{c09._MATCH.in_force_snapshot_date(y1)}; in force = 07.in_force_predicate")

    # --- geography -------------------------------------------------------
    rel = core_geo._load_relationship(xw)[["GEOID_TRACT_10", "GEOID_TRACT_20"]].copy()
    rel["GEOID_TRACT_20"], _ = core_geo.harmonize_ct_tracts(rel["GEOID_TRACT_20"], xw, ctrel)
    codes20, rescue = code_sets(rel)
    topo = core_geo.classify_vintage_topology(xw, ctrel)
    succ = successor_lists(topo)
    tlook = topo.set_index("legacy_fips11")

    # --- aggregates and 09c's panel -------------------------------------
    con = duckdb.connect()
    try:
        agg = {y: _aggregate(con, c09, nfip, y, xw, ctrel) for y in (y0, y1)}
    finally:
        con.close()
    panel, _ = c09.build_link_panel(proc, xw, ctrel)

    grad = pd.read_csv(GRADIENT_PATH)
    g = grad[(grad["outcome"] == "CER") & (grad["scope"] == "NATIONAL")
             & (grad["fiar_definition"] == "CBO")]
    panel_check = {"panel_n_rebuilt": int(len(panel)),
                   "panel_n_committed_gradient": int(g["n_tracts"].sum()),
                   "panel_policies_rebuilt": float(panel["n_policies"].sum()),
                   "panel_policies_committed_gradient": float(g["n_policies"].sum())}
    print(f"Panel check: {panel_check}")
    if panel_check["panel_n_rebuilt"] != panel_check["panel_n_committed_gradient"]:
        raise SystemExit(
            f"STOP: rebuilt 09c panel has {len(panel):,} tracts, the committed "
            f"fiar_response_gradient.csv CER rows {int(g['n_tracts'].sum()):,}. "
            "Nothing written.")

    fiar = pd.read_parquet(fiar_path)
    keep = [c for c in ("fips11", "income_vintage_rescued", "vintage_topology")
            if c in fiar.columns]
    fiar = fiar[keep].copy()
    fiar["fips11"] = fiar["fips11"].astype(str).str.zfill(11)
    panel = panel.merge(fiar, on="fips11", how="left", validate="one_to_one")
    panel["state_fips"] = panel["fips11"].str[:2]
    panel_codes = set(panel["fips11"])

    # --- A: code population ---------------------------------------------
    rows_a = []
    pol_by_class = {}
    for y in (y0, y1):
        a = agg[y].reset_index()
        a["code_class"] = classify_codes(a["fips11"], codes20, rescue).to_numpy()
        tot = float(a["n_policies"].sum())
        for cls in (CLASS_VALID, CLASS_RESCUE, CLASS_UNMATCHED):
            s = a[a["code_class"] == cls]
            n_pol = float(s["n_policies"].sum())
            pol_by_class[(y, cls)] = n_pol
            rows_a.append({"year": y, "snapshot_date": c09._MATCH.in_force_snapshot_date(y),
                           "code_class": cls, "n_codes": int(len(s)), "n_policies": n_pol,
                           "share_of_policies": n_pol / tot if tot else np.nan,
                           "n_codes_in_panel_2023": int(s["fips11"].isin(panel_codes).sum()),
                           "n_policies_change_from_2023": (
                               n_pol - pol_by_class[(y0, cls)] if y == y1 else np.nan)})
    tab_a = pd.DataFrame(rows_a)

    # --- B: rescue units --------------------------------------------------
    n0, n1 = agg[y0]["n_policies"], agg[y1]["n_policies"]
    carrying = rescue & (set(n0.index[n0 > 0]) | set(n1.index[n1 > 0]))
    tab_b = rescue_unit_table(carrying, succ, n0, n1)
    tab_b.insert(1, "state_fips", tab_b["rescue_fips11"].str[:2])
    for col in ("vintage_topology", "is_exact_partition", "n_successors",
                "max_predecessors_per_successor"):
        tab_b[col] = tab_b["rescue_fips11"].map(tlook[col])
    tab_b["in_panel_2023"] = tab_b["rescue_fips11"].isin(panel_codes)
    ivr = panel.set_index("fips11")["income_vintage_rescued"] \
        if "income_vintage_rescued" in panel else pd.Series(dtype=object)
    tab_b["income_vintage_rescued"] = tab_b["rescue_fips11"].map(ivr)
    tab_b["in_part_c"] = tab_b["in_panel_2023"] & tab_b["is_exact_partition"].fillna(False).astype(bool)
    st = panel.set_index("fips11")["propertyState"]
    tab_b["propertyState"] = tab_b["rescue_fips11"].map(st)
    order_b = ["rescue_fips11", "state_fips", "propertyState", "vintage_topology",
               "is_exact_partition", "n_successors", "max_predecessors_per_successor",
               "successors", "in_panel_2023", "income_vintage_rescued", "in_part_c",
               "n_code_2023", "n_code_2024", "n_successors_2023", "n_successors_2024",
               "n_unit_2023", "n_unit_2024", "loss_at_code", "gain_at_successors",
               "loss_matched_pm5", "full_exit", "cer_code", "cer_unit"]
    tab_b = tab_b[order_b]

    def _summary(frame: pd.DataFrame) -> dict[str, float]:
        m = frame["loss_matched_pm5"].dropna().astype(bool)
        return {"n_codes": int(len(frame)),
                "share_loss_matched_pm5": float(m.mean()) if len(m) else np.nan,
                "share_full_exit": float(frame["full_exit"].mean()) if len(frame) else np.nan,
                "n_full_exit": int(frame["full_exit"].sum())}
    summary_b = {"all": _summary(tab_b),
                 "part_c_units": _summary(tab_b[tab_b["in_part_c"]]),
                 "not_in_panel": _summary(tab_b[~tab_b["in_panel_2023"]])}
    for t, fr in tab_b.groupby(tab_b["vintage_topology"].fillna("unmapped")):
        summary_b[f"topology_{t}"] = _summary(fr)

    # --- full exits -------------------------------------------------------
    pe = panel[panel["n_policies_y1"] == 0].copy()
    pe["code_class"] = classify_codes(pe["fips11"], codes20, rescue).to_numpy()
    bl = tab_b.set_index("rescue_fips11")
    fe_panel = pd.DataFrame({
        "fips11": pe["fips11"].to_numpy(), "code_class": pe["code_class"].to_numpy(),
        "in_panel_2023": True,
        "vintage_topology": pe["fips11"].map(tlook["vintage_topology"]).to_numpy(),
        "successors": pe["fips11"].map(bl["successors"]).to_numpy(),
        "n_2023": pe["n_policies"].to_numpy(float), "n_2024": 0.0,
        "n_successors_2023": pe["fips11"].map(bl["n_successors_2023"]).to_numpy(),
        "n_successors_2024": pe["fips11"].map(bl["n_successors_2024"]).to_numpy(),
        "propertyState": pe["propertyState"].to_numpy(),
        "regeocode_flag": pe["regeocode_flag"].to_numpy()})
    ro = tab_b[tab_b["full_exit"] & ~tab_b["in_panel_2023"]]
    fe_rest = pd.DataFrame({
        "fips11": ro["rescue_fips11"].to_numpy(), "code_class": CLASS_RESCUE,
        "in_panel_2023": False, "vintage_topology": ro["vintage_topology"].to_numpy(),
        "successors": ro["successors"].to_numpy(), "n_2023": ro["n_code_2023"].to_numpy(),
        "n_2024": 0.0, "n_successors_2023": ro["n_successors_2023"].to_numpy(),
        "n_successors_2024": ro["n_successors_2024"].to_numpy(),
        "propertyState": pd.NA, "regeocode_flag": pd.NA})
    tab_fe = pd.concat([fe_panel, fe_rest], ignore_index=True).sort_values(
        ["in_panel_2023", "fips11"], ascending=[False, True])

    # --- C: outcome effect (the exact-partition panel codes only) ---------
    c_codes = sorted(tab_b.loc[tab_b["in_part_c"], "rescue_fips11"])
    c_succ = {s for c in c_codes for s in succ.get(c, [])}
    shared = [s for s in c_succ if sum(s in succ.get(c, []) for c in c_codes) > 1]
    if shared:
        raise RuntimeError(f"exact-partition units share successors: {shared[:5]}")
    grp = pd.Series("other", index=panel.index, dtype=object)
    grp[panel["fips11"].isin(c_succ)] = "successor"
    grp[panel["fips11"].isin(c_codes)] = CLASS_RESCUE
    panel["c20_group"] = grp

    unit_rows, self_check = [], {k: 0.0 for k in OUTCOMES}
    pix = panel.set_index("fips11")
    for code in c_codes:
        members = [code] + succ.get(code, [])
        p0, p1 = pool_unit(agg[y0], members), pool_unit(agg[y1], members)
        unit_rows.append({"unit": code, "n_members": len(members), "n_2023": p0["n"],
                          **unit_outcomes(p0, p1)})
        # The pooling applied to the code alone must reproduce 09c's own values.
        own = unit_outcomes(pool_unit(agg[y0], [code]), pool_unit(agg[y1], [code]))
        for k in OUTCOMES:
            a_, b_ = own[k], float(pix.at[code, k])
            if np.isfinite(a_) or np.isfinite(b_):
                d = abs(a_ - b_) if (np.isfinite(a_) and np.isfinite(b_)) else np.inf
                self_check[k] = max(self_check[k], d)
    units = pd.DataFrame(unit_rows)
    member_codes = set(c_codes) | c_succ
    rest = panel[~panel["fips11"].isin(member_codes)]

    rows_c = []
    for k in OUTCOMES:
        for g_name, fr in (*panel.groupby("c20_group"), ("all", panel)):
            rows_c.append({"outcome": k, "panel": "09c_as_built", "group": g_name,
                           **distribution(fr[k], fr["n_policies"])})
        for g_name, v, w in (("unit", units[k], units["n_2023"]),
                             ("other", rest[k], rest["n_policies"]),
                             ("all", pd.concat([units[k], rest[k]]),
                              pd.concat([units["n_2023"], rest["n_policies"]]))):
            rows_c.append({"outcome": k, "panel": "T1_units", "group": g_name,
                           **distribution(v, w)})
    tab_c = pd.DataFrame(rows_c)

    # --- D: by state, and the SQ2 cells ----------------------------------
    rows_d = []
    for (sf, ps), fr in panel.groupby(["state_fips", "propertyState"], dropna=False):
        n = len(fr)
        nr = int((fr["c20_group"] == CLASS_RESCUE).sum())
        ns = int((fr["c20_group"] == "successor").sum())
        rows_d.append({"state_fips": sf, "propertyState": ps, "n_panel_tracts": n,
                       "n_rescue": nr, "share_rescue": nr / n,
                       "n_successor_in_panel": ns, "share_successor": ns / n})
    tab_d = pd.DataFrame(rows_d).sort_values("state_fips")

    rows_q, sq2_inputs = [], []
    for outcome in th.H3_OUTCOMES:
        for tv in th.THRESHOLD_CANDIDATES:
            for spec in (th.SPEC_BIVARIATE, th.SPEC_CENSORING):
                path = os.path.join(proc, th.THRESHOLD_H3_PANEL_TMPL.format(
                    stem=th.intermediates_stem(outcome, tv, spec)))
                row = {"outcome": outcome, "threshold_variable": tv,
                       "specification": spec, "file_present": os.path.exists(path),
                       "n_rows": np.nan, "n_rescue_found": np.nan,
                       "n_successor_found": np.nan}
                if row["file_present"]:
                    sq2_inputs.append(path)
                    f = pd.read_parquet(path, columns=["fips11"])["fips11"].astype(str).str.zfill(11)
                    row.update(n_rows=int(len(f)), n_rescue_found=int(f.isin(c_codes).sum()),
                               n_successor_found=int(f.isin(c_succ).sum()))
                rows_q.append(row)
    tab_q = pd.DataFrame(rows_q)

    # --- write --------------------------------------------------------------
    written: list[str] = []
    for df, name in ((tab_a, "c20_code_population.csv"), (tab_b, "c20_rescue_units.csv"),
                     (tab_fe, "c20_full_exit_codes.csv"), (tab_c, "c20_outcome_effect.csv"),
                     (tab_d, "c20_by_state.csv"), (tab_q, "c20_sq2_cells.csv")):
        core_io.write_table(df, OUT_TABLES, name, written, BASE_DIR)
    fig_path = os.path.join(OUT_FIGS, FIG_NAME)
    _figure(tab_b, fig_path, y0, y1)
    written.append(core_io.project_relative(fig_path, BASE_DIR))

    flag_n = int(panel["income_vintage_rescued"].fillna(False).astype(bool).sum()) \
        if "income_vintage_rescued" in panel else None
    manifest = core_io.stage_manifest(
        analysis="C20 step 1: rescue-code diagnostic (measurement only)",
        script=SCRIPT, base_dir=BASE_DIR, input_paths=inputs + sq2_inputs,
        outputs=written, runtime_seconds=time.time() - started, git=git,
        extra={
            "status": "DIAGNOSTIC - nothing here changes a result",
            "snapshot_dates": [c09._MATCH.in_force_snapshot_date(y) for y in (y0, y1)],
            "in_force_definition": "07_acs_nfip_match.in_force_predicate (via 09c)",
            "in_force_predicate": {str(y): c09._in_force_sql(y) for y in (y0, y1)},
            "counting_unit": {str(y): c09._MATCH.counting_unit_label(y) for y in (y0, y1)},
            "panel_check": panel_check,
            "rescue_definition": ("GEOID_TRACT_10 not in the CT-renamed GEOID_TRACT_20 "
                                  "set (11b.rescue_successors)"),
            "relation_type": "core_geo.classify_vintage_topology",
            "panel_rescue_codes": {
                "by_relationship_file": int(panel["fips11"].isin(rescue).sum()),
                "income_vintage_rescued_flag": flag_n,
                "part_c_exact_partition": len(c_codes)},
            "loss_matched_rule": ("|gain at successors - loss at code| <= "
                                  f"{MATCH_TOLERANCE} x code's {y0} count"),
            "rescue_unit_summary": summary_b,
            "t1_unit_definition": ("exact-partition panel rescue code plus all its 2020 "
                                   "successors, panel membership irrelevant; policies "
                                   "summed; CDI/DII means pooled by non-null counts; "
                                   "unit FIAR left open"),
            "t1_n_units": len(c_codes),
            "t1_self_check_max_abs_diff": self_check,
        })
    core_io.write_manifest(os.path.join(OUT_TABLES, MANIFEST_NAME), manifest, BASE_DIR)
    print(f"Rescue units: {summary_b['all']}")
    print(f"Part C units: {len(c_codes):,}; self-check {self_check}")
    print(f"Wrote {len(written)} outputs + manifest in {time.time() - started:.0f} s.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--allow-dirty", action="store_true")
    main(ap.parse_args().allow_dirty)
