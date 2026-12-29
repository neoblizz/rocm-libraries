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

import importlib
import os
from copy import deepcopy

import pytest

import config_harness
from toolchain_test_helpers import shared_isa_info_map_or_skip, toolchain_for

pytestmark = pytest.mark.unit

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

# A gfx1250 logic file of an MX problem type (scales on A and B) with one stored kernel, and
# the keys that kernel stores for its matrix instruction.
_LOGIC = os.path.join(
    os.path.dirname(__file__), "characterization", "_codegen", "data", "gfx1250", "F4_MX.yaml"
)
_MATRIX_INSTRUCTION_KEYS = (
    "MIBlock",
    "MIInputPerThread",
    "MIInputPerThreadA",
    "MIInputPerThreadB",
    "MIInputPerThreadMXSA",
    "MIInputPerThreadMXSB",
    "MIInputPerThreadMetadata",
    "MIOutputVectorWidth",
    "MIRegPerOut",
    "MIWaveGroup",
    "MIWaveTile",
    "MIWaveTileA",
    "MIWaveTileB",
    "MIWaveTileMXSA",
    "MIWaveTileMXSB",
    "MIWaveTileMetadata",
    "MatrixInstB",
    "MatrixInstBM",
    "MatrixInstBN",
    "MatrixInstK",
    "MatrixInstM",
    "MatrixInstN",
)

_REASON = (
    "MX scales (MXBlockA=%d, MXBlockB=%d) are implemented only for kernels with a matrix "
    "instruction: the scales are operands of that instruction, which this kernel does not "
    "have. Set a MatrixInstruction"
)


def _reason(problemType):
    """The line the generator prints for ``problemType``."""
    return "reject: " + _REASON % (problemType.get("MXBlockA", 0), problemType.get("MXBlockB", 0))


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


def _assert_refused(arch, problemType, kernel, capsys):
    """The step refused the kernel without an exception; returns the reasons it printed."""
    derived, outcome, rejections = _derive(arch, problemType, kernel, capsys)
    # The step's handler would have recorded an exception, as "KeyError: 'MIWaveTileB'".
    assert "error" not in outcome, outcome["error"]
    assert derived is None
    assert outcome["check"] == "Valid"
    assert outcome["solution"]["Valid"] is False
    return rejections


@pytest.mark.parametrize(
    "arch, mx",
    [
        ("gfx1250", "a"),
        ("gfx1250", "b"),
        ("gfx1250", "both"),
        ("gfx942", "both"),
        ("gfx1201", "both"),
    ],
)
def test_mx_scales_on_a_vector_kernel_are_refused_with_a_reason(arch, mx, capsys):
    """Scales on A only, on B only and on both; off gfx1250 only scales on both get this far."""
    problemType = dict(_PROBLEM_TYPE, **_MX[mx])
    rejections = _assert_refused(arch, problemType, _VECTOR_KERNEL, capsys)
    assert rejections == [_reason(problemType)]


def test_the_reported_request_is_refused_with_a_reason(capsys):
    """gfx1250, F8N x B8N with the scale on B: "Error processing permutation: 'MIWaveTileB'"."""
    problemType = dict(_PROBLEM_TYPE, DataType="F8N", DataTypeB="B8N", **_MX["b"])
    rejections = _assert_refused("gfx1250", problemType, _VECTOR_KERNEL, capsys)
    assert rejections == [_reason(problemType)]


@pytest.mark.parametrize("arch", ["gfx950", "gfx1250"])
def test_a_subtile_request_is_refused_before_the_subtile_derivation(arch, capsys):
    """UseSubtileImpl, kept on gfx950 and gfx1250, reads matrix-instruction keys of its own."""
    problemType = dict(_PROBLEM_TYPE, **_MX["both"])
    kernel = dict(_VECTOR_KERNEL, UseSubtileImpl=True)
    rejections = _assert_refused(arch, problemType, kernel, capsys)
    assert rejections == [_reason(problemType)]


def test_noreject_does_not_make_the_request_valid(capsys):
    """NoReject silences the reason, and the kernel still cannot exist."""
    problemType = dict(_PROBLEM_TYPE, **_MX["b"])
    kernel = dict(_VECTOR_KERNEL, NoReject=True)
    assert _assert_refused("gfx1250", problemType, kernel, capsys) == []


