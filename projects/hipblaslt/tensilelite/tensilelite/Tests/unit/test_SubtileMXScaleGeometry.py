# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""A UseSubtileImpl kernel whose MX scales the subtile path cannot read is refused with a reason.

The subtile path reads the scales of a tensor through an MX scale geometry
(``Components/Subtile/Kernel.py``, ``selectMXScaleGeometry``). There is one for fp4 and 6-bit
data and one for 8-bit float data, both laid out for the scaled matrix instruction, 16x16x128.
``Solution`` did not ask it, so three kinds of request went past the derivation's rules:

* half or bf16 data with MX scales derived as valid, and the kernel writer then failed with
  ``selectMXScaleGeometry: unsupported dtype``: a benchmark step dropped the kernel with a
  warning and a library build stopped with "kernel generation failure";
* the same request with an automatic local read width raised
  ``TypeError: ...calcLdsPad() takes 1 positional argument but 2 were given``;
* fp8 or bf8 data with MX scales on the plain 16x16x32 instruction raised
  ``ZeroDivisionError`` in ``validateSubtileGRKPartition``.

Every case derives one fork permutation of a benchmark config for gfx950 as a benchmark step
derives it. CPU only: nothing is assembled or run.
"""

from copy import deepcopy
from pathlib import Path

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
    "TransposeA": True,
    "TransposeB": False,
    "UseBeta": True,
    "Batched": True,
}
_MX = {"MXBlockA": 32, "MXBlockB": 32}

# A 128x32 macro tile.
_KERNEL = {
    "DepthU": 128,
    "PrefetchGlobalRead": 1,
    "PrefetchLocalRead": 1,
    "ScheduleIterAlg": 3,
    "TransposeLDS": 1,
    "1LDSBuffer": 0,
    "StaggerU": 0,
    "GlobalSplitU": 1,
    "UseSubtileImpl": True,
}

_NO_GEOMETRY = "reject: UseSubtileImpl=1 has no MX scale geometry for data type %s (MXBlockA=32)"
_OTHER_K = (
    "reject: UseSubtileImpl=1 applies MX scales of data type %s (MXBlockA=32) with MatrixInstK "
    "128 only, got %u"
)

# A gfx950 logic file of an MX fp4 problem type with one stored UseSubtileImpl kernel.
_LOGIC = (
    Path(__file__).resolve().parent
    / "logic_yaml"
    / "mx_scale_format"
    / "gfx950_Cijk_Alik_Bljk_F4BS_MXA32_MXB32_BH_BiasSB_GG_HAS_SAB_SAV_UserArgs.yaml"
)


def _mi(k):
    return [16, 16, k, 1, 1, 2, 2, 4, 1]


def _derive(dataType, kernel, capsys, scales=True, **problem):
    """Derive one kernel for gfx950 as a benchmark step does.

    Returns the Solution (None when it was not accepted), the step's record of the outcome and
    the "reject:" lines it printed.
    """
    from tensilelite.BenchmarkProblems import _build_and_validate_solution
    from tensilelite.BenchmarkStructs import BenchmarkProcess, constructForkPermutations
    from tensilelite.Common.Types import makeDebugConfig

    shared_isa_info_map_or_skip(_ARCH)
    assembler, isaInfoMap = toolchain_for(_ARCH)
    problemType = dict(_PROBLEM_TYPE, DataType=dataType, **(_MX if scales else {}), **problem)
    sizeGroup = {
        "InitialSolutionParameters": None,
        "BenchmarkCommonParameters": [{"KernelLanguage": ["Assembly"]}],
        "ForkParameters": [{key: [value]} for key, value in dict(_KERNEL, **kernel).items()],
        "BenchmarkJoinParameters": None,
        "BenchmarkFinalParameters": [{"ProblemSizes": [{"Exact": [128, 128, 1, 256]}]}],
    }
    outcome = {}
    capsys.readouterr()
    with config_harness._isolated_globals_with_isa(isaInfoMap):
        process = BenchmarkProcess(problemType, sizeGroup, False)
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


def _printed(capsys):
    """The rejections and the swallowed exceptions printed since the last read."""
    lines = (line.strip() for line in capsys.readouterr().out.splitlines())
    return [line for line in lines if line.startswith(("reject:", "Error "))]


def _assert_refused(dataType, kernel, capsys, **problem):
    """The step refused the kernel without an exception; returns the reasons it printed."""
    derived, outcome, rejections = _derive(dataType, kernel, capsys, **problem)
    # The step's handler would have recorded an exception, as "TypeError: ...calcLdsPad()...".
    assert "error" not in outcome, outcome["error"]
    assert derived is None
    assert outcome["check"] == "Valid"
    assert outcome["solution"]["Valid"] is False
    return rejections


@pytest.mark.parametrize(
    "dataType, k, width",
    [
        ("H", 16, -1),
        ("H", 16, 8),
        ("H", 32, -1),
        ("H", 32, 8),
        ("B", 32, 8),
        ("B", 16, -1),
        ("B", 8, -1),
    ],
)
def test_scales_on_data_without_a_scale_geometry_are_refused(dataType, k, width, capsys):
    """Half and bf16: the writer failed for every width; the automatic width raised TypeError."""
    kernel = {"MatrixInstruction": _mi(k), "LocalReadVectorWidth": width}
    assert _assert_refused(dataType, kernel, capsys) == [_NO_GEOMETRY % dataType]


@pytest.mark.parametrize("dataType", ["F8", "B8"])
@pytest.mark.parametrize("depthU", [128, 256])
def test_scales_on_another_matrix_instruction_are_refused(dataType, depthU, capsys):
    """8-bit float data on the plain 16x16x32 instruction: it raised ZeroDivisionError."""
    kernel = {"MatrixInstruction": _mi(32), "DepthU": depthU, "LocalReadVectorWidth": -1}
    assert _assert_refused(dataType, kernel, capsys) == [_OTHER_K % (dataType, 32)]


def test_noreject_does_not_make_the_request_valid(capsys):
    """NoReject silences the reason, and the kernel still cannot be generated."""
    kernel = {"MatrixInstruction": _mi(16), "LocalReadVectorWidth": 8, "NoReject": True}
    assert _assert_refused("H", kernel, capsys) == []


def test_noreject_past_an_earlier_refusal_does_not_make_the_request_valid(capsys):
    """A is column-major: the rule that refuses that layout for half returns first, silenced."""
    kernel = {"MatrixInstruction": _mi(16), "LocalReadVectorWidth": 8, "NoReject": True}
    assert _assert_refused("H", kernel, capsys, TransposeA=False) == []


def test_noreject_past_a_refusal_that_ends_the_derivation_does_not_make_the_request_valid(capsys):
    """An odd MIWaveTile: its rule ends the derivation before the scale tensors, silenced."""
    kernel = {
        "MatrixInstruction": [16, 16, 16, 1, 1, 1, 2, 4, 1],
        "LocalReadVectorWidth": 8,
        "NoReject": True,
    }
    assert _assert_refused("H", kernel, capsys) == []


def test_the_scales_of_each_tensor_are_asked():
    """The first tensor whose scales the geometry does not implement gives the reason."""
    from tensilelite.Common.DataType import DataType
    from tensilelite.SolutionStructs.Solution import subtileMXScaleGeometryReason

    def reason(typeA, typeB, k=128, blockA=32, blockB=32):
        problemType = {
            "DataTypeA": DataType(typeA),
            "DataTypeB": DataType(typeB),
            "MXBlockA": blockA,
            "MXBlockB": blockB,
        }
        return subtileMXScaleGeometryReason({"ProblemType": problemType, "MatrixInstK": k})

    assert reason("F8", "F4") is None
    assert reason("F8", "H") == (
        "UseSubtileImpl=1 has no MX scale geometry for data type H (MXBlockB=32)"
    )
    assert reason("H", "F8") == (
        "UseSubtileImpl=1 has no MX scale geometry for data type H (MXBlockA=32)"
    )
    assert reason("F4", "F8", k=32) == (
        "UseSubtileImpl=1 applies MX scales of data type F4 (MXBlockA=32) with MatrixInstK 128 "
        "only, got 32"
    )
    # A tensor without an MX block has no scales to read.
    assert reason("H", "F8", blockA=0) is None
    assert reason("H", "B", k=16, blockA=0, blockB=0) is None


def test_the_refusal_survives_a_second_construction(capsys):
    """Library creation builds its own Solution from the state of the first one."""
    from tensilelite.SolutionStructs.Solution import Solution

    kernel = {"MatrixInstruction": _mi(32), "DepthU": 256, "LocalReadVectorWidth": -1}
    _, outcome, _ = _derive("F8", kernel, capsys)
    refused = outcome["solution"]
    assert refused["Valid"] is False
    assembler, isaInfoMap = toolchain_for(_ARCH)
    with config_harness._isolated_globals_with_isa(isaInfoMap):
        again = Solution(
            deepcopy(refused._state),
            False,
            True,
            False,
            assembler,
            isaInfoMap,
            raiseProblemTypeOnTypeMismatch=False,
        )
    assert again["Valid"] is False
    assert _printed(capsys) == [_OTHER_K % ("F8", 32)]


@pytest.mark.parametrize("dataType, width", [("F8", 16), ("F8", -1), ("F4", 32), ("F4", -1)])
def test_scales_the_geometry_implements_still_derive(dataType, width, capsys):
    """fp8 and fp4 with the scaled instruction, 16x16x128."""
    kernel = {"MatrixInstruction": _mi(128), "DepthU": 256, "LocalReadVectorWidth": width}
    derived, outcome, rejections = _derive(dataType, kernel, capsys)
    assert outcome == {} and rejections == []
    assert derived["Valid"] is True
    assert derived["MatrixInstK"] == 128


@pytest.mark.parametrize("dataType, k", [("H", 16), ("H", 32), ("B", 32), ("F8", 32), ("F8", 128)])
def test_a_kernel_without_scales_is_not_asked(dataType, k, capsys):
    """The rule is about the scales: the same instructions without an MX block still derive."""
    kernel = {"MatrixInstruction": _mi(k), "LocalReadVectorWidth": -1}
    derived, outcome, rejections = _derive(dataType, kernel, capsys, scales=False)
    assert outcome == {} and rejections == []
    assert derived["Valid"] is True


def test_a_solution_pool_drops_the_refused_kernel_and_keeps_the_valid_one(monkeypatch, capsys):
    """One refused entry must not take the pool's other solutions with it."""
    import tensilelite.BenchmarkProblems as benchmarkProblems
    from tensilelite.Common.Types import makeDebugConfig

    # What a step hands to the constructor for each kernel is a pool entry that is not derived.
    handed = []
    construct = benchmarkProblems.Solution

    def record(config, *args, **kwargs):
        handed.append(deepcopy(config))
        return construct(config, *args, **kwargs)

    monkeypatch.setattr(benchmarkProblems, "Solution", record)
    for k in (32, 128):
        _derive(
            "F8", {"MatrixInstruction": _mi(k), "DepthU": 256, "LocalReadVectorWidth": 16}, capsys
        )
    monkeypatch.setattr(benchmarkProblems, "Solution", construct)
    refused, valid = handed
    assert (refused["MatrixInstK"], valid["MatrixInstK"]) == (32, 128)

    assembler, isaInfoMap = toolchain_for(_ARCH)
    problemType = dict(_PROBLEM_TYPE, DataType="F8", **_MX)
    pool = [("pool.yaml", {"ProblemType": problemType, "Solutions": [refused, valid]})]
    with config_harness._isolated_globals_with_isa(isaInfoMap):
        stages = benchmarkProblems._poolSolutionStages(
            pool, assembler, makeDebugConfig({}), isaInfoMap
        )
        solutions = benchmarkProblems.runBuildStages([stages], 1)[0].result()
    assert [solution["MatrixInstK"] for solution in solutions] == [128]
    assert solutions[0]["Valid"] is True


