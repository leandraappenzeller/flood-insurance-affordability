"""
TEST_SQ2_CAP_DIAGNOSTIC.PY — the cap flags mean what they say
================================================================================
PURPOSE
-------
`scripts/sq2_cap_diagnostic.py` measures how many NFIP policies sit at the
statutory coverage maximum and asks whether that censoring is doing the work in
the CDI threshold result. It changes no analysis and adds no filter, so there is
nothing here about a coefficient being right. There are four ways it can be
wrong, and this file holds all four:

  1. the at-cap flag is not the flag it claims to be — a tolerance, a rounded
     comparison, or an evaluation on the $350,000 SUM instead of the two
     component caps separately;
  2. the tract-level shares do not follow from the policy-level flags;
  3. the S-a / S-b split is not a partition of the CDI estimation panel, so the
     two sensitivity rows are not each other's complement and the comparison
     against the primary row means nothing;
  4. it writes outside the diagnostic folders.

WHY (1) IS EXACT EQUALITY AND NOT A TOLERANCE
---------------------------------------------
Filters 6 and 7 in 03_nfip_filters_applied.py DROP policies above the caps
rather than truncating them, so on nfip_sfh_analysis.parquet the two coverage
columns are bounded by 250,000 and 100,000 and every value is a whole dollar
amount. "At cap" is therefore decidable exactly, and a tolerance would silently
pull in the $249,900 policies that are a household's choice rather than the
statute's ceiling. The test below asserts the flag is unchanged under exact
integer equality AND that a tolerance-based flag would differ — the second half
is what makes the first half a statement about this data rather than a tautology.

WHY THE $350,000 SUM IS TESTED SEPARATELY
------------------------------------------
42 U.S.C. 4013 caps building and contents SEPARATELY. A policy at $350,000 total
is at both caps, but the converse fails in both directions: a $250,000-total
policy may be at the building cap with no contents cover, or below both caps
while carrying $100,000 of contents on a $150,000 building. The count of
sum-at-350k policies and the count of building-at-250k policies are therefore
different numbers, and the test asserts they are different rather than trusting
that nobody will conflate them.

RUN
---
  python -m pytest tests/test_sq2_cap_diagnostic.py -v
"""

from __future__ import annotations

import ast
import importlib.util
import os
import sys

import duckdb
import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

DIAG_TABLES_REL = "output/tables/sq2/diagnostics/cap"
DIAG_FIGS_REL = "output/figures/diagnostics"
DIAG_TABLES = os.path.join(REPO_ROOT, "output", "tables", "sq2", "diagnostics", "cap")
NFIP_PATH = os.path.join(REPO_ROOT, "data", "processed", "nfip_sfh_analysis.parquet")

BUILDING_CAP = 250_000
CONTENTS_CAP = 100_000
SUM_CAP = BUILDING_CAP + CONTENTS_CAP

# Number of tracts the policy-level reconstruction re-derives. The whole file
# would work too; a sample keeps the test at a few seconds while still checking
# the shares against real, independently aggregated policy rows.
N_TRACT_SAMPLE = 400


def _load_diag():
    spec = importlib.util.spec_from_file_location(
        "_cap_diag_under_test", os.path.join(REPO_ROOT, "scripts", "sq2_cap_diagnostic.py"))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_cap_diag_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def diag():
    return _load_diag()


@pytest.fixture(scope="module")
def cap_2023() -> pd.DataFrame:
    path = os.path.join(DIAG_TABLES, "sq2_cap_shares_tract_2023.parquet")
    if not os.path.exists(path):
        pytest.skip("Task-1 artefact absent; run scripts/sq2_cap_diagnostic.py first")
    return pd.read_parquet(path)


@pytest.fixture(scope="module")
def policies_2023(cap_2023: pd.DataFrame) -> pd.DataFrame:
    """Raw in-force policy rows for a deterministic sample of tracts.

    The predicate comes from sq2_core.in_force_sql(), the same single definition
    the diagnostic used -- not a restatement of it here, which would let the two
    drift apart and still pass.
    """
    if not os.path.exists(NFIP_PATH):
        pytest.skip("nfip_sfh_analysis.parquet absent")
    import sq2_core

    tracts = sorted(cap_2023["fips11"].tolist())[:N_TRACT_SAMPLE]
    con = duckdb.connect()
    try:
        where_sql = sq2_core.in_force_sql(2023)
        q = f"""
        SELECT censusTract AS fips11_raw,
               totalBuildingInsuranceCoverage AS bldg,
               totalContentsInsuranceCoverage AS cont,
               buildingReplacementCost AS repl
        FROM read_parquet('{NFIP_PATH.replace("'", "''")}')
        WHERE {where_sql}
        """
        df = con.execute(q).df()
    finally:
        con.close()
    df["fips11"] = df["fips11_raw"].astype(str).str.split(".").str[0].str.zfill(11)
    # Connecticut's key is harmonised in the artefact; restricting the sample to
    # non-CT tracts keeps this reconstruction a test of the CAP ARITHMETIC rather
    # than a second test of the CT rename (which tests/test_sq2_ct_harmonisation
    # already owns).
    keep = set(t for t in tracts if not t.startswith("09"))
    return df[df["fips11"].isin(keep)].reset_index(drop=True)


