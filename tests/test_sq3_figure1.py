"""
TEST_SQ3_FIGURE1.PY — Figure SQ3-1 draws what the locked decisions say
============================================================================
Figure SQ3-1 (`sq3_coastal_inland_state_fiar`) is the primary state-level FIAR
comparison. Its design is fixed by docs/decisions_sq3.md D-E39, D-E40 and D-E43,
and its statistical content by D-E14 … D-E20 and D-E38.

WHAT IS TESTED, AND HOW
-----------------------
Two kinds, and the split matters:

  * SOURCE tests read the drawing block out of 13_figures.py and assert
    properties of the code — that the primary column is resolved from metadata
    rather than typed in, that no benchmark line or p-value is drawn, that the
    labels and colours are the decided ones. These run everywhere and are the
    only way to hold a PNG's *construction* to account.
  * ARTEFACT tests recompute what the figure must display from the same canonical
    CSVs and check the drawing block would agree. They skip when the SQ3 stage has
    not been run in this checkout, this repository's convention for a test whose
    subject is a real output.

WHY THE BLOCK IS SLICED OUT OF main()
-------------------------------------
13_figures draws ~90 figures in one function and has no subset switch, so a test
cannot execute this figure alone without also downloading shapefiles and writing
every other PNG. The block is therefore located by its own sentinel constant
(`_SF_STEM`) and read as text. That is a weaker instrument than executing it, and
it is chosen deliberately over the alternative of duplicating the plotting code
into the test, which would test a copy rather than the figure.

RUN
---
  python -m pytest tests/test_sq3_figure1.py -v
"""

from __future__ import annotations

import importlib.util
import io
import os
import re
import sys
import tokenize

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

_FIGURES_PATH = os.path.join(_SRC, "13_figures.py")
_STEM = "sq3_coastal_inland_state_fiar"


def _figures_module():
    spec = importlib.util.spec_from_file_location("sq3_fig1_probe", _FIGURES_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sq3_fig1_probe"] = mod
    spec.loader.exec_module(mod)          # side-effect-free; see the sibling test
    return mod


FIG = _figures_module()

_SOURCE = open(_FIGURES_PATH, encoding="utf-8").read()


_CELL = "\n    # %%\n"


def _slice_block(sentinel: str, what: str) -> str:
    """From *sentinel* to the next cell marker.

    The end marker is the NEXT CELL, never a named later figure. An earlier draft
    ended SQ3-1's slice at the FL/AZ/IL banner; inserting SQ3-2 between the two
    silently widened the slice to cover it, and SQ3-1's "must not contain" guards
    began scanning a figure they were never written about. A slice bounded by
    structure survives insertion; one bounded by a neighbour's name does not.
    """
    start = _SOURCE.find(sentinel)
    assert start != -1, f"the {what} block's sentinel constant is gone"
    nxt = _SOURCE.find(_CELL, start)
    assert nxt != -1, f"could not find the end of the {what} block"
    return _SOURCE[start:nxt]


def _block_raw() -> str:
    """The SQ3-1 drawing block."""
    return _slice_block(f'_SF_STEM = "{_STEM}"', "SQ3-1")


def _block() -> str:
    """The block with COMMENTS STRIPPED.

    Necessary for exactly the reason tests/test_sq3_phase2.py's `_code_only` is:
    this block documents at length what it must NOT do — "no benchmark line",
    "state_fiar_ew_median is robustness, not this figure", "no seed here at all" —
    so a scan of the raw text matches the warning and reports the very thing it is
    checking for. The first draft of this file failed on its own comments.

    Only the tokenize half of `_code_only` is used: dropping COMMENT tokens keeps
    the original string quoting, which several assertions below match on. There
    are no docstrings inside the block to strip. `if True:` is prepended because
    the slice starts at main()'s indentation and would not tokenize alone.
    """
    src = "if True:\n" + _block_raw()
    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
            if t.type != tokenize.COMMENT]
    return tokenize.untokenize(
        [(t.type, t.string, t.start, t.end, t.line) for t in toks])


def _squash(text: str) -> str:
    """All whitespace removed, so an assertion is not hostage to untokenize spacing."""
    return re.sub(r"\s+", "", text)


def _has(needle: str, haystack: str | None = None) -> bool:
    """Is *needle* in the block, ignoring whitespace on both sides?"""
    return _squash(needle) in _squash(haystack if haystack is not None else _block())


_RESULT_DIR = os.path.join(_ROOT, "output", "tables", "sq3", "coastal_inland")
_STATES_CSV = os.path.join(_RESULT_DIR, "sq3_state_fiar.csv")
_CMP_CSV = os.path.join(_RESULT_DIR, "sq3_fiar_group_comparison.csv")

_needs_artefacts = pytest.mark.skipif(
    not (os.path.exists(_STATES_CSV) and os.path.exists(_CMP_CSV)),
    reason="SQ3 coastal/inland stage not run in this checkout")


def _primary_row() -> pd.Series:
    cmp_df = pd.read_csv(_CMP_CSV)
    hit = cmp_df[cmp_df["role"].astype(str) == "confirmatory_primary_2024"]
    assert len(hit) == 1
    return hit.iloc[0]


def _plotted() -> tuple[pd.DataFrame, str]:
    r = _primary_row()
    col = str(r["fiar_statistic"]).strip()
    d = pd.read_csv(_STATES_CSV)
    return d[d["year"] == int(r["year"])].copy(), col


# --------------------------------------------------------------------------- #
# 1-2 — registry
# --------------------------------------------------------------------------- #

def test_1_the_stem_is_registered_exactly_once():
    assert FIG.FIGURE_GROUPS[_STEM] == "sq3"
    assert sum(1 for k in FIG.FIGURE_GROUPS if k == _STEM) == 1
    # The save site is a LITERAL filename. Not cosmetic: test_figure_registry
    # expands each f-string hole to `.+`, so a site spelled f"{_SF_STEM}.png"
    # matches every registered stem and destroys the save-site accounting for the
    # whole file. The first draft of this figure did exactly that.
    assert _SOURCE.count(f'fig_path("{_STEM}.png")') == 1
    assert 'fig_path(f"{_SF_STEM}.png")' not in _SOURCE


def test_2_the_source_registry_lists_the_right_sq3_files():
    srcs = dict(FIG.FIGURE_SOURCES)[_STEM]
    paths = [p for p, _cols in srcs]
    assert "output/tables/sq3/coastal_inland/sq3_state_fiar.csv" in paths
    assert ("output/tables/sq3/coastal_inland/sq3_fiar_group_comparison.csv"
            in paths)
    assert any(p.endswith("sq3_coastal_inland_manifest.json") for p in paths)
    # It must NOT claim to read tract-level data: the figure aggregates nothing.
    for p in paths:
        assert "fiar_tract_B19013" not in p, (
            "the figure would be declaring a tract source it never opens")
        assert "dyn_panel_tract" not in p


