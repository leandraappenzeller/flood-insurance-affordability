"""Draw the NFIP stakeholder map of the background chapter.

The figure shows who legislates, lends, administers, delivers, maps,
regulates and oversees the NFIP as boxes and arrows. It is drawn from two
reference tables: the nodes, with coordinates and sizes so that the
layout is data, and the edges, each with its route, chapter section and
citation. The script reads no analysis data; the figure is a diagram.

Notes
-----
Run::

    python scripts/stakeholder_map.py [--out DIR] [--measure] [--fit]

stakeholder_map_nodes.csv has one row per box and one per lane (fill
"lane", a dotted frame whose members name it in `lane`). x, y are the
centre and w, h the size in layout units (CANVAS_W x CANVAS_H); "|" breaks
a line. stakeholder_map_edges.csv has one row per arrow. `route` is the polyline
"x y; x y; ...", from the source's border to the target's (the
arrowhead); `label_x`, `label_y`, `label_ha` place the label; `note`
glosses an edge. The leading "#" lines are the caption footnote.

Treasury sits top right and the oversight lane top left. With Treasury
top left, the loop Treasury -> NFIP -> FEMA -> Congress -> Treasury would
enclose FEMA's left side, so FEMA -> owners, routed left of NFIP, would
have to cut a money edge. tests/test_stakeholder_map.py holds the
clearances that measure() returns.

Inputs:

data/reference/stakeholder_map_edges.csv
    Reference file.
data/reference/stakeholder_map_nodes.csv
    Reference file.

Outputs:

output/figures/diagnostics/nfip_stakeholder_map.pdf
output/figures/diagnostics/nfip_stakeholder_map.png
output/tables/provenance/stakeholder_map_manifest.json
"""
from __future__ import annotations

import argparse
import math
import os
import sys

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
sys.path.insert(0, SRC_DIR)

import labels as GL  # noqa: E402

NODES_PATH = os.path.join(BASE_DIR, "data", "reference", "stakeholder_map_nodes.csv")
EDGES_PATH = os.path.join(BASE_DIR, "data", "reference", "stakeholder_map_edges.csv")
OUT_FIGS = os.path.join(BASE_DIR, "output", "figures", "diagnostics")
FIG_STEM = "nfip_stakeholder_map"
MANIFEST_PATH = os.path.join(BASE_DIR, "output", "tables", "provenance",
                             "stakeholder_map_manifest.json")

# The canvas in layout units (the nodes file's x, y, w, h) and its size on paper.
CANVAS_W, CANVAS_H = 16.4, 10.55
INCH_PER_UNIT = 13.0 / 16.4
# An optional figure title in a strip of TITLE_IN inches above the canvas; the
# canvas keeps its size and origin, so every layout unit is unchanged. None,
# because the thesis caption carries the title in the text's own type.
FIGURE_TITLE: str | None = None
TITLE_IN = 0.45
PT_PER_UNIT = 72.0 * INCH_PER_UNIT

# Node fills by level, edge colours by kind.
FILL = {"federal": "#e9e9e9", "delivery": "#dde7f2", "evidence": "#f6f1e3",
        "local": "#e6efe3", "instrument": "#ffffff"}
KIND_COLOUR = {"rules": "#1f4e79", "money": "#2a7f62", "risk": "#a0411f",
               "information": "#c99a06"}
KIND_LEGEND = {"rules": "rules, administration", "money": "money",
               "risk": "risk bearing, policy service", "information": "information, reports"}
GREY = "#999999"

# Text sizes (points): edge labels and the legend take their role's size in
# labels; box titles, subtitles and lane titles have no role there and stay
# literal.
SIZE_TITLE, SIZE_SUB, SIZE_LANE = 8.5, 6.8, 7.5
SIZE_EDGE, SIZE_LEGEND = GL.STYLE_ANNOT, GL.STYLE_LEGEND
PAD_X_PT, PAD_Y_PT, GAP_PT = 7.0, 5.0, 3.0      # text to box border; title to subtitle


def _read_csv(path: str) -> pd.DataFrame:
    """Read a reference table, skipping its '#' comment lines.

    Parameters
    ----------
    path : str
        Path of the CSV.

    Returns
    -------
    pandas.DataFrame
        All columns as strings; empty cells stay "".
    """
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    body = [ln for ln in lines if not ln.startswith("#")]
    from io import StringIO
    return pd.read_csv(StringIO("\n".join(body)), dtype=str, keep_default_na=False)


