"""
A60 — the fifteen required diagnostic figures (brief section 74).

EVERY figure carries the stamp "DIAGNOSTIC - NOT FOR THESIS REPORTING" and no
causal label. Each reads an audit table or the cached model frames; none
recomputes an estimate.
"""
from __future__ import annotations

import os
import pickle
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

STAMP = "DIAGNOSTIC - NOT FOR THESIS REPORTING"
YEARS = [2022, 2023, 2024]
C22, C23, C24 = "#4C6EF5", "#12B886", "#F08C00"
CPAIR = {"2022->2023": "#4C6EF5", "2023->2024": "#F08C00"}
MARGINS = ("CER", "CDI", "CTU", "DII_building")


def rd(name: str) -> pd.DataFrame:
    return pd.read_csv(os.path.join(A.AUDIT_DIR, name))


def finish(fig, ax_or_axes, title: str, fname: str, note: str = "") -> None:
    fig.suptitle(title, fontsize=12, fontweight="bold", y=0.975)
    fig.text(0.5, 0.925, STAMP, ha="center", va="top", fontsize=8,
             color="#C92A2A", fontweight="bold")
    # Manual wrapping, not matplotlib's wrap=True: with a multi-panel figure the
    # auto-wrapper reports a NaN text extent during layout and savefig dies with
    # "cannot convert float NaN to integer".
    n_lines = 0
    if note:
        wrapped = textwrap.fill(note, width=150)
        n_lines = len(wrapped.splitlines())
        fig.text(0.01, 0.004, wrapped, ha="left", va="bottom", fontsize=7,
                 color="#555555")
    # subplots_adjust, NOT tight_layout. On this matplotlib build tight_layout
    # on a shared-y multi-panel figure that also carries per-axes titles asks a
    # y-axis for a tick space it computes as NaN, and savefig dies with
    # "cannot convert float NaN to integer". Explicit margins avoid the
    # measurement entirely and are deterministic across figures.
    n_panels = (len(ax_or_axes) if hasattr(ax_or_axes, "__len__") else 1)
    fig.subplots_adjust(
        top=0.84, bottom=0.13 + 0.022 * n_lines,
        left=0.10 if n_panels == 1 else 0.06, right=0.98, wspace=0.14)
    out = os.path.join(A.FIG_DIR, fname)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(f"  wrote figures/{fname}")


# ---------------------------------------------------------------- 1
def fig1() -> None:
    p = rd("19_nfip_2022_snapshot_passport.csv")
    j = p[p.step.str.startswith("J")].drop_duplicates("snapshot_date")
    j = j.sort_values("snapshot_date")
    fig, ax = plt.subplots(figsize=(7, 4.5))
    bars = ax.bar([d[:4] for d in j.snapshot_date], j.value.astype(float),
                  color=[C22, C23, C24], width=.6)
    for b, v in zip(bars, j.value.astype(float)):
        ax.text(b.get_x() + b.get_width() / 2, v, f"{v:,.0f}", ha="center",
                va="bottom", fontsize=9)
    ax.set_ylabel("policies in force at 31 December")
    ax.set_ylim(0, float(j.value.astype(float).max()) * 1.15)
    ax.grid(axis="y", alpha=.3)
    finish(fig, ax, "Figure 1 — filtered thesis NFIP snapshot, 50 states + DC",
           "fig01_snapshot_counts.png",
           "counting unit = policies in force at the snapshot date, "
           "excluding records cancelled on or before it")


