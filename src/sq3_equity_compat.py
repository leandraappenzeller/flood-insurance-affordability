"""
SQ3_EQUITY_COMPAT.PY — the symbols the two UNCHANGED SQ3 companions still need.

WHY THIS EXISTS
---------------
Two stages must keep producing byte-identical numbers across the Equity
reconstruction, and neither is being redesigned:

  11c_SQ3_appendix_fiar_decomposition.py   the appendix FIAR decomposition
  11d_SQ3_crs_context.py / sq3_h9_core.py  the CRS institutional context

Both reached into the old `11_SQ3_equity.py` for its sample assembly, its design
helper, its run-mode path map and two NRI wiring assertions. That module has been
rebuilt around a different architecture, so the helpers they used no longer sit
where they sat. Reimplementing them inside each consumer would create the exact
drift the reconstruction removes; changing the consumers' analysis to fit the new
core would move numbers that are not in scope.

So the helpers move HERE, unchanged in behaviour, and each consumer changes one
import line and nothing else.

WHAT THIS IS NOT. It is not a second analysis layer and nothing new may be added
to it. Every function is either a verbatim relocation or a thin adapter over
`sq3_equity_core`, and each says which.

THE ONE SUBSTANTIVE NOTE. `prepare_analysis_universe()` returns the canonical
Equity frame. Its universe rule — ACS-valid tracts in the 51 analysis units,
zero-policy tracts retained — is the same rule the old `load_sample(
include_zeros=True)` applied, and it yields the same 82,386 tracts. What it also
carries now are the reconstruction's added columns (owner-occupied SFH stock,
the relative-presence ratio, the racial/ethnic shares, the 2023 panel). A
consumer that selects the columns it needs is unaffected by the additions; one
that iterates every column is not, and neither consumer does.
"""

from __future__ import annotations

import os
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_geo
import sq2_core
import sq3_equity_core as C

# ---------------------------------------------------------------------------
# Re-exports: identical objects, not copies
# ---------------------------------------------------------------------------
BASE_DIR = C.BASE_DIR
# The DATA/OUTPUT root, re-exported from the core like every other name here:
# this module is a relocation layer and must not resolve the run context a
# second time, or the two could disagree.
RUN_ROOT = C.RUN_ROOT
PROC_DIR = C.PROC_DIR
RAW_DIR = C.RAW_DIR
YEAR = C.YEAR
ols = C.ols
_frac_logit = C.frac_logit
_TERRITORY_FIPS = C.TERRITORY_FIPS
NRI_ARTEFACT = C.NRI_ARTEFACT

CROSSWALK_FILENAME: str = "tab20_tract20_tract10_natl.txt"
CT_RELATIONSHIP_FILENAME: str = core_geo.CT_RELATIONSHIP_FILENAME

FIAR_PANEL: str = os.path.join(PROC_DIR, f"fiar_tract_B19013_{YEAR}.parquet")
# Measured on this tree and asserted by the appendix before it reads an
# estimate: a different row count means the decomposition sample changed
# upstream and every number would describe a different set of tracts.
#
# RE-PINNED 2026-09-15 (T-006), 25,486 -> 25,483, by MEASUREMENT: the
# 2026-08-25 OpenFEMA v2 re-pull moved the 2024 FIAR panel by -3 tracts.
# Source: data/processed/fiar_tract_B19013_2024.parquet written by
# 09_SQ1_national.py at 1657ca7 on 2026-09-14 (sha256 76f3840a734a...),
# 25,483 rows = 25,483 non-null FIAR_median = 25,483 unique fips11 — both
# equalities the appendix asserts hold at this value.
FIAR_PANEL_EXPECTED_N: int = 25_483


def _stars(p: float) -> str:
    """Significance markers for the appendix console. Relocated verbatim."""
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""


def _design(df: pd.DataFrame, cols: "list[str]",
            state_dummies: pd.DataFrame) -> "tuple[np.ndarray, list[str]]":
    """Stack an intercept, the named columns and a caller-supplied FE block.

    The THREE-ARGUMENT legacy signature, kept because the appendix builds its own
    State dummies on its own sample. `sq3_equity_core.design` is the two-argument
    form the reconstructed stage uses and additionally guards the primary
    conditioning set; this one deliberately does not, because the appendix's
    conditioning set is its own and is not a primary Equity design.
    """
    base = df[cols].to_numpy(float)
    X = np.column_stack([np.ones(len(df)), base, state_dummies.to_numpy(float)])
    names = ["const"] + list(cols) + list(state_dummies.columns)
    return X, names


