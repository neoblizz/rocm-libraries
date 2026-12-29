# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""A kernel whose derived WorkGroup the registry does not list is refused with a reason.

A 9-item ``MatrixInstruction`` carries its wave group, and
``matrixInstructionToMIParameters`` replaces the requested ``WorkGroup`` with the one that
wave group gives, keeping the requested LocalSplitU. The registry
(``validParameters["WorkGroup"]``: 32 to 1024 threads) has then checked the request,
``[16, 16, 4]``, and not what the kernel uses: 8 waves of 64 threads split 4 ways are
``[32, 16, 4]``, 2048 threads. ``Solution`` used to derive that kernel as valid, and the
library logic check (``tensilelite logic --check-all``), which holds the stored
``WorkGroup`` against the same registry, rejected the logic file that held it.

The rule is the derivation's last one and runs only for a kernel no other rule refused, so
a refused kernel is derived in full and a kernel refused before keeps its reason. A stored
kernel (a solution pool, a logic file) is built from its saved derivation and stays with
the logic check.

Every case is one fork permutation of a benchmark config, derived as a benchmark step
derives it. CPU only: nothing is assembled or run.
"""

from copy import deepcopy
from pathlib import Path

import pytest

import config_harness
from toolchain_test_helpers import shared_isa_info_map_or_skip, toolchain_for

pytestmark = pytest.mark.unit

_PROBLEM_TYPE = {
    "OperationType": "GEMM",
    "DataType": "H",
    "DestDataType": "H",
    "ComputeDataType": "s",
    "HighPrecisionAccumulate": True,
    "TransposeA": False,
    "TransposeB": False,
    "UseBeta": True,
    "Batched": True,
}

# Wave group and LocalSplitU of layouts with more than 1024 threads at 64 per wave. Each is
# derived as valid without the rule, on the architectures listed: gfx942 has the LDS for the
# first two only.
_TOO_MANY = {
    ((2, 4), 4): ("gfx942", "gfx950"),
    ((4, 2), 4): ("gfx942", "gfx950"),
    ((8, 2), 2): ("gfx950",),
    ((4, 4), 2): ("gfx950",),
    ((4, 4), 4): ("gfx950",),
}
# Layouts of 1024 threads or fewer at 64 per wave, the largest first.
_FITS = [((2, 4), 2), ((4, 2), 2), ((2, 2), 4), ((2, 4), 1), ((1, 1), 4)]


def _cases(layouts, archs=None):
    """One case per layout and architecture, named like ``gfx950-2x4-lsu4``."""
    return [
        pytest.param(
            arch, waveGroup, localSplitU, id="%s-%dx%d-lsu%d" % (arch, *waveGroup, localSplitU)
        )
        for waveGroup, localSplitU in layouts
        for arch in (archs or layouts[waveGroup, localSplitU])
    ]


def _kernel(waveGroup, localSplitU):
    return {
        # shape, block, wave tile, wave group
        "MatrixInstruction": [16, 16, 16, 1, 1, 1, 1, *waveGroup],
        # Only the third entry of a request survives a 9-item MatrixInstruction.
        "WorkGroup": [16, 16, localSplitU],
        "DepthU": 128,
        "PrefetchGlobalRead": 2,
        "1LDSBuffer": 0,
        "GlobalSplitU": -1,
    }


def _workGroup(waveGroup, localSplitU, wavefront):
    """The WorkGroup ``matrixInstructionToMIParameters`` derives for ``_kernel``."""
    waves = waveGroup[0] * waveGroup[1]
    first = 16 * waveGroup[0]
    return [first, waves * wavefront // first, localSplitU]


def _derive(arch, kernel, capsys):
    """Derive one kernel for ``arch`` as a benchmark step does.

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
        process = BenchmarkProcess(deepcopy(_PROBLEM_TYPE), sizeGroup, False)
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


def _logicCheckAccepts(workGroup):
    """What the library logic check's work-group validator says of a stored WorkGroup."""
    from tensilelite.logic.valid_work_group import _validateWorkGroup

    return _validateWorkGroup(
        {"WorkGroup": workGroup, "Valid": True, "SolutionIndex": 0}, Path(".")
    )


def _assert_refused(arch, wavefront, waveGroup, localSplitU, capsys):
    workGroup = _workGroup(waveGroup, localSplitU, wavefront)
    threads = workGroup[0] * workGroup[1] * workGroup[2]
    derived, outcome, rejections = _derive(arch, _kernel(waveGroup, localSplitU), capsys)
    assert "error" not in outcome, outcome["error"]
    assert derived is None
    assert outcome["check"] == "Valid"
    assert outcome["solution"]["Valid"] is False
    assert outcome["solution"]["WorkGroup"] == workGroup
    assert rejections == [
        "reject: WorkGroup %s (%d threads) is not a valid WorkGroup" % (workGroup, threads)
    ]
    # The logic check refuses the same WorkGroup: the two agree.
    capsys.readouterr()
    assert _logicCheckAccepts(workGroup) is False


