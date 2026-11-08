"""Describe how broadly the H2a policy loss is shared across counties.

The script describes the H2a result (net policy loss rate, CER) beyond its
preregistered test. It counts the tract units and counties that lost or
gained policies, the gross losses and gains behind the net change, and the
county whose exclusion moves the policy-weighted mean most, with the mean
and its county block interval without that county. The analysis is
descriptive, was added after the H2 results were known, and states no
verdict (docs/decisions_sq2.md, H2A-BREADTH).

Notes
-----
Run::

    python src/analysis/sq2_h2a_breadth.py [--allow-dirty]

Run after 10_SQ2_indicators and 10_SQ2_threshold. Under FIA_PAIR=2024_2025
the script reads and writes the pass tree.

The sample, weights, clusters, draw count and seed are H2's own: the CER
panel of 10, weighted by baseline in-force policies, with county clusters
and the bootstrap_draws and seed that 10_SQ2_indicators recorded; the
bootstrap is H2's own (sq2_core). The script first reproduces the H2 CER
mean and interval and stops if it cannot, so every number it adds describes
the tested sample.

Inputs:

data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/unit_panel_<year>_<year>.parquet
    From 07b.
output/tables/sq2/primary/h2_year_change.csv
    From 10_SQ2_indicators.

Outputs:

output/tables/sq2/diagnostics/h2a_breadth/sq2_h2a_breadth.csv
output/tables/sq2/diagnostics/h2a_breadth/sq2_h2a_breadth_manifest.json
output/tables/sq2/diagnostics/h2a_breadth/sq2_h2a_counties.csv

sq2_h2a_breadth.csv has one row with the breadth statistics and the
leave-one-county-out mean; sq2_h2a_counties.csv has one row per county,
largest influence first.
"""

from __future__ import annotations

import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# The repository root holds config.py; src/lib holds the shared modules and
# the other src/ folders hold the stages that load each other.
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT)] + [str(REPO_ROOT / "src" / folder) for folder in
                                   ("lib", "preprocessing", "analysis", "figures",
                                    "validation")]

import argparse
import os
import sys
import time

import numpy as np
import pandas as pd

BASE_DIR = os.fspath(REPO_ROOT)
import core_io  # noqa: E402
import sq2_core  # noqa: E402

SCRIPT = "src/analysis/sq2_h2a_breadth.py"
ANALYSIS_NAME = "SQ2 H2a breadth - how the net policy loss is shared across counties"
RUN_ROOT: str = core_io.run_root()

OUTCOME = "CER"
PANEL_STEM = "CER_FIAR_bivariate"
OUT_DIR_PARTS = ("output", "tables", "sq2", "diagnostics", "h2a_breadth")
SUMMARY_NAME = "sq2_h2a_breadth.csv"
COUNTIES_NAME = "sq2_h2a_counties.csv"
MANIFEST_NAME = "sq2_h2a_breadth_manifest.json"
H2_TABLE_PARTS = ("output", "tables", "sq2", "primary", sq2_core.H2_FILENAME)

#: The H2 CER mean and interval must be reproduced to this absolute tolerance.
#: Same rows, same draws; only the order of floating-point sums may differ.
REPRODUCTION_TOL = 1e-9
ROLE_NOTE = ("descriptive; added after the H2 results were known; "
             "states no verdict and changes none (H2A-BREADTH)")


def input_paths(run_root: str = RUN_ROOT) -> dict[str, str]:
    """Return the paths of the three files this script reads.

    Parameters
    ----------
    run_root : str, default RUN_ROOT
        Root under which the paths are built.

    Returns
    -------
    dict
        Paths keyed "panel" (CER panel of 10), "units" (unit panel of 07b)
        and "h2" (the H2 year-change table).
    """
    y0, y1 = sorted(core_io.run_context().years)
    processed = os.path.join(run_root, "data", "processed")
    return {
        "panel": os.path.join(
            processed, core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL.format(stem=PANEL_STEM)),
        "units": os.path.join(processed, f"unit_panel_{y0}_{y1}.parquet"),
        "h2": os.path.join(run_root, *H2_TABLE_PARTS),
    }


