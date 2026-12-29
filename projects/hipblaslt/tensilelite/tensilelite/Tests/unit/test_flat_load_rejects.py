# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Solution-validation guards for kernels without buffer loads (``BufferLoad: False``).

A kernel without buffer loads ("flat loads") reads A and B through 64-bit addresses held in
VGPR pairs. A feature whose read-address setup is written for buffer loads only still derives
on this path, and its kernel then does not assemble or reads the wrong memory, so
``Solution.assignDerivedParameters`` refuses it. Covered here:

- a persistent ``TileProcessingStrategy`` (DataParallel, and StreamK with every
  ``WorkAssignment``): the flat address setup reads split registers, which only a kernel with
  ``GlobalSplitU`` defines.
- ``GlobalSplitUCoalesced``: the flat start offset of a split is ``GSUSumIdx * DepthU`` whatever
  the coalesced bit says, while the flat step follows the bit, so the splits walk overlapping
  K ranges.
- a mirrored index (``MirrorDimsA`` / ``MirrorDimsB``): the flat start offset of a mirrored
  index gets a wrong upper word, and the flat step of a mirrored summation index is not negated.
- a scale vector in the epilogue (``UseScaleAlphaVec``, ``UseScaleAB: "Vector"``): the flat
  vector load takes a pair of 32-bit offset registers as its address; the vector's base pointer
  is never added, and a null vector is not suppressed before the load.
- reads of less than four bytes: the kernel reads A and B as ``DataTypeA`` and ``DataTypeB``,
  which a problem type can set apart from ``DataType``; the refusal of sub-dword data types
  holds for them too.

Each refusal test turns one feature on in a flat-load kernel that is valid without it and
asserts the specific reason, so a kernel refused earlier for another reason fails instead of
passing. The controls pin what a refusal has to leave alone: the same feature with buffer
loads, and the flat-load kernel without the feature.