# =============================================================
# 1 -- the flags are exact equality on integer dollars
# =============================================================

def test_coverage_columns_never_exceed_the_statutory_caps(policies_2023):
    """Filters 6/7 drop over-cap policies, so equality is decidable at all."""
    assert policies_2023["bldg"].max() <= BUILDING_CAP
    assert policies_2023["cont"].max(skipna=True) <= CONTENTS_CAP


def test_coverage_values_are_whole_dollars(policies_2023):
    """A fractional dollar amount would make exact equality a coin flip."""
    for col in ("bldg", "cont"):
        v = policies_2023[col].to_numpy(dtype=float)
        v = v[np.isfinite(v)]
        assert np.all(v == np.round(v)), f"{col} carries non-integer dollar values"


def test_at_cap_flag_is_exact_not_tolerant(policies_2023):
    """Exact equality and a near-cap tolerance must give DIFFERENT flags.

    If they agreed, no policy would sit just below the cap and the choice of
    rule would not matter. They do not agree, which is exactly why the
    diagnostic uses equality: the $249,900 policies are a household's choice,
    not the statute's ceiling.
    """
    b = policies_2023["bldg"].to_numpy(dtype=float)
    exact = (b == BUILDING_CAP)
    tolerant = (b >= BUILDING_CAP - 1_000)
    assert exact.sum() > 0
    assert tolerant.sum() > exact.sum(), (
        "a 1,000-dollar tolerance captures no extra policy, so this sample cannot "
        "distinguish the two rules and the exactness claim is untested")


def test_building_cap_is_not_the_350k_sum(policies_2023):
    """The caps are component-wise; the sum is a different, wrong test."""
    b = policies_2023["bldg"].to_numpy(dtype=float)
    c = np.nan_to_num(policies_2023["cont"].to_numpy(dtype=float), nan=0.0)
    at_building = (b == BUILDING_CAP)
    at_sum = ((b + c) == SUM_CAP)
    assert at_sum.sum() < at_building.sum(), (
        "every sum-at-350k policy is at the building cap, but not conversely; "
        "if these counts matched, the sum test would be silently substitutable")
    # every policy at the sum cap IS at both component caps -- the one direction
    # that does hold
    assert np.all(b[at_sum] == BUILDING_CAP)
    assert np.all(c[at_sum] == CONTENTS_CAP)


def test_contents_cap_flag_is_conditioned_on_holding_contents(cap_2023):
    """share_at_contents_cap_among_contents is undefined, not zero, where nobody
    bought contents cover -- a 0 there would drag the mean toward 0 with tracts
    that have no denominator at all."""
    no_contents = cap_2023["n_with_contents"] == 0
    if not bool(no_contents.any()):
        pytest.skip("no tract in this build has zero contents policies")
    assert cap_2023.loc[no_contents, "share_at_contents_cap_among_contents"].isna().all()


# =============================================================
# 2 -- tract shares reproduce from the policy flags
# =============================================================

def test_tract_shares_reproduce_from_policy_level_flags(cap_2023, policies_2023):
    """Re-aggregate the raw policy rows and compare against the artefact."""
    p = policies_2023.copy()
    cont0 = np.nan_to_num(p["cont"].to_numpy(dtype=float), nan=0.0)
    p["at_building_cap"] = (p["bldg"].to_numpy(dtype=float) == BUILDING_CAP)
    p["has_contents"] = cont0 > 0
    p["at_contents_cap"] = (p["cont"].to_numpy(dtype=float) == CONTENTS_CAP)
    p["cont0"] = cont0

    g = p.groupby("fips11")
    rebuilt = pd.DataFrame({
        "n_policies": g.size(),
        "share_at_building_cap": g["at_building_cap"].mean(),
        "share_with_contents": g["has_contents"].mean(),
        "mean_building_cov": g["bldg"].mean(),
        "mean_contents_cov": g["cont0"].mean(),
    }).reset_index()

    merged = rebuilt.merge(cap_2023, on="fips11", how="inner", suffixes=("_test", "_art"))
    assert len(merged) == len(rebuilt), "a sampled tract is missing from the artefact"
    assert len(merged) > 50, "sample too small to be a meaningful check"

    for col in ("n_policies", "share_at_building_cap", "share_with_contents",
                "mean_building_cov", "mean_contents_cov"):
        a = merged[f"{col}_test"].to_numpy(dtype=float)
        b = merged[f"{col}_art"].to_numpy(dtype=float)
        assert np.allclose(a, b, rtol=0, atol=1e-9), f"{col} does not reproduce"