def stage_inputs(base_dir: str = BASE_DIR,
                 run_root: str | None = None) -> list[core_io.StageInput]:
    """Return every file this script reads, with the stage that writes it.

    Parameters
    ----------
    base_dir : str, default BASE_DIR
        Repository root; used as the root when `run_root` is None.
    run_root : str or None, optional
        Root under which the paths are built.

    Returns
    -------
    list of core_io.StageInput
        The panel (from 10_SQ2_threshold), the unit panel (from 07b) and
        the H2 table (from 10_SQ2_indicators).
    """
    paths = input_paths(run_root or base_dir)
    return [
        core_io.StageInput(path=paths["panel"], produced_by="10_SQ2_threshold.py"),
        core_io.StageInput(path=paths["units"], produced_by="07b_tract_units.py"),
        core_io.StageInput(path=paths["h2"], produced_by="10_SQ2_indicators.py"),
    ]


def load_cer_sample(panel_path: str, units_path: str) -> pd.DataFrame:
    """Load H2a's sample with its weights, later-year policies and counties.

    Parameters
    ----------
    panel_path : str
        CER panel of 10_SQ2_threshold.
    units_path : str
        Unit panel of 07b.

    Returns
    -------
    pandas.DataFrame
        One row per tract unit with unit_id, outcome, cer, weight (baseline
        policies, the H2 weight), policies_later and county.

    Raises
    ------
    ValueError
        If the panel is not a CER panel, a unit has no policy counts or
        county, or the panel's CER disagrees with the counts.
    """
    panel = pd.read_parquet(panel_path, columns=["unit_id", "outcome", "outcome_value"])
    if set(panel["outcome"]) != {OUTCOME}:
        raise ValueError(f"{panel_path} is not a {OUTCOME} panel")
    units = pd.read_parquet(units_path, columns=["unit_id", "n_policies_y0",
                                                 "n_policies_y1", "county5"])
    sample = panel.merge(units, on="unit_id", how="left", validate="one_to_one")
    if sample[["n_policies_y0", "n_policies_y1", "county5"]].isna().any().any():
        raise ValueError("a CER panel unit has no policy counts or county in the unit panel")
    implied = (sample["n_policies_y0"] - sample["n_policies_y1"]) / sample["n_policies_y0"]
    if not np.allclose(implied, sample["outcome_value"], rtol=0.0, atol=1e-12):
        raise ValueError("the panel's CER disagrees with the unit panel's policy counts")
    return sample.rename(columns={"outcome_value": "cer", "n_policies_y0": "weight",
                                  "n_policies_y1": "policies_later", "county5": "county"})


def reproduce_h2(sample: pd.DataFrame, h2_row: pd.Series) -> None:
    """Recompute the H2 CER mean and interval and stop unless they match.

    Parameters
    ----------
    sample : pandas.DataFrame
        H2a sample from `load_cer_sample`.
    h2_row : pandas.Series
        CER row of the H2 table, with mean_change, ci_low_x100, ci_high_x100,
        bootstrap_draws and seed.

    Raises
    ------
    AssertionError
        If the mean or either interval bound differs by more than
        REPRODUCTION_TOL.
    """
    v, w = sample["cer"].to_numpy(float), sample["weight"].to_numpy(float)
    point = sq2_core.h2_weighted_mean(v, w)
    boot = sq2_core.h2_cluster_bootstrap(v, w, sample["county"].to_numpy(),
                                         int(h2_row["bootstrap_draws"]), int(h2_row["seed"]))
    ours = (point, np.percentile(boot, 2.5), np.percentile(boot, 97.5))
    theirs = (h2_row["mean_change"], h2_row["ci_low_x100"] / 100, h2_row["ci_high_x100"] / 100)
    for label, a, b in zip(("mean", "CI low", "CI high"), ours, theirs, strict=True):
        if abs(a - b) > REPRODUCTION_TOL:
            raise AssertionError(f"H2 {OUTCOME} {label} not reproduced: {a!r} vs {b!r}")