# ---------------------------------------------------------------- 2
def fig2() -> None:
    a = rd("10_filter_attrition_by_year.csv")
    a = a[a.filter_id != "CHECK"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 5.2), sharey=True)
    for ax, y, c in zip(axes, YEARS, [C22, C23, C24]):
        d = a[a.snapshot_year == y].copy()
        d["order"] = range(len(d))
        ax.step(d["order"], d["n_after"].astype(float), where="post", color=c, lw=2)
        ax.fill_between(d["order"], d["n_after"].astype(float), step="post",
                        alpha=.15, color=c)
        # An in-axes annotation, not set_title: on a shared-y multi-panel
        # figure this matplotlib build silently drops the titles of every panel
        # but the first (the same defect that made tight_layout raise).
        ax.text(.5, 1.02, f"{y}-12-31", transform=ax.transAxes, ha="center",
                va="bottom", fontsize=10, fontweight="bold", color=c)
        ax.set_xticks(d["order"][::3])
        ax.set_xticklabels(d["filter_id"][::3], fontsize=7)
        ax.set_xlabel("filter id (0 = structural snapshot population)")
        ax.grid(alpha=.3)
    axes[0].set_ylabel("records remaining")
    finish(fig, axes, "Figure 2 — filter attrition waterfall by snapshot year",
           "fig02_filter_attrition.png",
           "each panel applies the same 26 rules in the same order to that "
           "year's snapshot population; the endpoint equals production's count "
           "exactly (10_filter_attrition_by_year.csv, CHECK rows)")


# ---------------------------------------------------------------- 3
def fig3() -> None:
    o = rd("13_occupancy_type_transition.csv")
    d = o[o.population == "post-filter"]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    bottom = np.zeros(3)
    for code, col, lab in ((1, "#E8590C", "occupancyType 1 (legacy SFH code)"),
                           (11, "#1C7ED6", "occupancyType 11 (RR2.0 SFH code)")):
        vals = [float(d[(d.snapshot_year == y) & (d.occupancyType == code)]
                      ["share_pct"].sum()) for y in YEARS]
        ax.bar([str(y) for y in YEARS], vals, bottom=bottom, color=col, label=lab,
               width=.6)
        for i, v in enumerate(vals):
            if v > 1:
                ax.text(i, bottom[i] + v / 2, f"{v:.2f}%", ha="center",
                        va="center", fontsize=9, color="white", fontweight="bold")
        bottom += np.array(vals)
    ax.set_ylabel("share of the filtered snapshot (%)")
    ax.set_ylim(0, 108)
    ax.legend(fontsize=8, loc="lower left")
    ax.grid(axis="y", alpha=.3)
    finish(fig, ax, "Figure 3 — single-family occupancy coding by snapshot",
           "fig03_occupancy_composition.png",
           "no policy is observed switching code: these are three independent "
           "snapshots of the policy book")


