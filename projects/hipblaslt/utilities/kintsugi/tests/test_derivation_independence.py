# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A certificate depends on its candidate alone.

The same candidates derived in order, reversed, one generator session each, and one per fresh
process give identical certificates (verdict, reasons, derived state, digest). This is what
lets derivation be split across processes. Real generator on the CPU; skipped without it.
"""

import pytest

from . import derivation_cases as cases
from .advisor_cases import needs_generator

ARCH = "gfx1201"


@needs_generator
@pytest.mark.parametrize(
    "label, layout, mode", [("f16->f16/f32", "NN", "mi"), ("f32->f32/f32", "NN", "mac")]
)
def test_certificates_do_not_depend_on_order_session_or_process(label, layout, mode):
    from kintsugi.advisor.zeroshot.oracle import Oracle, ToolError

    problem = cases.problem(label, layout)
    try:
        Oracle(ARCH, problem)  # the toolchain probe every oracle of either mode starts with
    except ToolError as error:
        pytest.skip(f"no ROCm toolchain for {ARCH}: {error}")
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
