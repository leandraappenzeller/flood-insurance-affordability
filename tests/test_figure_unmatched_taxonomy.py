"""
tests/test_figure_unmatched_taxonomy.py
=======================================
The unmatched-tract category vocabulary, as the figure stage consumes it.

WHY THIS EXISTS
---------------
07_acs_nfip_match.py classifies every ACS-unmatched tract and then its vintage
rescue SPLITS the pre-rescue "vintage" label into three outcomes. When that
split landed (818fafb) the figure stage was updated in three places and missed
one, producing an 8-key order, an 8-key label map and a 6-key colour map. Two
defects followed, and NOTHING in the suite caught either:

* `unmatched_tracts_by_cause_and_state` raised KeyError on the first
  `vintage_requires_allocation` tract — loud, and therefore the lesser problem;
* `attrition_waterfall` kept rendering while reporting ZERO net vintage loss,
  because it defined the vintage family as ["vintage", "vintage_rescued"] and
  then subtracted the rescued rows from it. The true loss was ~1,090 tracts a
  year. A silent numerical error in a thesis-facing methods figure.

So the properties pinned here are the ones whose failure is silent or whose
failure mode was actually observed:

  * every category the producer currently emits has a full style entry;
  * the vintage family is the producer's whole post-rescue vocabulary, and the
    LOST subset is exactly the outcomes not recovered into the sample;
  * an unknown category stops the run instead of being folded into "other";
  * the empty-but-live branches (ct_reorg, other) keep working.

Behavioural throughout: none of these reads the source text.

RUN
---
  python -m pytest tests/test_figure_unmatched_taxonomy.py -v
"""

from __future__ import annotations

import importlib.util
import os
import sys

import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
_UNMATCHED = os.path.join(_ROOT, "data", "processed",
                          "fiar_unmatched_tracts_B19013.csv")