def _assert_derived(arch, wavefront, waveGroup, localSplitU, capsys):
    workGroup = _workGroup(waveGroup, localSplitU, wavefront)
    derived, outcome, rejections = _derive(arch, _kernel(waveGroup, localSplitU), capsys)
    assert outcome == {} and rejections == []
    assert derived["Valid"] is True
    assert derived["WorkGroup"] == workGroup
    assert derived["LocalSplitU"] == localSplitU
    assert derived["NumThreads"] == workGroup[0] * workGroup[1] * workGroup[2] <= 1024
    assert _logicCheckAccepts(derived["WorkGroup"]) is True


@pytest.mark.parametrize("arch, waveGroup, localSplitU", _cases(_TOO_MANY))
def test_a_layout_of_more_threads_than_a_work_group_holds_is_refused(
    arch, waveGroup, localSplitU, capsys
):
    """The requested WorkGroup is listed; the one the wave group gives is not."""
    from tensilelite.Common.ValidParameters import validParameters

    assert _kernel(waveGroup, localSplitU)["WorkGroup"] in validParameters["WorkGroup"]
    _assert_refused(arch, 64, waveGroup, localSplitU, capsys)


@pytest.mark.parametrize("arch, waveGroup, localSplitU", _cases(_FITS, ("gfx942", "gfx950")))
def test_a_layout_a_work_group_holds_still_derives(arch, waveGroup, localSplitU, capsys):
    _assert_derived(arch, 64, waveGroup, localSplitU, capsys)


def test_the_limit_is_the_registrys_thread_count_not_the_wave_count(capsys):
    """Eight waves split four ways are 2048 threads at 64 per wave and 1024 at 32 per wave,
    which gfx1201 runs: there the same request derives, and sixteen waves do not."""
    _assert_derived("gfx1201", 32, (2, 4), 4, capsys)
    _assert_refused("gfx1201", 32, (4, 4), 4, capsys)


# Keys the derivation sets late: a caller of a kept solution reads them.
_LATE = ("MacroTile0", "MacroTile1", "LdsNumBytes", "NumElementsPerThread", "_GlobalAccumulation")


def test_a_refused_kernel_is_derived_in_full_and_no_reject_keeps_it(capsys):
    """Nothing a caller reads of a kept solution is skipped: the refused kernel holds every
    key the same request holds with ``NoReject``, which derives it as it did before."""
    kernel = _kernel((2, 4), 4)
    _, outcome, _ = _derive("gfx950", kernel, capsys)
    refused = outcome["solution"]
    kept, outcome, rejections = _derive("gfx950", dict(kernel, NoReject=True), capsys)
    assert outcome == {} and rejections == []
    assert kept["Valid"] is True and kept["NoReject"] is True
    assert kept["WorkGroup"] == [32, 16, 4] and kept["NumThreads"] == 2048
    assert refused["Valid"] is False and refused["NoReject"] is False
    assert refused["AssignedDerivedParameters"] is True
    assert sorted(refused.keys()) == sorted(kept.keys())
    assert [refused[key] for key in _LATE] == [kept[key] for key in _LATE]
    assert (refused["MacroTile0"], refused["MacroTile1"]) == (32, 64)


def test_a_stored_kernel_is_left_to_the_logic_check(capsys):
    """A solution pool builds a kernel from its saved derivation: the rule does not run
    again, the entry is built as before, and the logic check is what refuses it."""
    import tensilelite.BenchmarkProblems as bp
    from tensilelite.Common.Utilities import state as serialize
    from tensilelite.SolutionStructs.Solution import Solution

    arch = "gfx950"
    derived, _, _ = _derive(arch, dict(_kernel((2, 4), 4), NoReject=True), capsys)
    stored = {}
    for key, value in derived.getAttributes().items():
        if key != "ProblemType":
            stored[key] = list(value) if key == "ISA" else serialize(value)
    stored["NoReject"] = False
    assert stored["AssignedDerivedParameters"] is True and stored["WorkGroup"] == [32, 16, 4]
    assembler, isaInfoMap = toolchain_for(arch)
    with config_harness._isolated_globals_with_isa(isaInfoMap):
        built = bp._create_solution_from_state(
            stored, derived["ProblemType"], False, False, False, assembler, isaInfoMap, "pool.yaml"
        )
    assert isinstance(built, Solution), capsys.readouterr().out
    assert built["Valid"] is True and built["NoReject"] is False
    assert built["WorkGroup"] == [32, 16, 4] and built["NumThreads"] == 2048
    assert [built[key] for key in _LATE] == [derived[key] for key in _LATE]
    capsys.readouterr()
    assert _logicCheckAccepts(built["WorkGroup"]) is False
