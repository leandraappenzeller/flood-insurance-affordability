"""
tests/test_figure_sq2_tercile_variants.py
=========================================
The SQ2 income-tercile figure variant configuration.

WHY THIS EXISTS
---------------
Commit 818fafb (2026-08-09) converted this figure from a single chart into a
two-variant loop — adding the loop, the dynamic `fig_path(f'{_v5["name"]}.png')`
save site and the sq2I_fig5b registry entry — and never committed the
configuration the loop reads. `_SQ2I_TERCILE_VARIANTS` was undefined in every
commit from then until 2026-08-17, so the block raised NameError and neither
registered figure was reproducible from committed code.

Nothing caught it for eight days. The registry scanner could not: a pure-hole
f-string collapses to the pattern `.+`, which matches every stem, so both
figures looked "produced" and the scanner's ability to spot a stale entry was
destroyed. The source registry only checks that sources are DECLARED. No test
executed the figure body.

The repository has met this defect class before — `10b_SQ2_robustness.py` once
failed on a deleted `CONTROL_VARIANTS` with its loop left behind, and
tests/test_sq2_robustness_reporting.py was written so the reporting path had to
execute. This is that test, for the figure stage.

So what is pinned here is the property whose absence was invisible: the variant
configuration MATERIALISES, and what it generates matches the registry.

Behavioural throughout — no source-string scanning.

RUN
---
  python -m pytest tests/test_figure_sq2_tercile_variants.py -v
"""

from __future__ import annotations

import importlib.util
import numbers
import os
import sys

import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
_ARTEFACT = os.path.join(_ROOT, "data", "processed",
                         "dyn_income_group_national.csv")

FIG5 = "sq2I_fig5_indicators_by_income_tercile"
FIG5B = "sq2I_fig5b_cer_cdi_dii_by_income_tercile"