def test_a_solution_pool_drops_an_already_derived_kernel_too(capsys):
    """A saved pool entry skips the derivation, so it is asked where the derivation is skipped."""
    import tensilelite.BenchmarkProblems as benchmarkProblems
    from tensilelite.Common.Types import makeDebugConfig
    from tensilelite.SolutionStructs import ProblemType

    # A half kernel without scales derives completely; the pool's problem type has the scales.
    kernel = {"MatrixInstruction": _mi(16), "LocalReadVectorWidth": 8}
    derived, _, _ = _derive("H", kernel, capsys, scales=False)
    saved = dict(derived.getAttributes())
    del saved["ProblemType"]
    assert saved["AssignedProblemIndependentDerivedParameters"] is True
    assert saved["AssignedDerivedParameters"] is True

    assembler, isaInfoMap = toolchain_for(_ARCH)
    problemType = dict(_PROBLEM_TYPE, DataType="H", **_MX)
    with config_harness._isolated_globals_with_isa(isaInfoMap):
        solution = benchmarkProblems._create_solution_from_state(
            deepcopy(saved),
            ProblemType(problemType, False),
            False,
            True,
            False,
            assembler,
            isaInfoMap,
            "pool.yaml",
        )
        printed = _printed(capsys)
        stages = benchmarkProblems._poolSolutionStages(
            [("pool.yaml", {"ProblemType": problemType, "Solutions": [deepcopy(saved)]})],
            assembler,
            makeDebugConfig({}),
            isaInfoMap,
        )
        solutions = benchmarkProblems.runBuildStages([stages], 1)[0].result()
    # Constructed, not dropped for an exception: refused.
    assert solution is not None and solution["Valid"] is False
    assert printed == [_NO_GEOMETRY % "H"]
    assert solutions == []


