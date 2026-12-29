# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""A GEMM request as hipBLASLt hands it to a generated kernel, and an oracle for the kernel's reads.

``kernel_arguments`` builds the kernel-argument block the way ContractionSolution.cpp does
(generateSingleCall, singleCallArgs, calculateInternalArgs), laid out by the names, offsets
and sizes of the kernel's own metadata.

Two oracles, neither with a model of the kernel's read pattern:

- differential (``differential``): a wave is traced twice for the same sizes, once with a
  reference layout and once with the layout under test (say, leading dimensions past 4 GiB of
  offsets). Control flow depends on the sizes only, so both waves must run the same lines; a
  tested lane must read the element the reference lane reads at that point, every read of an
  element the reference makes the tested wave must make, and no load may leave the matrix its
  work-group reads.
- coverage (``elements_read``): the work-groups of a launch together read every element of A
  and of B, and for whole tiles each element once per tile that needs it.
"""

import math
import struct
from collections import Counter
from dataclasses import dataclass

from flat_load_trace import M32, M64, UNKNOWN, trace_wave


@dataclass(frozen=True)
class Matrix:
    """Where an operand lives: the address of its first element, its leading dimension and the
    distance from one batch to the next, both in elements."""
    address: int
    ld: int
    batch_stride: int


@dataclass(frozen=True)
class Gemm:
    """D = alpha * op(A) * op(B) + beta * C for ``batches`` matrices."""
    m: int
    n: int
    k: int
    a: Matrix
    b: Matrix
    c: Matrix
    d: Matrix
    transpose_a: bool = False
    transpose_b: bool = False
    batches: int = 1
    alpha: float = 1.0
    beta: float = 1.0
    split: int = 0                    # the caller's split of the summation (GemmTuning splitK); 0: the kernel's
    split_coalesced: bool = False     # the caller's "GSUC"; the kernel's is added
    split_round_robin: bool = False   # the caller's "GSUWGMRR"; the kernel's is added
    workspace: int = 0                # where a split kernel writes its partial sums
    compute_units: int = 64           # of the device: sizes the automatic split, packed beside the mapping
    # A pointer-array batch: the address of the arrays that hold, for A, B, C and D, the address
    # of each batch's matrix less ``batch_offset`` bytes. The matrices lie where a strided batch
    # has them. 0: a strided batch.
    pointer_arrays: int = 0
    batch_offset: int = 0

    def shape(self, tensor):
        """(rows, columns) of the matrix as stored."""
        if tensor == "A":
            return (self.k, self.m) if self.transpose_a else (self.m, self.k)
        return (self.n, self.k) if self.transpose_b else (self.k, self.n)

    def matrix(self, tensor):
        return {"A": self.a, "B": self.b, "C": self.c, "D": self.d}[tensor]

    def first(self, tensor, batch, size):
        """Address of the first element of the matrix of ``batch``; ``size`` is the bytes of an element."""
        return self.matrix(tensor).address + size * self.matrix(tensor).batch_stride * batch


def _float32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def tiles(solution, gemm):
    """Macro tiles of one batch: the work-groups without a split (CS calculateGrid)."""
    return -(-gemm.m // solution["MacroTile0"]) * -(-gemm.n // solution["MacroTile1"])


def automatic_split(solution, gemm):
    """The split the host chooses for a ``GlobalSplitU: -1`` kernel (AutoGSU.hpp, calculate)."""
    if solution["_GlobalAccumulation"] == "MultipleBufferSingleKernel":
        raise ValueError("the synchronizer bound of the automatic split has no model")
    groups = tiles(solution, gemm) * gemm.batches
    if groups == 0:
        return 1
    # In single precision where the host computes in it.
    loops = _float32(_float32(gemm.k) / _float32(solution["DepthU"]))
    split = min(gemm.compute_units // groups, int(loops / 3.0))
    if split <= 1:
        return 1
    rows = math.ceil(_float32(_float32(gemm.m) / _float32(solution["MacroTile0"])))
    columns = math.ceil(_float32(_float32(gemm.n) / _float32(solution["MacroTile1"])))
    split = min(split, int(_float32(_float32(_float32(16777216 / rows) / columns) / gemm.batches)))
    if split > 1:
        split = min(split, math.ceil(loops))
    return max(1, min(split, (M32 // solution["NumThreads"]) // groups))


def split(solution, gemm):
    """The split of the launch (CS generateSingleCall: the caller's, else the kernel's, else the automatic one)."""
    if gemm.split > 0:
        return gemm.split
    return solution["GlobalSplitU"] if solution["GlobalSplitU"] != -1 else automatic_split(solution, gemm)


def work_groups(solution, gemm):
    """Work-groups of the launch, a grid of one dimension: tiles x split x batches."""
    return tiles(solution, gemm) * max(1, split(solution, gemm)) * gemm.batches


def kernel_arguments(kernel, solution, gemm):
    """The kernel-argument block of ``gemm``, as bytes.

    A stride is passed as uint32, as the host passes it, so a batch stride of 2^32 elements or
    more arrives truncated. An argument of the kernel this function has no host value for raises.
    """
    support, problem = solution["InternalSupportParams"], solution["ProblemType"]
    if (support["KernArgsVersion"] != 3 or not support["UseUniversalArgs"] or support["UseSFC"]
            or support["SupportPureGemmArgBit"]):
        raise ValueError("only the universal argument layout of version 3 has a model")
    if (problem["TransposeA"], problem["TransposeB"]) != (gemm.transpose_a, gemm.transpose_b):
        raise ValueError("the request is not of the kernel's problem type")
    if solution["WorkGroupMapping"] == 0 or solution["WorkGroupMappingXCC"] == -1:
        raise ValueError("a work-group mapping the host derives from the device has no model")
    if solution["AdaptiveGemmNTAB"] != 0:
        raise ValueError("the non-temporal bits of the packed argument have no model")

    gsu = split(solution, gemm)
    if gsu & ~0xFFF:
        raise ValueError("the split %d does not fit the packed argument" % gsu)   # the host throws
    stagger = (solution["StaggerU"] & 0xFF | 0x1F00 & solution["_staggerStrideShift"] << 8
               | (solution["StaggerUMapping"] & 7) << 13)
    group = solution["WorkGroupMappingXCCGroup"]
    if group == -1 and solution["WorkGroupMappingXCC"] >= 1:
        group = gemm.compute_units
    c, d = gemm.c, gemm.d
    if gsu > 1:
        # A split kernel writes partial sums: the host passes the workspace for D and C, packed.
        if solution["_GlobalAccumulation"] != "MultipleBuffer" or gemm.pointer_arrays:
            raise ValueError("only the MultipleBuffer accumulation of a split strided batch has a model")
        c = d = Matrix(gemm.workspace, gemm.m, gemm.m * gemm.n)
    # A pointer-array batch passes the arrays in place of the operands, as argument type 3.
    operands = {name: gemm.pointer_arrays + 8 * gemm.batches * index if gemm.pointer_arrays else matrix.address
                for index, (name, matrix) in enumerate(zip("ABCD", (gemm.a, gemm.b, c, d)))}
    round_robin = gemm.split_round_robin or solution["GlobalSplitUWorkGroupMappingRoundRobin"]
    coalesced = gemm.split_coalesced or solution["GlobalSplitUCoalesced"]
    values = {
        "Gemm info": 1 | (3 << 30 if gemm.pointer_arrays else 0),   # one GEMM, and the argument type
        "kernel info0": gsu | bool(round_robin) << 14 | bool(coalesced) << 15 | stagger << 16,
        "kernel info1": solution["WorkGroupMapping"] & 0xFFFF | solution["WorkGroupMappingXCC"] << 16 | group << 22,
        "numWG": work_groups(solution, gemm),
        "SizesFree0": gemm.m, "SizesFree1": gemm.n, "SizesFree2": gemm.batches, "SizesSum0": gemm.k,
        "A": operands["A"], "B": operands["B"], "D": operands["D"], "C": operands["C"],
        "strideA0": gemm.a.ld, "strideA1": gemm.a.batch_stride,
        "strideB0": gemm.b.ld, "strideB1": gemm.b.batch_stride,
        "strideD0": d.ld, "strideD1": d.batch_stride, "strideC0": c.ld, "strideC1": c.batch_stride,
        "alpha": gemm.alpha, "beta": gemm.beta,
        **dict.fromkeys(("batchOffsetD", "batchOffsetC", "batchOffsetA", "batchOffsetB"), gemm.batch_offset),
    }
    block = bytearray(kernel.kernarg_size)
    for argument in kernel.arguments:
        if argument.name not in values:
            raise ValueError("no host value is known for the kernel argument %r" % argument.name)
        value = values[argument.name]
        if argument.value_type in ("f32", "f64") and argument.value_kind == "by_value":
            data = struct.pack("<f" if argument.value_type == "f32" else "<d", value)
        else:
            data = (value & (M64 if argument.size == 8 else M32)).to_bytes(argument.size, "little")
        if len(data) != argument.size or argument.size not in (4, 8):
            raise ValueError("the kernel argument %r has a size without a model" % argument.name)
        block[argument.offset:argument.offset + argument.size] = data
    return bytes(block)


def element_bytes(kernel, tensor):
    return {"f32": 4, "f64": 8}[next(a for a in kernel.arguments if a.name == tensor).value_type]


def trace(kernel, solution, gemm, work_group=0, wave=0, **options):
    """``trace_wave`` of one wave of the launch of ``gemm``."""
    memory = ()
    if gemm.pointer_arrays:
        matrices = [gemm.first(name, batch, element_bytes(kernel, name))
                    for name in "ABCD" for batch in range(gemm.batches)]
        memory = ((gemm.pointer_arrays, b"".join((m - gemm.batch_offset).to_bytes(8, "little") for m in matrices)),)
    return trace_wave(kernel, kernel_arguments(kernel, solution, gemm), work_group, wave, memory=memory, **options)


def matrix_elements(gemm, tensor):
    """Elements from the first to the last of one matrix of ``tensor``, both included: the host's
    extent of an operand of one batch, 1 + (rows - 1) + (columns - 1) * leading dimension
    (TensorDescriptor.hpp: 1 + the sum over the indices of (size - 1) * stride)."""
    rows, columns = gemm.shape(tensor)
    return 1 + (rows - 1) + (columns - 1) * gemm.matrix(tensor).ld


def coordinate(gemm, tensor, address, size):
    """(batch, column, row) of the element of ``tensor`` at ``address``, by the layout of ``gemm``.

    A strided batch is divided by its batch stride. One batch, and several at one address (batch
    stride 0), have none: the batch is 0 and the column unbounded. A pointer-array batch is
    searched for the matrix that holds the address.
    """
    matrix = gemm.matrix(tensor)
    index, rest = divmod(address - matrix.address, size)
    batch = 0
    if gemm.pointer_arrays:
        holds = [b for b in range(gemm.batches)
                 if 0 <= index - matrix.batch_stride * b < matrix_elements(gemm, tensor)]
        batch, index = (holds[0], index - matrix.batch_stride * holds[0]) if holds else (0, -1)
    elif gemm.batches > 1 and matrix.batch_stride and index >= 0:
        batch, index = divmod(index, matrix.batch_stride)
    if rest or index < 0:
        return ("no element", address - matrix.address, 0)
    return (batch,) + divmod(index, matrix.ld)


def address(gemm, tensor, element, size):
    """Where ``gemm`` keeps the element (batch, column, row) of ``tensor``."""
    batch, column, row = element
    return gemm.first(tensor, batch, size) + size * (row + gemm.matrix(tensor).ld * column)


def _where(read, lane):
    return "read %d, line %d: %s\n  operand %s, lane %d" % (read.index, read.line, read.text, read.tensor or "?", lane)


def outside_matrix(kernel, gemm, trace):
    """The first load of a lane that is on which is not inside the matrix the wave reads, as text;
    None when all are.

    A work-group reads the matrices of one batch. Every load, all of its bytes, lies between the
    first and the last element of that matrix: what is behind it is padding, another batch or
    not the caller's memory. The wave's matrix is the one that holds its first load.
    """
    for tensor in ("A", "B"):
        size = element_bytes(kernel, tensor)
        length = size * matrix_elements(gemm, tensor)
        matrices = [gemm.first(tensor, batch, size) for batch in range(gemm.batches)]
        mine = None
        for read in trace.reads:
            for lane, (start, on) in enumerate(zip(read.addresses, read.active)):
                if on and read.tensor == tensor:
                    if mine is None:
                        mine = next((first for first in matrices if first <= start <= first + length - read.nbytes),
                                    matrices[0])
                    if not mine <= start <= mine + length - read.nbytes:
                        return "%s\n  reads %d bytes at %#x, (batch, column, row) = %s; its matrix is %#x to %#x" % (
                            _where(read, lane), read.nbytes, start, coordinate(gemm, tensor, start, size),
                            mine, mine + length)
    return next(("read %d, line %d names no operand: %s" % (read.index, read.line, read.text)
                 for read in trace.reads if read.tensor not in ("A", "B")), None)


def first_difference(kernel, reference, reference_trace, tested, tested_trace, lines=True):
    """How the tested wave departs from the reference wave, as text; None when it does not.

    The element a tested lane reads is decoded with the tested layout; the reference lane must
    read the address the reference layout gives that element. A lane that reads an element of
    its matrix in the reference must be on in the tested wave. (Behind the rows or columns of
    a matrix, where the tail loop reads whole slabs, the two layouts may mask differently:
    ``outside_matrix`` bounds each.) ``lines`` False compares the reads alone, for two
    requests that differ in more than their layout.
    """
    if lines and reference_trace.lines != tested_trace.lines:
        step = next((i for i, (x, y) in enumerate(zip(reference_trace.lines, tested_trace.lines)) if x != y),
                    min(len(reference_trace.lines), len(tested_trace.lines)))
        return "the two waves run different lines from step %d on: the reference %s, the tested wave %s" % (
            step, reference_trace.lines[step:step + 3], tested_trace.lines[step:step + 3])
    if [read.line for read in reference_trace.reads] != [read.line for read in tested_trace.reads]:
        return "the two waves do not make the same reads"
    for expected, read in zip(reference_trace.reads, tested_trace.reads):
        if read.tensor not in ("A", "B"):
            return "read %d, line %d names no operand: %s" % (read.index, read.line, read.text)
        size = element_bytes(kernel, read.tensor)
        rows, columns = reference.shape(read.tensor)
        for lane, (on, expected_on) in enumerate(zip(read.active, expected.active)):
            if not (on or expected_on):
                continue
            addresses = expected.addresses[lane], read.addresses[lane]
            elements = [UNKNOWN if a is UNKNOWN else coordinate(gemm, read.tensor, a, size)
                        for gemm, a in zip((reference, tested), addresses)]
            if on:
                batch, column, row = elements[1]
                if tested.batches > 1 and not tested.pointer_arrays and not tested.matrix(read.tensor).batch_stride:
                    batch = elements[0][0] if elements[0] is not UNKNOWN else 0   # batches at one address
                same = (batch != "no element" and elements[1][0] != "no element"
                        and address(reference, read.tensor, (batch, column, row), size) == addresses[0])
            else:
                batch, column, row = elements[0]
                same = batch == "no element" or batch >= reference.batches or column >= columns or row >= rows
            if not same:
                return "%s\n  reference: %s\n  tested:    %s" % (_where(read, lane), *(
                    "address %s, (batch, column, row) = %s, lane %s" % (
                        a if a is UNKNOWN else "%#x" % a, e, "on" if lane_on else "off")
                    for a, e, lane_on in zip(addresses, elements, (expected_on, on))))
    return None


def elements_read(kernel, solution, gemm, groups=None, **options):
    """How often a launch reads each element of A and of B: {tensor: Counter of (batch, column, row)},
    over the lanes that are on in every wave of every work-group, or of ``groups``. Reads behind
    a matrix are left out."""
    counts = {"A": Counter(), "B": Counter()}
    for group in range(work_groups(solution, gemm)) if groups is None else groups:
        for wave in range(kernel.waves):
            for read in trace(kernel, solution, gemm, group, wave, **options).reads:
                size = element_bytes(kernel, read.tensor)
                rows, columns = gemm.shape(read.tensor)
                for start, on in zip(read.addresses, read.active):
                    for byte in range(0, read.nbytes if on else 0, size):
                        batch, column, row = coordinate(gemm, read.tensor, start + byte, size)
                        if batch != "no element" and batch < gemm.batches and column < columns and row < rows:
                            counts[read.tensor][batch, column, row] += 1
    return counts


def differential(kernel, solution, reference, tested, work_group=0, wave=0, lines=True, **options):
    """Trace one wave for ``reference`` and for ``tested``: (the first problem as text or None, the two traces).

    No problem: the reference wave stays inside its matrices, the tested wave reads the elements
    of the reference wave, and it stays inside its matrices too.
    """
    traces = [trace(kernel, solution, gemm, work_group, wave, **options) for gemm in (reference, tested)]
    problem = outside_matrix(kernel, reference, traces[0])
    if problem:
        return "the reference wave leaves its matrix: " + problem, traces
    problem = first_difference(kernel, reference, traces[0], tested, traces[1], lines)
    if not problem and outside_matrix(kernel, tested, traces[1]):
        problem = "the tested wave leaves its matrix: " + outside_matrix(kernel, tested, traces[1])
    return problem, traces
