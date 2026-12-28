# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The prerequisite markers follow the skips a test can reach."""

import importlib
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from . import conftest, prerequisites
from .prerequisites import Sources, missing, needs

PACKAGE_ROOT = Path(__file__).resolve().parents[3]

HELPERS = """
import pytest

def shipped(path):
    if not path.is_file():
        pytest.skip(f"requires the shipped logic file {path.name}")
    return path

def generator():
    pytest.importorskip("rocisa", reason="requires the TensileLite rocisa module")

def first(): return second()
def second(): return first() or shipped(None)
"""
CONFTEST = """
import pytest

@pytest.fixture
def scorer():
    pytest.skip("set KINTSUGI_SCORER or put origami-score on PATH")

@pytest.fixture
def grid():
    from .helpers import shipped
    return shipped(None)
"""
MODULE = """
import pytest
from . import helpers
from .helpers import generator, shipped, first, second
from .helpers import shipped as logic_file

unused = pytest.mark.skip(reason="requires the shipped logic tree")

@pytest.fixture
def document():
    generator()

def test_plain(): assert True
def test_literal(): pytest.skip("requires the shipped gfx942 Equality logic")
def test_helper(): shipped(None)
def test_renamed(): logic_file(None)
def test_module_fixture(document): pass
def test_directory_fixture(scorer): pass
def test_local_import(grid): pass
def test_cycle(): first()
def test_cycle_entered_later(): second()
def test_unnamed_import(): pytest.importorskip("tensilelite.Kintsugi.space.catalog")
def test_expected(): helpers.shipped(None)
def test_shadowed(tmp_path):
    shipped = tmp_path / "logic"
    document = [shipped]
    return document
def test_other_skip(): pytest.skip("needs strace")
def test_nested():
    def inner(): shipped(None)
    return inner
"""


def item(directory, name, fixtures=(), marks=(), module="test_sample.py"):
    """What ``needs`` reads of a collected test."""
    return SimpleNamespace(
        path=directory / module,
        name=name,
        originalname=name.partition("[")[0],
        fixturenames=list(fixtures),
        iter_markers=lambda: iter(marks),
    )


@pytest.fixture
def directory(tmp_path):
    for name, text in (
        ("helpers.py", HELPERS),
        ("conftest.py", CONFTEST),
        ("test_sample.py", MODULE),
        ("test_guarded.py", 'import pytest\npytest.importorskip("rocisa")\ndef test_one(): pass\n'),
    ):
        (tmp_path / name).write_text(text)
    return tmp_path


@pytest.mark.parametrize(
    "reason, names",
    [
        ("requires TensileLite's library loader", ["generator"]),
        ("requires TensileLite", ["generator"]),
        ("requires the TensileLite Python environment", ["generator"]),
        ("requires the TensileLite rocisa module", ["generator"]),
        ("could not import 'tensilelite.Kintsugi.space.catalog': No module", ["generator"]),
        ("set KINTSUGI_SCORER or put origami-score on PATH", ["origami"]),
        ("requires an origami-score built with rank_latency's mi_known", ["origami"]),
        ("requires the native Origami scorer beside origami-score", ["origami"]),
        ("optional browser test", ["browser"]),
        ("optional browser test: set KINTSUGI_CHROMIUM", ["browser"]),
        ("KINTSUGI_CHROMIUM=1, and Playwright installed no Chromium", ["browser"]),
        ("requires the shipped logic file a.yaml", ["shipped_logic"]),
        ("requires the shipped logic tree", ["shipped_logic"]),
        ("requires the Origami source shared/origami/x.cpp", []),
        ("needs strace", []),
    ],
)
def test_a_skip_reason_names_the_missing_prerequisite(reason, names):
    assert missing(reason) == names


@pytest.mark.parametrize(
    "name, fixtures, names",
    [
        ("test_plain", (), []),
        ("test_literal", (), ["shipped_logic"]),
        ("test_helper", (), ["shipped_logic"]),
        ("test_renamed", (), ["shipped_logic"]),
        ("test_module_fixture", ("document",), ["generator"]),
        ("test_directory_fixture", ("scorer",), ["origami"]),
        ("test_local_import", ("grid",), ["shipped_logic"]),
        ("test_cycle", (), ["shipped_logic"]),
        ("test_cycle_entered_later", (), ["shipped_logic"]),
        ("test_unnamed_import", (), ["generator"]),
        ("test_nested", (), ["shipped_logic"]),
        ("test_helper[case0]", ("tmp_path", "request"), ["shipped_logic"]),
        # A call through a module, a local of the same name and another reason are not followed.
        ("test_expected", (), []),
        ("test_shadowed", ("tmp_path",), []),
        ("test_other_skip", (), []),
    ],
)
def test_a_test_needs_what_it_its_fixtures_and_their_helpers_can_skip_for(
    directory, name, fixtures, names
):
    assert needs(item(directory, name, fixtures), Sources()) == names


def test_a_cycle_of_helpers_gives_each_the_skips_of_all(directory):
    sources = Sources()
    assert needs(item(directory, "test_cycle"), sources) == ["shipped_logic"]
    assert needs(item(directory, "test_cycle_entered_later"), sources) == ["shipped_logic"]