def county_table(sample: pd.DataFrame) -> pd.DataFrame:
    """Build the county table with each county's leave-one-out mean.

    Parameters
    ----------
    sample : pandas.DataFrame
        H2a sample from `load_cer_sample`.

    Returns
    -------
    pandas.DataFrame
        One row per county with units, policies_baseline, net_loss,
        loss_rate, mean_without_county and influence, sorted by absolute
        influence, largest first.

    Notes
    -----
    Because the H2 weight is the baseline count, the policy-weighted mean
    CER without a county equals the aggregate loss rate of the remaining
    counties, so no re-weighting is needed.
    """
    counties = (sample.assign(net_loss=sample["weight"] - sample["policies_later"])
                .groupby("county", as_index=False)
                .agg(units=("unit_id", "size"), policies_baseline=("weight", "sum"),
                     net_loss=("net_loss", "sum")))
    total_w, total_loss = counties["policies_baseline"].sum(), counties["net_loss"].sum()
    counties["loss_rate"] = counties["net_loss"] / counties["policies_baseline"]
    counties["mean_without_county"] = ((total_loss - counties["net_loss"])
                                       / (total_w - counties["policies_baseline"]))
    counties["influence"] = counties["mean_without_county"] - total_loss / total_w
    order = counties["influence"].abs().sort_values(ascending=False).index
    return counties.loc[order].reset_index(drop=True)


def breadth_summary(sample: pd.DataFrame, counties: pd.DataFrame,
                    h2_row: pd.Series) -> dict[str, object]:
    """Build the one-row breadth summary.

    Parameters
    ----------
    sample : pandas.DataFrame
        H2a sample from `load_cer_sample`.
    counties : pandas.DataFrame
        County table from `county_table`; its first row is the most
        influential county.
    h2_row : pandas.Series
        CER row of the H2 table.

    Returns
    -------
    dict
        Breadth over units and counties, gross flows, and the most
        influential county with the mean and its county block interval
        without it.
    """
    loss = sample["weight"] - sample["policies_later"]
    top = counties.iloc[0]
    rest = sample[sample["county"] != top["county"]]
    v, w = rest["cer"].to_numpy(float), rest["weight"].to_numpy(float)
    boot = sq2_core.h2_cluster_bootstrap(v, w, rest["county"].to_numpy(),
                                     int(h2_row["bootstrap_draws"]), int(h2_row["seed"]))
    y0, y1 = sorted(core_io.run_context().years)
    return {
        "outcome": OUTCOME, "years": f"{y0}-{y1}", "role": ROLE_NOTE,
        "n_units": len(sample), "n_counties": int(sample["county"].nunique()),
        "policies_baseline": float(sample["weight"].sum()),
        "policies_later": float(sample["policies_later"].sum()),
        "mean_change": float(h2_row["mean_change"]),
        "share_units_loss": float((loss > 0).mean()),
        "share_units_gain": float((loss < 0).mean()),
        "share_units_unchanged": float((loss == 0).mean()),
        "n_counties_loss": int((counties["net_loss"] > 0).sum()),
        "n_counties_gain": int((counties["net_loss"] < 0).sum()),
        "n_counties_unchanged": int((counties["net_loss"] == 0).sum()),
        "gross_loss_policies": float(loss[loss > 0].sum()),
        "gross_gain_policies": float(-loss[loss < 0].sum()),
        "net_loss_policies": float(loss.sum()),
        "most_influential_county": top["county"],
        "county_policies_baseline": float(top["policies_baseline"]),
        "county_net_loss": float(top["net_loss"]),
        "county_loss_rate": float(top["loss_rate"]),
        "mean_change_without_county": sq2_core.h2_weighted_mean(v, w),
        "ci_low_without_county": float(np.percentile(boot, 2.5)),
        "ci_high_without_county": float(np.percentile(boot, 97.5)),
        "n_units_without_county": len(rest),
        "n_counties_without_county": int(rest["county"].nunique()),
        "bootstrap_draws": int(h2_row["bootstrap_draws"]), "seed": int(h2_row["seed"]),
    }