# --------------------------------------------------------------------------- #
# 3-4 — what decides the plotted quantity
# --------------------------------------------------------------------------- #

def test_3_the_primary_column_is_resolved_from_metadata_not_hardcoded():
    """D-E14/D-E17: two weighting columns sit side by side; the role decides."""
    b = _block()
    assert "_SF_ROLE" in b
    assert _has('_sf_col = str(_sf_r["fiar_statistic"]).strip()'), (
        "the primary column must be read out of fiar_statistic")
    # the equal-tract robustness column must never be named as a plotting choice
    assert "state_fiar_ew_median" not in b, (
        "D-E17's robustness weighting is not this figure")
    # and the primary column name must not be typed in as the selector
    assert '"state_fiar_pw_median"' not in b and "'state_fiar_pw_median'" not in b, (
        "the column is hardcoded; if D-E17 were ever promoted this would draw the "
        "wrong series under the right title")


def test_4_only_the_primary_year_is_drawn():
    b = _block()
    assert _has("_SF_YEAR = 2024")
    assert _has('_sf_all["year"] == _SF_YEAR')
    assert _has('int(_sf_r["year"]) != _SF_YEAR'), (
        "the artefact's own year must be checked against the primary year")


# --------------------------------------------------------------------------- #
# 5-6 — the sample
# --------------------------------------------------------------------------- #

@_needs_artefacts
def test_5_fifty_one_state_observations():
    d, _col = _plotted()
    assert len(d) == 51
    assert d["state_abbr"].nunique() == 51


@_needs_artefacts
def test_6_the_group_split_is_31_and_20():
    d, _col = _plotted()
    counts = d["group"].value_counts().to_dict()
    assert counts["coastal_exposure"] == 31
    assert counts["no_coastal_exposure"] == 20
    r = _primary_row()
    assert int(r["n_coastal_states"]) == 31
    assert int(r["n_inland_states"]) == 20


# --------------------------------------------------------------------------- #
# 7-8 — the decided labels and colours
# --------------------------------------------------------------------------- #

def test_7_group_labels_are_exactly_the_decided_ones():
    """D-E39."""
    b = _block()
    assert '"Coastal-exposure states"' in b
    assert '"No coastal exposure"' in b
    for banned in ("Inland states", "Inland flood", "riverine", "Riverine",
                   "fluvial", "Fluvial"):
        assert banned not in b, f"D-E39 forbids the label {banned!r}"


def test_8_group_colours_are_exactly_the_decided_ones():
    """D-E40."""
    b = _block()
    assert '"#5D3A9B"' in b, "coastal-exposure violet"
    assert '"#0B7A75"' in b, "no-coastal-exposure teal"
    # the year palette must not be reused for groups
    for banned in ("#0072B2", "#E69F00", "#1d4e89", "#c1440e"):
        assert banned not in b, (
            f"{banned} carries another semantic in this file (year / the retired "
            f"pooled figure); D-E40 puts the group pair outside it")


# --------------------------------------------------------------------------- #
# 9-10 — the drawn numbers come from the canonical tables
# --------------------------------------------------------------------------- #

@_needs_artefacts
def test_9_displayed_medians_reconstruct_the_canonical_summary():
    d, col = _plotted()
    r = _primary_row()
    x = d.loc[d["group"] == "coastal_exposure", col].to_numpy(float)
    y = d.loc[d["group"] == "no_coastal_exposure", col].to_numpy(float)
    assert np.isclose(np.median(x), float(r["coastal_state_median"]), rtol=1e-12)
    assert np.isclose(np.median(y), float(r["inland_state_median"]), rtol=1e-12)
    assert np.isclose(np.median(x) - np.median(y),
                      float(r["diff_state_median_coastal_minus_inland"]),
                      rtol=1e-9, atol=1e-15)


def test_10_the_difference_and_ci_are_read_not_recomputed():
    b = _block()
    assert _has('_sf_diff = float(_sf_r["diff_state_median_coastal_minus_inland"])')
    assert _has('_sf_lo = float(_sf_r["diff_ci_lo"])')
    assert _has('_sf_hi = float(_sf_r["diff_ci_hi"])')
    # D-E25's bootstrap belongs to the stage. No resampling may happen here.
    for banned in ("default_rng", "np.random", "rng.integers", "percentile(boot",
                   "n_boot", "bootstrap("):
        assert banned not in b, (
            f"{banned!r} in the figure block: the published interval would have a "
            f"second implementation, free to disagree with it")


# --------------------------------------------------------------------------- #
# 11-14 — what must NOT be on the image
# --------------------------------------------------------------------------- #

def test_the_titles_describe_the_comparison_and_never_assert_it():
    """The approved wording, and the standing rule it implements.

    A title is the one part of a figure that gets quoted without the figure. The
    SQ3-1 title names what is compared; it must never announce what was found —
    least of all here, where the direct median difference's interval contains
    zero and a title claiming a difference would outrun the panel beneath it.
    """
    b = _block()
    assert _has(
        'f"Flood-insurance affordability by coastal-flood exposure, {_SF_YEAR}"'), (
        "the approved main title has changed")
    assert "State-level flood-insurance affordability" not in b, (
        "the superseded longer title is back; the subtitle carries 'state-level'")
    assert _has('"A   Distribution of state-level FIAR"')
    assert _has('"B   Coastal-exposure − no coastal exposure"')
    # the subtitle stays, and stays methodological rather than result-bearing
    assert "unit of observation" in b
    # no conclusion may appear in any titling call
    for phrase in ("lower", "higher", "differs", "significant", "no difference",
                   "substantially", "greater"):
        for call in ("suptitle(", "set_title("):
            idx = 0
            while True:
                i = b.find(call, idx)
                if i == -1:
                    break
                seg = b[i:b.find(")", i) + 1].lower()
                assert phrase not in seg, (
                    f"a title asserts a conclusion ({phrase!r}): {seg}")
                idx = i + 1


# --------------------------------------------------------------------------- #
# D-E41 — the superseded pooled figure is retired
# --------------------------------------------------------------------------- #

_RETIRED_STEM = "sq3_coastal_inland_fiar_comparison"


