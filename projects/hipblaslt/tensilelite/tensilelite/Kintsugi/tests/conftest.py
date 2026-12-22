# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from ... import LibraryIO
from .. import automatic, load_logic


@pytest.fixture(scope="session")
def native_helper(tmp_path_factory):
    """Build only the host helper when testing a source tree with a prebuilt rocisa."""
    if calculate := automatic._native_calculator():
        return calculate

    source = Path(__file__).resolve().parents[1] / "native"
    build = tmp_path_factory.mktemp("native")
    subprocess.run(
        ["cmake", "-S", source, "-B", build, f"-DPython_EXECUTABLE={sys.executable}"],
        check=True,
    )
    subprocess.run(["cmake", "--build", build, "--parallel", "4"], check=True)
    subprocess.run(["cmake", "--install", build, "--prefix", build / "install"], check=True)
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(build / "install"))
        from _tensilelite_gsu import calculate

    return calculate


@pytest.fixture
def native_split(monkeypatch, native_helper):
    monkeypatch.setattr(automatic, "_native_calculator", lambda: native_helper)


@pytest.fixture(scope="session")
def logic_file():
    return Path(__file__).with_name("fixtures") / "gfx942.yaml"


@pytest.fixture
def logic_data(logic_file, monkeypatch):
    """Allow one test to vary the input; LibraryIO normalizes each copy in place."""
    data = LibraryIO.read(str(logic_file), customizedLoader=True)
    monkeypatch.setattr(LibraryIO, "read", lambda *args, **kwargs: deepcopy(data))
    return data


@pytest.fixture
def auto_logic(logic_data):
    logic_data["LibraryType"] = "GridBased"
    for solution in logic_data["Solutions"]:
        solution.update(GlobalSplitU=-1, GlobalSplitUAlgorithm="MultipleBufferSingleKernel")
    logic_data["ExactLogic"] = [
        [[32, 8388608, 1, 10], [0, 1.0]],
        [[10, 32, 1, 8388608], [1, 1.0]],
        [[8388608, 10, 1, 32], [0, 1.0]],
    ]
    return logic_data


@pytest.fixture(scope="session")
def incumbents(logic_file):
    return load_logic(logic_file).solutions


@pytest.fixture(scope="session")
def grid(tmp_path_factory):
    """The largest shipped logic file, activated once in a fresh process and measured."""
    from .space_cases import GRID, measured_witnesses, shipped

    output = tmp_path_factory.mktemp("grid") / "space.json"
    return measured_witnesses(shipped(GRID), output)
