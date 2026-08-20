"""
A31 — the 2023 snapshot invariance gate, and the pair-dependence of analytical
      eligibility (brief sections 35, 36).

THE DISTINCTION THIS SCRIPT EXISTS TO MAKE
------------------------------------------
  PER-YEAR RAW SNAPSHOT IDENTITY
      the set of policies in force at 31 December 2023, and their tract-level
      aggregates, must be IDENTICAL whether 2023 was processed alongside 2022 or
      alongside 2024. Anything else is a BLOCKER: it would mean the pipeline's
      idea of "2023" depends on what it was compared with.

  PAIR-SPECIFIC ANALYTICAL ELIGIBILITY
      which tracts enter an analysis legitimately DOES depend on the pair,
      because 07's Step C retains a tract that fails its own year's
      minimum-policy floor if it clears the floor in the OTHER analysis year.
      That is by design. It is quantified, not treated as an error.

Outputs
  31_cross_year_rescue_pair_dependence.csv
  32_2023_snapshot_pair_invariance.csv
"""
from __future__ import annotations

import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A
import a03_compare as C

sys.path.insert(0, os.path.join(A.REPO_ROOT, "src"))
sys.path.insert(0, A.REPO_ROOT)
import core_io
from config import MIN_POLICIES_PER_TRACT

_M = core_io.load_sibling("07_acs_nfip_match.py", "_audit_match_a31")
SHADOW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22"


def p(run: str, name: str) -> str:
    return f"{SHADOW}/{run}/data/processed/{name}".replace("\\", "/")


