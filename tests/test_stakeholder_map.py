"""Tests for the NFIP stakeholder map and its two reference tables.

src/figures/stakeholder_map.py draws the map from a nodes and an edges table.
The tests check the tables (every edge joins two existing nodes, every
node is joined, every edge names its chapter section and citation) and
the drawing: the edge colours and node fills, the caption footnote, the
layout clearances (a)-(d), byte-identical renders and the figure hashes
in the manifest.

Notes
-----
Reads data/reference/stakeholder_map_nodes.csv and
stakeholder_map_edges.csv. The last test also reads the committed
output/tables/provenance/stakeholder_map_manifest.json. It is skipped
while the manifest is not committed (run src/figures/stakeholder_map.py), and
on a platform or matplotlib version other than the one the manifest
records, because the byte hash of a render depends on both.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import platform
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    "stakeholder_map", os.path.join(REPO, "src", "figures", "stakeholder_map.py"))
sm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sm)

MANIFEST_REL = "output/tables/provenance/stakeholder_map_manifest.json"
FIGURES_REL = ("output/figures/diagnostics/nfip_stakeholder_map.png",
               "output/figures/diagnostics/nfip_stakeholder_map.pdf")
FOOTNOTE = ("Academic studies cited "
            "in the text (e.g. Gourevitch et al., 2025) also supply evidence but are not "
            "drawn; private flood insurers (about 6 % of residential policies in 2018, "
            "11 % in 2025) are an alternative to the NFIP and are not drawn; federal "
            "disaster assistance and the mandatory-purchase requirement through lenders "
            "are described in the text only.")


@pytest.fixture(scope="module")
def nodes():
    """Return the nodes table.

    Returns
    -------
    pandas.DataFrame
        The nodes table from sm.read_nodes, indexed by id.
    """
    return sm.read_nodes()


@pytest.fixture(scope="module")
def edges():
    """Return the edges table.

    Returns
    -------
    pandas.DataFrame
        The edges table from sm.read_edges.
    """
    return sm.read_edges()


@pytest.fixture(scope="module")
def clearances(nodes, edges):
    """Draw the map once and measure its clearances.

    Parameters
    ----------
    nodes : pandas.DataFrame
        The nodes fixture.
    edges : pandas.DataFrame
        The edges fixture.

    Returns
    -------
    dict
        The clearances from sm.measure, keyed by description.
    """
    import matplotlib.pyplot as plt
    fig, rec = sm.draw(nodes, edges)
    fig.canvas.draw()
    out = sm.measure(fig, rec, nodes, edges)
    plt.close(fig)
    return out


def _sha(path) -> str:
    """Return the SHA-256 hex digest of a file."""
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


# ------------------------------------------------------------------ the tables
def test_every_edge_joins_two_nodes_that_exist(nodes, edges):
    """A source or target that is not a node id (a typo) would be drawn nowhere."""
    missing = {e for e in set(edges["source"]) | set(edges["target"]) if e not in nodes.index}
    assert missing == set()
    assert len(edges) == 14 and nodes["id"].is_unique


def test_every_node_has_an_edge(nodes, edges):
    """No box stands unconnected; a lane member is joined through its lane's edges."""
    joined = set(edges["source"]) | set(edges["target"])
    alone = [i for i, n in nodes.iterrows() if i not in joined and n["lane"] not in joined]
    assert alone == []


def test_every_edge_has_its_chapter_section_and_citation(edges):
    """Each arrow carries where the chapter discusses it and what it cites."""
    for _, e in edges.iterrows():
        assert e["chapter_section"].strip(), (e["source"], e["target"])
        assert e["citation"].strip(), (e["source"], e["target"])
        assert "PENDING" not in e["citation"], (e["source"], e["target"])


def test_lane_members_name_a_lane_and_lie_inside_it(nodes):
    """A member's lane is a lane row, and its box lies inside the lane's frame."""
    for i, n in nodes[nodes["lane"] != ""].iterrows():
        lane = nodes.loc[n["lane"]]
        assert lane["fill"] == "lane", i
        bx, lx = sm._rect(n), sm._rect(lane)
        assert lx[0] < bx[0] and bx[2] < lx[2] and lx[1] < bx[1] and bx[3] < lx[3], i


def test_caption_footnote_is_the_ruled_text():
    """The edges table's header comment is the caption footnote, word for word."""
    assert sm.header_comment() == FOOTNOTE


# ------------------------------------------------------------------ colours
def test_edge_colours_by_kind_are_the_four_ruled(edges):
    """Check the colours of the four edge kinds and that no other kind occurs."""
    assert sm.KIND_COLOUR == {"rules": "#1f4e79", "money": "#2a7f62", "risk": "#a0411f",
                              "information": "#c99a06"}
    assert set(edges["kind"]) == set(sm.KIND_COLOUR)


def test_node_fills_are_the_ruled(nodes):
    """Federal grey, delivery blue, evidence sand, local green, instruments white."""
    assert sm.FILL == {"federal": "#e9e9e9", "delivery": "#dde7f2", "evidence": "#f6f1e3",
                       "local": "#e6efe3", "instrument": "#ffffff"}
    assert set(nodes["fill"]) == set(sm.FILL) | {"lane"}


# ------------------------------------------------------------------ the layout
def test_routes_start_and_end_on_their_boxes(clearances):
    """Every route starts on its source's border and ends on its target's."""
    assert clearances["route ends off their border"] == "none"


