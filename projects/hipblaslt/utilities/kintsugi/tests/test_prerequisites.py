# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""This suite's tests carry the markers of what they need beyond Python."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from tensilelite.Kintsugi.tests import prerequisites
from tensilelite.Kintsugi.tests.test_prerequisites import run_pytest

from . import conftest

TESTS = Path(__file__).parent
UTILITIES = TESTS.parents[1]
GENERATOR = UTILITIES.parent / "tensilelite"
USAGE_ERRORS = "test_space_config.py::test_unclear_requests_are_usage_errors"
WHOLE_MODULE = "kintsugi/tests/test_real_logic.py"  # skips as a whole without rocisa
# A plugin that writes the prerequisite markers of every collected test, by "file::test".
DUMP = f"""
import json, os
NAMES = {set(prerequisites.MARKERS)!r}
def pytest_collection_finish(session):
    marks = {{
        f"{{item.path.name}}::{{item.name}}": sorted({{m.name for m in item.iter_markers()}} & NAMES)
        for item in session.items
    }}
    with open(os.environ["MARKS_FILE"], "w") as out:
        json.dump(marks, out)
"""


@pytest.fixture(scope="module")
def plugins(tmp_path_factory):
    """A directory of plugins for real runs: ``no_rocisa`` and ``dump_marks``."""
    directory = tmp_path_factory.mktemp("plugins")
    (directory / "no_rocisa.py").write_text("import sys\nsys.modules['rocisa'] = None\n")
    (directory / "dump_marks.py").write_text(DUMP)
    return directory


@pytest.fixture(scope="module")
def marks(plugins):
    """The markers pytest's own collection gives the tests of the files the tables name."""
    files = {test.partition("::")[0] for _, test in conftest.UNGATED}
    files |= {"test_space_config.py", "test_graph.py", "test_real_logic.py"}
    out = plugins / "marks.json"
    targets = [f"kintsugi/tests/{name}" for name in sorted(files)]
    code, _, text = run_pytest(
        plugins, "--collect-only", "-p", "dump_marks", *targets, cwd=UTILITIES, MARKS_FILE=str(out)
    )
    assert code == 0, text
    return json.loads(out.read_text())


def test_the_markers_are_declared(pytestconfig):
    declared = {line.split(":")[0].strip() for line in pytestconfig.getini("markers")}
    assert set(prerequisites.MARKERS) <= declared


def test_each_ungated_test_is_collected_with_its_marker(marks):
    for marker, test in conftest.UNGATED:
        cases = [name for name in marks if name == test or name.startswith(f"{test}[")]
        assert cases, test
        assert all(marker in marks[name] for name in cases), test
        module = test.partition("::")[0]
        others = [found for name, found in marks.items() if name.startswith(f"{module}::")]
        assert any(marker not in found for found in others), module


def test_one_usage_error_case_needs_the_generator(marks):
    cases = {name: found for name, found in marks.items() if name.startswith(f"{USAGE_ERRORS}[")}
    needing = [name for name, found in cases.items() if "generator" in found]
    assert len(cases) > 1 and len(needing) == 1 and needing[0].endswith("-no 9]"), cases


def test_skips_in_a_test_and_at_the_top_of_a_module_give_their_markers(marks):
    logic = "test_graph.py::test_shipped_logic_agrees_with_decoded_solution_names"
    assert marks[logic] == ["shipped_logic"]
    whole = marks.get("test_real_logic.py::import")
    if whole is None:  # the module imported: its own guard, its fixture and the test's skip
        listed = "test_real_logic.py::test_gfx1201_list_layout_patches_by_line"
        assert marks[listed] == ["generator", "origami", "shipped_logic"]
    else:
        assert whole == ["generator"]


def test_without_their_prerequisite_the_ungated_tests_skip(plugins, tmp_path):
    targets = [f"kintsugi/tests/{test}" for _, test in conftest.UNGATED]
    lacking = {"KINTSUGI_SCORER": str(tmp_path / "missing"), "cwd": UTILITIES}
    code, counts, text = run_pytest(plugins, "-rs", "-p", "no_rocisa", *targets, **lacking)
    assert (code, counts) == (0, {"skipped": len(targets)}), text
    assert "requires the TensileLite rocisa module" in text
    assert "set KINTSUGI_SCORER or put origami-score on PATH" in text

    strict = {**lacking, prerequisites.NO_SKIP: "1"}
    code, counts, text = run_pytest(plugins, "-p", "no_rocisa", *targets, **strict)
    assert code == 1 and counts == {"error": len(targets)}, text


def test_a_module_skipped_as_a_whole_is_one_test_that_markers_select(plugins):
    plain = f"kintsugi/tests/test_prerequisites.py::{test_the_markers_are_declared.__name__}"
    targets = ("-p", "no_rocisa", WHOLE_MODULE, plain)
    code, counts, text = run_pytest(plugins, "-rs", *targets, cwd=UTILITIES)
    assert (code, counts) == (0, {"passed": 1, "skipped": 1}), text
    assert "test_real_logic.py: requires the TensileLite" in text

    strict = {prerequisites.NO_SKIP: "1", "cwd": UTILITIES}
    code, counts, text = run_pytest(plugins, *targets, **strict)
    assert code == 1 and counts == {"passed": 1, "error": 1}, text

    code, counts, text = run_pytest(plugins, "-m", "not generator", *targets, **strict)
    assert (code, counts) == (0, {"passed": 1, "deselected": 1}), text

    required = {**strict, prerequisites.REQUIRE: "generator"}
    code, _, text = run_pytest(plugins, "-m", "not generator", *targets, **required)
    assert code == pytest.ExitCode.USAGE_ERROR, text
    assert "no selected test carries generator" in text


def test_rocisa_imports_again_after_the_run_ends():
    script = (
        "import sys, pytest\n"
        "code = pytest.main(['-q', '-p', 'no:cacheprovider', sys.argv[1]])\n"
        "print('blocked' if sys.modules.get('rocisa', ...) is None else 'free', int(code))\n"
    )
    target = f"kintsugi/tests/test_prerequisites.py::{test_the_markers_are_declared.__name__}"
    # The two trees alone: rocisa is then the sources of the checkout, unless it is installed.
    environment = dict(os.environ, PYTHONPATH=os.pathsep.join([str(UTILITIES), str(GENERATOR)]))
    environment.pop("PYTEST_ADDOPTS", None)
    done = subprocess.run(
        [sys.executable, "-B", "-c", script, target],
        cwd=UTILITIES,
        env=environment,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert done.stdout.strip().splitlines()[-1] == "free 0", done.stdout + done.stderr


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