def prepare_analysis_universe() -> "tuple[pd.DataFrame, dict]":
    """(frame, info) — the canonical Equity tract frame.

    Adapter over `sq3_equity_core.build_equity_frame()`. The universe rule and
    the tract set are those of the old `load_sample(include_zeros=True)`:
    ACS-valid tracts in the 51 analysis units, zero-policy tracts retained.
    """
    df = C.build_equity_frame()
    info = {
        "universe": df.attrs.get("universe", ""),
        "n_tracts": int(len(df)),
        "n_counties": int(df["county"].nunique()),
        "n_states": int(df["state_fips"].nunique()),
        "n_nfip_positive": int(df["pop_nfip_positive"].sum()),
        "share_nfip_positive": float(df["pop_nfip_positive"].mean()),
    }
    return df, info


def load_sample(include_zeros: bool = False) -> pd.DataFrame:
    """The legacy sample accessor.

    include_zeros=True  -> the full eligible tract universe.
    include_zeros=False -> its NFIP-positive subset.

    The reconstruction expresses populations as FLAGS on one frame rather than
    as separate loads; this restores the old two-call interface over them so a
    consumer that asks for the conditional sample gets exactly the tracts it
    always got.
    """
    df = C.build_equity_frame()
    if include_zeros:
        return df
    return df[df["pop_nfip_positive"]].reset_index(drop=True)


# ---------------------------------------------------------------------------
# NRI wiring assertions — relocated verbatim
# ---------------------------------------------------------------------------
def nri_equivalence_max_diff() -> "dict[str, float]":
    """Old raw-CSV derivation vs 08's artefact, ON THE JOINED LIVE PANEL.

    The two universes differ in SIZE — 08 filters territories and invalid tracts
    — and that difference is a filter, not a disagreement, so the comparison is
    made where both are defined: the inner join.
    """
    res = C.assert_flood_eal_identity()
    return {"n_joined": float(res["n_joined"]),
            "max_abs_diff": float(res["max_abs_diff"])}


def nri_population_equivalence_max_diff() -> "dict[str, float]":
    """Raw-CSV POPULATION vs 08's artefact, on the joined live panel.

    The population counterpart of the flood-EAL check, and it exists for the
    same reason: the read moved from the raw CSV to 08's artefact, and "the
    column is the same column" is a claim that should be checked once rather
    than asserted in a comment.
    """
    con = duckdb.connect()
    nri = os.path.join(RAW_DIR, "NRI_Table_CensusTracts.csv").replace("\\", "/")
    art = NRI_ARTEFACT.replace("\\", "/")
    row = con.execute(f"""
        WITH old AS (
            SELECT lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips,
                   POPULATION AS v
            FROM read_csv_auto('{nri}', SAMPLE_SIZE=-1)
        ), new AS (
            SELECT fips11 AS fips, POPULATION AS v FROM read_parquet('{art}')
        )
        SELECT COUNT(*) AS n_joined,
               MAX(ABS(COALESCE(old.v, 0) - COALESCE(new.v, 0))) AS max_abs_diff,
               COUNT(*) FILTER (WHERE (old.v IS NULL) <> (new.v IS NULL))
                                                   AS n_null_disagreements
        FROM old JOIN new ON old.fips = new.fips
    """).df()
    con.close()
    return {"n_joined": float(row["n_joined"].iloc[0]),
            "max_abs_diff": float(row["max_abs_diff"].iloc[0]),
            "n_null_disagreements": float(row["n_null_disagreements"].iloc[0])}


