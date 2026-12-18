# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest

from .. import load_logic


@pytest.fixture(scope="session")
def logic_file():
    hipblaslt = Path(__file__).resolve().parents[4]
    return (
        hipblaslt
        / "library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942"
        / "Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml"
    )


@pytest.fixture(scope="session")
def incumbents(logic_file):
    return load_logic(logic_file).solutions