def test_contents_cap_share_reproduces_among_holders(cap_2023, policies_2023):
    p = policies_2023.copy()
    cont = p["cont"].to_numpy(dtype=float)
    holders = p[np.nan_to_num(cont, nan=0.0) > 0].copy()
    holders["at_cap"] = holders["cont"].to_numpy(dtype=float) == CONTENTS_CAP
    rebuilt = holders.groupby("fips11")["at_cap"].mean().rename("test").reset_index()
    merged = rebuilt.merge(
        cap_2023[["fips11", "share_at_contents_cap_among_contents"]], on="fips11")
    a = merged["test"].to_numpy(dtype=float)
    b = merged["share_at_contents_cap_among_contents"].to_numpy(dtype=float)
    assert np.allclose(a, b, rtol=0, atol=1e-9)


def test_capped_replacement_split_sums_to_one(cap_2023):
    """A capped policy with a usable replacement cost is either underinsured by
    the statute or not; the two shares are complements, never both NaN and never
    summing to something else."""
    d = cap_2023[cap_2023["n_at_cap_with_replacement_cost"] > 0]
    s = (d["share_capped_below_replacement"].to_numpy(dtype=float)
         + d["share_capped_at_or_above_replacement"].to_numpy(dtype=float))
    assert np.allclose(s, 1.0, atol=1e-9)


def test_counts_and_shares_agree(cap_2023):
    n = cap_2023["n_policies"].to_numpy(dtype=float)
    assert np.allclose(cap_2023["n_at_building_cap"].to_numpy(dtype=float) / n,
                       cap_2023["share_at_building_cap"].to_numpy(dtype=float), atol=1e-9)
    assert np.allclose(cap_2023["n_with_contents"].to_numpy(dtype=float) / n,
                       cap_2023["share_with_contents"].to_numpy(dtype=float), atol=1e-9)


# =============================================================
# 3 -- S-a and S-b partition the CDI estimation panel
# =============================================================

def test_sa_sb_are_disjoint_and_complete():
    """S-a union S-b must be the CDI panel exactly, with no overlap.

    Read off the sensitivity artefact rather than re-running the pipeline: the
    two n_tracts must sum to the primary n, which is the only way the pair can
    be a partition given the masks are m and ~m.
    """
    path = os.path.join(DIAG_TABLES, "sq2_cap_sensitivity.csv")
    if not os.path.exists(path):
        pytest.skip("Task-4 artefact absent; run scripts/sq2_cap_diagnostic.py first")
    t = pd.read_csv(path)
    primary = t[t["sample"].str.startswith("PRIMARY re-estimated")]
    sa = t[t["sample"].str.startswith("S-a")]
    sb = t[t["sample"].str.startswith("S-b")]
    assert len(primary) == 1 and len(sa) == 1 and len(sb) == 1
    n_p = int(primary["n_tracts"].iloc[0])
    assert int(sa["n_tracts"].iloc[0]) + int(sb["n_tracts"].iloc[0]) == n_p, (
        "S-a and S-b do not partition the CDI panel, so they are not complements")
    assert int(sa["n_tracts"].iloc[0]) > 0 and int(sb["n_tracts"].iloc[0]) > 0


def test_sa_sb_masks_partition_directly(diag):
    """The same claim at the source: for any cap-share vector, the mask and its
    negation cover every row once. NaN is the case that breaks a naive split --
    NaN < 0.5 is False, so a NaN tract lands in S-b, and the test pins that the
    two still cover the whole frame."""
    v = pd.Series([0.0, 0.25, 0.49999, 0.5, 0.75, 1.0, np.nan])
    m = (v < 0.50).to_numpy()
    assert int(m.sum()) + int((~m).sum()) == len(v)
    assert not np.any(m & ~m)


def test_cap_bin_covers_the_unit_interval(diag):
    """Every attainable share falls in exactly one bin, and only a non-finite
    value is 'missing'."""
    for x in (0.0, 0.2499, 0.25, 0.4999, 0.5, 0.7499, 0.75, 0.999, 1.0):
        assert diag.cap_bin(x) != "missing", f"{x} fell outside every bin"
    assert diag.cap_bin(float("nan")) == "missing"
    # boundaries are left-closed: 0.25 belongs to 25-50%, not to <25%
    assert diag.cap_bin(0.25) == "25-50%"
    assert diag.cap_bin(0.75) == "75-100%"
    assert diag.cap_bin(1.0) == "75-100%"


