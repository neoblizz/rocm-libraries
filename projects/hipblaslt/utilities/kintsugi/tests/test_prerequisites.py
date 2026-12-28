# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""This suite's tests carry the markers of what they need beyond Python."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from tensilelite.Kintsugi.tests import prerequisites

from . import conftest

TESTS = Path(__file__).parent


def collected(module, name, fixtures=()):
    """What the marker derivation reads of a test of this directory."""
    return SimpleNamespace(
        path=TESTS / module,
        name=name,
        originalname=name,
        fixturenames=list(fixtures),
        iter_markers=lambda: iter(()),
    )


def test_the_markers_are_declared(pytestconfig):
    declared = {line.split(":")[0].strip() for line in pytestconfig.getini("markers")}
    assert set(prerequisites.MARKERS) <= declared


@pytest.mark.parametrize(
    "module, name, fixtures, names",
    [
        # A skip in the test, and one in a module with its own import guard and a fixture.
        (
            "test_graph.py",
            "test_shipped_logic_agrees_with_decoded_solution_names",
            (),
            ["shipped_logic"],
        ),
        (
            "test_real_logic.py",
            "test_gfx1201_list_layout_patches_by_line",
            ("prerequisites", "tmp_path"),
            ["generator", "origami", "shipped_logic"],
        ),
        ("test_graph.py", "test_no_such_test", (), []),
    ],
)
def test_real_tests_need_what_their_skips_say(module, name, fixtures, names):
    found = prerequisites.needs(collected(module, name, fixtures), prerequisites.Sources())
    assert found == names


def test_every_ungated_test_exists():
    for start, _ in conftest.UNGATED:
        module, _, name = start.partition("::")
        assert f"\ndef {name.rstrip('[')}(" in (TESTS / module).read_text(), start


def test_ungated_tests_take_the_marker_and_skip_without_the_generator(monkeypatch):
    def run(available):
        monkeypatch.setattr(prerequisites, "generator_available", lambda: available)
        start, end = conftest.UNGATED[1]
        module, _, name = start.partition("::")
        ungated = collected(module, f"{name}arguments12{end}")
        other = collected(module, f"{name}arguments0-other]")
        elsewhere = collected(f"nested/{module}", ungated.name)
        added = []
        for item in (ungated, other, elsewhere):
            item.add_marker = lambda mark, item=item: added.append((item, mark))
        conftest.pytest_collection_modifyitems([ungated, other, elsewhere])
        assert all(item is ungated for item, _ in added)
        return [getattr(mark, "name", mark) for _, mark in added]

    assert run(True) == ["generator"]
    assert run(False) == ["generator", "skip"]
