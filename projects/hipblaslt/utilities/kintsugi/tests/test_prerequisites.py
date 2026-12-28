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
    for marker, start, _ in conftest.UNGATED:
        module, _, name = start.partition("::")
        assert marker in prerequisites.MARKERS
        assert f"\ndef {name.rstrip('[')}(" in (TESTS / module).read_text(), start


@pytest.mark.parametrize(
    "lacking, marks", [({}, ["generator"]), ({"generator": "no rocisa"}, ["generator", "skip"])]
)
def test_an_ungated_test_takes_the_marker_and_skips_without_the_prerequisite(
    monkeypatch, lacking, marks
):
    monkeypatch.setattr(conftest, "absent", lambda: lacking)
    marker, start, end = next(entry for entry in conftest.UNGATED if entry[2])
    module, _, name = start.partition("::")
    ungated = collected(module, f"{name}arguments12{end}")
    others = [
        collected(module, f"{name}arguments0-other]"),
        collected(f"nested/{module}", ungated.name),
    ]
    added = []
    for item in (ungated, *others):
        item.add_marker = lambda mark, item=item: added.append((item, mark))
    conftest.pytest_collection_modifyitems([ungated, *others])
    assert all(item is ungated for item, _ in added)
    assert [getattr(mark, "name", mark) for _, mark in added] == marks
    assert marker == "generator"


def test_absent_names_the_prerequisites_this_run_lacks(monkeypatch, tmp_path):
    scorer = tmp_path / "origami-score"
    scorer.write_text("#!/bin/sh\n")
    scorer.chmod(0o755)
    monkeypatch.setattr(prerequisites, "generator_available", lambda: True)
    monkeypatch.setenv("KINTSUGI_SCORER", str(scorer))
    assert conftest.absent() == {}
    monkeypatch.setattr(prerequisites, "generator_available", lambda: False)
    monkeypatch.setenv("KINTSUGI_SCORER", str(tmp_path / "missing"))
    assert set(conftest.absent()) == {"generator", "origami"}
    assert all(
        prerequisites.missing(reason) == [name] for name, reason in conftest.absent().items()
    )
