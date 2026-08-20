"""
A40 — THE EQUITY ADAPTER, and the H6b interval comparison.

WHY AN ADAPTER EXISTS AT ALL
----------------------------
`sq3_equity_core` carries the analysis pair as MODULE CONSTANTS — `YEAR = 2024`,
`YEAR_BASE = 2023` — and spells the baseline columns with a literal `_2023`
suffix (issue EQ22-005). Every other stage in the pipeline follows
`config.YEARS`; this one does not, so a [2022, 2023] Equity block cannot be
produced by configuration alone.

WHAT THE ADAPTER DOES, AND WHAT IT REFUSES TO DO
------------------------------------------------
It REBINDS four module attributes before `build_equity_frame()` is called:

    C.PROC_DIR       -> the shadow run's data/processed
    C.SQ2_PANEL      -> that run's dyn_panel_tract.parquet
    C.NRI_ARTEFACT   -> that run's (copied, year-invariant) NRI artefact
    C.YEAR / C.YEAR_BASE -> the pair's (Y1, Y0)

and NOTHING ELSE. No estimator, no sample rule, no control set, no formula and
no registry is re-implemented: the four margins are fitted by
`sq3_changes_core.fit_change_margin`, the frozen function, and the Holm
adjustment by `sq3_equity_core.holm`.

The `_2023` suffix is deliberately NOT renamed inside the frame. It is the
frozen code's spelling for "the baseline year of this pair", and renaming it
would mean editing `sq3_changes_core.VINTAGES` — i.e. touching the model code.
The columns are relabelled in the OUTPUT instead, where every row carries an
explicit `baseline_year` and `comparison_year`.

THE ADAPTER IS NOT TRUSTED UNTIL IT REPRODUCES THE FROZEN RESULT
----------------------------------------------------------------
It is run FIRST on shadow A (the frozen 2023->2024 pair) and its four estimates
are compared against
`output/tables/sq3/h6b_changes/01_h6b_primary_margins_2023_2024.csv`. If any
effect, CI bound, p-value, tract count or county count differs beyond 1e-9, the
2022->2023 estimates are not written.

Outputs
  35_indicator_positive_control_23_24.csv
  36_pairwise_sample_registry.csv
  43_change_distribution_interval_comparison.csv
  h6b_interval_comparison.csv  (feeds figure 13 and the report)
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

SHADOW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22"
MARGINS = ("CER", "CDI", "CTU", "DII_building")
PAIRS = {"A": (2023, 2024), "B": (2022, 2023)}
FROZEN_H6B = os.path.join(A.REPO_ROOT, "output", "tables", "sq3", "h6b_changes",
                          "01_h6b_primary_margins_2023_2024.csv")


def load_cores(run: str):
    """Import the production Equity modules with the shadow run's paths bound.

    A fresh import each time: the modules hold their paths as globals, so two
    runs must not share one imported copy.
    """
    for mod in ("sq3_equity_core", "sq3_changes_core", "sq2_core", "core_geo",
                "core_io", "core_stats", "config"):
        sys.modules.pop(mod, None)
    src = os.path.join(A.REPO_ROOT, "src")
    for p in (src, A.REPO_ROOT):
        while p in sys.path:
            sys.path.remove(p)
    sys.path.insert(0, A.REPO_ROOT)
    sys.path.insert(0, src)

    import sq3_equity_core as C
    y0, y1 = PAIRS[run]
    proc = os.path.join(SHADOW, run, "data", "processed")
    C.PROC_DIR = proc
    C.SQ2_PANEL = os.path.join(proc, "dyn_panel_tract.parquet")
    C.NRI_ARTEFACT = os.path.join(proc, "nri_flood_index_tract.parquet")
    C.YEAR, C.YEAR_BASE = y1, y0

    import sq3_changes_core as CH
    return C, CH


def build(run: str):
    C, CH = load_cores(run)
    y0, y1 = PAIRS[run]
    frame = C.build_equity_frame(include_change_panel=True)
    counting = C.assert_point_in_time_counting_unit(frame)
    d = CH.build_change_frame(frame)
    return C, CH, d, counting


def fit_pair(run: str, C, CH, d: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    y0, y1 = PAIRS[run]
    rows, frames = [], {}
    for outcome in MARGINS:
        sub = CH.change_sample(d, outcome, CH.PRIMARY_VINTAGE)
        res = CH.fit_change_margin(sub, outcome, CH.PRIMARY_VINTAGE,
                                   family=f"H6b_changes_{y0}_{y1}")
        r = dict(res["row"])
        r["baseline_year"] = y0
        r["comparison_year"] = y1
        # Same relabelling as in the sample registry: the frozen code's "_2023"
        # suffix means "the baseline year of this pair".
        r["controls"] = str(r["controls"]).replace("_2023", f"_{y0}")
        r["estimand"] = (f"conditional association between the tract poverty rate "
                         f"at {y0} and the {y0}-to-{y1} change in "
                         f"{r['outcome_label']}")
        r["population"] = str(r["population"]).replace("2023", str(y0)).replace(
            "2024", str(y1)) if run == "B" else r["population"]
        r["outcome_formula"] = (str(r["outcome_formula"])
                                .replace("2023", "<Y0>").replace("2024", "<Y1>")
                                .replace("<Y0>", str(y0)).replace("<Y1>", str(y1)))
        r["interval"] = f"{y0}->{y1}"
        r["shadow_run"] = run
        rows.append(r)
        frames[outcome] = res["frame"]
    out = pd.DataFrame(rows)
    # Holm ACROSS THE FOUR MARGINS OF THIS INTERVAL, by the frozen function.
    out["p_holm_interval_diagnostic"] = C.holm(out["p_raw"].tolist())
    out["multiplicity_note"] = (
        "DIAGNOSTIC INTERVAL-SPECIFIC ADJUSTMENT. NOT PROMOTED TO THESIS "
        "MULTIPLICITY REGISTRY. It exists so the four 2022->2023 margins are "
        "read under the same rule as the frozen 2023->2024 block, not to "
        "declare a new confirmatory family.")
    return out, frames


def positive_control(a_rows: pd.DataFrame) -> pd.DataFrame:
    frozen = pd.read_csv(FROZEN_H6B)
    frozen = frozen[frozen.control_vintage == "2023_baseline"].set_index("outcome")
    checks = []
    fields = ["effect", "ci_low", "ci_high", "p_raw", "n_tracts", "n_counties",
              "coef_per_pp", "se_per_pp", "r2"]
    for _, r in a_rows.iterrows():
        f = frozen.loc[r["outcome"]]
        for fld in fields:
            a, b = float(f[fld]), float(r[fld])
            scale = max(abs(a), abs(b), 1.0)
            ok = abs(a - b) <= 1e-9 * scale
            checks.append({
                "outcome": r["outcome"], "field": fld,
                "frozen_production": a, "shadow_adapter": b,
                "abs_diff": abs(a - b), "within_1e-9_relative": ok,
                "verdict": "PASS" if ok else "FAIL"})
    df = pd.DataFrame(checks)
    df["gate"] = ("ADAPTER REPRODUCES THE FROZEN H6b BLOCK"
                  if (df.verdict == "PASS").all()
                  else "ADAPTER FAILED — 2022->2023 ESTIMATES NOT WRITTEN")
    return df


def distributions(frames_by_run: dict) -> pd.DataFrame:
    rows = []
    for run, frames in frames_by_run.items():
        y0, y1 = PAIRS[run]
        for outcome, sub in frames.items():
            s = 100.0 * sub[outcome].astype(float)
            rows.append({
                "interval": f"{y0}->{y1}", "outcome": outcome,
                "N": int(s.size), "mean": s.mean(), "median": s.median(),
                "p10": s.quantile(.10), "p25": s.quantile(.25),
                "p75": s.quantile(.75), "p90": s.quantile(.90),
                "share_gt_0_pct": 100.0 * float((s > 0).mean()),
                "share_eq_0_pct": 100.0 * float((s == 0).mean()),
                "share_lt_0_pct": 100.0 * float((s < 0).mean()),
                "unit": "percentage points",
                "positive_means": ("policy erosion" if outcome == "CER" else
                                   "coverage decline" if outcome == "CDI" else
                                   "contents coverage-share decline" if outcome == "CTU"
                                   else "building deductible increase"),
                "status": "DESCRIPTIVE ONLY — no causal attribution",
            })
    return pd.DataFrame(rows)


def sample_registry(frames_by_run: dict, d_by_run: dict) -> pd.DataFrame:
    rows = []
    for run, frames in frames_by_run.items():
        y0, y1 = PAIRS[run]
        d = d_by_run[run]
        for outcome, sub in frames.items():
            flag = ("pop_cer" if outcome == "CER" else "pop_cdidii")
            # The frozen code spells the baseline columns "_2023"; in shadow B
            # those columns hold 2022 values. Relabel for the OUTPUT only.
            cols = [c.replace("_2023", f"_{y0}") for c in
                    ("poverty_pct_2023", "log_owner_occ_sfh_2023")] + ["flood_eal"]
            n_eligible = int(d["pop_eligible"].sum())
            n_panel = int(d[flag].sum())
            n_outcome = int((d[flag] & d[outcome].notna()).sum())
            n_final = int(len(sub))
            counties = int(sub["county"].nunique())
            singleton = int((sub.groupby("county").size() == 1).sum())
            rows.append({
                "interval": f"{y0}->{y1}", "margin": outcome,
                "step_1_acs_valid_tracts": n_eligible,
                "step_2_min_policy_panel_flag": n_panel,
                "step_2_rule": ("baseline floor n_policies_Y0 >= 10 (exits kept)"
                                if outcome == "CER" else
                                "balanced floor n_policies >= 10 in BOTH years"),
                "step_3_outcome_defined": n_outcome,
                "step_4_baseline_covariates_complete": n_final,
                "baseline_covariates": " + ".join(cols),
                "final_N_tracts": n_final,
                "n_county_clusters": counties,
                "n_singleton_counties": singleton,
            })
    return pd.DataFrame(rows)


def main() -> None:
    A.ensure_dirs()
    results, frames_by_run, d_by_run, counting = {}, {}, {}, {}

    for run in ("A", "B"):
        panel = os.path.join(SHADOW, run, "data", "processed", "dyn_panel_tract.parquet")
        if not os.path.exists(panel):
            print(f"  shadow {run}: dyn_panel_tract.parquet missing — skipped")
            continue
        print(f"\n=== shadow {run}  ({PAIRS[run][0]} -> {PAIRS[run][1]}) ===")
        C, CH, d, cu = build(run)
        counting[run] = cu
        d_by_run[run] = d
        rows, frames = fit_pair(run, C, CH, d)
        results[run] = rows
        frames_by_run[run] = frames
        print(rows[["outcome", "n_tracts", "n_counties", "effect",
                    "ci_low", "ci_high", "p_raw"]].to_string(index=False))

    if "A" not in results:
        print("\n  shadow A missing — positive control cannot run.")
        return

    pc = positive_control(results["A"])
    A.write_table(pc, "35_indicator_positive_control_23_24.csv")
    gate_ok = bool((pc.verdict == "PASS").all())
    print(f"\n  ADAPTER GATE: {pc['gate'].iloc[0]}")
    if not gate_ok:
        print(pc[pc.verdict == "FAIL"].to_string(index=False))
        return

    if "B" not in results:
        print("  shadow B not available yet — interval comparison deferred.")
        return

    both = pd.concat([results["B"], results["A"]], ignore_index=True)
    both["counting_unit"] = "snapshot"
    both["interval_difference_test"] = (
        "NOT PERFORMED. The two intervals share the 2023 snapshot and largely "
        "the same tracts, so (b1 - b2) / sqrt(se1^2 + se2^2) would assume an "
        "independence the design does not have. A valid test would require "
        "joint estimation over a stacked tract-interval panel with the "
        "covariance between the two interval coefficients estimated from "
        "tract-level (county-clustered) resampling. FUTURE AUTHOR DECISION.")
    A.write_table(both, "h6b_interval_comparison.csv")

    A.write_table(distributions(frames_by_run),
                  "43_change_distribution_interval_comparison.csv")
    A.write_table(sample_registry(frames_by_run, d_by_run),
                  "36_pairwise_sample_registry.csv")

    # a compact side-by-side for the report
    piv = both.pivot_table(index="outcome", columns="interval",
                           values=["effect", "ci_low", "ci_high", "p_raw",
                                   "n_tracts"])
    print("\n  H6b poverty gradient, both intervals (per +10 pp baseline poverty):")
    print(piv.round(4).to_string())

    # frames are needed by a44 (common-sample sensitivity); keep them
    import pickle
    with open(os.path.join(A.CACHE_DIR, "h6b_frames.pkl"), "wb") as fh:
        pickle.dump({r: {k: v for k, v in f.items()}
                     for r, f in frames_by_run.items()}, fh)
    with open(os.path.join(A.CACHE_DIR, "change_frames.pkl"), "wb") as fh:
        pickle.dump(d_by_run, fh)
    print("\n  frames cached to shadow_receipts/ for the common-sample sensitivity")


if __name__ == "__main__":
    main()