@pytest.mark.parametrize(
    "omitted", [(), ("PackedC0IndicesX",)], ids=["as-stored", "without-a-derived-field"]
)
def test_a_logic_file_with_the_kernel_loads_with_its_solution_in_place(omitted):
    """The stored fp4 kernel rewritten onto 16x16x32, loaded without printing as a tool loads it.

    Library creation reads derived fields of a refused solution too, and builds its own Solution
    from the state of the first one.
    """
    from tensilelite import LibraryIO

    shared_isa_info_map_or_skip(_ARCH)
    assembler, isaInfoMap = toolchain_for(_ARCH)
    document = LibraryIO.read(str(_LOGIC), customizedLoader=True)
    (state,) = document[5]
    assert state["UseSubtileImpl"] is True and state["MatrixInstruction"] == [16, 16, 128, 1]
    state["MatrixInstruction"] = [16, 16, 32, 1]
    state["MatrixInstK"] = 32
    state["MIBlock"] = [16, 16, 32, 1] + list(state["MIBlock"][4:])
    for key in omitted:
        del state[key]

    with config_harness._isolated_globals_with_isa(isaInfoMap):
        logic = LibraryIO.parseLibraryLogicData(
            document, str(_LOGIC), assembler, False, False, False, isaInfoMap, False
        )
    assert len(logic.solutions) == 1
    assert logic.solutions[0]["Valid"] is False
    assert logic.solutions[0]["MatrixInstK"] == 32
    records = list(logic.library.solutions.values())
    assert [record.originalSolution["Valid"] for record in records] == [False]
