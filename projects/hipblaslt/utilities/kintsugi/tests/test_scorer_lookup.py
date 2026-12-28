# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What the two scorer loaders share and what each keeps.

The forecast loader (``space.origami.locate``) and the ranking loader
(``advisor.zeroshot.scoring.native_module``) find the module beside ``origami-score`` with one
step and convert a reduction with one table; each then applies its own interface check. The
modules here are stand-ins: no scorer is built or needed.
"""

import ast
from pathlib import Path

import pytest
from kintsugi import native
from kintsugi.advisor.zeroshot import provenance, scoring
from kintsugi.space import origami

SCORER = Path(__file__).resolve().parents[5] / "shared" / "origami" / "edit_delta" / "score.py.in"


class Module:
    """A stand-in scorer module with every entry point except ``missing``."""

    def __init__(self, path, missing=(), parity=scoring.RANK_PARITY):
        self.__file__ = str(path)
        self.RANK_PARITY = parity
        self._missing = missing

    def __getattr__(self, name):
        if name in self._missing or name.startswith("__"):
            raise AttributeError(name)
        return lambda *args, **kwargs: None


@pytest.fixture
def executable(tmp_path, monkeypatch):
    """An ``origami-score`` in a directory of its own, named by ``KINTSUGI_SCORER``."""
    found = tmp_path.resolve() / "build" / "origami-score"
    found.parent.mkdir()
    found.write_text("#!/bin/sh\n")
    found.chmod(0o755)
    monkeypatch.setenv("KINTSUGI_SCORER", str(found))
    return found


def build(monkeypatch, executable, **options):
    """Put an extension file beside ``executable`` and make it load as a stand-in module."""
    path = executable.parent / f"{native.MODULE}.cpython-312-x86_64-linux-gnu.so"
    path.write_bytes(b"")
    module = Module(path, **options)
    monkeypatch.setitem(native._EXTENSIONS, str(path), module)
    return path, module


# --- the shared lookup -----------------------------------------------------------------------


def test_both_loaders_load_the_module_beside_the_executable(executable, monkeypatch):
    path, module = build(monkeypatch, executable)
    (executable.parent / f"{native.MODULE}.later.so").write_bytes(b"")  # first in name order wins
    assert native.extension_file(native.module_directory(executable)) == path
    assert scoring.native_module() == (module, str(path))
    assert origami.locate() is module
    # A link to the executable leads to the directory the module was built into.
    link = executable.parents[1] / "bin" / "origami-score"
    link.parent.mkdir()
    link.symlink_to(executable)
    monkeypatch.setenv("KINTSUGI_SCORER", str(link))
    assert native.module_directory(link) == executable.parent
    assert scoring.native_module(str(link)) == scoring.native_module() == (module, str(path))
    assert origami.locate() is module


def test_each_loader_keeps_its_own_interface_check(executable, monkeypatch):
    # Without a ranking entry point, or of an older binding generation: forecasts only.
    for lacking in ({"missing": ("rank_picks",)}, {"parity": scoring.RANK_PARITY - 1}):
        _, module = build(monkeypatch, executable, **lacking)
        assert origami.locate() is module
        with pytest.raises(ValueError, match="rebuild origami-score"):
            scoring.native_module()
    # Without a forecast entry point: rankings only.
    path, module = build(monkeypatch, executable, missing=("score_kernels",))
    assert scoring.native_module() == (module, str(path))
    with pytest.raises(ValueError, match="score_kernels"):
        origami.locate()


def test_only_the_forecast_loader_takes_a_source_module(executable):
    source = "def score(*args):\n    return {}\n\n\ndef score_kernels(*args):\n    return {}\n"
    (executable.parent / f"{native.MODULE}.py").write_text(source)
    assert all(callable(getattr(origami.locate(), name)) for name in origami.INTERFACE)
    assert native.extension_file(executable.parent, (".so", ".pyd")) is None
    with pytest.raises(ValueError, match=f"no {native.MODULE} module beside"):
        scoring.native_module()


def test_without_the_executable_one_loader_has_no_scorer_and_one_says_why(tmp_path, monkeypatch):
    monkeypatch.setenv("KINTSUGI_SCORER", str(tmp_path / "origami-score"))
    assert origami.locate() is None
    with pytest.raises(ValueError, match="is not installed"):
        scoring.native_module()


def test_the_shared_step_is_in_the_source_identity_of_a_job():
    """The digest a job records, and the coverage cache is keyed by, covers the lookup."""
    assert Path(native.__file__).resolve() in provenance.source_files()


# --- the shared accumulation table -----------------------------------------------------------


def test_the_loaders_convert_a_reduction_with_one_table():
    assert scoring.ACCUMULATION is origami.ACCUMULATION is native.ACCUMULATION
    codes = {name: code for name, code in native.ACCUMULATION.items() if name is not None}
    assert sorted(codes.values()) == [1, 2, 3, 4] and native.ACCUMULATION[None] == 0
    for name, code in native.ACCUMULATION.items():
        assert scoring.runtime_fields({"_GlobalAccumulation": name})["_GlobalAccumulation"] == code
        solution, _, _ = origami.inputs({"solution/_GlobalAccumulation": name})
        assert solution["_GlobalAccumulation"] == code
    # A name outside the table: no reduction for a ranking, no code for a forecast.
    for name in ("None", "Unlisted"):
        assert scoring.runtime_fields({"_GlobalAccumulation": name})["_GlobalAccumulation"] == 0
        solution, _, _ = origami.inputs({"solution/_GlobalAccumulation": name})
        assert solution["_GlobalAccumulation"] is None


def test_the_table_is_the_one_origami_score_converts_with():
    if not SCORER.is_file():
        pytest.skip(f"requires the Origami source {SCORER}")
    tree = ast.parse(SCORER.read_text(encoding="utf-8"))
    tables = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "ACCUMULATION"
    ]
    assert [ast.literal_eval(table) for table in tables] == [native.ACCUMULATION]
