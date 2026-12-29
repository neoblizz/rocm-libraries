# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""The automatic local read width of a gfx950 kernel with MX scales is sized against its LDS.

``calLRVWFor950MX`` picks ``LocalReadVectorWidthA`` and ``LocalReadVectorWidthB`` for a gfx950
kernel with MX scales. When the automatic width covers more than one matrix-instruction input
per thread, it keeps that wide read only if one LDS buffer of A, B, the scales and the metadata
fits ``MaxLDS`` and halves it otherwise, as ``calLRVW`` does for every other kernel.

That step called three LDS helpers with signatures they did not have, so every request that
reached it raised ``TypeError: ...calcLdsPad() takes 1 positional argument but 2 were given``,
and a benchmark step reported "Error processing permutation" and one kernel fewer, without a
reason. It is reached by half and bf16 data with MX scales on a 16x16x16 or 16x16x8 matrix
instruction (4 or 2 inputs per thread against an automatic width of 8) with a transposed LDS.
The scaled fp8 and fp4 instructions take 32 inputs per thread, so their automatic width never
exceeds one input.

Every case is one fork permutation of a benchmark config, derived as a benchmark step derives
it. CPU only: nothing is assembled or run.
"""

from copy import deepcopy

import pytest

import config_harness
from toolchain_test_helpers import shared_isa_info_map_or_skip, toolchain_for

pytestmark = pytest.mark.unit

_ARCH = "gfx950"

_PROBLEM_TYPE = {
    "OperationType": "GEMM",
    "DestDataType": "s",
    "ComputeDataType": "s",
    "HighPrecisionAccumulate": True,
    "MXBlockA": 32,
    "MXBlockB": 32,
    "TransposeA": True,
    "TransposeB": False,
    "UseBeta": True,
    "Batched": True,
}

# A 128x32 macro tile. One LDS buffer of half or bf16 data holds 41,600 bytes at DepthU 128 and
# 83,200 at DepthU 256 (A, B and the two scale tensors); the kernel has two buffers.
_KERNEL = {
    "MatrixInstruction": [16, 16, 16, 1, 1, 2, 2, 4, 1],
    "DepthU": 128,
    "PrefetchGlobalRead": 1,
    "PrefetchLocalRead": 1,
    "ScheduleIterAlg": 3,
    "TransposeLDS": 1,
    "1LDSBuffer": 0,
    "LocalReadVectorWidth": -1,
    "StaggerU": 0,
    "GlobalSplitU": 1,
    "UseSubtileImpl": True,
}

_LDS_SIZES = (
    "LdsNumElementsAlignedA",
    "LdsNumElementsAlignedB",
    "LdsNumElementsAlignedMXSA",
    "LdsNumElementsAlignedMXSB",
    "LdsNumElementsAlignedMetadata",
)


def _derive(dataType, kernel, capsys):
    """Derive one kernel of the MX problem type for gfx950 as a benchmark step does.

    Returns the derived state (also when it was refused), the step's record of the outcome
    and the "reject:" lines it printed.
    """
    from tensilelite.BenchmarkProblems import _build_and_validate_solution
    from tensilelite.BenchmarkStructs import BenchmarkProcess, constructForkPermutations
    from tensilelite.Common.Types import makeDebugConfig

    shared_isa_info_map_or_skip(_ARCH)
    assembler, isaInfoMap = toolchain_for(_ARCH)
    sizeGroup = {
        "InitialSolutionParameters": None,
        "BenchmarkCommonParameters": [{"KernelLanguage": ["Assembly"]}],
        "ForkParameters": [{key: [value]} for key, value in kernel.items()],
        "BenchmarkJoinParameters": None,
        "BenchmarkFinalParameters": [{"ProblemSizes": [{"Exact": [128, 128, 1, 256]}]}],
    }
    outcome = {}
    capsys.readouterr()
    with config_harness._isolated_globals_with_isa(isaInfoMap):
        process = BenchmarkProcess(dict(_PROBLEM_TYPE, DataType=dataType), sizeGroup, False)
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
    # No exception: the step's handler would have recorded it, as "TypeError: ...calcLdsPad()...".
    assert "error" not in outcome, outcome["error"]
    state = derived if derived is not None else outcome["solution"]
    return state, outcome, rejections


def _widths(state):
    return state["LocalReadVectorWidthA"], state["LocalReadVectorWidthB"]


def _lds_buffer_bytes(state):
    return sum(state[key] for key in _LDS_SIZES)


def _assert_same_as_explicit(state, rejections, dataType, kernel, width, capsys):
    """The automatic request derived what the same request with ``width`` asked for derives."""
    explicit, _, explicitRejections = _derive(
        dataType, dict(kernel, LocalReadVectorWidth=width), capsys
    )
    different = {
        key: (state.get(key), explicit.get(key))
        for key in sorted(set(state.keys()) | set(explicit.keys()))
        if repr(state.get(key)) != repr(explicit.get(key))
    }
    # The request itself: automatic against the width asked for.
    assert different == {"LocalReadVectorWidth": (-1, width)}
    assert rejections == explicitRejections


@pytest.mark.parametrize("transposeLDS", [-1, 1])
@pytest.mark.parametrize(
    "dataType, matrixInstruction, inputsPerThread",
    [
        ("H", [16, 16, 16, 1, 1, 2, 2, 4, 1], 4),
        ("B", [16, 16, 16, 1, 1, 2, 2, 4, 1], 4),
        ("B", [16, 16, 8, 1, 1, 2, 2, 4, 1], 2),
    ],
    ids=["half-16x16x16", "bf16-16x16x16", "bf16-16x16x8"],
)
def test_a_wide_automatic_width_is_kept_when_the_lds_fits(
    dataType, matrixInstruction, inputsPerThread, transposeLDS, capsys
):
    """16 bytes per local read: 8 two-byte elements, two or four inputs of the instruction."""
    kernel = dict(_KERNEL, MatrixInstruction=matrixInstruction, TransposeLDS=transposeLDS)
    state, outcome, rejections = _derive(dataType, kernel, capsys)
    assert outcome == {} and rejections == []
    assert state["Valid"] is True
    assert state["MIInputPerThread"] == inputsPerThread
    assert _widths(state) == (8, 8)
    assert _lds_buffer_bytes(state) == 41600 <= state["MaxLDS"]
    _assert_same_as_explicit(state, rejections, dataType, kernel, 8, capsys)


def test_a_wide_automatic_width_is_kept_when_only_the_whole_kernel_exceeds_the_lds(capsys):
    """One buffer fits, so the width stays; the two buffers do not, and that is the refusal."""
    kernel = dict(_KERNEL, DepthU=256)
    state, outcome, rejections = _derive("H", kernel, capsys)
    assert outcome["check"] == "Valid" and state["Valid"] is False
    assert rejections == ["reject: Kernel Uses 166400 > 163840 bytes of LDS"]
    assert _widths(state) == (8, 8)
    assert _lds_buffer_bytes(state) == 83200 <= state["MaxLDS"] == 163840
    _assert_same_as_explicit(state, rejections, "H", kernel, 8, capsys)


def test_a_wide_automatic_width_is_halved_when_one_buffer_exceeds_the_lds(capsys):
    """The same kernel with a MaxLDS below one buffer: one input of the instruction per read."""
    kernel = dict(_KERNEL, DepthU=256, MaxLDS=65536)
    state, outcome, rejections = _derive("H", kernel, capsys)
    assert outcome["check"] == "Valid" and state["Valid"] is False
    assert rejections == ["reject: Kernel Uses 166400 > 65536 bytes of LDS"]
    assert state["MIInputPerThread"] == 4
    assert _widths(state) == (4, 4)
    assert _lds_buffer_bytes(state) == 83200 > state["MaxLDS"] == 65536
    _assert_same_as_explicit(state, rejections, "H", kernel, 4, capsys)


def test_an_explicit_width_is_not_resized(capsys):
    """Only an automatic width is sized against the LDS: a width that was asked for is kept."""
    kernel = dict(_KERNEL, DepthU=256, MaxLDS=65536, LocalReadVectorWidth=8)
    state, outcome, rejections = _derive("H", kernel, capsys)
    assert outcome["check"] == "Valid" and state["Valid"] is False
    assert rejections == ["reject: Kernel Uses 166400 > 65536 bytes of LDS"]
    assert _widths(state) == (8, 8)
    assert _lds_buffer_bytes(state) == 83200 > state["MaxLDS"] == 65536