def test_layout_clearances_hold(clearances):
    """Check the layout clearances (a)-(c) and the global minima.

    (a) The risk transfer clears the repayment edge and its label. (b)
    FEMA -> owners clears Treasury -> NFIP and the NFIP box. (c) No text
    touches a box, a frame or another text; no edge crosses another or runs
    through a box it does not join; every box holds its text and padding.
    """
    c = clearances
    assert c["(a) risk transfer to repayment edge"] > 2
    assert c["(a) risk transfer to repayment label"] > 2
    assert c["(b) FEMA->owners to Treasury->NFIP edge"] > 2
    assert c["(b) FEMA->owners to NFIP box"] > 2
    assert c["(c) min text to box/frame"] > 2
    assert c["(c) min text to text"] > 2
    assert c["text to any edge line (own included)"] > 2
    assert c["edge line to a box/frame it does not join"] > 2
    assert c["edge crossings"] == 0
    assert c["min box slack over text+pad (pt)"] >= 0
    assert c["min distance to the canvas edge"] > 2


def test_fema_owners_runs_left_of_nfip(nodes, edges):
    """Check (b): the FEMA -> owners route lies left of the NFIP box."""
    e = edges[(edges["source"] == "fema") & (edges["target"] == "owners")].iloc[0]
    assert max(x for x, _ in sm.route_points(e["route"])) < sm._rect(nodes.loc["nfip"])[0]


def test_congress_fema_enters_fema_at_its_top(nodes, edges, clearances):
    """Check (d): the arrow comes down onto FEMA's top, away from its corners."""
    e = edges[(edges["source"] == "congress") & (edges["target"] == "fema")].iloc[0]
    pts = sm.route_points(e["route"])
    assert pts[-1][1] == pytest.approx(sm._rect(nodes.loc["fema"])[3])
    assert pts[-2][1] > pts[-1][1] and pts[-2][0] == pts[-1][0]
    assert clearances["(d) Congress->FEMA end to nearest FEMA corner"] > 20


def test_risk_transfer_leaves_the_delivery_lane_mid_top(nodes, edges):
    """Check that the risk edge leaves the delivery lane mid-top.

    The lane's top is also level with the top of the NFIP box.
    """
    e = edges[(edges["source"] == "delivery") & (edges["target"] == "fema")].iloc[0]
    start = sm.route_points(e["route"])[0]
    lane = sm._rect(nodes.loc["delivery"])
    assert start == pytest.approx((nodes.loc["delivery", "x"], lane[3]))
    assert lane[3] == pytest.approx(sm._rect(nodes.loc["nfip"])[3])


# ------------------------------------------------------------------ the figure
def test_render_is_deterministic(tmp_path):
    """Two renders write byte-identical PNG and PDF (no date in either file)."""
    a, _ = sm.render(str(tmp_path / "a"))
    b, _ = sm.render(str(tmp_path / "b"))
    assert [os.path.basename(p) for p in a] == ["nfip_stakeholder_map.png",
                                                 "nfip_stakeholder_map.pdf"]
    assert [_sha(p) for p in a] == [_sha(p) for p in b]


def test_main_hashes_both_figures_in_its_manifest(tmp_path, monkeypatch):
    """Check that main() hashes, lists and sources its outputs in the manifest.

    figure_sha256 hashes the PNG and PDF written, the outputs list them, and
    the inputs record both tables.
    """
    figs, man = tmp_path / "figs", tmp_path / "stakeholder_map_manifest.json"
    monkeypatch.setattr(sm, "OUT_FIGS", str(figs))
    monkeypatch.setattr(sm, "MANIFEST_PATH", str(man))
    monkeypatch.setattr(sys, "argv", ["stakeholder_map.py"])
    assert sm.main() == 0
    m = json.loads(man.read_text(encoding="utf-8"))
    pngs = {os.path.basename(k): v for k, v in m["figure_sha256"].items()}
    assert pngs == {n: _sha(figs / n) for n in ("nfip_stakeholder_map.png",
                                                "nfip_stakeholder_map.pdf")}
    assert sorted(os.path.basename(o) for o in m["outputs"]) == sorted(pngs)
    assert {r["path"] for r in m["inputs"]} == {
        "data/reference/stakeholder_map_nodes.csv", "data/reference/stakeholder_map_edges.csv"}
    assert m["caption_footnote"] == FOOTNOTE and m["seed"] is None


def test_committed_manifest_hashes_the_current_render(tmp_path):
    """Check that the committed manifest's hashes match a fresh render.

    The test is skipped while the manifest is not committed, and when the
    platform system or the matplotlib version differs from the manifest's
    `environment`: both PNG and PDF are deflate-compressed renders, so
    their bytes depend on the platform's font and zlib builds.
    """
    import matplotlib

    tracked = subprocess.run(["git", "ls-files", MANIFEST_REL], capture_output=True,
                             text=True, cwd=REPO, check=False).stdout.strip()
    if not tracked:
        pytest.skip("stakeholder_map_manifest.json is not committed "
                    "(run src/figures/stakeholder_map.py)")
    with open(os.path.join(REPO, MANIFEST_REL), encoding="utf-8") as fh:
        m = json.load(fh)
    env = m.get("environment", {})
    recorded_system = str(env.get("platform", "")).split("-")[0]
    recorded_mpl = env.get("packages", {}).get("matplotlib")
    if (recorded_system, recorded_mpl) != (platform.system(), matplotlib.__version__):
        pytest.skip("the manifest was rendered on %s with matplotlib %s, this run is on "
                    "%s with matplotlib %s" % (recorded_system, recorded_mpl,
                                              platform.system(), matplotlib.__version__))
    assert set(m["figure_sha256"]) == set(FIGURES_REL)
    paths, _ = sm.render(str(tmp_path))
    fresh = {os.path.basename(p): _sha(p) for p in paths}
    assert {os.path.basename(k): v for k, v in m["figure_sha256"].items()} == fresh
