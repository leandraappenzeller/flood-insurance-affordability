"""Tests that the glossary in src/lib/labels.py is complete.

src/lib/labels.py is the one source of every human-readable label. A key
without a label, a unit or a definition would put an empty string on an
axis or into a *_label column, so every key must carry all three.

Notes
-----
Reads only the labels module.
"""

from __future__ import annotations

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import labels as GL  # noqa: E402


def test_every_key_has_label_unit_and_definition():
    assert GL.LABEL, "the glossary is empty"
    assert set(GL.LABEL) == set(GL.UNIT) == set(GL.DEFINITION)
    missing = [k for k in GL.LABEL
               if not (GL.LABEL[k].strip() and GL.UNIT[k].strip()
                       and GL.DEFINITION[k].strip())]
    assert missing == [], f"keys without a label, unit or definition: {missing}"


def test_print_size_draws_every_figure_at_the_thesis_text_width():
    """A figure designed wider keeps its aspect ratio at 16 cm."""
    w, h = GL.print_size(15.0, 4.9)
    assert w == GL.PRINT_WIDTH_IN
    assert abs(w * 2.54 - 16.0) < 1e-12
    assert abs(h / w - 4.9 / 15.0) < 1e-12