class TestPooledFigureIsRetired:
    """D-E41: the pooled FIAR figure is gone from the active pipeline.

    The point of these is asymmetric and worth stating. Removing a figure is easy
    to do ALMOST completely — a registry line left behind is a stale entry that
    reads like a live decision, and a save site left behind writes a PNG nobody
    registered. So each half is checked separately. The last test is the other
    half of the decision: the pooled ESTIMAND is untouched, and a future cleanup
    that mistook "retire the figure" for "delete the result" would fail it.
    """

    def test_the_retired_stem_is_not_in_figure_groups(self):
        assert _RETIRED_STEM not in FIG.FIGURE_GROUPS, (
            "a registry entry for a figure nothing draws reads like a live "
            "decision (D-E41)")

    def test_the_retired_stem_is_not_in_figure_sources(self):
        assert _RETIRED_STEM not in dict(FIG.FIGURE_SOURCES)

    def test_the_retired_stem_has_no_save_site(self):
        assert f'fig_path("{_RETIRED_STEM}.png")' not in _SOURCE
        assert f"{_RETIRED_STEM}.png" not in _SOURCE, (
            "a save site would write a PNG that fig_path() can no longer place, "
            "because the stem is unregistered")

    def test_its_drawing_block_and_private_helpers_are_gone(self):
        for symbol in ("_ci3_", "_CI3_", "_sq3_coastal_inland_stale_reason"):
            assert symbol not in _SOURCE, (
                f"{symbol} survived the retirement; it existed only for the "
                f"pooled figure")

    def test_the_shared_currency_guard_and_its_other_callers_survive(self):
        """Removing the wrapper must not take the procedure or its siblings."""
        for kept in ("_sq3_manifest_currency_reason",
                     "_sq3_statecomparison_stale_reason",
                     "_sq3_state_fiar_stale_reason"):
            assert kept in _SOURCE, f"{kept} is still in use and must survive"

    def test_the_replacement_is_registered_and_sourced(self):
        assert FIG.FIGURE_GROUPS[_STEM] == "sq3"
        srcs = dict(FIG.FIGURE_SOURCES)[_STEM]
        paths = [p for p, _c in srcs]
        assert "output/tables/sq3/coastal_inland/sq3_state_fiar.csv" in paths
        assert ("output/tables/sq3/coastal_inland/sq3_fiar_group_comparison.csv"
                in paths)

    def test_only_historical_references_to_the_retired_stem_remain(self):
        """A name may be mentioned; it may not be wired to anything."""
        for i, line in enumerate(_SOURCE.splitlines(), 1):
            if _RETIRED_STEM not in line:
                continue
            assert line.lstrip().startswith("#"), (
                f"13_figures.py:{i} references the retired stem outside a "
                f"comment: {line.strip()}")

    @_needs_artefacts
    def test_the_pooled_estimand_itself_was_not_deleted(self):
        """D-E41 retires a FIGURE. D-E19 keeps the quantity it drew."""
        pooled_csv = os.path.join(
            _RESULT_DIR, "fiar_coastal_inland_comparison.csv")
        assert os.path.exists(pooled_csv), (
            "the pooled result table is gone; D-E41 retires the figure only")
        d = pd.read_csv(pooled_csv)
        for col in ("pw_p50_coastal", "pw_p50_inland",
                    "pw_p50_gap_coastal_minus_inland"):
            assert col in d.columns

        # and the pooled rows in the state-level comparison table, which D-E19
        # keeps beside the inferential ones under their own role
        cmp_df = pd.read_csv(_CMP_CSV)
        pooled_rows = cmp_df[cmp_df["role"].astype(str)
                             == "pooled_policy_weighted_fiar_descriptive"]
        assert len(pooled_rows) >= 1, (
            "the descriptive pooled rows are gone from "
            "sq3_fiar_group_comparison.csv; D-E19 retains them")


def test_11_no_literature_benchmark_line():
    b = _block()
    for banned in ("CBO", "Choi", "0.8%", "1.0%", "benchmark"):
        assert banned not in b, (
            f"{banned!r} appears in the SQ3-1 block; the SQ1 FIAR benchmarks are a "
            f"different estimand and would imply a test SQ3 never ran")
    # no axvline in panel A (the only axvline allowed is panel B's zero)
    assert b.count("axvline") == 1
    assert _has("ax_sfB.axvline(0.0")


def test_12_no_pooled_fiar_value_is_plotted():
    """D-E19: the pooled group medians are a different estimand."""
    b = _block()
    for banned in ("pw_p50_coastal", "pw_p50_inland", "pooled",
                   "fiar_coastal_inland_comparison",
                   "02_fiar_distribution"):
        assert banned not in b, (
            f"{banned!r} is the POOLED estimand or its table; this figure plots "
            f"one median per state (D-E14) and must not mix the two")


def test_13_rank_biserial_is_not_sign_reversed():
    """D-E38: computation unchanged, direction always stated."""
    b = _block()
    assert "rank_biserial_r" in b
    assert not _has("-float(_sf_r['rank_biserial_r'])")
    assert not _has('-float(_sf_r["rank_biserial_r"])')
    assert "1 - " not in b.split("rank_biserial")[1][:200]
    # wherever it is reported, the direction goes with it
    assert "LOWER FIAR" in b or "lower FIAR" in b


def test_14_no_p_value_or_star_is_drawn_on_the_image():
    b = _block()
    # the only mention of the p-value is the console print, never an annotate
    for line in b.splitlines():
        s = line.strip()
        if s.startswith("#"):
            continue
        if "annotate(" in s or "set_title(" in s or "suptitle(" in s or "fig_sf.text(" in s:
            assert "mwu_p" not in s and "p_raw" not in s, (
                f"a p-value would be drawn onto the image: {s}")
        assert not re.search(r'["\']\s*\*{1,3}\s*["\']', s), (
            f"a significance star would be drawn: {s}")
    assert _has('print(f"  MWU p'), (
        "the MWU should still be reported to the console for the caption")


# --------------------------------------------------------------------------- #
# 15 — the label rule
# --------------------------------------------------------------------------- #

@_needs_artefacts
def test_15_outlier_labels_follow_the_iqr_rule():
    """Labels are the states outside their OWN group's 1.5xIQR fence."""
    d, col = _plotted()
    got = set()
    for g in ("coastal_exposure", "no_coastal_exposure"):
        v = 100.0 * d.loc[d["group"] == g, col].to_numpy(float)
        q1, q3 = np.percentile(v, [25.0, 75.0])
        iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        blk = d[d["group"] == g]
        for abbr, val in zip(blk["state_abbr"], 100.0 * blk[col].to_numpy(float)):
            if val < lo or val > hi:
                got.add(str(abbr))
    assert got == {"DC", "AK", "KY", "WV"}, (
        f"the fence rule now yields {sorted(got)}; the caption states the rule, so "
        f"a change here is a caption change, not a test change")
    # and nothing is labelled for being interesting
    for interesting in ("FL", "TX", "LA", "CA", "NY"):
        assert interesting not in got

    b = _block()
    assert _has("np.percentile(_v_sf, [25.0, 75.0])")
    assert _has("1.5 * _iqr_sf")
    for hardcoded in ('"DC"', '"AK"', '"KY"', '"WV"'):
        assert hardcoded not in b, (
            f"{hardcoded} is hardcoded as a label; the rule must be computed")