def header_comment(path: str = EDGES_PATH) -> str:
    """Return the leading '#' lines of a table, the caption footnote.

    Parameters
    ----------
    path : str, default EDGES_PATH
        Path of the CSV.

    Returns
    -------
    str
        The non-empty comment lines without '#', joined by spaces.
    """
    out = []
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            if not ln.startswith("#"):
                break
            out.append(ln[1:].strip())
    return " ".join(x for x in out if x)


def read_nodes(path: str = NODES_PATH) -> pd.DataFrame:
    """Read the nodes table.

    Parameters
    ----------
    path : str, default NODES_PATH
        Path of the nodes CSV.

    Returns
    -------
    pandas.DataFrame
        Indexed by id (also kept as a column); x, y, w, h as floats and
        historical as bool.
    """
    df = _read_csv(path)
    for c in ("x", "y", "w", "h"):
        df[c] = df[c].astype(float)
    df["historical"] = df["historical"].map({"True": True, "False": False})
    return df.set_index("id", drop=False)


def read_edges(path: str = EDGES_PATH) -> pd.DataFrame:
    """Read the edges table.

    Parameters
    ----------
    path : str, default EDGES_PATH
        Path of the edges CSV.

    Returns
    -------
    pandas.DataFrame
        One row per edge; historical as bool, label_x and label_y as
        floats (NaN for an edge without a label).
    """
    df = _read_csv(path)
    df["historical"] = df["historical"].map({"True": True, "False": False})
    for c in ("label_x", "label_y"):
        df[c] = pd.to_numeric(df[c].replace("", float("nan")))
    return df


def route_points(route: str) -> list[tuple[float, float]]:
    """Parse a polyline "x y; x y; ..." into points.

    Parameters
    ----------
    route : str
        The route cell of the edges table.

    Returns
    -------
    list of tuple of float
        The (x, y) points in layout units.
    """
    return [tuple(float(v) for v in p.split()) for p in route.split(";")]


def _lines(s: str) -> str:
    """Turn a table cell's "|" line breaks into newlines.

    Parameters
    ----------
    s : str
        Cell text.

    Returns
    -------
    str
        The text with every "|" replaced by a newline.
    """
    return s.replace("|", "\n")


# ------------------------------------------------------------------ drawing
def _node_texts(ax, row):
    """Draw a box's bold title and its subtitle.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Axes to draw on.
    row : pandas.Series
        Node row with x, y, title, subtitle and historical.

    Returns
    -------
    title : matplotlib.text.Text
        The title text.
    sub : matplotlib.text.Text or None
        The subtitle text; None when the node has no subtitle.
    """
    hist = bool(row["historical"])
    title = ax.text(row["x"], row["y"], _lines(row["title"]), ha="center", va="top",
                    fontsize=SIZE_TITLE, weight="bold",
                    color="#555555" if hist else "#111111")
    sub = None
    if row["subtitle"]:
        sub = ax.text(row["x"], row["y"], _lines(row["subtitle"]), ha="center",
                      va="bottom", fontsize=SIZE_SUB, color="#444444")
    return title, sub


def _extent_units(fig, text) -> tuple[float, float]:
    """Measure a drawn text in layout units.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        Figure the text is drawn in.
    text : matplotlib.text.Text
        The drawn text.

    Returns
    -------
    tuple of float
        (width, height) in layout units.
    """
    bb = text.get_window_extent(renderer=fig.canvas.get_renderer())
    return (bb.width * 72.0 / fig.dpi / PT_PER_UNIT, bb.height * 72.0 / fig.dpi / PT_PER_UNIT)


