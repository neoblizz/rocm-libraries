# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A certificate depends on its candidate alone.

The same candidates derived in order, reversed, one generator session each, and one per fresh
process give identical certificates (verdict, reasons, derived state, digest). This is what
lets derivation be split across processes. Real generator on the CPU; skipped without it or
without the ROCm compiler, and never for an error of the oracle.
"""

import pytest

from . import derivation_cases as cases
from .advisor_cases import needs_generator

ARCH = "gfx1201"


def requires_compiler():
    """Skip without the ROCm compiler TensileLite assembles with. TensileLite's own lookup
    answers, not the oracle under test: an oracle that fails with the compiler present fails
    the test."""
    from tensilelite.Toolchain.Validators import ToolchainDefaults, validateToolchain

    try:
        validateToolchain(ToolchainDefaults.CXX_COMPILER)
    except FileNotFoundError as error:
        pytest.skip(f"requires the ROCm compiler of the TensileLite generator: {error}")


@needs_generator
@pytest.mark.parametrize(
    "label, layout, mode", [("f16->f16/f32", "NN", "mi"), ("f32->f32/f32", "NN", "mac")]
)
def test_certificates_do_not_depend_on_order_session_or_process(label, layout, mode):
    requires_compiler()
    problem = cases.problem(label, layout)
    # No guard from here on: a ToolError of either mode's oracle is a failure of the oracle.
    shape = cases.instruction(ARCH, label, layout) if mode == "mi" else None
    assert mode == "mac" or shape is not None
    params = cases.candidates(shape, 12)
    reference = cases.derive(ARCH, problem, params)
    assert any(item["legal"] for item in reference)
    assert any(not item["legal"] for item in reference)
    assert cases.derive(ARCH, problem, params[::-1])[::-1] == reference
    order = [*range(1, len(params), 2), *range(0, len(params), 2)]
    each = cases.derive(ARCH, problem, [params[i] for i in order], sessions="each")
    assert [each[order.index(i)] for i in range(len(params))] == reference
    fresh = cases.derive_in_processes(ARCH, problem, [[item] for item in params], 4)
    assert [found[0] for found in fresh] == reference