# --------------------------------------------------------------------------- #
# 16 — reproducibility
# --------------------------------------------------------------------------- #

def test_16_the_layout_jitter_is_deterministic_and_seedless():
    """Same input, same picture — with no RNG to set."""
    b = _block()
    assert "_SF_JITTER" in b and _has("def _sf_offsets")
    assert "np.argsort" in b
    for banned in ("default_rng", "np.random", "seed", "RandomState"):
        assert banned not in b, (
            f"{banned!r} in the layout: a drawing seed sitting beside this file's "
            f"bootstrap figures is one somebody eventually mistakes for a "
            f"statistical seed")


def test_16b_the_offsets_are_stable_across_calls():
    """The scheme itself, exercised directly rather than described."""
    pattern = (0.0, 0.58, -0.58, 0.29, -0.29)

    def offsets(values, amp):
        order = np.argsort(values, kind="mergesort")
        out = np.empty(len(values), dtype=float)
        for rank, idx in enumerate(order):
            out[idx] = amp * pattern[rank % len(pattern)]
        return out

    v = np.array([0.9, 0.3, 1.5, 0.7, 1.1, 0.4])
    a, b_ = offsets(v, 0.3), offsets(v, 0.3)
    assert np.array_equal(a, b_)
    # neighbours in value never share an offset
    order = np.argsort(v)
    for i in range(len(order) - 1):
        assert a[order[i]] != a[order[i + 1]]


@_needs_artefacts
def test_the_png_exists_where_the_registry_says():
    png = os.path.join(_ROOT, "output", "figures", "sq3", f"{_STEM}.png")
    if not os.path.exists(png):
        pytest.skip("figure not rendered in this checkout")
    assert FIG.FIGURE_GROUPS[_STEM] == "sq3"
    assert os.path.getsize(png) > 10_000


# =========================================================================== #
# FIGURE SQ3-2 — insurance-response indicators (CER / CDI / DII_combined)
# =========================================================================== #
# Same two-kind split as the SQ3-1 tests above: SOURCE tests read the drawing
# block (comments stripped, whitespace-insensitive) and ARTEFACT tests recompute
# what the figure must display from the canonical CSVs.
#
# The heaviest guards here are the ones about what is NOT done: no bootstrap, no
# Holm, no sign reversal. Each of those would be invisible in the rendered PNG and
# would produce a figure that looks entirely correct while contradicting the
# published tables.

_STEM2 = "sq3_coastal_inland_insurance_response"
_VALUES_CSV = os.path.join(_RESULT_DIR, "sq3_state_indicator_values.csv")
_IND_CMP_CSV = os.path.join(_RESULT_DIR, "sq3_state_indicator_comparison.csv")
_OUTCOMES = ("CER", "CDI", "DII_combined")

_needs_indicators = pytest.mark.skipif(
    not (os.path.exists(_VALUES_CSV) and os.path.exists(_IND_CMP_CSV)),
    reason="SQ3 coastal/inland stage not run in this checkout")


def _block2_raw() -> str:
    """The SQ3-2 drawing block."""
    return _slice_block(f'_SQ3B_STEM = "{_STEM2}"', "SQ3-2")


def _block2() -> str:
    """Comments stripped — see _block()'s docstring for why that is necessary."""
    src = "if True:\n" + _block2_raw()
    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
            if t.type != tokenize.COMMENT]
    return tokenize.untokenize(
        [(t.type, t.string, t.start, t.end, t.line) for t in toks])


def _has2(needle: str) -> bool:
    return _squash(needle) in _squash(_block2())


def _ind_values() -> pd.DataFrame:
    return pd.read_csv(_VALUES_CSV)


def _ind_cmp() -> pd.DataFrame:
    d = pd.read_csv(_IND_CMP_CSV)
    return d[d["role"].astype(str) == "confirmatory_focused_family"]


