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


def _block_raw() -> str:
    """The SQ3-1 drawing block: from its stem constant to the next figure banner."""
    start = _SOURCE.find(f'_SF_STEM = "{_STEM}"')
    assert start != -1, "the SQ3-1 block's sentinel constant is gone"
    nxt = _SOURCE.find("# FIGURE: SQ3 — FL / AZ / IL FIAR levels", start)
    assert nxt != -1, "could not find the block's end marker"
    return _SOURCE[start:nxt]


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
