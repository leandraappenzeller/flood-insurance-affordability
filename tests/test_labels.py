"""test_labels.py - the glossary is complete

COVERS    labels
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  CL-4.3

src/labels.py is the one source of every human-readable label (CL-4.3). A key
without a label, a unit or a definition would put an empty string on an axis
or into a *_label column, so every key must carry all three.
"""

from __future__ import annotations

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import labels as GL                                               # noqa: E402


def test_every_key_has_label_unit_and_definition():
    assert GL.LABEL, "the glossary is empty"
    assert set(GL.LABEL) == set(GL.UNIT) == set(GL.DEFINITION)
    missing = [k for k in GL.LABEL
               if not (GL.LABEL[k].strip() and GL.UNIT[k].strip()
                       and GL.DEFINITION[k].strip())]
    assert missing == [], f"keys without a label, unit or definition: {missing}"