# ---------------------------------------------------------------- 4
def fig4() -> None:
    r = rd("14_rating_regime_composition.csv")
    d = r[r.field == "rateMethod"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    eng = [float(d[(d.snapshot_year == y) & (d.value == "RatingEngine")]
                 ["share_pct"].sum()) for y in YEARS]
    leg = [100 - e for e in eng]
    ax.bar([str(y) for y in YEARS], eng, color="#1C7ED6", label="RatingEngine",
           width=.6)
    ax.bar([str(y) for y in YEARS], leg, bottom=eng, color="#E8590C",
           label="legacy rateMethod codes (1,2,7,8,9,A,B,E,R,S,W)", width=.6)
    for i, (e, l) in enumerate(zip(eng, leg)):
        ax.text(i, e / 2, f"{e:.2f}%", ha="center", va="center", color="white",
                fontsize=9, fontweight="bold")
        if l > 1:
            ax.text(i, e + l / 2, f"{l:.2f}%", ha="center", va="center",
                    color="white", fontsize=9, fontweight="bold")
    ax.set_ylabel("share of the filtered snapshot (%)")
    ax.set_ylim(0, 108)
    ax.legend(fontsize=8, loc="lower left")
    ax.grid(axis="y", alpha=.3)
    finish(fig, ax, "Figure 4 — rating-method composition by snapshot",
           "fig04_rating_regime.png",
           "OFFICIAL TIMELINE NOT VERIFIED IN THIS AUDIT: no FEMA rollout date "
           "is asserted and no policy is described as having switched method")


# ---------------------------------------------------------------- 5-8
def _var_panel(varname: str, title: str, fname: str, ylab: str,
               note: str) -> None:
    v = rd("15_policy_variable_comparability.csv")
    d = v[v.variable == varname].set_index("snapshot_year")
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    x = np.arange(3)
    for i, y in enumerate(YEARS):
        r = d.loc[y]
        ax.vlines(x[i], r["p10"], r["p90"], color="#868E96", lw=2)
        ax.add_patch(plt.Rectangle((x[i] - .16, r["p25"]), .32,
                                   r["p75"] - r["p25"],
                                   facecolor=[C22, C23, C24][i], alpha=.55,
                                   edgecolor="#343A40"))
        ax.hlines(r["median"], x[i] - .16, x[i] + .16, color="#212529", lw=2)
        ax.plot(x[i], r["mean"], marker="D", color="#C92A2A", ms=6, zorder=5)
        ax.text(x[i] + .22, r["mean"], f"mean {r['mean']:,.0f}", fontsize=8,
                va="center", color="#C92A2A")
    ax.set_xticks(x)
    ax.set_xticklabels([str(y) for y in YEARS])
    ax.set_ylabel(ylab)
    ax.grid(axis="y", alpha=.3)
    ax.text(.01, .98, "box = P25-P75, whisker = P10-P90, line = median, "
                      "diamond = mean", transform=ax.transAxes, fontsize=7,
            va="top", color="#555555")
    finish(fig, ax, title, fname, note)


def fig5() -> None:
    _var_panel("policyCost", "Figure 5 — premium distribution by snapshot",
               "fig05_premium.png", "policy cost ($, nominal)",
               "NOMINAL dollars of each snapshot year; no CPI adjustment is "
               "applied anywhere in this audit")


def fig6() -> None:
    v = rd("41_three_year_national_descriptives.csv")
    d = v[v.measure == "coverage per policy"].set_index("snapshot_year")
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(YEARS, [d.loc[y, "national_policy_weighted"] for y in YEARS],
            marker="o", lw=2, color="#1C7ED6", label="national, policy-weighted")
    ax.plot(YEARS, [d.loc[y, "tract_median_unweighted"] for y in YEARS],
            marker="s", lw=2, ls="--", color="#12B886",
            label="tract median, unweighted")
    for y in YEARS:
        ax.annotate(f"{d.loc[y, 'national_policy_weighted']:,.0f}",
                    (y, d.loc[y, "national_policy_weighted"]),
                    textcoords="offset points", xytext=(0, 8), ha="center",
                    fontsize=8)
    ax.set_xticks(YEARS)
    ax.set_ylabel("building + contents coverage per policy ($)")
    ax.legend(fontsize=8)
    ax.grid(alpha=.3)
    finish(fig, ax, "Figure 6 — coverage per policy by snapshot",
           "fig06_coverage_per_policy.png",
           "contents is capped at $100,000 and building at $250,000 upstream, "
           "so the combined statutory maximum is $350,000")


def fig7() -> None:
    v = rd("17_contents_2022_comparability.csv")
    d = v[v["breakdown_field"].isna()].set_index("snapshot_year")
    fig, ax = plt.subplots(figsize=(7, 4.5))
    vals = [float(d.loc[y, "share_with_contents_pct"]) for y in YEARS]
    bars = ax.bar([str(y) for y in YEARS], vals, color=[C22, C23, C24], width=.6)
    for b, v_ in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v_, f"{v_:.2f}%", ha="center",
                va="bottom", fontsize=9)
    ax.set_ylim(min(vals) - 2, max(vals) + 1.5)
    ax.set_ylabel("share of policies carrying contents coverage (%)")
    ax.grid(axis="y", alpha=.3)
    finish(fig, ax, "Figure 7 — contents coverage share by snapshot",
           "fig07_contents_share.png",
           "a COVERAGE SHARE of the observed policy book. It is not household "
           "take-up and is never called that")