class TestFigureSQ32:

    # ---- registry --------------------------------------------------------
    def test_1_stem_registered_exactly_once(self):
        assert FIG.FIGURE_GROUPS[_STEM2] == "sq3"
        assert _SOURCE.count(f'fig_path("{_STEM2}.png")') == 1
        # literal, never f"{stem}.png": a dynamic hole becomes `.+` in
        # test_figure_registry and matches every figure in the file.
        assert 'fig_path(f"{_SQ3B_STEM}.png")' not in _SOURCE

    def test_2_sources_are_only_the_canonical_state_indicator_inputs(self):
        paths = [p for p, _c in dict(FIG.FIGURE_SOURCES)[_STEM2]]
        assert "output/tables/sq3/coastal_inland/sq3_state_indicator_values.csv" in paths
        assert ("output/tables/sq3/coastal_inland/sq3_state_indicator_comparison.csv"
                in paths)
        assert any(p.endswith("sq3_coastal_inland_manifest.json") for p in paths)
        for banned in ("fiar_tract_B19013", "dyn_panel_tract", "nfip_sfh_analysis",
                       "acs_analysis", "nri_flood_index", "NRI_Table"):
            assert not any(banned in p for p in paths), (
                f"{banned} is declared but never opened: the figure aggregates "
                f"nothing")

    # ---- the family ------------------------------------------------------
    @_needs_indicators
    def test_3_exactly_three_outcomes(self):
        assert set(_ind_values()["outcome"]) == set(_OUTCOMES)
        assert set(_ind_cmp()["outcome"]) == set(_OUTCOMES)
        assert _has2('_SQ3B_OUTCOMES = ("CER", "CDI", "DII_combined")')

    @_needs_indicators
    def test_4_fifty_one_states_per_outcome(self):
        d = _ind_values()
        for o in _OUTCOMES:
            assert len(d[d["outcome"] == o]) == 51
        assert len(d) == 153

    @_needs_indicators
    def test_5_group_split_is_31_20_for_every_outcome(self):
        d = _ind_values()
        for o in _OUTCOMES:
            c = d[d["outcome"] == o]["group"].value_counts().to_dict()
            assert c["coastal_exposure"] == 31
            assert c["no_coastal_exposure"] == 20

    @_needs_indicators
    def test_6_no_duplicate_state_outcome_rows(self):
        assert not _ind_values().duplicated(subset=["state_abbr", "outcome"]).any()

    # ---- what the figure must NOT compute --------------------------------
    def test_7_no_bootstrap_in_the_figure_block(self):
        """D-E25's bootstrap belongs to the stage; see also test_9's note."""
        for banned in ("default_rng", "np.random", "RandomState", "bootstrap(",
                       "n_boot", "rng.integers", "resample"):
            assert banned not in _block2(), (
                f"{banned!r} in the SQ3-2 block: the published interval would have "
                f"a second implementation")

    def test_8_no_holm_recomputation(self):
        """The word may appear — it is printed for the caption. The MACHINERY may not."""
        b = _block2()
        for banned in ("holm_pvalues", "_ind_holm", "multipletests", "fdr_",
                       "bonferroni", "argsort(p", "sort(pvals"):
            assert banned not in b, (
                f"{banned!r} suggests the correction is recomputed; it is read "
                f"from the comparison table")
        # the adjusted value is READ from its column
        assert _has2("_r['mwu_p_holm']") or _has2('_r["mwu_p_holm"]')

    def test_9_ci_comes_from_the_comparison_table(self):
        """And it MUST, for a reason specific to this artefact.

        group_median_difference_bootstrap draws integer POSITIONS into its inputs,
        and sq3_state_indicator_values.csv is stored in canonical sorted order —
        not the order the analysis held in memory. Resampling it would hand the
        same seed a different sample and yield an interval that is not the
        published one, while looking perfectly correct.
        """
        assert _has2('_lo = 100.0 * float(_r["diff_ci_lo"])')
        assert _has2('_hi = 100.0 * float(_r["diff_ci_hi"])')
        assert _has2('_d = 100.0 * float(_r["diff_state_median_coastal_minus_inland"])')

    @_needs_indicators
    def test_10_dii_combined_not_building_or_contents(self):
        d = _ind_values()
        assert "DII_combined" in set(d["outcome"])
        b = _block2()
        for demoted in ("DII_building", "DII_contents", "CTU"):
            assert demoted not in set(d["outcome"])
            # a MENTION in an error message explaining the exclusion is fine; a
            # USE as an outcome is not
            for use in (f'"{demoted}",', f"'{demoted}',", f'== "{demoted}"',
                        f'_SQ3B_LABEL["{demoted}"]'):
                assert use not in b, (
                    f"{demoted} is used as an outcome; it is an appendix quantity "
                    f"(D-E27), not a member of this family")

    # ---- sign conventions ------------------------------------------------
    def test_11_12_13_no_sign_is_reversed(self):
        """No outcome may be negated for presentation (D-E24: positive = adverse)."""
        b = _block2()
        for pattern in ("-1 *", "* -1", "-1.0 *", "* -1.0", "neg(", "np.negative"):
            assert pattern not in b, f"a sign reversal ({pattern!r}) is present"
        # the only arithmetic applied to a stored value is the ratio->percent
        # conversion, and it is positive
        assert _has2("100.0 * _gv")
        assert "-100.0" not in b

    @_needs_indicators
    def test_11b_cdi_negative_medians_are_plotted_as_negative(self):
        """Both CDI group medians are negative and must stay negative."""
        d, c = _ind_values(), _ind_cmp()
        r = c[c["outcome"] == "CDI"].iloc[0]
        assert float(r["coastal_state_median"]) < 0
        assert float(r["inland_state_median"]) < 0
        b = d[d["outcome"] == "CDI"]
        for g, col in (("coastal_exposure", "coastal_state_median"),
                       ("no_coastal_exposure", "inland_state_median")):
            m = float(np.median(b.loc[b["group"] == g, "value"].to_numpy(float)))
            assert m < 0
            assert np.isclose(m, float(r[col]), rtol=1e-12)
        # and the axis must not be inverted to make increases look positive
        assert "invert_xaxis" not in _block2()

    # ---- reference lines --------------------------------------------------
    def test_14_15_zero_lines_in_both_columns(self):
        b = _block2()
        assert _has2("axL.axvline(0.0"), "left panels need a zero reference"
        assert _has2("axR.axvline(0.0"), "right panels need a zero reference"
        # both are inside the per-outcome loop, so all three rows get them
        assert b.count("axvline") == 2

    # ---- what must not be drawn ------------------------------------------
    def test_16_17_no_pvalues_stars_or_effect_sizes_on_the_image(self):
        b = _block2()
        for line in b.splitlines():
            s = line.strip()
            if any(k in s for k in ("annotate(", "set_title(", "suptitle(",
                                    "set_xlabel(", "fig_sq3b.text(")):
                for banned in ("mwu_p", "p_holm", "rank_biserial", "p =", "p="):
                    assert banned not in s, f"{banned!r} would be drawn: {s}"
            assert not re.search(r'["\']\s*\*{1,3}\s*["\']', s), f"star: {s}"
        # they are still printed to the console, for the caption
        assert _has2("caption only, not drawn")

    # ---- labels and colours ----------------------------------------------
    def test_18_group_labels_are_exactly_the_decided_ones(self):
        b = _block2()
        assert '"Coastal-exposure states"' in b
        assert '"No coastal exposure"' in b
        for banned in ("Inland states", "Inland flood", "riverine", "Riverine",
                       "fluvial", "Fluvial"):
            assert banned not in b, f"D-E39 forbids {banned!r}"

    def test_19_group_colours_are_exactly_the_decided_ones(self):
        b = _block2()
        assert '"#5D3A9B"' in b and '"#0B7A75"' in b
        for banned in ("#0072B2", "#E69F00"):
            assert banned not in b, f"{banned} is the YEAR palette (D-E40)"

    def test_19b_the_internal_identifier_and_the_visible_label_differ(self):
        """Nomenclature only: DII_combined selects, DII displays."""
        b = _block2()
        # internal selection keeps the canonical suffix
        assert _has2('_SQ3B_OUTCOMES = ("CER", "CDI", "DII_combined")')
        # the visible label drops it
        assert _has2('"DII_combined": "Deductible increase (DII)"')
        assert '"Combined deductible increase (DII)"' not in b, (
            "the visible label must not expose the combined construction")
        # and `_combined` never reaches a drawn string
        for line in b.splitlines():
            s = line.strip()
            if any(k in s for k in ("set_title(", "annotate(", "suptitle(",
                                    "set_xlabel(", "set_yticklabels(",
                                    "fig_sq3b.text(")):
                assert "_combined" not in s, (
                    f"the internal suffix would be rendered: {s}")

    # ---- the drawn numbers -------------------------------------------------
    @_needs_indicators
    def test_20_group_medians_reconstruct_the_comparison_table(self):
        d, c = _ind_values(), _ind_cmp()
        for o in _OUTCOMES:
            b = d[d["outcome"] == o]
            r = c[c["outcome"] == o].iloc[0]
            for g, col in (("coastal_exposure", "coastal_state_median"),
                           ("no_coastal_exposure", "inland_state_median")):
                m = np.median(b.loc[b["group"] == g, "value"].to_numpy(float))
                assert np.isclose(m, float(r[col]), rtol=1e-12), o

    @_needs_indicators
    def test_21_differences_reconstruct_the_comparison_table(self):
        d, c = _ind_values(), _ind_cmp()
        for o in _OUTCOMES:
            b = d[d["outcome"] == o]
            r = c[c["outcome"] == o].iloc[0]
            x = b.loc[b["group"] == "coastal_exposure", "value"].to_numpy(float)
            y = b.loc[b["group"] == "no_coastal_exposure", "value"].to_numpy(float)
            assert np.isclose(np.median(x) - np.median(y),
                              float(r["diff_state_median_coastal_minus_inland"]),
                              rtol=1e-9, atol=1e-15), o

    @_needs_indicators
    def test_22_stored_ci_contains_its_point_estimate(self):
        c = _ind_cmp()
        for o in _OUTCOMES:
            r = c[c["outcome"] == o].iloc[0]
            lo, hi = float(r["diff_ci_lo"]), float(r["diff_ci_hi"])
            pt = float(r["diff_state_median_coastal_minus_inland"])
            assert lo <= pt <= hi, o

    def test_23_24_no_tract_source_and_no_reaggregation(self):
        """No re-aggregation. The FIAR parquet is named, but only as a yardstick.

        _sq3_manifest_currency_reason compares the manifest's recorded digest for
        fiar_tract_B19013_2024.parquet against the file on disk; the figure never
        opens it. That is the established SQ3 guard convention, so the filename
        appearing here is correct — what must be absent is any READ or any
        aggregation.
        """
        b = _block2()
        for banned in ("read_parquet", "read_csv(_PROC", "groupby", "rollup",
                       "duckdb", "pivot", "agg(", "dyn_panel", "nfip_sfh",
                       "acs_analysis"):
            assert banned not in b, (
                f"{banned!r} in the figure block: the state values are read from "
                f"the canonical artefact, never rebuilt")
        # the only parquet reference is the guard argument, and it is passed
        # straight into the staleness helper
        assert _has2("_sq3b_fiar_in = os.path.join(_PROC_DIR, "
                     '"fiar_tract_B19013_2024.parquet")')
        assert _has2("_sq3_state_indicator_stale_reason(")

    def test_25_layout_is_deterministic_and_seedless(self):
        b = _block2()
        assert "_SQ3B_JITTER" in b and _has2("def _sq3b_offsets")
        assert "np.argsort" in b
        for banned in ("seed", "default_rng", "np.random"):
            assert banned not in b

    def test_the_visible_wording_is_the_approved_wording(self):
        """The exact strings a reader sees, pinned (author wording pass).

        Text on a figure is the part that gets quoted without the figure, and it
        is the part no numeric assert can reach. Each string below was chosen for
        a reason the test records, so that a later edit has to disagree with the
        reason rather than merely with the words.
        """
        b = _block2()
        # The subtitle must not claim the RIGHT panels differ in scale: they
        # deliberately share one difference axis so the three contrasts can be
        # compared. Only the left column is outcome-specific.
        assert _has2('"One state-level outcome value per state · state = unit of "'
                     '"inference · left panels use outcome-specific x-scales"')
        assert "panels do not share an x-scale" not in b, (
            "the superseded subtitle is back; it was false of the right column")

        # The right header names the QUANTITY, not only the contrast — the panel
        # shows a difference in medians, not a difference in anything.
        assert _has2('"Median difference: coastal-exposure "'
                     '"− no coastal exposure"')

        # One sign clause per outcome, parallel in construction. CDI carries both
        # directions because every state median it holds is negative.
        assert _has2('"% change 2023–2024  ·  positive = policy count fell"')
        assert _has2('"% change 2023–2024  ·  positive = coverage fell  ·  "'
                     '"negative = coverage rose"')
        assert _has2('"% change 2023–2024  ·  positive = deductible rose"')
        for superseded in ("positive = fewer policies",
                           "positive = lower mean coverage",
                           "positive = higher mean deductible"):
            assert superseded not in b, f"superseded clause {superseded!r} is back"

    def test_titles_describe_and_never_assert_or_imply_cause(self):
        b = _block2()
        assert _has2('"Insurance-response indicators by coastal-flood exposure, '
                     '2023–2024"')
        for phrase in ("caused", "because", "reduced", "protected", "improved",
                       "significant", "led to", "drove"):
            for call in ("suptitle(", "set_title("):
                idx = 0
                while True:
                    i = b.find(call, idx)
                    if i == -1:
                        break
                    seg = b[i:b.find(")", i) + 1].lower()
                    assert phrase not in seg, f"causal/conclusive title: {seg}"
                    idx = i + 1