def _place_node_texts(fig, row, title, sub) -> tuple[float, float]:
    """Stack the title over the subtitle, centred on the box.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        Figure the texts are drawn in.
    row : pandas.Series
        Node row with x and y.
    title : matplotlib.text.Text
        The title text.
    sub : matplotlib.text.Text or None
        The subtitle text, or None.

    Returns
    -------
    tuple of float
        (w, h) the box needs in layout units: the text block plus
        PAD_X_PT / PAD_Y_PT on each side.
    """
    tw, th = _extent_units(fig, title)
    sw, sh = _extent_units(fig, sub) if sub is not None else (0.0, 0.0)
    gap = GAP_PT / PT_PER_UNIT if sub is not None else 0.0
    block = th + gap + sh
    title.set_y(row["y"] + block / 2)
    if sub is not None:
        sub.set_y(row["y"] - block / 2)
    return (max(tw, sw) + 2 * PAD_X_PT / PT_PER_UNIT,
            block + 2 * PAD_Y_PT / PT_PER_UNIT)


def draw(nodes: pd.DataFrame, edges: pd.DataFrame):
    """Draw the map: lanes, boxes, edges and the legend.

    Parameters
    ----------
    nodes : pandas.DataFrame
        Nodes table, as from `read_nodes`.
    edges : pandas.DataFrame
        Edges table, as from `read_edges`.

    Returns
    -------
    fig : matplotlib.figure.Figure
        The figure.
    rec : dict
        What was drawn, for `measure` and `fitted_sizes`: the size each box
        needs ("needed"), the edge-label and lane-title texts, and the
        legend.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

    canvas_in = CANVAS_H * INCH_PER_UNIT
    fig_h = canvas_in + (TITLE_IN if FIGURE_TITLE else 0.0)
    fig = plt.figure(figsize=(CANVAS_W * INCH_PER_UNIT, fig_h), dpi=150)
    ax = fig.add_axes((0, 0, 1, canvas_in / fig_h))
    if FIGURE_TITLE:
        fig.text(0.5, 1 - 0.5 * TITLE_IN / fig_h, FIGURE_TITLE, ha="center",
                 va="center", fontsize=GL.STYLE_TITLE)
    ax.set_xlim(0, CANVAS_W)
    ax.set_ylim(0, CANVAS_H)
    ax.axis("off")
    rec = {"needed": {}, "labels": {}, "lane_titles": {}, "legend": None}

    for _, n in nodes.iterrows():
        x0, y0 = n["x"] - n["w"] / 2, n["y"] - n["h"] / 2
        if n["fill"] == "lane":
            ax.add_patch(Rectangle((x0, y0), n["w"], n["h"], fc="none", ec=GREY,
                                   lw=0.8, ls=":"))
            rec["lane_titles"][n["id"]] = ax.text(
                x0 + 0.12, y0 + n["h"] - 0.1, n["title"], ha="left", va="top",
                fontsize=SIZE_LANE, color="#666666", style="italic")
            continue
        hist = bool(n["historical"])
        ax.add_patch(FancyBboxPatch((x0, y0), n["w"], n["h"],
                                    boxstyle="round,pad=0,rounding_size=0.05",
                                    fc=FILL[n["fill"]], ec=GREY if hist else "#444444",
                                    lw=1.0, ls="--" if hist else "-"))
        title, sub = _node_texts(ax, n)
        rec["needed"][n["id"]] = _place_node_texts(fig, n, title, sub)

    for i, e in edges.iterrows():
        pts = route_points(e["route"])
        colour = KIND_COLOUR[e["kind"]]
        ls = "--" if e["historical"] else "-"
        alpha = 0.55 if e["historical"] else 1.0
        for p, q in zip(pts[:-2], pts[1:-1], strict=True):
            ax.plot([p[0], q[0]], [p[1], q[1]], color=colour, lw=1.3, ls=ls, alpha=alpha,
                    solid_capstyle="butt")
        ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=10,
                                     color=colour, lw=1.3, ls=ls, shrinkA=0, shrinkB=0,
                                     alpha=alpha))
        if e["label"]:
            rec["labels"][i] = ax.text(e["label_x"], e["label_y"], e["label"],
                                       ha=e["label_ha"] or "center", va="center",
                                       fontsize=SIZE_EDGE, color=colour)

    handles = [Line2D([0], [0], color=KIND_COLOUR[k], lw=1.6, label=KIND_LEGEND[k])
               for k in ("rules", "money", "risk", "information")]
    handles.append(Line2D([0], [0], color=GREY, lw=1.0, ls="--",
                          label="historical (dashed box)"))
    rec["legend"] = ax.legend(handles=handles, loc="lower left",
                              bbox_to_anchor=(0.01, 0.005), fontsize=SIZE_LEGEND, ncol=2,
                              frameon=False, title="Relationship",
                              title_fontsize=SIZE_LEGEND)
    return fig, rec


def save(fig, out_dir: str) -> list[str]:
    """Save the figure as PNG (150 dpi) and PDF, with no date in either.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        The figure.
    out_dir : str
        Directory to write into; created if needed.

    Returns
    -------
    list of str
        Paths of the PNG and the PDF.
    """
    os.makedirs(out_dir, exist_ok=True)
    png = os.path.join(out_dir, FIG_STEM + ".png")
    pdf = os.path.join(out_dir, FIG_STEM + ".pdf")
    fig.savefig(png, dpi=150, metadata={"Software": None})
    fig.savefig(pdf, metadata={"Creator": None, "Producer": None, "CreationDate": None})
    return [png, pdf]


# ------------------------------------------------------------------ geometry
def _rect(n) -> tuple[float, float, float, float]:
    """Return a node's box as (x0, y0, x1, y1) in layout units.

    Parameters
    ----------
    n : pandas.Series
        Node row with x, y, w and h.

    Returns
    -------
    tuple of float
        Lower-left and upper-right corners.
    """
    return (n["x"] - n["w"] / 2, n["y"] - n["h"] / 2, n["x"] + n["w"] / 2, n["y"] + n["h"] / 2)


def _bbox_units(fig, artist) -> tuple[float, float, float, float]:
    """Return a drawn artist's extent as (x0, y0, x1, y1) in layout units.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        Figure the artist is drawn in.
    artist : matplotlib.artist.Artist
        A text or legend.

    Returns
    -------
    tuple of float
        Lower-left and upper-right corners.
    """
    bb = artist.get_window_extent(renderer=fig.canvas.get_renderer())
    k = 72.0 / fig.dpi / PT_PER_UNIT
    return (bb.x0 * k, bb.y0 * k, bb.x1 * k, bb.y1 * k)


def _cross(o, a, b) -> float:
    """Return the z component of the cross product (a - o) x (b - o).

    Parameters
    ----------
    o : tuple of float
        Origin point.
    a : tuple of float
        First point.
    b : tuple of float
        Second point.

    Returns
    -------
    float
        Positive when o, a, b turn counter-clockwise.
    """
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _proper_cross(p, q, r, s) -> bool:
    """Check whether two segments cross at a point interior to both.

    Parameters
    ----------
    p, q : tuple of float
        End points of the first segment.
    r, s : tuple of float
        End points of the second segment.

    Returns
    -------
    bool
        True for a proper crossing; touching or collinear segments give
        False.
    """
    d1, d2, d3, d4 = _cross(r, s, p), _cross(r, s, q), _cross(p, q, r), _cross(p, q, s)
    return (d1 > 0) != (d2 > 0) and (d3 > 0) != (d4 > 0) and all((d1, d2, d3, d4))


def _seg_seg(p, q, r, s) -> float:
    """Return the distance between two segments.

    Parameters
    ----------
    p, q : tuple of float
        End points of the first segment.
    r, s : tuple of float
        End points of the second segment.

    Returns
    -------
    float
        Distance in layout units; 0 when they cross.
    """
    if _proper_cross(p, q, r, s):
        return 0.0
    return min(_pt_seg(p, r, s), _pt_seg(q, r, s), _pt_seg(r, p, q), _pt_seg(s, p, q))


def _pt_seg(p, a, b) -> float:
    """Return the distance from a point to a segment.

    Parameters
    ----------
    p : tuple of float
        The point.
    a, b : tuple of float
        End points of the segment.

    Returns
    -------
    float
        Distance in layout units.
    """
    ax_, ay = b[0] - a[0], b[1] - a[1]
    L = ax_ * ax_ + ay * ay
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ax_ + (p[1] - a[1]) * ay) / L))
    return math.hypot(p[0] - a[0] - t * ax_, p[1] - a[1] - t * ay)


def _rect_rect(a, b) -> float:
    """Return the gap between two rectangles.

    Parameters
    ----------
    a, b : tuple of float
        Rectangles as (x0, y0, x1, y1).

    Returns
    -------
    float
        Gap in layout units; negative values are the overlap depth.
    """
    dx = max(b[0] - a[2], a[0] - b[2])
    dy = max(b[1] - a[3], a[1] - b[3])
    if dx < 0 and dy < 0:
        return max(dx, dy)
    return math.hypot(max(dx, 0), max(dy, 0))


def _rect_edges(r):
    """Return the four sides of a rectangle as segments.

    Parameters
    ----------
    r : tuple of float
        Rectangle as (x0, y0, x1, y1).

    Returns
    -------
    list of tuple
        Four ((x, y), (x, y)) segments.
    """
    x0, y0, x1, y1 = r
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]


def _seg_rect(p, q, r) -> float:
    """Return the distance from a segment to a rectangle's outline.

    Parameters
    ----------
    p, q : tuple of float
        End points of the segment.
    r : tuple of float
        Rectangle as (x0, y0, x1, y1).

    Returns
    -------
    float
        Distance in layout units; 0 when an end point lies inside or the
        segment crosses a side.
    """
    inside = lambda t: r[0] <= t[0] <= r[2] and r[1] <= t[1] <= r[3]  # noqa: E731
    if inside(p) or inside(q):
        return 0.0
    return min(_seg_seg(p, q, a, b) for a, b in _rect_edges(r))


def _segments(route: str):
    """Split a route into its segments.

    Parameters
    ----------
    route : str
        The route cell of the edges table.

    Returns
    -------
    list of tuple
        Consecutive point pairs.
    """
    pts = route_points(route)
    return list(zip(pts[:-1], pts[1:], strict=True))


def measure(fig, rec, nodes, edges) -> dict[str, float | str]:
    """Measure the layout clearances in points.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        The drawn figure; its canvas must have been drawn.
    rec : dict
        The record from `draw`.
    nodes : pandas.DataFrame
        Nodes table.
    edges : pandas.DataFrame
        Edges table.

    Returns
    -------
    dict
        Clearance name mapped to its value in points (or to a count or a
        location string). Keys (a)-(d) are the named clearances: risk
        transfer against the repayment edge and label, FEMA -> owners
        against Treasury -> NFIP and the NFIP box, text against boxes,
        frames and text, and where Congress -> FEMA ends on FEMA. The
        other keys are the global minima, edge crossings, route ends off
        their border, box slack and distance to the canvas edge.
    """
    pt = PT_PER_UNIT
    boxes = {i: _rect(n) for i, n in nodes.iterrows() if n["fill"] != "lane"}
    frames = {i: _rect(n) for i, n in nodes.iterrows() if n["fill"] == "lane"}
    lane_of = {i: n["lane"] for i, n in nodes.iterrows() if n["lane"]}
    labels = {i: _bbox_units(fig, t) for i, t in rec["labels"].items()}
    texts = {**{f"label:{edges.loc[i, 'label']}": b for i, b in labels.items()},
             **{f"lane title:{k}": _bbox_units(fig, t) for k, t in rec["lane_titles"].items()},
             "legend": _bbox_units(fig, rec["legend"])}
    segs = {i: _segments(e["route"]) for i, e in edges.iterrows()}
    name = {i: f"{e['source']}->{e['target']}" for i, e in edges.iterrows()}
    out: dict[str, float | str] = {}

    def edge_edge(i, j):
        return min(_seg_seg(p, q, r, s) for p, q in segs[i] for r, s in segs[j]) * pt

    def find(src, tgt):
        return edges.index[(edges["source"] == src) & (edges["target"] == tgt)][0]

    risk, repay = find("delivery", "fema"), find("nfip", "treasury")
    loans, f_o = find("treasury", "nfip"), find("fema", "owners")
    c_f = find("congress", "fema")
    out["(a) risk transfer to repayment edge"] = edge_edge(risk, repay)
    out["(a) risk transfer to repayment label"] = min(
        _seg_rect(p, q, labels[repay]) for p, q in segs[risk]) * pt
    out["(b) FEMA->owners to Treasury->NFIP edge"] = edge_edge(f_o, loans)
    out["(b) FEMA->owners to NFIP box"] = min(
        _seg_rect(p, q, boxes["nfip"]) for p, q in segs[f_o]) * pt
    end = route_points(edges.loc[c_f, "route"])[-1]
    fr = boxes["fema"]
    out["(d) Congress->FEMA end above FEMA top (0 = on it)"] = (end[1] - fr[3]) * pt
    out["(d) Congress->FEMA end to nearest FEMA corner"] = min(end[0] - fr[0], fr[2] - end[0]) * pt

    # (c) every label and text block against every box, frame line and other text
    worst = (math.inf, "")
    for a, ra in texts.items():
        for b, rb in boxes.items():
            g = _rect_rect(ra, rb) * pt
            worst = min(worst, (g, f"{a} | box {b}"))
        for b, rb in frames.items():
            if a == f"lane title:{b}":
                continue
            g = min(_seg_rect(p, q, ra) for p, q in _rect_edges(rb)) * pt
            worst = min(worst, (g, f"{a} | frame {b}"))
    out["(c) min text to box/frame"] = worst[0]
    out["(c) min text to box/frame at"] = worst[1]
    worst = (math.inf, "")
    keys = list(texts)
    for k, a in enumerate(keys):
        for b in keys[k + 1:]:
            worst = min(worst, (_rect_rect(texts[a], texts[b]) * pt, f"{a} | {b}"))
    out["(c) min text to text"] = worst[0]
    out["(c) min text to text at"] = worst[1]
    worst = (math.inf, "")
    for a, ra in texts.items():
        for j, js in segs.items():
            g = min(_seg_rect(p, q, ra) for p, q in js) * pt
            worst = min(worst, (g, f"{a} | edge {name[j]}"))
    out["text to any edge line (own included)"] = worst[0]
    out["text to any edge line at"] = worst[1]
    worst = (math.inf, "")
    for i, iseg in segs.items():
        ends = {edges.loc[i, "source"], edges.loc[i, "target"]}
        for b, rb in {**boxes, **frames}.items():
            if b in ends or lane_of.get(b) in ends:
                continue
            g = min(_seg_rect(p, q, rb) for p, q in iseg) * pt
            worst = min(worst, (g, f"edge {name[i]} | {b}"))
    out["edge line to a box/frame it does not join"] = worst[0]
    out["edge line to a box/frame at"] = worst[1]
    worst = (math.inf, "")
    n_cross = 0
    ids = list(segs)
    for k, i in enumerate(ids):
        for j in ids[k + 1:]:
            shared = ({edges.loc[i, "source"], edges.loc[i, "target"]}
                      & {edges.loc[j, "source"], edges.loc[j, "target"]})
            n_cross += any(_proper_cross(p, q, r, t) for p, q in segs[i]
                           for r, t in segs[j])
            if not shared:
                worst = min(worst, (edge_edge(i, j), f"{name[i]} | {name[j]}"))
    out["edge crossings"] = n_cross
    out["min edge to edge (no shared node)"] = worst[0]
    out["min edge to edge at"] = worst[1]
    # endpoints on borders
    bad = []
    for i, e in edges.iterrows():
        pts = route_points(e["route"])
        for node, p in ((e["source"], pts[0]), (e["target"], pts[-1])):
            r = boxes.get(node) or frames.get(node)
            on = min(_pt_seg(p, a, b) for a, b in _rect_edges(r))
            if on > 1e-9:
                bad.append(f"{name[i]} {node} off by {on * pt:.2f} pt")
    out["route ends off their border"] = "; ".join(bad) or "none"
    # boxes vs their text
    tight = []
    for i, (w, h) in rec["needed"].items():
        n = nodes.loc[i]
        tight.append((min(n["w"] - w, n["h"] - h) * pt, i))
    out["min box slack over text+pad (pt)"] = min(tight)[0]
    out["min box slack at"] = min(tight)[1]
    # nothing drawn closer to the canvas edge than this
    drawn = {**texts, **{f"box {b}": r for b, r in boxes.items()},
             **{f"frame {b}": r for b, r in frames.items()}}
    worst = min((min(r[0], r[1], CANVAS_W - r[2], CANVAS_H - r[3]) * pt, k)
                for k, r in drawn.items())
    out["min distance to the canvas edge"] = worst[0]
    out["min distance to the canvas edge at"] = worst[1]
    return out


def fitted_sizes(rec, nodes) -> dict[str, tuple[float, float]]:
    """Compute box sizes from their text.

    Parameters
    ----------
    rec : dict
        The record from `draw`.
    nodes : pandas.DataFrame
        Nodes table.

    Returns
    -------
    dict
        Node id mapped to (w, h): the text plus padding, rounded up to
        0.05. The boxes of the delivery lane (one per era) share the
        widest one's width.
    """
    def up(v):
        return math.ceil(v / 0.05 - 1e-9) * 0.05
    size = {i: (up(w), up(h)) for i, (w, h) in rec["needed"].items()}
    for lane in {n for n in nodes["lane"] if n}:
        members = [i for i in size if nodes.loc[i, "lane"] == lane]
        if lane == "delivery":
            wmax = max(size[i][0] for i in members)
            for i in members:
                size[i] = (wmax, size[i][1])
    return size


def stage_inputs(base_dir: str = BASE_DIR) -> list:
    """Return the two reference tables the script reads.

    Parameters
    ----------
    base_dir : str, default BASE_DIR
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        The nodes and edges tables, as tracked reference files.
    """
    import core_io
    ref = os.path.join(base_dir, "data", "reference")
    return [core_io.StageInput(path=os.path.join(ref, name),
                               produced_by=core_io.TRACKED_REFERENCE_ORIGIN)
            for name in ("stakeholder_map_nodes.csv", "stakeholder_map_edges.csv")]


def render(out_dir: str) -> tuple[list[str], dict[str, float | str]]:
    """Draw the map from the two tables, measure it and save it.

    Parameters
    ----------
    out_dir : str
        Directory for the PNG and the PDF.

    Returns
    -------
    paths : list of str
        Paths of the PNG and the PDF.
    clearances : dict
        The clearances from `measure`.
    """
    import matplotlib.pyplot as plt
    nodes, edges = read_nodes(), read_edges()
    fig, rec = draw(nodes, edges)
    fig.canvas.draw()
    clearances = measure(fig, rec, nodes, edges)
    paths = save(fig, out_dir)
    plt.close(fig)
    return paths, clearances


def main() -> int:
    """Render the map; with the default --out also write the manifest.

    Returns
    -------
    int
        Exit code 0.
    """
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=OUT_FIGS,
                    help="figure directory; any other than the default is a dry "
                         "render and writes no manifest")
    ap.add_argument("--fit", action="store_true", help="print text-fitted box sizes")
    ap.add_argument("--measure", action="store_true", help="print the clearances")
    a = ap.parse_args()
    if a.fit:
        nodes, edges = read_nodes(), read_edges()
        fig, rec = draw(nodes, edges)
        fig.canvas.draw()
        for i, (w, h) in fitted_sizes(rec, nodes).items():
            n = nodes.loc[i]
            flag = "" if (abs(n["w"] - w) < 1e-9 and abs(n["h"] - h) < 1e-9) else "  <- change"
            print(f"{i:12s} w {n['w']:.2f} -> {w:.2f}   h {n['h']:.2f} -> {h:.2f}{flag}")
        return 0
    import time

    import core_io
    started = time.time()
    inputs = stage_inputs(BASE_DIR)
    core_io.validate_inputs(inputs, BASE_DIR)
    paths, clearances = render(a.out)
    if a.measure:
        for k, v in clearances.items():
            print(f"{k:55s} {v:.2f}" if isinstance(v, float) else f"{k:55s} {v}")
    for p in paths:
        print("wrote", p)
    if os.path.abspath(a.out) != os.path.abspath(OUT_FIGS):
        print("dry render: no manifest")
        return 0
    manifest = core_io.stage_manifest(
        analysis="FIG-SM: NFIP stakeholder map (background chapter)",
        script="scripts/stakeholder_map.py", base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs],
        outputs=[core_io.project_relative(p, BASE_DIR) for p in paths],
        runtime_seconds=time.time() - started,
        git=core_io.git_state(BASE_DIR), seed=None,
        extra={"figure_sha256": core_io.figure_hashes(paths, BASE_DIR),
               "caption_footnote": header_comment(),
               "layout_clearances_pt": {k: round(v, 2) if isinstance(v, float) else v
                                        for k, v in clearances.items()}})
    print("wrote", core_io.write_manifest(MANIFEST_PATH, manifest, BASE_DIR))
    return 0


if __name__ == "__main__":
    sys.exit(main())