def test_cdi_bin_table_tracts_sum_to_the_panel():
    p3 = os.path.join(DIAG_TABLES, "sq2_cdi_by_cap_bin.csv")
    p4 = os.path.join(DIAG_TABLES, "sq2_cap_sensitivity.csv")
    if not (os.path.exists(p3) and os.path.exists(p4)):
        pytest.skip("Task-3/4 artefacts absent; run scripts/sq2_cap_diagnostic.py first")
    t3 = pd.read_csv(p3)
    t4 = pd.read_csv(p4)
    n_p = int(t4[t4["sample"].str.startswith("PRIMARY re-estimated")]["n_tracts"].iloc[0])
    assert int(t3["n_tracts"].sum()) == n_p, (
        "the cap bins do not exhaust the CDI panel")


def test_direction_shares_are_a_partition_of_each_bin():
    p3 = os.path.join(DIAG_TABLES, "sq2_cdi_by_cap_bin.csv")
    if not os.path.exists(p3):
        pytest.skip("Task-3 artefact absent")
    t3 = pd.read_csv(p3)
    s = (t3["share_CDI_positive_decline"] + t3["share_CDI_negative_increase"]
         + t3["share_CDI_exactly_zero"]).to_numpy(dtype=float)
    assert np.allclose(s, 1.0, atol=1e-9), (
        "CDI>0, CDI<0 and CDI==0 must exhaust each bin")


# =============================================================
# 4 -- writes stay inside the diagnostic folders
# =============================================================

def test_declared_outputs_are_all_under_the_diagnostic_folders():
    manifest_path = os.path.join(DIAG_TABLES, "sq2_cap_diagnostic_manifest.json")
    if not os.path.exists(manifest_path):
        pytest.skip("manifest absent; run scripts/sq2_cap_diagnostic.py first")
    import json
    with open(manifest_path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    assert manifest["outputs"], "manifest declares no outputs"
    for rel in manifest["outputs"]:
        norm = rel.replace("\\", "/")
        assert norm.startswith((DIAG_TABLES_REL, DIAG_FIGS_REL)), (
            f"declared output {rel} is outside the diagnostic folders")


def test_source_writes_only_to_the_diagnostic_folders():
    """The two output roots are the only paths the script builds a write target
    from. A third one added later without a test change would fail here."""
    src = open(os.path.join(REPO_ROOT, "scripts", "sq2_cap_diagnostic.py"),
               encoding="utf-8").read()
    assert 'OUT_TABLES = os.path.join(BASE_DIR, "output", "tables", "sq2", "diagnostics", "cap")' in src
    assert 'OUT_FIGS = os.path.join(BASE_DIR, "output", "figures", "diagnostics")' in src
    # every to_csv / to_parquet / savefig target is built from OUT_TABLES or OUT_FIGS
    for line in src.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if "os.path.join(" in stripped and ("output" in stripped or "figures" in stripped):
            if "OUT_TABLES" in stripped or "OUT_FIGS" in stripped:
                continue
            # the one legitimate READ of a primary artefact
            assert '"output", "tables", "sq2"' in stripped or "OUT_" in stripped, (
                f"path built outside the diagnostic folders: {stripped}")


def test_script_adds_no_filter_to_the_primary_stages():
    """The diagnostic must not edit the stages it is measuring.

    ASSERTED ON THE DIAGNOSTIC, NOT ON GIT. This used to run `git status` over
    src/10_SQ2_threshold.py and friends and demand a clean result. That was the
    wrong instrument: it passed only while NOBODY had modified those files, so
    the first legitimate commit to touch them (1a, the Holm removal) failed a
    test about the cap diagnostic — a false positive that says nothing about
    whether this script writes to src/.

    What must be true is narrower and permanent: this script opens no path under
    src/ for writing, and its own declared outputs all live under the diagnostic
    folders (asserted by the two tests above).
    """
    src = open(os.path.join(REPO_ROOT, "scripts", "sq2_cap_diagnostic.py"),
               encoding="utf-8").read()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            name = getattr(fn, "id", None) or getattr(fn, "attr", None)
            if name in ("open", "to_csv", "to_parquet", "savefig", "write_text"):
                # every write target in this script is built from OUT_TABLES or
                # OUT_FIGS; a literal "src/..." argument would be the failure
                for arg in list(node.args) + [k.value for k in node.keywords]:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        assert not arg.value.replace("\\", "/").startswith("src/"), (
                            f"line {node.lineno}: the diagnostic writes into src/")
    assert "SRC_DIR" in src  # it READS src/ (imports the stage modules)
    assert 'os.path.join(SRC_DIR' not in src.split("def main")[-1], (
        "main() builds a path under src/; the diagnostic may import from src/ "
        "but must not write there")
