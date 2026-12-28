# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Compare the guide with the package it describes."""

import re
from pathlib import Path

from .. import __all__ as planner_names
from ..space import __all__ as space_names

GUIDE = Path(__file__).resolve().parents[1] / "README.md"


def test_guide_names_every_exported_name():
    text = GUIDE.read_text(encoding="utf-8")
    section = text[text.index("\n## Python API") : text.index("\n## Documents")]
    named = set(re.findall(r"[A-Za-z_]+", section))
    assert not sorted({*planner_names, *space_names} - named)
