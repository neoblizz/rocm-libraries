# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""An MX problem type on a kernel without a matrix instruction is refused with a reason.

MX scales are operands of the matrix instruction. A kernel without one
(``MatrixInstruction: []``) multiplies and accumulates with the MAC components, which take
no scale, so no such kernel can apply the scales of ``MXBlockA`` or ``MXBlockB``.
``Solution`` has to refuse the request with a reason. It used to raise
``KeyError: 'MIWaveTileA'`` or ``'MIWaveTileB'`` while it copied matrix-instruction keys
for the scale tensors, and a benchmark step reported that as
"Error processing permutation: 'MIWaveTileB'" and one kernel fewer.

Every case is one fork permutation of a benchmark config, derived as a benchmark step
derives it. CPU only: nothing is assembled or run.
"""

from copy import deepcopy

import pytest

import config_harness
from toolchain_test_helpers import shared_isa_info_map_or_skip, toolchain_for

pytestmark = pytest.mark.unit

_ARCHS = ["gfx942", "gfx950", "gfx1201", "gfx1250"]

_PROBLEM_TYPE = {
    "OperationType": "GEMM",
    "DataType": "F8",
    "DestDataType": "s",
    "ComputeDataType": "s",
    "HighPrecisionAccumulate": True,
    "TransposeA": False,
    "TransposeB": False,
    "UseBeta": True,
    "Batched": True,
}

_MX = {
    "a": {"MXBlockA": 32, "DataTypeMXSA": "E8"},
    "b": {"MXBlockB": 32, "DataTypeMXSB": "E8"},
    "both": {"MXBlockA": 32, "DataTypeMXSA": "E8", "MXBlockB": 32, "DataTypeMXSB": "E8"},
}

# A vector kernel: no matrix instruction.
_VECTOR_KERNEL = {
    "MatrixInstruction": [],
    "ThreadTile": [2, 2],
    "WorkGroup": [16, 16, 1],
    "DepthU": 8,
    "GlobalReadVectorWidthA": 1,
    "GlobalReadVectorWidthB": 1,
    "VectorWidthA": 1,
    "VectorWidthB": 1,
    "ScheduleIterAlg": 1,
    "PrefetchGlobalRead": 1,
    "GlobalSplitU": -1,
}

# A gfx1250 kernel that takes MX scales: they ride its matrix instruction.
_MATRIX_KERNEL = {
    "MatrixInstruction": [16, 16, 128, 1, 1, 2, 2, 2, 2],
    "DepthU": 128,
    "PrefetchGlobalRead": 2,
    "1LDSBuffer": 0,
    "GlobalSplitU": -1,
    "MXScaleFormat": "InMemorySwizzle",
    "TDMInst": 3,
    "LDSTrInst": True,
    "ExpandPointerSwap": False,
}

_REASON = (
    "reject: MX scales (MXBlockA=%d, MXBlockB=%d) are implemented only for kernels with a "
    "matrix instruction: the scales are operands of that instruction, which this kernel does "
    "not have. Set a MatrixInstruction"
)


def _reason(problemType):
    return _REASON % (problemType.get("MXBlockA", 0), problemType.get("MXBlockB", 0))


def _derive(arch, problemType, kernel, capsys):
    """Derive one kernel of one problem type for ``arch`` as a benchmark step does.

    Returns the Solution (None when it was not accepted), the step's record of the outcome,
    and the "reject:" lines it printed.
    """
    from tensilelite.BenchmarkProblems import _build_and_validate_solution
    from tensilelite.BenchmarkStructs import BenchmarkProcess, constructForkPermutations
    from tensilelite.Common.Types import makeDebugConfig

    shared_isa_info_map_or_skip(arch)
    assembler, isaInfoMap = toolchain_for(arch)
    sizeGroup = {
        "InitialSolutionParameters": None,
        "BenchmarkCommonParameters": [{"KernelLanguage": ["Assembly"]}],
        "ForkParameters": [{key: [value]} for key, value in kernel.items()],
        "BenchmarkJoinParameters": None,
        "BenchmarkFinalParameters": [{"ProblemSizes": [{"Exact": [128, 128, 1, 128]}]}],
    }
    outcome = {}
    capsys.readouterr()
    with config_harness._isolated_globals_with_isa(isaInfoMap):
        process = BenchmarkProcess(deepcopy(problemType), sizeGroup, False)
        step = process[0]
        (permutation,) = constructForkPermutations(step.forkParams, step.paramGroups)
        solution = {
            "ProblemType": deepcopy(process.problemType.state),
            "ISA": next(iter(isaInfoMap)),
        }
        solution.update(step.constantParams)
        solution.update(permutation)
        derived = _build_and_validate_solution(
            solution,
            assembler,
            makeDebugConfig({"PrintSolutionRejectionReason": True}),
            isaInfoMap,
            outcome=outcome,
        )
    rejections = [
        line.strip() for line in capsys.readouterr().out.splitlines() if line.startswith("reject:")
    ]
    return derived, outcome, rejections


def _assert_refused_for_the_missing_matrix_instruction(arch, problemType, kernel, capsys):
    derived, outcome, rejections = _derive(arch, problemType, kernel, capsys)
    # No exception: the step's handler would have recorded it, as "KeyError: 'MIWaveTileB'".
    assert "error" not in outcome, outcome["error"]
    assert derived is None
    assert outcome["check"] == "Valid"
    assert outcome["solution"]["Valid"] is False
    assert rejections == [_reason(problemType)]


@pytest.mark.parametrize("mx", sorted(_MX))
@pytest.mark.parametrize("arch", _ARCHS)
def test_mx_scales_on_a_vector_kernel_are_refused_with_a_reason(arch, mx, capsys):
    """Scales on A only, on B only and on both, with one reason on every architecture."""
    problemType = dict(_PROBLEM_TYPE, **_MX[mx])
    _assert_refused_for_the_missing_matrix_instruction(arch, problemType, _VECTOR_KERNEL, capsys)


def test_the_reported_request_is_refused_with_a_reason(capsys):
    """gfx1250, F8N x B8N with the scale on B: "Error processing permutation: 'MIWaveTileB'"."""
    problemType = dict(_PROBLEM_TYPE, DataType="F8N", DataTypeB="B8N", **_MX["b"])
    _assert_refused_for_the_missing_matrix_instruction(
        "gfx1250", problemType, _VECTOR_KERNEL, capsys
    )


@pytest.mark.parametrize("arch", ["gfx950", "gfx1250"])
def test_a_subtile_request_is_refused_for_the_missing_matrix_instruction(arch, capsys):
    """UseSubtileImpl, kept on gfx950 and gfx1250, reads matrix-instruction keys of its own."""
    problemType = dict(_PROBLEM_TYPE, **_MX["both"])
    kernel = dict(_VECTOR_KERNEL, UseSubtileImpl=True)
    _assert_refused_for_the_missing_matrix_instruction(arch, problemType, kernel, capsys)


@pytest.mark.parametrize(
    "mx, transposeA", [("a", True), ("b", False), ("both", True)], ids=["a", "b", "both"]
)
def test_mx_scales_on_a_matrix_instruction_still_derive(mx, transposeA, capsys):
    """The same scales on a kernel with a matrix instruction: accepted, with their keys derived."""
    problemType = dict(_PROBLEM_TYPE, TransposeA=transposeA, **_MX[mx])
    derived, outcome, rejections = _derive("gfx1250", problemType, _MATRIX_KERNEL, capsys)
    assert outcome == {} and rejections == []
    assert derived["Valid"] is True
    scaled = [tc for tc in "AB" if problemType.get("MXBlock" + tc)]
    for tc in "AB":
        if tc in scaled:
            assert derived["MIWaveTileMXS" + tc] == derived["MIWaveTile" + tc] == 2
        else:
            assert "MIWaveTileMXS" + tc not in derived
    assert derived["LocalReadVectorWidthMXS"] == derived["MIInputPerThreadMXS" + scaled[0]]


@pytest.mark.parametrize("arch", _ARCHS)
def test_a_vector_kernel_without_mx_scales_still_derives(arch, capsys):
    """The rule is about the scales: the same vector kernel of an fp32 problem type is accepted."""
    problemType = dict(_PROBLEM_TYPE, DataType="s")
    derived, outcome, rejections = _derive(arch, problemType, _VECTOR_KERNEL, capsys)
    assert outcome == {} and rejections == []
    assert derived["Valid"] is True
    assert derived["EnableMatrixInstruction"] is False