def main() -> None:
    A.ensure_dirs()
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("SET threads=4")
    pred = _M.in_force_predicate(2023)
    rows: list[dict] = []

    def add(check: str, a, b, note: str = "") -> None:
        ok = (a == b)
        rows.append({"check": check, "value_in_pair_2023_2024": a,
                     "value_in_pair_2022_2023": b, "identical": ok,
                     "verdict": "PASS" if ok else "BLOCKER", "note": note})

    # ---- 1. the policy-id set of the 2023 snapshot ----------------------
    for label, path_a, path_b in (
            ("stage 00 pre-filter output", p("A", "nfip_sfh_primary.parquet"),
             p("B", "nfip_sfh_primary.parquet")),
            ("stage 03 analysis file", p("A", "nfip_sfh_analysis.parquet"),
             p("B", "nfip_sfh_analysis.parquet"))):
        n_a, n_b = (con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{q}') WHERE ({pred})").fetchone()[0]
            for q in (path_a, path_b))
        add(f"{label}: records in force at 2023-12-31", n_a, n_b)
        only_a = con.execute(f"""
            SELECT COUNT(*) FROM (
              SELECT id FROM read_parquet('{path_a}') WHERE ({pred})
              EXCEPT SELECT id FROM read_parquet('{path_b}') WHERE ({pred}))"""
                             ).fetchone()[0]
        only_b = con.execute(f"""
            SELECT COUNT(*) FROM (
              SELECT id FROM read_parquet('{path_b}') WHERE ({pred})
              EXCEPT SELECT id FROM read_parquet('{path_a}') WHERE ({pred}))"""
                             ).fetchone()[0]
        add(f"{label}: policy ids present in one pair only", 0, only_a + only_b,
            f"{only_a} only in the 2023/24 pair, {only_b} only in the 2022/23 pair")

    # ---- 2. tract-level RAW aggregates, before any pair-specific rule ---
    agg = """
        SELECT censusTract AS t, COUNT(*) AS n,
               SUM(policyCost) AS prem,
               SUM(totalBuildingInsuranceCoverage) AS covb,
               SUM(COALESCE(totalContentsInsuranceCoverage, 0)) AS covc
        FROM read_parquet('{path}') WHERE ({pred}) GROUP BY 1"""
    d_a = con.execute(agg.format(path=p("A", "nfip_sfh_analysis.parquet"), pred=pred)).df()
    d_b = con.execute(agg.format(path=p("B", "nfip_sfh_analysis.parquet"), pred=pred)).df()
    add("2023 tract aggregates: number of tracts", len(d_a), len(d_b))
    m = d_a.merge(d_b, on="t", how="outer", suffixes=("_a", "_b"), indicator=True)
    add("2023 tract aggregates: tracts present in one pair only", 0,
        int((m["_merge"] != "both").sum()))
    for col in ("n", "prem", "covb", "covc"):
        diff = float((m[f"{col}_a"].fillna(0) - m[f"{col}_b"].fillna(0)).abs().max())
        add(f"2023 tract aggregates: max |difference| in {col}", 0.0, diff)

    # ---- 3. the ACS side --------------------------------------------------
    acs = C.compare_parquet(p("A", "acs_analysis_2023.parquet"),
                            p("B", "acs_analysis_2023.parquet"),
                            "fips11", "acs_analysis_2023 across pairs", con=con)
    for _, r in acs.iterrows():
        rows.append({"check": f"ACS 2023 — {r['check']}",
                     "value_in_pair_2023_2024": r["expected_production"],
                     "value_in_pair_2022_2023": r["observed_shadow"],
                     "identical": r["verdict"] == "PASS",
                     "verdict": "PASS" if r["verdict"] == "PASS" else "BLOCKER",
                     "note": r["note"]})

    inv = pd.DataFrame(rows)
    inv["gate"] = ("SAME UNDERLYING 2023 SNAPSHOT = YES"
                   if inv["verdict"].eq("PASS").all()
                   else "BLOCKER — the 2023 snapshot depends on its pair")
    A.write_table(inv, "32_2023_snapshot_pair_invariance.csv")
    print("\n  invariance gate:", inv["gate"].iloc[0])
    bad = inv[inv.verdict != "PASS"]
    if len(bad):
        print(bad.to_string(index=False))

    # ================= 31  cross-year rescue pair dependence =============
    dep: list[dict] = []
    sc_a = pd.read_csv(p("A", "fiar_sample_counts_B19013.csv"))
    sc_b = pd.read_csv(p("B", "fiar_sample_counts_B19013.csv"))
    a23 = sc_a[sc_a.year == 2023].iloc[0]
    b23 = sc_b[sc_b.year == 2023].iloc[0]
    dep += [
        {"quantity": "2023 raw tracts (Steps A+B, no pair logic)",
         "as_Y0_in_2023_2024": int(a23.n_tracts_raw),
         "as_Y1_in_2022_2023": int(b23.n_tracts_raw),
         "difference": int(b23.n_tracts_raw - a23.n_tracts_raw),
         "kind": "PER-YEAR RAW SNAPSHOT — must be identical"},
        {"quantity": "2023 raw policies in force",
         "as_Y0_in_2023_2024": int(a23.n_policies_raw),
         "as_Y1_in_2022_2023": int(b23.n_policies_raw),
         "difference": int(b23.n_policies_raw - a23.n_policies_raw),
         "kind": "PER-YEAR RAW SNAPSHOT — must be identical"},
        {"quantity": "2023 tracts in the final SQ1 analysis sample",
         "as_Y0_in_2023_2024": int(a23.n_tracts_final),
         "as_Y1_in_2022_2023": int(b23.n_tracts_final),
         "difference": int(b23.n_tracts_final - a23.n_tracts_final),
         "kind": "PAIR-SPECIFIC ELIGIBILITY — expected to differ"},
        {"quantity": "2023 policies in the final SQ1 analysis sample",
         "as_Y0_in_2023_2024": int(a23.n_policies_final),
         "as_Y1_in_2022_2023": int(b23.n_policies_final),
         "difference": int(b23.n_policies_final - a23.n_policies_final),
         "kind": "PAIR-SPECIFIC ELIGIBILITY — expected to differ"},
    ]

    # which tracts, and why: the Step C cross-year retention rule, applied to
    # the 2023 tract aggregate against each partner year.
    part = {}
    for run, partner in (("A", 2024), ("B", 2022)):
        q = (f"SELECT censusTract AS t, COUNT(*) AS n FROM "
             f"read_parquet('{p(run, 'nfip_sfh_analysis.parquet')}') "
             f"WHERE ({_M.in_force_predicate(partner)}) GROUP BY 1")
        part[run] = con.execute(q).df()
    own23 = set(d_a.loc[d_a["n"] >= MIN_POLICIES_PER_TRACT, "t"])
    for run, partner in (("A", 2024), ("B", 2022)):
        pset = set(part[run].loc[part[run]["n"] >= MIN_POLICIES_PER_TRACT, "t"])
        rescued = pset - own23
        dep.append({
            "quantity": f"2023 tracts BELOW the {MIN_POLICIES_PER_TRACT}-policy floor "
                        f"but retained because they clear it in {partner}",
            "as_Y0_in_2023_2024": len(rescued) if run == "A" else "",
            "as_Y1_in_2022_2023": len(rescued) if run == "B" else "",
            "difference": "", "kind": "PAIR-SPECIFIC ELIGIBILITY — the rescue itself"})
    dep.append({
        "quantity": "2023 tracts clearing the floor on their own",
        "as_Y0_in_2023_2024": len(own23), "as_Y1_in_2022_2023": len(own23),
        "difference": 0, "kind": "PER-YEAR — pair-independent by construction"})

    dd = pd.DataFrame(dep)
    dd["interpretation"] = (
        "A difference in the PER-YEAR RAW rows would be a BLOCKER. A difference "
        "in the PAIR-SPECIFIC rows is the documented Step C cross-year retention "
        "(07_acs_nfip_match.compute_per_year_passing_tracts and the retention "
        "applied in main()): a tract below the floor in its own year is kept if "
        "it clears the floor in the other analysis year. 2023 therefore has a "
        "LARGER eligible set when paired with 2022 than when paired with 2024, "
        "and that is correct behaviour, not drift.")
    A.write_table(dd, "31_cross_year_rescue_pair_dependence.csv")
    print("\n", dd[["quantity", "as_Y0_in_2023_2024", "as_Y1_in_2022_2023",
                    "difference"]].to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