The base is the flat-load kernel of ``characterization/_codegen/data/test_data/_designed/
gfx942/s07_non_bufferload_flat_global_read.yaml`` (fp32 NN, MT 64x64, DepthU 16,
PrefetchGlobalRead 1), targeted at gfx950.
"""

import pytest

from config_harness import assert_assembles
from emit_test_helpers import emit_asm
from tensilelite.SolutionStructs.Solution import Solution

pytestmark = pytest.mark.unit

_ARCH = "gfx950"

# MT 64x64: MIWaveTile [2, 2] x MatrixInstM/N 16 x MIWaveGroup [2, 2].
_MI = [16, 16, 4, 1, 1, 2, 2, 2, 2]


def _params(iim, **overrides):
    """The base kernel. ``overrides`` replace solution parameters; a ``ProblemType`` among
    them updates the problem type."""
    from tensilelite.Common.Architectures import gfxToIsa
    from tensilelite.SolutionStructs.Validators.MatrixInstruction import (
        matrixInstructionToMIParameters,
    )

    isa = gfxToIsa(_ARCH)
    problem_type = {
        "OperationType": "GEMM",
        "DataType": "s",
        "DestDataType": "s",
        "ComputeDataType": "s",
        "TransposeA": False,
        "TransposeB": False,
        "UseBeta": True,
        "Batched": True,
    }
    problem_type.update(overrides.pop("ProblemType", {}))

    params = {
        "ProblemType": problem_type,
        "ISA": isa,
        "MatrixInstruction": list(_MI),
        "WorkGroup": [16, 16, 1],   # only [2] is consumed; [0]/[1] are derived.
        "WavefrontSize": 64,
        "DepthU": 16,
        "KernelLanguage": "Assembly",
        "PrefetchGlobalRead": 1,
        "GlobalSplitU": 1,
        "BufferLoad": False,
    }
    params.update(overrides)
    params.update(matrixInstructionToMIParameters(
        params["MatrixInstruction"], isa, params["WavefrontSize"], problem_type,
        params["WorkGroup"], iim,
    ))
    return params


def _derive(iim, assembler, capsys, **overrides):
    """Construct a Solution with reject printing on; return (sol, stdout)."""
    sol = Solution(_params(iim, **overrides), False, True, False, assembler, iim)
    return sol, capsys.readouterr().out


def _assert_kept(sol, buffer_load, problem_type=None):
    """The derived state of a control still has the load form and every problem-type key the
    control asked for. A data type is kept as a DataType, whose character is the upper-case name."""
    assert sol["BufferLoad"] is buffer_load
    for key, value in (problem_type or {}).items():
        kept = sol["ProblemType"][key]
        if hasattr(kept, "toChar"):
            kept, value = kept.toChar(), value.upper()
        assert kept == value, key


def test_flat_load_base_is_accepted(gp_gfx950, gfx950_iim, assembler, capsys):
    """Without this the refusal tests below could all pass on a base that was
    rejected for an unrelated reason."""
    sol, out = _derive(gfx950_iim, assembler, capsys)
    assert sol.get("Valid") is True, f"expected accept, rejected with: {out!r}"
    assert sol["BufferLoad"] is False


# ---------------------------------------------------------------------------
# A persistent TileProcessingStrategy -> rejected.
# ---------------------------------------------------------------------------
_PERSISTENT = [
    {"TileProcessingStrategy": "DataParallel", "WorkAssignment": "StaticGrid"},
    {"TileProcessingStrategy": "StreamK", "WorkAssignment": "StaticGrid"},
    {"TileProcessingStrategy": "StreamK", "WorkAssignment": "DynamicWorkQueue"},
    {"TileProcessingStrategy": "StreamK", "WorkAssignment": "Hybrid"},
]


def _policy_id(policy):
    return "-".join(policy.values()) or "None"


@pytest.mark.parametrize("policy", _PERSISTENT, ids=_policy_id)
def test_flat_load_rejects_persistent_strategy(gp_gfx950, gfx950_iim, assembler, capsys, policy):
    sol, out = _derive(gfx950_iim, assembler, capsys, **policy)
    assert sol.get("Valid") is False
    assert "BufferLoad=0 does not support a persistent TileProcessingStrategy" in out


@pytest.mark.parametrize("policy", _PERSISTENT, ids=_policy_id)
def test_persistent_strategy_is_accepted_with_buffer_loads(gp_gfx950, gfx950_iim, assembler, capsys,
                                                           policy):
    sol, out = _derive(gfx950_iim, assembler, capsys, BufferLoad=True, **policy)
    assert sol.get("Valid") is True, f"expected accept, rejected with: {out!r}"
    _assert_kept(sol, True)
    assert sol["TileProcessingStrategy"] == policy["TileProcessingStrategy"]
    assert sol["WorkAssignment"] == policy["WorkAssignment"]


@pytest.mark.parametrize("policy", [{}] + _PERSISTENT, ids=_policy_id)
def test_flat_load_kernel_that_derives_assembles(gp_gfx950, gfx950_iim, assembler, policy):
    """What the persistent refusal is for. Derived, a persistent flat-load kernel reads split
    registers that only a kernel with GlobalSplitU defines, and the assembler refuses its text.
    So a flat-load kernel with a persistent strategy is refused, or it assembles as the one
    without does."""
    _, asm = emit_asm(gfx950_iim, assembler, _params(gfx950_iim, **policy))
    if asm is None:
        assert policy, "the flat-load kernel without a persistent strategy has to derive"
    else:
        assert_assembles(asm, "flat-load kernel, TileProcessingStrategy " + _policy_id(policy))


# ---------------------------------------------------------------------------
# GlobalSplitUCoalesced -> rejected, whatever the split: chosen at run time (-1), fixed (2), or
# 1, which a caller's split replaces.
# ---------------------------------------------------------------------------
_SPLITS = [-1, 1, 2]


@pytest.mark.parametrize("split", _SPLITS)
def test_flat_load_rejects_coalesced_split(gp_gfx950, gfx950_iim, assembler, capsys, split):
    sol, out = _derive(gfx950_iim, assembler, capsys, GlobalSplitU=split,
                       GlobalSplitUCoalesced=True)
    assert sol.get("Valid") is False
    assert "BufferLoad=0 does not support GlobalSplitUCoalesced" in out


@pytest.mark.parametrize("split", _SPLITS)
def test_coalesced_split_is_accepted_with_buffer_loads(gp_gfx950, gfx950_iim, assembler, capsys,
                                                       split):
    sol, out = _derive(gfx950_iim, assembler, capsys, BufferLoad=True, GlobalSplitU=split,
                       GlobalSplitUCoalesced=True)
    assert sol.get("Valid") is True, f"expected accept, rejected with: {out!r}"
    _assert_kept(sol, True)
    assert sol["GlobalSplitU"] == split
    assert sol["GlobalSplitUCoalesced"] is True


@pytest.mark.parametrize("split", [-1, 2])   # 1 is the base
def test_flat_load_split_is_accepted_without_coalescing(gp_gfx950, gfx950_iim, assembler, capsys,
                                                        split):
    sol, out = _derive(gfx950_iim, assembler, capsys, GlobalSplitU=split)
    assert sol.get("Valid") is True, f"expected accept, rejected with: {out!r}"
    _assert_kept(sol, False)
    assert sol["GlobalSplitU"] == split
    assert sol["GlobalSplitUCoalesced"] is False


# ---------------------------------------------------------------------------
# A mirrored index -> rejected, whatever its kind. In a batched GEMM, 3 is the summation index,
# 0 the free index of A, 1 the free index of B and 2 the batch index.
# ---------------------------------------------------------------------------
_MIRRORED = {
    "summation-A": {"MirrorDimsA": [3]},
    "summation-B": {"MirrorDimsB": [3]},
    "free-A": {"MirrorDimsA": [0]},
    "free-B": {"MirrorDimsB": [1]},
    # Past the validator, the flat offset of a mirrored batch index is an assertion in the writer.
    "batch-A": {"MirrorDimsA": [2]},
    "batch-B": {"MirrorDimsB": [2]},
}


@pytest.mark.parametrize("index", list(_MIRRORED))
def test_flat_load_rejects_mirrored_index(gp_gfx950, gfx950_iim, assembler, capsys, index):
    sol, out = _derive(gfx950_iim, assembler, capsys, ProblemType=_MIRRORED[index])
    assert sol.get("Valid") is False
    assert "BufferLoad=0 does not support MirrorDims" in out


@pytest.mark.parametrize("index", list(_MIRRORED))
def test_mirrored_index_is_accepted_with_buffer_loads(gp_gfx950, gfx950_iim, assembler, capsys,
                                                      index):
    sol, out = _derive(gfx950_iim, assembler, capsys, BufferLoad=True,
                       ProblemType=_MIRRORED[index])
    assert sol.get("Valid") is True, f"expected accept, rejected with: {out!r}"
    problem_type = sol["ProblemType"]
    # What the cases call the summation index, the free indices and the batch index.
    assert problem_type["IndexUnroll"] == 3
    assert (problem_type["IndicesFree"], problem_type["IndicesBatch"]) == ([0, 1], [2])
    _assert_kept(sol, True, _MIRRORED[index])


# ---------------------------------------------------------------------------
# A scale vector in the epilogue -> rejected. UseScaleAlphaVec 1, 2 and 3 are the vector along
# M, along N and along both; 5, 6 and 7 add the device scalar and derive on gfx1250 only.
# ---------------------------------------------------------------------------
# (problem type, how the reason names it)
_SCALE_VECTORS = {
    "UseScaleAlphaVec-1": ({"UseScaleAlphaVec": 1}, "UseScaleAlphaVec"),
    "UseScaleAlphaVec-2": ({"UseScaleAlphaVec": 2}, "UseScaleAlphaVec"),
    "UseScaleAlphaVec-3": ({"UseScaleAlphaVec": 3}, "UseScaleAlphaVec"),
    "UseScaleAB-Vector": ({"UseScaleAB": "Vector"}, "UseScaleAB=Vector"),
}

# Epilogue features without a vector load: scalars are loaded through their pointers.
_NO_VECTOR_LOAD = {
    "UseScaleAB-Scalar": {"UseScaleAB": "Scalar"},
    "UseScaleCD": {"UseScaleCD": True},
    "Activation": {"Activation": True, "ActivationType": "hipblaslt_all"},
    "UseE": {"UseE": True, "Activation": True, "ActivationType": "hipblaslt_all"},
    "OutputAmaxD": {"OutputAmaxD": True},
}


@pytest.mark.parametrize("scale", list(_SCALE_VECTORS))
def test_flat_load_rejects_scale_vector(gp_gfx950, gfx950_iim, assembler, capsys, scale):
    problem_type, name = _SCALE_VECTORS[scale]
    sol, out = _derive(gfx950_iim, assembler, capsys, ProblemType=problem_type)
    assert sol.get("Valid") is False
    assert "BufferLoad=0 does not support " + name in out


@pytest.mark.parametrize("scale", list(_SCALE_VECTORS))
def test_scale_vector_is_accepted_with_buffer_loads(gp_gfx950, gfx950_iim, assembler, capsys,
                                                    scale):
    problem_type, _ = _SCALE_VECTORS[scale]
    sol, out = _derive(gfx950_iim, assembler, capsys, BufferLoad=True, ProblemType=problem_type)
    assert sol.get("Valid") is True, f"expected accept, rejected with: {out!r}"
    _assert_kept(sol, True, problem_type)


@pytest.mark.parametrize("feature", list(_NO_VECTOR_LOAD))
def test_flat_load_accepts_epilogue_without_vector_load(gp_gfx950, gfx950_iim, assembler, capsys,
                                                        feature):
    """A refusal that is too wide would take these kernels away."""
    problem_type = _NO_VECTOR_LOAD[feature]
    sol, out = _derive(gfx950_iim, assembler, capsys, ProblemType=problem_type)
    assert sol.get("Valid") is True, f"expected accept, rejected with: {out!r}"
    _assert_kept(sol, False, problem_type)


# ---------------------------------------------------------------------------
# Reads of less than four bytes -> rejected, also where DataType itself has four or more: the
# kernel reads A and B as DataTypeA and DataTypeB, which default to the MAC types.
# ---------------------------------------------------------------------------
_FP64 = {"DataType": "d", "DestDataType": "d", "ComputeDataType": "d"}
_HPA = {"ComputeDataType": "s", "HighPrecisionAccumulate": True}
_MI_K16 = {"MatrixInstruction": [16, 16, 16, 1, 1, 2, 2, 2, 2], "DepthU": 32}

# (problem type, solution parameters): DataType is fp32 unless named, A and / or B are narrower.
_NARROW_READS = {
    "A-h": ({"DataTypeA": "h"}, {}),
    "B-h": ({"DataTypeB": "h"}, {}),
    "AB-h": ({"DataTypeA": "h", "DataTypeB": "h"}, {}),
    "AB-b": ({"DataTypeA": "b", "DataTypeB": "b"}, {}),
    "AB-I8": ({"DataTypeA": "I8", "DataTypeB": "I8"}, {}),
    "AB-F8": ({"DataTypeA": "F8", "DataTypeB": "F8"}, {}),
    "fp64-AB-h": (dict(_FP64, DataTypeA="h", DataTypeB="h"), {"DepthU": 32}),
    "mac-h": (dict(_HPA, MacDataTypeA="h", MacDataTypeB="h", DestDataType="s"), _MI_K16),
    "mac-h-dest-h": (dict(_HPA, MacDataTypeA="h", MacDataTypeB="h", DestDataType="h"), _MI_K16),
    "mac-b": (dict(_HPA, MacDataTypeA="b", MacDataTypeB="b", DestDataType="s"), _MI_K16),
    "mac-F8": (dict(_HPA, MacDataTypeA="F8", MacDataTypeB="F8", DestDataType="s"), _MI_K16),
    "mac-I8": ({"MacDataTypeA": "I8", "MacDataTypeB": "I8", "DestDataType": "I",
                "ComputeDataType": "I", "HighPrecisionAccumulate": True}, _MI_K16),
    # The subtile body has geometries for sub-dword A and B only, and no flat global read.
    "subtile-AB-h": ({"DataTypeA": "h", "DataTypeB": "h", "TransposeA": True},
                     {"UseSubtileImpl": True, "PrefetchLocalRead": 0, "ScheduleIterAlg": 3,
                      "MatrixInstruction": [16, 16, 32, 1, 1, 4, 4, 2, 2], "DepthU": 64}),
}

# (problem type, solution parameters) whose reads all have four bytes or more; fp32 is the base.
_WIDE_READS = {
    "fp64": (_FP64, {"DepthU": 32}),
    "complex-fp32": ({"DataType": "c", "DestDataType": "c", "ComputeDataType": "c"}, {}),
    "complex-fp64": ({"DataType": "z", "DestDataType": "z", "ComputeDataType": "z"}, {}),
    "AB-d": ({"DataTypeA": "d", "DataTypeB": "d"}, {}),
    "fp64-AB-s": (dict(_FP64, DataTypeA="s", DataTypeB="s"), {"DepthU": 32}),
}

_READ_TYPES = ("DataType", "DataTypeA", "DataTypeB")


@pytest.mark.parametrize("types", list(_NARROW_READS))
def test_flat_load_rejects_sub_dword_reads(gp_gfx950, gfx950_iim, assembler, capsys, types):
    problem_type, solution = _NARROW_READS[types]
    sol, out = _derive(gfx950_iim, assembler, capsys, ProblemType=problem_type, **solution)
    assert sol.get("Valid") is False
    assert "BufferLoad=0 does not support sub-dword data types" in out


@pytest.mark.parametrize("types", list(_NARROW_READS))
def test_sub_dword_reads_are_accepted_with_buffer_loads(gp_gfx950, gfx950_iim, assembler, capsys,
                                                        types):
    problem_type, solution = _NARROW_READS[types]
    sol, out = _derive(gfx950_iim, assembler, capsys, BufferLoad=True, ProblemType=problem_type,
                       **solution)
    assert sol.get("Valid") is True, f"expected accept, rejected with: {out!r}"
    _assert_kept(sol, True, problem_type)
    assert sol["UseSubtileImpl"] is solution.get("UseSubtileImpl", False)
    # What makes the case: DataType has four bytes or more, a read type has fewer.
    num_bytes = [sol["ProblemType"][key].numBytes() for key in _READ_TYPES]
    assert num_bytes[0] >= 4 and min(num_bytes[1:]) < 4


@pytest.mark.parametrize("types", list(_WIDE_READS))
def test_flat_load_accepts_reads_of_four_bytes_or_more(gp_gfx950, gfx950_iim, assembler, capsys,
                                                       types):
    problem_type, solution = _WIDE_READS[types]
    sol, out = _derive(gfx950_iim, assembler, capsys, ProblemType=problem_type, **solution)
    assert sol.get("Valid") is True, f"expected accept, rejected with: {out!r}"
    _assert_kept(sol, False, problem_type)
    assert min(sol["ProblemType"][key].numBytes() for key in _READ_TYPES) >= 4


def test_flat_load_rejects_sub_dword_data_type_read_as_dwords(gp_gfx950, gfx950_iim, assembler,
                                                              capsys):
    """bf16 read as fp32: every read is a dword, but no flat kernel of a sub-dword DataType
    has been validated, so it stays refused."""
    problem_type = dict(_HPA, DataType="b", DestDataType="b", DataTypeA="s", DataTypeB="s")
    sol, out = _derive(gfx950_iim, assembler, capsys, ProblemType=problem_type, **_MI_K16)
    assert sol.get("Valid") is False
    assert "BufferLoad=0 does not support sub-dword data types" in out
