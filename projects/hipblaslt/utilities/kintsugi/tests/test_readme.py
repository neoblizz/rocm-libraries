# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Compare the guides' tables with the code they describe.

``test_cli.test_readme_covers_command_help`` does the same for command-line options.
"""

import ast
import re
from pathlib import Path

from ..mcp.tools import TOOLS, Handlers

PACKAGE = Path(__file__).resolve().parents[1]
PLANNER = PACKAGE.parents[1] / "tensilelite" / "tensilelite" / "Kintsugi"
GUIDES = [PACKAGE / "README.md", PLANNER / "README.md"]
VARIABLE = re.compile(r"KINTSUGI_[A-Z][A-Z0-9_]*")
SCHEMA = re.compile(r"\bkintsugi\.[a-z][a-z-]*/[0-9]+\b")


def test_guide_lists_every_mcp_tool():
    guide = GUIDES[0].read_text(encoding="utf-8")
    listed = re.findall(r"^\| `(kintsugi_[a-z_]+)` \|", guide, re.MULTILINE)
    names = [tool["name"] for tool in TOOLS]
    assert sorted(listed) == sorted(names)
    # A tool is served by the handler method of its name, so the two sets must match too.
    handlers = {
        f"kintsugi_{name}"
        for name, value in vars(Handlers).items()
        if callable(value) and not name.startswith("_") and name != "call"
    }
    assert handlers == set(names)


def test_guides_list_every_environment_variable():
    """The variables the code reads and the ones the guides document are the same set.

    Read: a string constant that is exactly a ``KINTSUGI_*`` name in Python, an expansion in
    a shell script. Documented: a row of this guide's Environment table, or a code span of
    the planner's guide. Help text and prose that merely mention a name count on neither side.
    """
    read = set()
    for root in (PACKAGE, PLANNER):
        for path in root.rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if VARIABLE.fullmatch(node.value):
                        read.add(node.value)
        for path in root.rglob("*.sh"):
            expansions = re.findall(
                rf"\$\{{?({VARIABLE.pattern})", path.read_text(encoding="utf-8")
            )
            read.update(expansions)
    rows = re.findall(
        rf"^\| `({VARIABLE.pattern})` \|", GUIDES[0].read_text(encoding="utf-8"), re.M
    )
    spans = re.findall(rf"`({VARIABLE.pattern})", GUIDES[1].read_text(encoding="utf-8"))
    assert read == {*rows, *spans}


def test_guides_name_every_schema():
    """Every ``kintsugi.<name>/<version>`` the code reads or writes is named in a document."""
    used = set()
    for root in (PACKAGE, PLANNER):
        for path in root.rglob("*.py"):
            if "tests" not in path.relative_to(root).parts:
                used.update(SCHEMA.findall(path.read_text(encoding="utf-8")))
    named = set()
    for guide in [*GUIDES, *sorted(PACKAGE.glob("KINTSUGI_ZERO_SHOT*.md"))]:
        named.update(SCHEMA.findall(guide.read_text(encoding="utf-8")))
    assert not sorted(used - named)
