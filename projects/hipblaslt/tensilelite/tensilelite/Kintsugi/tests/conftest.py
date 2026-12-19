# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

from copy import deepcopy
from pathlib import Path

import pytest

from ... import LibraryIO
from .. import load_logic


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