# =========================================================================== #
# FIGURE SQ3-3 — state premium growth
# =========================================================================== #
# The slice uses _slice_block, so this block ends at the next structural cell
# marker and adding a fourth SQ3 figure later cannot widen it (the defect that
# once let SQ3-1's guards scan SQ3-2's code).
#
# The heaviest guards are about estimand confusion, which is where this figure is
# most exposed: the SAME artefact holds the pooled premium change (+13.96% /
# +12.78%) and the secondary mean-growth statistic beside the primary median of
# per-state median-premium growth (+11.67% / +10.95%). Drawing the wrong one would
# look entirely plausible.

_STEM3 = "sq3_coastal_inland_premium_growth"
_PREMIUM_CSV = os.path.join(_RESULT_DIR, "sq3_premium_development.csv")

_needs_premium = pytest.mark.skipif(
    not os.path.exists(_PREMIUM_CSV),
    reason="SQ3 coastal/inland stage not run in this checkout")


def _block3() -> str:
    src = "if True:\n" + _slice_block(f'_SQ3C_STEM = "{_STEM3}"', "SQ3-3")
    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
            if t.type != tokenize.COMMENT]
    return tokenize.untokenize(
        [(t.type, t.string, t.start, t.end, t.line) for t in toks])


def _has3(needle: str) -> bool:
    return _squash(needle) in _squash(_block3())


def _prem() -> pd.DataFrame:
    return pd.read_csv(_PREMIUM_CSV)


def _prem_states() -> pd.DataFrame:
    d = _prem()
    return d[d["row_kind"].astype(str) == "state"]


def _prem_diff() -> pd.Series:
    d = _prem()
    hit = d[(d["row_kind"].astype(str) == "group_difference")
            & (d["metric"].astype(str) == "g_median")
            & (d["metric_role"].astype(str) == "primary")]
    assert len(hit) == 1
    return hit.iloc[0]