def fig8() -> None:
    _var_panel("building_deductible_usd",
               "Figure 8 — building deductible per policy by snapshot",
               "fig08_building_deductible.png", "building deductible ($)",
               "the 2022 code menu includes $3,000 and $4,000 steps that are "
               "absent in 2023 and 2024 (16_deductible_2022_comparability.csv)")


# ---------------------------------------------------------------- 9-12
def figs_9_12() -> None:
    frames = pickle.load(open(os.path.join(A.CACHE_DIR, "h6b_frames.pkl"), "rb"))
    dist = rd("43_change_distribution_interval_comparison.csv")
    titles = {"CER": ("Figure 9 — coverage erosion rate", "positive = policy erosion"),
              "CDI": ("Figure 10 — coverage decline", "positive = mean coverage per policy fell"),
              "CTU": ("Figure 11 — contents coverage-share change",
                      "positive = contents coverage share fell"),
              "DII_building": ("Figure 12 — building deductible change",
                               "positive = mean building deductible rose")}
    for i, m in enumerate(MARGINS, start=9):
        title, meaning = titles[m]
        fig, ax = plt.subplots(figsize=(8, 4.8))
        for run, interval in (("B", "2022->2023"), ("A", "2023->2024")):
            # frames[run][m] is the whole estimation FRAME for that margin;
            # the outcome column inside it carries the same name.
            s = 100.0 * frames[run][m][m].astype(float)
            lo, hi = np.nanpercentile(s, [1, 99])
            ax.hist(s.clip(lo, hi), bins=90, histtype="step", lw=1.8,
                    color=CPAIR[interval], label=interval, density=True)
            med = float(s.median())
            ax.axvline(med, color=CPAIR[interval], ls="--", lw=1, alpha=.8)
        ax.axvline(0, color="#343A40", lw=1)
        r = dist[dist.outcome == m].set_index("interval")
        txt = "\n".join(
            f"{iv}:  N={int(r.loc[iv, 'N']):,}   mean={r.loc[iv, 'mean']:+.3f}   "
            f"median={r.loc[iv, 'median']:+.3f}   share>0={r.loc[iv, 'share_gt_0_pct']:.1f}%"
            for iv in ("2022->2023", "2023->2024"))
        ax.text(.02, .97, txt, transform=ax.transAxes, fontsize=8, va="top",
                family="monospace")
        ax.set_xlabel(f"{m} (percentage points) — {meaning}")
        ax.set_ylabel("density")
        ax.legend(fontsize=8, loc="upper right")
        ax.grid(alpha=.3)
        finish(fig, ax, f"{title}: {m} by interval",
               f"fig{i:02d}_{m.lower()}_intervals.png",
               "tracts trimmed to the 1st-99th percentile FOR DISPLAY ONLY; "
               "every statistic in the box is computed on the untrimmed sample. "
               "DESCRIPTIVE — no causal attribution.")


# ---------------------------------------------------------------- 13
def fig13() -> None:
    h = rd("h6b_interval_comparison.csv")
    fig, ax = plt.subplots(figsize=(9, 5))
    ys = np.arange(len(MARGINS))
    for off, interval in ((-.16, "2022->2023"), (.16, "2023->2024")):
        d = h[h.interval == interval].set_index("outcome")
        for k, m in enumerate(MARGINS):
            r = d.loc[m]
            ax.plot([r["ci_low"], r["ci_high"]], [ys[k] + off] * 2,
                    color=CPAIR[interval], lw=2.5,
                    solid_capstyle="butt")
            ax.plot(r["effect"], ys[k] + off, "o", color=CPAIR[interval], ms=7,
                    label=interval if k == 0 else None)
            ax.text(r["ci_high"], ys[k] + off, f"  {r['effect']:+.3f}", fontsize=8,
                    va="center", color=CPAIR[interval])
    ax.axvline(0, color="#343A40", lw=1)
    ax.set_yticks(ys)
    ax.set_yticklabels(MARGINS)
    ax.invert_yaxis()
    ax.set_xlabel("change in the margin per +10 percentage points of BASELINE "
                  "tract poverty (percentage points)")
    ax.legend(fontsize=8)
    ax.grid(axis="x", alpha=.3)
    finish(fig, ax, "Figure 13 — H6b poverty gradient, both intervals",
           "fig13_h6b_gradients.png",
           "PAIR-SPECIFIC samples, State FE, county-clustered 95% CIs, controls "
           "at each interval's own baseline year. DIAGNOSTIC: the 2022->2023 row "
           "is not a thesis result and enters no multiplicity family. The two "
           "intervals are NOT tested against each other — they share the 2023 "
           "snapshot and most of their tracts.")