@pytest.fixture(scope="module")
def fig():
    if _SRC not in sys.path:
        sys.path.insert(0, _SRC)
    spec = importlib.util.spec_from_file_location(
        "figures_for_taxonomy_tests", os.path.join(_SRC, "13_figures.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def observed():
    if not os.path.exists(_UNMATCHED):
        pytest.skip("unmatched CSV absent — run 07_acs_nfip_match.py")
    return pd.read_csv(_UNMATCHED)


# =============================================================
# A  Taxonomy coverage
# =============================================================

def test_every_emitted_category_has_a_full_style_entry(fig, observed):
    """The exact failure of 818fafb: a category the producer emits that the
    figure has no colour for."""
    missing = sorted(set(observed["category"]) - set(fig.UNMATCHED_CATEGORY_STYLE))
    assert not missing, (
        f"producer emits {missing} with no entry in UNMATCHED_CATEGORY_STYLE")


def test_order_labels_and_colours_cannot_disagree(fig):
    """All three views are derived from one mapping, so their key sets are
    identical by construction. Pinned because the drift they replaced was
    precisely a disagreement between them."""
    style = set(fig.UNMATCHED_CATEGORY_STYLE)
    assert set(fig.UNMATCHED_CATEGORY_ORDER) == style
    for cat in style:
        assert fig.unmatched_category_label(cat)
        assert fig.unmatched_category_color(cat).startswith("#")


def test_colours_are_distinguishable(fig):
    """Two categories sharing a colour makes a stacked bar unreadable."""
    colours = [fig.unmatched_category_color(c) for c in fig.UNMATCHED_CATEGORY_ORDER]
    assert len(colours) == len(set(colours))


# =============================================================
# B  The vintage family
# =============================================================

def test_the_vintage_family_is_the_whole_post_rescue_vocabulary(fig):
    assert set(fig.UNMATCHED_VINTAGE_FAMILY) == {
        "vintage", "vintage_rescued", "vintage_requires_allocation",
        "vintage_unrescued"}


def test_the_lost_subset_is_the_family_minus_what_was_recovered(fig):
    """vintage_rescued IS in the final sample; the other outcomes are not."""
    assert set(fig.UNMATCHED_VINTAGE_LOST) == \
        set(fig.UNMATCHED_VINTAGE_FAMILY) - {"vintage_rescued"}


def test_the_three_outcomes_are_not_collapsed(fig):
    """They answer different questions — recovery, a methodological refusal to
    allocate, and a data gap — so they must stay separately labelled."""
    labels = {c: fig.unmatched_category_label(c)
              for c in ("vintage_rescued", "vintage_requires_allocation",
                        "vintage_unrescued")}
    assert len(set(labels.values())) == 3
    assert "allocation" in labels["vintage_requires_allocation"].lower()
    assert "unavailable" in labels["vintage_unrescued"].lower()


def test_the_allocation_exclusion_is_not_described_as_a_data_gap(fig):
    """It is a decision not to impose an allocation rule, not missing data."""
    label = fig.unmatched_category_label("vintage_requires_allocation").lower()
    assert "unavailable" not in label
    assert "missing" not in label


def test_the_legacy_key_is_not_labelled_unrescued(fig):
    """`vintage_unrescued` is now its own precise category; the pre-rescue
    label must not claim that meaning."""
    legacy = fig.unmatched_category_label("vintage").lower()
    assert "legacy" in legacy or "pre-rescue" in legacy
    assert "unrescued" not in legacy


# =============================================================
# C  Attrition accounting
# =============================================================

def test_net_vintage_loss_is_allocation_plus_unrescued(fig):
    """The corrected waterfall arithmetic, on a synthetic frame with all three
    outcomes present. Under the OLD rule this returned 0."""
    synthetic = pd.DataFrame({"category": (
        ["vintage_rescued"] * 5
        + ["vintage_requires_allocation"] * 3
        + ["vintage_unrescued"] * 2
        + ["suppressed"] * 4 + ["territory"] * 1)})
    n_vint = int(synthetic["category"].isin(fig.UNMATCHED_VINTAGE_FAMILY).sum())
    n_resc = int((synthetic["category"] == "vintage_rescued").sum())
    assert n_vint == 10 and n_resc == 5
    assert n_vint - n_resc == 5                      # 3 allocation + 2 unrescued
    n_lost = int(synthetic["category"].isin(fig.UNMATCHED_VINTAGE_LOST).sum())
    assert n_lost == n_vint - n_resc


def test_the_old_rule_would_have_reported_zero(fig):
    """Anti-vacuity: without this correction the same frame yields zero loss,
    which is what the figure displayed."""
    synthetic = pd.DataFrame({"category": (
        ["vintage_rescued"] * 5 + ["vintage_requires_allocation"] * 3
        + ["vintage_unrescued"] * 2)})
    old_family = ["vintage", "vintage_rescued"]
    old_n_vint = int(synthetic["category"].isin(old_family).sum())
    old_n_resc = int((synthetic["category"] == "vintage_rescued").sum())
    assert old_n_vint - old_n_resc == 0
    assert int(synthetic["category"].isin(fig.UNMATCHED_VINTAGE_LOST).sum()) == 5


def test_the_identity_holds_on_the_current_data(fig, observed):
    """total = rescued + requires_allocation + unrescued (+ legacy), per year."""
    for year, d in observed.groupby("year"):
        total = int(d["category"].isin(fig.UNMATCHED_VINTAGE_FAMILY).sum())
        parts = sum(int((d["category"] == c).sum())
                    for c in fig.UNMATCHED_VINTAGE_FAMILY)
        assert total == parts, year
        lost = int(d["category"].isin(fig.UNMATCHED_VINTAGE_LOST).sum())
        rescued = int((d["category"] == "vintage_rescued").sum())
        assert lost == total - rescued, year
        assert lost > 0, f"{year}: net vintage loss of zero is the old defect"


# =============================================================
# D  Unknown category
# =============================================================

def test_an_unknown_producer_category_fails_loudly(fig):
    with pytest.raises(ValueError) as exc:
        fig.assert_unmatched_categories_supported(
            pd.Series(["vintage_rescued", "future_new_category"]), _UNMATCHED)
    message = str(exc.value)
    assert "future_new_category" in message
    assert _UNMATCHED in message
    assert "vintage_rescued" in message          # the supported list is shown


def test_a_known_vocabulary_passes(fig, observed):
    fig.assert_unmatched_categories_supported(observed["category"], _UNMATCHED)


def test_an_unknown_category_is_not_folded_into_other(fig):
    """Silently colouring the unknown grey would keep the figure rendering
    while removing a cause from the reader's view."""
    with pytest.raises(ValueError):
        fig.assert_unmatched_categories_supported(
            pd.Series(["something_new"]), _UNMATCHED)


# =============================================================
# E  Empty-but-live branches
# =============================================================

@pytest.mark.parametrize("category", ["ct_reorg", "other"])
def test_empty_but_live_branches_keep_full_support(fig, observed, category):
    """Both remain reachable in 07's classifier; they simply have no current
    rows. Dropping them would lose a cause the moment one appeared."""
    assert category in fig.UNMATCHED_CATEGORY_STYLE
    assert category in fig.UNMATCHED_CATEGORY_ORDER
    assert int((observed["category"] == category).sum()) == 0
    fig.assert_unmatched_categories_supported(
        pd.Series(list(observed["category"]) + [category]), _UNMATCHED)