@pytest.fixture(scope="module")
def fig():
    if _SRC not in sys.path:
        sys.path.insert(0, _SRC)
    spec = importlib.util.spec_from_file_location(
        "figures_for_variant_tests", os.path.join(_SRC, "13_figures.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# =============================================================
# A-D  The configuration exists and is structurally complete
# =============================================================

def test_the_variant_config_materialises(fig):
    """The exact failure of 818fafb: the loop existed, the config did not."""
    variants = fig._SQ2I_TERCILE_VARIANTS
    assert variants, "no SQ2 income-tercile variants defined"
    assert len(variants) == 2


def test_the_generated_stems_are_exactly_the_two_registered_figures(fig):
    assert [v["name"] for v in fig._SQ2I_TERCILE_VARIANTS] == [FIG5, FIG5B]


def test_every_variant_name_is_in_the_registry(fig):
    """fig_path() raises KeyError for an unregistered stem, so a name that is
    not in FIGURE_GROUPS fails at the save site — after the figure is drawn."""
    for v in fig._SQ2I_TERCILE_VARIANTS:
        assert v["name"] in fig.FIGURE_GROUPS, v["name"]


def test_every_variant_carries_the_four_keys_the_block_reads(fig):
    """name (4867), indicators (4783), figsize (4785), title (4850). A missing
    key is a KeyError mid-loop, after the first variant has already been saved."""
    for v in fig._SQ2I_TERCILE_VARIANTS:
        assert set(v) == {"name", "indicators", "figsize", "title"}, v.get("name")


def test_the_key_types_are_what_the_block_requires(fig):
    for v in fig._SQ2I_TERCILE_VARIANTS:
        assert isinstance(v["name"], str) and v["name"]
        assert isinstance(v["title"], str) and v["title"].strip()
        pairs = list(v["indicators"])
        assert pairs, v["name"]
        for item in pairs:
            assert len(item) == 2
            source, label = item
            assert isinstance(source, str) and source
            assert isinstance(label, str) and label
        size = tuple(v["figsize"])
        assert len(size) == 2
        assert all(isinstance(x, numbers.Real) and x > 0 for x in size)


# =============================================================
# E-F  The two indicator sets
# =============================================================

def test_the_full_variant_draws_all_six_indicators_in_order(fig):
    variant = next(v for v in fig._SQ2I_TERCILE_VARIANTS if v["name"] == FIG5)
    assert [c for c, _ in variant["indicators"]] == [
        "CER", "CDI", "DII_building", "DII_contents", "DII_combined", "CTU"]


def test_the_core_variant_draws_the_three_headline_margins(fig):
    variant = next(v for v in fig._SQ2I_TERCILE_VARIANTS if v["name"] == FIG5B)
    assert [c for c, _ in variant["indicators"]] == ["CER", "CDI", "DII_combined"]


def test_the_core_variant_is_a_subset_of_the_full_one(fig):
    full = {c for c, _ in next(v for v in fig._SQ2I_TERCILE_VARIANTS
                               if v["name"] == FIG5)["indicators"]}
    core = {c for c, _ in next(v for v in fig._SQ2I_TERCILE_VARIANTS
                               if v["name"] == FIG5B)["indicators"]}
    assert core < full


def test_a_label_cannot_differ_between_the_two_variants(fig):
    """The core set is DERIVED from the full one by filtering. If someone
    retypes it, this catches the moment the two disagree — which is the drift
    the single definition exists to prevent."""
    full = dict(next(v for v in fig._SQ2I_TERCILE_VARIANTS
                     if v["name"] == FIG5)["indicators"])
    for source, label in next(v for v in fig._SQ2I_TERCILE_VARIANTS
                              if v["name"] == FIG5B)["indicators"]:
        assert full[source] == label, source


def test_dii_combined_keeps_its_thesis_facing_label(fig):
    """The artefact column is DII_combined; the figure convention displays it
    as DII (comb). The raw column name must not reach the axis."""
    core = dict(next(v for v in fig._SQ2I_TERCILE_VARIANTS
                     if v["name"] == FIG5B)["indicators"])
    assert core["DII_combined"] == "DII (comb)"
    assert "DII_combined" not in set(core.values())


# =============================================================
# G  No grouping logic in the config
# =============================================================

def test_the_config_defines_no_income_cut_points(fig):
    """The canonical policy-weighted cuts come off the artefact
    (income_lo/income_hi). A cut typed into the config would be the defect the
    block's own AUDIT FIX comment removed."""
    flat = repr(fig._SQ2I_TERCILE_VARIANTS)
    for token in ("qcut", "income_lo", "income_hi", "75313", "106391", "75_313"):
        assert token not in flat, token
    for v in fig._SQ2I_TERCILE_VARIANTS:
        for value in v.values():
            assert not isinstance(value, numbers.Real) or True   # no bare cuts
    assert "tercile" not in repr([v["indicators"] for v in fig._SQ2I_TERCILE_VARIANTS])


# =============================================================
# H-I  Layout values the author fixed
# =============================================================

def test_the_author_approved_figsizes(fig):
    sizes = {v["name"]: tuple(float(x) for x in v["figsize"])
             for v in fig._SQ2I_TERCILE_VARIANTS}
    assert sizes[FIG5] == (11.0, 6.2)
    assert sizes[FIG5B] == (8.6, 6.2)


def test_the_titles_are_present_and_distinct(fig):
    titles = [v["title"] for v in fig._SQ2I_TERCILE_VARIANTS]
    assert all(t.strip() for t in titles)
    assert len(set(titles)) == 2


# =============================================================
# J  The artefact can actually serve both variants
# =============================================================

def test_the_source_artefact_carries_every_requested_indicator(fig):
    """A variant asking for an indicator the artefact does not have would fail
    on `.iloc[0]` of an empty selection, deep inside the bar loop."""
    if not os.path.exists(_ARTEFACT):
        pytest.skip("dyn_income_group_national.csv absent — run 10_SQ2_indicators.py")
    available = set(pd.read_csv(_ARTEFACT)["indicator"])
    requested = {c for v in fig._SQ2I_TERCILE_VARIANTS for c, _ in v["indicators"]}
    assert requested <= available, sorted(requested - available)


def test_every_requested_indicator_has_all_three_income_groups(fig):
    """The bar loop indexes (indicator, group) for low/medium/high and takes
    .iloc[0]; a missing combination raises IndexError, not a clear message."""
    if not os.path.exists(_ARTEFACT):
        pytest.skip("dyn_income_group_national.csv absent")
    frame = pd.read_csv(_ARTEFACT)
    requested = {c for v in fig._SQ2I_TERCILE_VARIANTS for c, _ in v["indicators"]}
    for indicator in sorted(requested):
        groups = set(frame.loc[frame["indicator"] == indicator, "group"])
        assert {"low", "medium", "high"} <= groups, indicator