# ---------------------------------------------------------------- 14
def fig14() -> None:
    s = rd("36_pairwise_sample_registry.csv")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    steps = ["step_1_acs_valid_tracts", "step_2_min_policy_panel_flag",
             "step_3_outcome_defined", "step_4_baseline_covariates_complete"]
    labels = ["ACS-valid\ntracts", "min-policy\npanel flag", "outcome\ndefined",
              "baseline covariates\ncomplete"]
    for ax, interval in zip(axes, ("2022->2023", "2023->2024")):
        d = s[s.interval == interval]
        for m, col in zip(MARGINS, ["#4C6EF5", "#12B886", "#F08C00", "#C92A2A"]):
            r = d[d.margin == m].iloc[0]
            ax.plot(range(4), [float(r[c]) for c in steps], marker="o", lw=2,
                    color=col, label=m)
        ax.set_xticks(range(4))
        ax.set_xticklabels(labels, fontsize=8)
        ax.text(.5, 1.02, interval, transform=ax.transAxes, ha="center",
                va="bottom", fontsize=10, fontweight="bold")
        ax.set_yscale("log")
        ax.grid(alpha=.3)
    axes[0].set_ylabel("tracts (log scale)")
    axes[0].legend(fontsize=8)
    finish(fig, axes, "Figure 14 — pair-specific sample attrition by margin",
           "fig14_sample_attrition.png",
           "CER uses the baseline floor (exits retained); CDI, CTU and "
           "DII_building the balanced floor. The four margins are deliberately "
           "NOT forced onto one intersection sample.")


# ---------------------------------------------------------------- 15
def fig15() -> None:
    r = rd("40_relative_nfip_presence_2022.csv").set_index("snapshot_year")
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    x = np.arange(3)
    for i, y in enumerate(YEARS):
        row = r.loc[y]
        ax.vlines(x[i], row["p10"], row["p90"], color="#868E96", lw=2)
        ax.add_patch(plt.Rectangle((x[i] - .16, row["p25"]), .32,
                                   row["p75"] - row["p25"],
                                   facecolor=[C22, C23, C24][i], alpha=.55,
                                   edgecolor="#343A40"))
        ax.hlines(row["median"], x[i] - .16, x[i] + .16, color="#212529", lw=2)
        ax.text(x[i] + .22, row["median"], f"median {row['median']:.4f}",
                fontsize=8, va="center")
    ax.set_xticks(x)
    ax.set_xticklabels([str(y) for y in YEARS])
    ax.set_ylabel("policies per owner-occupied single-family unit")
    ax.grid(axis="y", alpha=.3)
    finish(fig, ax,
           "Figure 15 — relative observed NFIP presence by snapshot",
           "fig15_relative_presence.png",
           "observed NFIP policy-to-owner-occupied-SFH-stock ratio. NOT a "
           "take-up, penetration or insurance rate: the denominator is broader "
           "than the population that can appear in the numerator, private cover "
           "is unobserved, and the ratio can exceed 1 (it is never clipped).")


def main() -> None:
    A.ensure_dirs()
    for f in (fig1, fig2, fig3, fig4, fig5, fig6, fig7, fig8, figs_9_12,
              fig13, fig14, fig15):
        f()
    man = pd.DataFrame([{"figure": f, "stamp": STAMP}
                        for f in sorted(os.listdir(A.FIG_DIR))
                        if f.endswith(".png")])
    A.write_table(man, "figures_manifest.csv")


if __name__ == "__main__":
    main()