def test_marks_and_module_level_skips_count_too(directory):
    browser = SimpleNamespace(
        name="skipif", args=(False,), kwargs={"reason": "optional browser test"}
    )
    tree = SimpleNamespace(name="skip", args=("requires the shipped logic tree",), kwargs={})
    other = SimpleNamespace(name="parametrize", args=("requires TensileLite",), kwargs={})
    marked = item(directory, "test_plain", marks=[browser, tree, other])
    assert needs(marked, Sources()) == ["browser", "shipped_logic"]
    assert needs(item(directory, "test_one", module="test_guarded.py"), Sources()) == ["generator"]


def test_only_the_tests_of_the_directory_are_marked(directory):
    added = []
    here = item(directory, "test_helper")
    here.add_marker = added.append
    elsewhere = item(directory / "nested", "test_helper")
    elsewhere.add_marker = added.append
    prerequisites.mark([here, elsewhere], directory)
    assert added == ["shipped_logic"]


def test_a_case_that_needs_less_is_spared_the_marker(directory):
    added = []
    cases = [item(directory, f"test_helper[{case}]") for case in ("fixture", "shipped")]
    for case in cases:
        case.add_marker = lambda name, case=case: added.append((case.name, name))
    prerequisites.mark(
        cases, directory, {"test_sample.py::test_helper[fixture]": {"shipped_logic"}}
    )
    assert added == [("test_helper[shipped]", "shipped_logic")]


def test_each_marker_is_declared_once_beside_the_configured_ones():
    lines = ["gpu: Tests requiring GPU hardware"]
    config = SimpleNamespace(
        getini=lambda name: lines, addinivalue_line=lambda name, line: lines.append(line)
    )
    prerequisites.register(config)
    prerequisites.register(config)
    assert [line.split(":")[0] for line in lines] == [
        "gpu",
        *(name for name in prerequisites.MARKERS if name != "gpu"),
    ]


def report(reason, **fields):
    return SimpleNamespace(
        skipped=True, outcome="skipped", longrepr=("test_x.py", 3, f"Skipped: {reason}"), **fields
    )


def test_no_skip_fails_a_test_that_skips_for_a_prerequisite(monkeypatch):
    monkeypatch.delenv(prerequisites.NO_SKIP, raising=False)
    skipped = report("requires the shipped logic tree")
    prerequisites.require(skipped)
    assert skipped.outcome == "skipped"

    monkeypatch.setenv(prerequisites.NO_SKIP, "1")
    prerequisites.require(skipped)
    assert skipped.outcome == "failed"
    assert "requires the shipped logic tree" in skipped.longrepr
    assert "shipped_logic" in skipped.longrepr

    unrelated, expected = report("needs strace"), report("requires TensileLite", wasxfail="")
    passed = SimpleNamespace(skipped=False, outcome="passed", longrepr=None)
    for other in (unrelated, expected, passed):
        before = other.outcome
        prerequisites.require(other)
        assert other.outcome == before


@pytest.fixture
def only(monkeypatch, tmp_path):
    """Make ``tmp_path`` the only place a rocisa can be imported from."""
    for name in [name for name in sys.modules if name.split(".")[0] == "rocisa"]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setattr(sys, "path", [str(tmp_path)])
    importlib.invalidate_caches()
    yield tmp_path
    for name in [name for name in sys.modules if name.split(".")[0] == "rocisa"]:
        del sys.modules[name]


def test_rocisa_sources_without_a_build_are_reported_absent(only):
    (only / "rocisa").mkdir()
    assert importlib.import_module("rocisa").__spec__.origin is None  # an empty namespace
    del sys.modules["rocisa"]
    assert not prerequisites.generator_available()
    prerequisites.hide_unbuilt_rocisa()
    with pytest.raises(ModuleNotFoundError) as error:
        importlib.import_module("rocisa")
    assert error.value.name == "rocisa"
    prerequisites.hide_unbuilt_rocisa()  # and again, once hidden


def test_a_built_or_missing_rocisa_is_left_alone(only):
    prerequisites.hide_unbuilt_rocisa()
    assert "rocisa" not in sys.modules and not prerequisites.generator_available()
    (only / "rocisa").mkdir()
    (only / "rocisa" / "__init__.py").write_text("rocIsa = object\n")
    importlib.invalidate_caches()
    prerequisites.hide_unbuilt_rocisa()
    assert prerequisites.generator_available()


def test_without_the_generator_its_modules_and_fixtures_skip(monkeypatch):
    monkeypatch.setattr(prerequisites, "generator_available", lambda: False)
    with pytest.raises(pytest.skip.Exception, match="requires the TensileLite rocisa module"):
        conftest.requires_generator()
    monkeypatch.setattr(prerequisites, "generator_available", lambda: True)
    conftest.requires_generator()


def test_the_generator_free_modules_import_without_rocisa():
    script = (
        "import importlib, json, sys\n"
        "sys.modules['rocisa'] = None\n"
        "failed = []\n"
        "for name in json.loads(sys.argv[1]):\n"
        "    try:\n"
        "        importlib.import_module('tensilelite.Kintsugi.tests.' + name)\n"
        "    except ImportError as error:\n"
        "        failed.append(f'{name}: {error}')\n"
        "print(json.dumps(failed))\n"
    )
    names = sorted(conftest.GENERATOR_FREE)
    assert all((Path(__file__).parent / f"{name}.py").is_file() for name in names)
    done = subprocess.run(
        [sys.executable, "-B", "-c", script, json.dumps(names)],
        cwd=PACKAGE_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout.splitlines()[-1]) == []