def report(summary: dict[str, object]) -> None:
    """Print the breadth summary to the console.

    Parameters
    ----------
    summary : dict
        Summary from `breadth_summary`.
    """
    s = summary
    print(f"\nH2a breadth, {s['years']} ({s['role']})")
    print(f"  units  : {s['n_units']:,}; lost {s['share_units_loss']:.1%}, gained "
          f"{s['share_units_gain']:.1%}, unchanged {s['share_units_unchanged']:.1%}")
    print(f"  counties: {s['n_counties']:,}; lost {s['n_counties_loss']:,}, gained "
          f"{s['n_counties_gain']:,}, unchanged {s['n_counties_unchanged']:,}")
    print(f"  policies: gross loss {s['gross_loss_policies']:,.0f}, gross gain "
          f"{s['gross_gain_policies']:,.0f}, net loss {s['net_loss_policies']:,.0f} "
          f"(mean change {s['mean_change']:.4%})")
    print(f"  most influential county {s['most_influential_county']}: net loss "
          f"{s['county_net_loss']:,.0f} of {s['county_policies_baseline']:,.0f} "
          f"({s['county_loss_rate']:.2%})")
    print(f"  without it: mean {s['mean_change_without_county']:.4%}, 95% CI "
          f"[{s['ci_low_without_county']:.4%}, {s['ci_high_without_county']:.4%}] "
          f"({s['bootstrap_draws']} county-block draws, seed {s['seed']})")


def main(allow_dirty: bool = False) -> None:
    """Reproduce H2's CER result, then write the summary, counties and manifest.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    """
    core_io.utf8_console()
    started = time.time()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty, SCRIPT)
    inputs = stage_inputs(BASE_DIR, RUN_ROOT)
    core_io.validate_inputs(inputs, BASE_DIR)
    paths = input_paths(RUN_ROOT)

    h2 = pd.read_csv(paths["h2"])
    h2_row = h2.loc[h2["outcome"] == OUTCOME].iloc[0]
    sample = load_cer_sample(paths["panel"], paths["units"])
    reproduce_h2(sample, h2_row)
    print(f"Reproduced the H2 {OUTCOME} mean and 95% CI to {REPRODUCTION_TOL:g}.")

    counties = county_table(sample)
    summary = breadth_summary(sample, counties, h2_row)
    report(summary)

    out_dir = os.path.join(RUN_ROOT, *OUT_DIR_PARTS)
    os.makedirs(out_dir, exist_ok=True)
    summary_path = os.path.join(out_dir, SUMMARY_NAME)
    counties_path = os.path.join(out_dir, COUNTIES_NAME)
    core_io.write_csv(pd.DataFrame([summary]), summary_path)
    core_io.write_csv(counties, counties_path)

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script=SCRIPT, base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs],
        outputs=[core_io.project_relative(p, BASE_DIR) for p in (summary_path, counties_path)],
        runtime_seconds=time.time() - started, git=git, seed=int(h2_row["seed"]),
        extra={**core_io.primary_reads_extra([i.path for i in inputs]),
               "role": ROLE_NOTE, "states_hypothesis_verdict": False})
    rel = core_io.write_manifest(os.path.join(out_dir, MANIFEST_NAME), manifest, BASE_DIR)
    print(f"\nWrote {core_io.project_relative(summary_path, BASE_DIR)}, "
          f"{core_io.project_relative(counties_path, BASE_DIR)} and {rel}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SQ2 H2a breadth (descriptive).")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="mark the run as deliberately dirty in the manifest; the "
                             "run is not refused. Results from such a run correspond to no "
                             "commit and must not be cited as reproducible from one.")
    main(allow_dirty=parser.parse_args().allow_dirty)