def _h6_risk_controls(year: int = YEAR, suffix: str = "") -> pd.DataFrame:
    """sfha_share and prefirm_share per tract, for the *year* in-force book.

    IMPORTED, not re-implemented: `sq2_core.aggregate_outcome_year` owns these
    two definitions, including the project's single SFHA rule
    (ratedFloodZone LIKE 'A%' OR 'V%'). A copy of that SQL here would create a
    second definition of SFHA in a project that spent a whole phase
    establishing there is exactly one.

    CONNECTICUT. The aggregate is taken through the CT-harmonised wrapper, not
    the bare one. Raw NFIP `censusTract` carries Connecticut's LEGACY county
    GEOIDs (09001-09015) while the ACS side carries the 2022 planning-region
    GEOIDs (09110-09190), so against the bare aggregate the two sides of every
    Connecticut join miss each other and 282 CT tracts arrive as NaN. That is a
    GEOID-convention mismatch, not a sample-eligibility rule, so it is repaired:
    the wrapper RENAMES the key over a mapping core_geo asserts is a bijection on
    the 879 non-water CT tracts. It creates no row, drops no row and reads no
    numeric column.
    """
    con = duckdb.connect()
    nfip = os.path.join(PROC_DIR, "nfip_sfh_analysis.parquet")
    agg, ct_report = sq2_core.aggregate_outcome_year_ct_harmonised(
        con, nfip, year, True,
        os.path.join(RAW_DIR, CROSSWALK_FILENAME),
        os.path.join(RAW_DIR, CT_RELATIONSHIP_FILENAME))
    con.close()
    print(core_geo.format_ct_report(ct_report, f"risk controls {year}"))
    out = agg[["fips11", "sfha_share", "prefirm_share"]].copy()
    out["fips11"] = out["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    out = out.rename(columns={"fips11": "fips"})
    if suffix:
        out = out.rename(columns={"sfha_share": f"sfha_share{suffix}",
                                  "prefirm_share": f"prefirm_share{suffix}"})
    return out


# ---------------------------------------------------------------------------
# Run-mode paths — relocated, with the reconstructed output tree added
# ---------------------------------------------------------------------------
_VALID_RUN_MODES: tuple[str, ...] = ("smoke", "final")
SMOKE_SUBDIR: str = os.path.join("data", "processed", "smoke")
SMOKE_MASK_FLAG: str = "smoke_masked"


def resolve_run_paths(run_mode: str, base_dir: str = BASE_DIR) -> "dict[str, str]":
    """Every directory and manifest path the SQ3 companion stages WRITE.

    One definition for every companion, so a smoke run cannot land in two
    different places depending on which stage started it. INPUT paths are never
    redirected: a smoke run reads exactly what a final run reads; only the write
    side moves.
    """
    if run_mode not in _VALID_RUN_MODES:
        raise ValueError(f"run_mode must be one of {_VALID_RUN_MODES}, "
                         f"got {run_mode!r}.")
    tab = os.path.join(base_dir, "output", "tables")
    final = {
        "landscape_dir": os.path.join(tab, "sq3", "landscape"),
        "h6a_dir": os.path.join(tab, "sq3", "h6a_levels"),
        "h6b_dir": os.path.join(tab, "sq3", "h6b_changes"),
        "crs_dir": os.path.join(tab, "sq3", "crs"),
        "race_dir": os.path.join(tab, "sq3", "race"),
        "h7_dir": os.path.join(tab, "sq3", "h7_measurement"),
        "synthesis_dir": os.path.join(tab, "sq3", "synthesis"),
        "rob_dir": os.path.join(tab, "sq3", "robustness"),
        "appendix_dir": os.path.join(tab, "sq3", "appendix"),
        "tab_dir": tab,
        "log_dir": os.path.join(base_dir, "output", "logs"),
        "proc_out_dir": os.path.join(base_dir, "data", "processed"),
        "equity_manifest": os.path.join(tab, "sq3", "sq3_equity_manifest.json"),
        "robustness_manifest": os.path.join(tab, "sq3",
                                            "sq3_robustness_manifest.json"),
        "appendix_manifest": os.path.join(
            tab, "sq3", "appendix", "sq3_fiar_decomposition_manifest.json"),
    }
    if run_mode == "final":
        return final
    root = os.path.join(base_dir, SMOKE_SUBDIR)
    return {key: os.path.join(root, os.path.relpath(path, base_dir))
            for key, path in final.items()}


def apply_smoke_mask(obj, columns, run_mode: str):
    """Mask named values in a smoke run; identity in a final run.

    A smoke artefact that looks like a result IS a result to whoever reads the
    file alone, so the masked columns are blanked and the artefact is stamped.
    """
    if run_mode == "final":
        return obj
    if isinstance(obj, pd.DataFrame):
        out = obj.copy()
        for c in columns:
            if c in out.columns:
                out[c] = np.nan
        out[SMOKE_MASK_FLAG] = True
        return out
    if isinstance(obj, dict):
        out = dict(obj)
        for c in columns:
            if c in out:
                out[c] = None
        out[SMOKE_MASK_FLAG] = True
        return out
    return obj


def stage_inputs(base_dir: str) -> list:
    """The Equity stage's declared inputs, so a companion can derive its own."""
    eq = __import__("core_io").load_sibling("11_SQ3_equity.py",
                                            "_sq3_equity_for_inputs")
    return eq.stage_inputs(base_dir)