class TestFigureSQ33:

    # ---- 1-2 registry ----------------------------------------------------
    def test_1_stem_registered_exactly_once(self):
        assert FIG.FIGURE_GROUPS[_STEM3] == "sq3"
        assert _SOURCE.count(f'fig_path("{_STEM3}.png")') == 1
        assert 'fig_path(f"{_SQ3C_STEM}.png")' not in _SOURCE, (
            "a dynamic save site becomes `.+` in test_figure_registry and matches "
            "every figure in the file")

    def test_2_source_registry_is_the_premium_table_and_the_manifest(self):
        paths = [p for p, _c in dict(FIG.FIGURE_SOURCES)[_STEM3]]
        assert "output/tables/sq3/coastal_inland/sq3_premium_development.csv" in paths
        assert any(p.endswith("sq3_coastal_inland_manifest.json") for p in paths)
        assert len(paths) == 2, f"unexpected extra sources: {paths}"
        for banned in ("nfip_sfh_analysis", "fiar_tract_B19013", "acs_analysis",
                       "nri_flood_index", "dyn_panel_tract"):
            assert not any(banned in p for p in paths), (
                f"{banned} is declared but never opened: the premium analysis "
                f"already ran and this figure only renders it")

    # ---- 3-5 the sample --------------------------------------------------
    @_needs_premium
    def test_3_4_5_fifty_one_states_split_31_20_no_duplicates(self):
        st = _prem_states()
        assert len(st) == 51
        assert st["state_abbr"].nunique() == 51
        assert not st["state_abbr"].duplicated().any()
        c = st["group"].value_counts().to_dict()
        assert c["coastal_exposure"] == 31
        assert c["no_coastal_exposure"] == 20
        assert set(st["group"]) == {"coastal_exposure", "no_coastal_exposure"}
        assert bool(np.isfinite(st["g_median"].to_numpy(float)).all())

    # ---- 6-8 the right estimand ------------------------------------------
    def test_6_g_median_is_the_plotted_metric(self):
        assert _has3('_SQ3C_METRIC = "g_median"')
        assert _has3('_SQ3C_METRIC in _sq3c_st.columns') or _has3("_SQ3C_METRIC")

    def test_7_g_mean_is_not_plotted(self):
        """D-E30 keeps the mean descriptive; the audit found it can even reverse
        the group ordering, so it must not appear beside the median.

        The block NAMES g_mean once, in the console line that records what was
        excluded — that is the point of the line. What must be absent is any use
        of it as a column, a metric or a drawn series.
        """
        b = _block3()
        for use in ('_SQ3C_METRIC = "g_mean"', '["g_mean"]', "['g_mean']",
                    '== "g_mean"', "== 'g_mean'", 'metric"] == "g_mean"',
                    '"g_mean").to_numpy', 'st["g_mean"]'):
            assert use not in b, (
                f"{use!r}: the primary estimand is g_median and the two must "
                f"never be combined or overlaid")
        # and the metric constant is the median one
        assert _has3('_SQ3C_METRIC = "g_median"')
        # every scatter/median/annotation flows from _SQ3C_METRIC, not a literal
        assert b.count('"g_mean"') <= 1, (
            "g_mean appears more than once; the single permitted occurrence is "
            "the console line recording its exclusion")

    def test_8_pooled_rows_are_never_selected(self):
        """The pooled change (+13.96% / +12.78%) is a different estimand from the
        median of per-state growth (+11.67% / +10.95%) — about 2 pp apart."""
        b = _block3()
        for banned in ("pooled_descriptive", "pooled_median_premium_2023",
                       "pooled_median_premium_2024", "pooled_median_pct_change",
                       "pooled_mean_pct_change", "median_premium_2023",
                       "median_premium_2024"):
            assert banned not in b, (
                f"{banned!r} is read by the SQ3-3 block; pooled premium levels and "
                f"growth are a separate descriptive estimand and are not plotted")

    # ---- 9-11 the inference is read, not made ----------------------------
    def test_9_the_group_difference_row_is_selected_uniquely(self):
        assert _has3('_sq3c_all["row_kind"].astype(str) == "group_difference"')
        assert _has3('_sq3c_all["metric"].astype(str) == _SQ3C_METRIC')
        assert _has3('_sq3c_all["metric_role"].astype(str) == "primary"')
        assert _has3("len(_sq3c_diff_all) != 1")

    def test_10_difference_and_ci_are_read_from_the_table(self):
        assert _has3('_sq3c_d = 100.0 * float(_sq3c_r["diff_state_median_coastal_minus_inland"])')
        assert _has3('_sq3c_lo = 100.0 * float(_sq3c_r["diff_ci_lo"])')
        assert _has3('_sq3c_hi = 100.0 * float(_sq3c_r["diff_ci_hi"])')

    def test_11_no_bootstrap_code(self):
        for banned in ("default_rng", "RandomState", "np.random", "bootstrap(",
                       "n_boot", "rng.integers", "resample", "percentile(boot"):
            assert banned not in _block3(), (
                f"{banned!r} in the SQ3-3 block: the stored CI is the only CI")

    # ---- 12-14 D-E37: no rank test, no correction ------------------------
    def test_12_13_no_mwu_or_rank_biserial_is_computed(self):
        b = _block3()
        for banned in ("mannwhitneyu", "mwu_normal_approx", "_mwu_with_effect",
                       "rankdata", "1 - 2 * u", "rank_biserial_r ="):
            assert banned not in b, f"{banned!r}: D-E37 omits the premium rank test"
        # the columns may be READ, but only to check they are still empty
        if "mwu_U" in b:
            assert _has3("np.isfinite(float(_sq3c_r[_c3]))"), (
                "mwu columns are touched for something other than the D-E37 guard")

    def test_12b_holm_is_not_applied_to_premium(self):
        """The word appears once, in the console line stating Holm was NOT applied.

        Premium is not a fourth member of the CER/CDI/DII family (D-E24/D-E26),
        and D-E37 settled that no further premium test is run. What is banned is
        the machinery and the column, not the sentence saying neither is used.
        """
        b = _block3()
        for banned in ("_ind_holm", "holm_pvalues", "multipletests", "mwu_p_holm",
                       "fdr_", "bonferroni"):
            assert banned not in b, (
                f"{banned!r}: premium is not a fourth member of the CER/CDI/DII "
                f"Holm family (D-E24/D-E26/D-E37)")

    def test_14_no_pvalue_or_star_is_drawn(self):
        b = _block3()
        for line in b.splitlines():
            s = line.strip()
            if any(k in s for k in ("annotate(", "set_title(", "suptitle(",
                                    "set_xlabel(", "fig_sq3c.text(")):
                for banned in ("mwu_p", "p_raw", "rank_biserial", "p =", "p<", "p >"):
                    assert banned not in s, f"{banned!r} would be drawn: {s}"
            assert not re.search(r'["\']\s*\*{1,3}\s*["\']', s), f"star: {s}"

    # ---- 15-16 labels and colours ----------------------------------------
    def test_15_group_labels_are_exactly_the_decided_ones(self):
        b = _block3()
        assert '"Coastal-exposure states"' in b
        assert '"No coastal exposure"' in b
        for banned in ("Inland states", "Inland flood", "riverine", "Riverine",
                       "fluvial", "Fluvial"):
            assert banned not in b, f"D-E39 forbids {banned!r}"

    def test_16_group_colours_are_exactly_the_decided_ones(self):
        b = _block3()
        assert '"#5D3A9B"' in b and '"#0B7A75"' in b
        for banned in ("#0072B2", "#E69F00"):
            assert banned not in b, (
                f"{banned} is the YEAR palette — and this outcome IS a 2023-vs-2024 "
                f"comparison, so reusing it for groups is the worst possible place")

    # ---- 17-18 units ------------------------------------------------------
    def test_17_panel_a_is_percent(self):
        assert _has3('"Change in state median policy premium, 2023–2024 (%)"')

    def test_18_panel_b_is_percentage_points(self):
        assert _has3('"Coastal-exposure − no coastal exposure (percentage points)"')
        b = _block3()
        # the difference annotation says pp, never %
        assert _has3('f"{_c_d_txt} pp"')
        assert 'f"{_c_d_txt}%"' not in b, (
            "a difference between two growth rates is in percentage points")

    # ---- 19-20 zero lines --------------------------------------------------
    def test_19_20_zero_lines_in_both_panels(self):
        assert _has3("ax_cA.axvline(0.0")
        assert _has3("ax_cB.axvline(0.0")
        assert _block3().count("axvline") == 2

    # ---- 21-23 the mandatory warning and neutral wording -------------------
    def test_21_22_repeated_cross_section_subtitle_is_on_the_image(self):
        assert _has3('"Repeated cross-section — 2023 and 2024 in-force policy '
                     'snapshots, "')
        assert _has3('"not the same policies"')

    def test_23_no_causal_or_rr20_wording_in_any_drawn_string(self):
        b = _block3()
        for line in b.splitlines():
            s = line.strip()
            if any(k in s for k in ("annotate(", "set_title(", "suptitle(",
                                    "set_xlabel(", "fig_sq3c.text(")):
                low = s.lower()
                for banned in ("risk rating", "rr2", "repricing", "caused",
                               "because", "reform", "effect of", "no difference",
                               "similar premium", "significant"):
                    assert banned not in low, f"{banned!r} in a drawn string: {s}"

    # ---- 24-26 the drawn numbers ------------------------------------------
    @_needs_premium
    def test_24_group_medians_reconstruct_the_canonical_rows(self):
        st, r = _prem_states(), _prem_diff()
        x = st.loc[st["group"] == "coastal_exposure", "g_median"].to_numpy(float)
        y = st.loc[st["group"] == "no_coastal_exposure", "g_median"].to_numpy(float)
        assert np.isclose(np.median(x), float(r["coastal_state_median"]), rtol=1e-12)
        assert np.isclose(np.median(y), float(r["inland_state_median"]), rtol=1e-12)
        # and against the group_state_distribution summaries, a third source
        d = _prem()
        dist = d[(d["row_kind"].astype(str) == "group_state_distribution")
                 & (d["metric"].astype(str) == "g_median")]
        for g, m in (("coastal_exposure", np.median(x)),
                     ("no_coastal_exposure", np.median(y))):
            hit = dist[dist["group"].astype(str) == g]
            assert len(hit) == 1
            assert np.isclose(float(hit.iloc[0]["median"]), m, rtol=1e-12)

    @_needs_premium
    def test_25_difference_reconstructs_from_the_group_medians(self):
        st, r = _prem_states(), _prem_diff()
        x = st.loc[st["group"] == "coastal_exposure", "g_median"].to_numpy(float)
        y = st.loc[st["group"] == "no_coastal_exposure", "g_median"].to_numpy(float)
        assert np.isclose(np.median(x) - np.median(y),
                          float(r["diff_state_median_coastal_minus_inland"]),
                          rtol=1e-9, atol=1e-15)

    @_needs_premium
    def test_26_ci_is_ordered_finite_and_contains_the_estimate(self):
        r = _prem_diff()
        lo, hi = float(r["diff_ci_lo"]), float(r["diff_ci_hi"])
        pt = float(r["diff_state_median_coastal_minus_inland"])
        assert np.isfinite(lo) and np.isfinite(hi)
        assert lo < hi
        assert lo <= pt <= hi
        # and the D-E37 columns are still empty
        for c in ("mwu_U", "mwu_p_raw", "rank_biserial_r"):
            assert not np.isfinite(float(r[c])), (
                f"{c} is populated; D-E37 omits the premium rank test")

    # ---- 27-28 the label rule ---------------------------------------------
    @_needs_premium
    def test_27_28_the_iqr_rule_is_applied_and_yields_no_labels(self):
        st = _prem_states()
        got = set()
        for g in ("coastal_exposure", "no_coastal_exposure"):
            v = 100.0 * st.loc[st["group"] == g, "g_median"].to_numpy(float)
            q1, q3 = np.percentile(v, [25.0, 75.0])
            iqr = q3 - q1
            lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            blk = st[st["group"] == g]
            for ab, vv in zip(blk["state_abbr"],
                              100.0 * blk["g_median"].to_numpy(float)):
                if vv < lo or vv > hi:
                    got.add(str(ab))
        assert got == set(), (
            f"the fence rule now yields {sorted(got)}; the figure currently draws "
            f"no labels, so a change here is a figure change")
        # and no state abbreviation is hardcoded as a label
        b = _block3()
        for ad_hoc in ('"AK"', '"HI"', '"CO"', '"VT"', '"FL"', '"TX"'):
            assert ad_hoc not in b, f"{ad_hoc} is labelled ad hoc"
        assert _has3("np.percentile(_v3, [25.0, 75.0])")
        assert _has3("1.5 * _iqr3")

    # ---- 30 determinism ----------------------------------------------------
    def test_30_layout_is_deterministic_and_seedless(self):
        b = _block3()
        assert "_SQ3C_JITTER" in b and _has3("def _sq3c_offsets")
        assert "np.argsort" in b
        for banned in ("seed", "default_rng", "np.random"):
            assert banned not in b

    def test_the_title_describes_and_never_asserts(self):
        assert _has3('"State premium growth by coastal-flood exposure, 2023–2024"')
        b = _block3().lower()
        for banned in ("higher premium growth", "did not differ", "no difference",
                       "similar premium growth", "equivalent"):
            assert banned not in b, (
                f"{banned!r}: the interval is wide and proves neither a difference "
                f"nor equivalence")


class TestSQ3BlockSlicesStayIsolated:
    """Inserting a figure must never widen an earlier figure's test slice."""

    def test_each_block_contains_only_its_own_figure(self):
        b1, b2, b3 = _block(), _block2(), _block3()
        assert "_SQ3B_" not in b1 and "_SQ3C_" not in b1
        assert "_SF_STEM" not in b2 and "_SQ3C_" not in b2
        assert "_SF_STEM" not in b3 and "_SQ3B_" not in b3
        for b in (b1, b2, b3):
            assert b.count("savefig") == 1