@pytest.mark.parametrize("arch, mx", [("gfx942", "a"), ("gfx942", "b"), ("gfx950", "both")])
def test_a_rule_that_refuses_the_request_earlier_still_answers(arch, mx, capsys):
    """Scales on one tensor off gfx1250, and gfx950 without UseSubtileImpl: their own reasons."""
    problemType = dict(_PROBLEM_TYPE, **_MX[mx])
    rejections = _assert_refused(arch, problemType, _VECTOR_KERNEL, capsys)
    assert len(rejections) == 1 and rejections != [_reason(problemType)]


def test_a_solution_pool_drops_the_refused_kernel_and_keeps_the_valid_one(monkeypatch, capsys):
    """One refused entry must not take the pool's other solutions with it."""
    import tensilelite.BenchmarkProblems as benchmarkProblems
    from tensilelite.Common.Types import makeDebugConfig

    problemType = dict(_PROBLEM_TYPE, TransposeA=True, **_MX["both"])
    # What a step hands to the constructor for each kernel is a pool entry that is not derived.
    handed = []
    construct = benchmarkProblems.Solution

    def record(config, *args, **kwargs):
        handed.append(deepcopy(config))
        return construct(config, *args, **kwargs)

    monkeypatch.setattr(benchmarkProblems, "Solution", record)
    for kernel in (_VECTOR_KERNEL, _MATRIX_KERNEL):
        _derive("gfx1250", problemType, kernel, capsys)
    monkeypatch.setattr(benchmarkProblems, "Solution", construct)
    vector, matrix = handed
    assert vector["EnableMatrixInstruction"] is False and matrix["EnableMatrixInstruction"] is True

    assembler, isaInfoMap = toolchain_for("gfx1250")
    pool = [("pool.yaml", {"ProblemType": deepcopy(problemType), "Solutions": [vector, matrix]})]
    with config_harness._isolated_globals_with_isa(isaInfoMap):
        stages = benchmarkProblems._poolSolutionStages(
            pool, assembler, makeDebugConfig({}), isaInfoMap
        )
        solutions = benchmarkProblems.runBuildStages([stages], 1)[0].result()
    assert [solution["EnableMatrixInstruction"] for solution in solutions] == [True]
    assert solutions[0]["Valid"] is True


@pytest.mark.parametrize(
    "schedule, by_this_rule", [(1, True), (3, False)], ids=["this-rule", "an-earlier-rule"]
)
def test_a_logic_file_with_the_kernel_loads_with_its_solution_in_place(
    schedule, by_this_rule, monkeypatch
):
    """The stored kernel rewritten as a vector kernel, loaded without printing as a tool loads it.

    With ScheduleIterAlg 3 the schedule rule refuses the vector kernel before this one.
    """
    from tensilelite import LibraryIO

    shared_isa_info_map_or_skip("gfx1250")
    assembler, isaInfoMap = toolchain_for("gfx1250")
    document = LibraryIO.read(_LOGIC, customizedLoader=True)
    (state,) = document[5]
    state.update(EnableMatrixInstruction=False, MatrixInstruction=[], ScheduleIterAlg=schedule)
    for key in ("MacroTile0", *_MATRIX_INSTRUCTION_KEYS):
        del state[key]

    reasons = []
    generator = importlib.import_module("tensilelite.SolutionStructs.Solution")
    reject = generator.reject

    def record(state, printReason=True, *words):
        reasons.append(" ".join(str(word) for word in words))
        return reject(state, printReason, *words)

    monkeypatch.setattr(generator, "reject", record)
    with config_harness._isolated_globals_with_isa(isaInfoMap):
        logic = LibraryIO.parseLibraryLogicData(
            document, _LOGIC, assembler, False, False, False, isaInfoMap, False
        )
    assert len(logic.solutions) == 1
    assert logic.solutions[0]["Valid"] is False
    assert reasons and (_REASON % (32, 32) in reasons) is by_this_rule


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


@pytest.mark.parametrize("arch", ["gfx942", "gfx950", "gfx1201", "gfx1250"])
def test_a_vector_kernel_without_mx_scales_still_derives(arch, capsys):
    """The rule is about the scales: the same vector kernel of an fp32 problem type is accepted."""
    problemType = dict(_PROBLEM_TYPE, DataType="s")
    derived, outcome, rejections = _derive(arch, problemType, _VECTOR_KERNEL, capsys)
    assert outcome == {} and rejections == []
    assert derived["Valid"] is True
    assert derived["EnableMatrixInstruction"] is False
