# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""A GEMM request as hipBLASLt hands it to a generated kernel, and an oracle for the kernel's reads.

``kernel_arguments`` builds the kernel-argument block the way ContractionSolution.cpp does
(generateSingleCall, singleCallArgs, calculateInternalArgs), laid out by the names, offsets
and sizes of the kernel's own metadata.

Two oracles, neither with a model of the kernel's read pattern:

- differential (``differential``): a wave is traced twice for the same sizes, once with a
  small reference layout and once with the layout under test (say, leading dimensions past
  4 GiB of offsets). The reference layout has room behind its rows and columns, so each of its
  addresses names one (batch, column, row). A tested lane that is on must read the address the
  tested layout gives that (batch, column, row) and be on in the reference; a reference lane
  that reads an element must be on in the tested wave; no load may leave the matrix its
  work-group reads.
- coverage (``launch_problem``): the lanes that are on in a whole launch read every element of
  A and of B as often as GEMM needs it, each work-group one batch and the same K indices of
  both operands. This is what tells a reference that is wrong itself.

Known limits. The differential oracle takes control flow to depend on sizes alone and checks
that by comparing the executed lines; a kernel with a path that legitimately depends on a
stride needs another reference. Which operand a load reads is taken from the name of its
address register (flat_load_trace). What a work-group writes is not traced, so that its A, B
and D belong to one tile and batch is checked for A and B only. Operand data is not traced
either: where the tail loop reads a whole slab inside the matrix, a lane that reads padding
in the reference reads, at the same (batch, column, row), an element of the next column in a
packed layout, and that the kernel leaves such a value out of the sum is not shown here.
"""

import math
import struct
from collections import Counter
from dataclasses import dataclass
from itertools import product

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
    # of each batch's matrix less ``batch_offset`` bytes. The matrices lie ``pointer_gap`` bytes
    # times 0, 2, 5, 9, ... behind the first, unrelated to the batch stride. 0: a strided batch.
    pointer_arrays: int = 0
    pointer_gap: int = 0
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
        if self.pointer_arrays:
            return self.matrix(tensor).address + self.pointer_gap * (batch * (batch + 3) // 2)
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


def room(solution):
    """Rows or columns a load may lie behind a matrix: a slab of the tail loop or a tile."""
    return max(solution["DepthU"], solution["MacroTile0"], solution["MacroTile1"])


def has_room(solution, gemm):
    """Every address the kernel may form in this layout names one (batch, column, row): there is
    ``room`` behind the rows of a matrix and, between strided batches, behind its columns."""
    for tensor in ("A", "B"):
        (rows, columns), matrix = gemm.shape(tensor), gemm.matrix(tensor)
        strided = gemm.batches > 1 and not gemm.pointer_arrays
        if matrix.ld < rows + room(solution) or (
                strided and matrix.batch_stride < matrix.ld * (columns + room(solution))):
            return False
    return True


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
        offsets = [address - gemm.first(tensor, b, size) for b in range(gemm.batches)]
        holds = [b for b, offset in enumerate(offsets) if 0 <= offset < size * matrix_elements(gemm, tensor)]
        batch, index = (holds[0], offsets[holds[0]] // size) if holds else (0, -1)
    elif gemm.batches > 1 and matrix.batch_stride and index >= 0:
        batch, index = divmod(index, matrix.batch_stride)
    if rest or index < 0:
        return ("no element", address - matrix.address, 0)
    return (batch,) + divmod(index, matrix.ld)


def address(gemm, tensor, element, size):
    """Where ``gemm`` keeps the element (batch, column, row) of ``tensor``."""
    batch, column, row = element
    return gemm.first(tensor, batch, size) + size * (row + gemm.matrix(tensor).ld * column)


def real(gemm, tensor, element):
    """(batch, column, row) is an element of a matrix of ``tensor``, not padding behind its rows or columns."""
    batch, column, row = element
    rows, columns = gemm.shape(tensor)
    return batch != "no element" and batch < gemm.batches and column < columns and row < rows


def _where(read, lane):
    return "read %d, line %d: %s\n  operand %s, lane %d" % (read.index, read.line, read.text, read.tensor or "?", lane)


def wave_batches(kernel, gemm, trace):
    """(problem as text or None, {tensor: batch}) for the loads of the lanes that are on.

    A work-group reads the matrices of one batch. Every load, all of its bytes, lies between the
    first and the last element of that matrix: what is behind it is padding, another batch or
    not the caller's memory. The batch of the wave is the one whose matrix holds its first load.
    """
    batches = {}
    for tensor in ("A", "B"):
        size = element_bytes(kernel, tensor)
        length = size * matrix_elements(gemm, tensor)
        firsts = [gemm.first(tensor, batch, size) for batch in range(gemm.batches)]
        for read in trace.reads:
            for lane, (start, on) in enumerate(zip(read.addresses, read.active)):
                if on and read.tensor == tensor:
                    if tensor not in batches:
                        batches[tensor] = next((batch for batch, first in enumerate(firsts)
                                                if first <= start <= first + length - read.nbytes), 0)
                    mine = firsts[batches[tensor]]
                    if not mine <= start <= mine + length - read.nbytes:
                        return "%s\n  reads %d bytes at %#x, (batch, column, row) = %s; its matrix is %#x to %#x" % (
                            _where(read, lane), read.nbytes, start, coordinate(gemm, tensor, start, size),
                            mine, mine + length), batches
    return next(("read %d, line %d names no operand: %s" % (read.index, read.line, read.text)
                 for read in trace.reads if read.tensor not in ("A", "B")), None), batches


def outside_matrix(kernel, gemm, trace):
    """The first load of a lane that is on which is not inside the matrix the wave reads, as text;
    None when all are."""
    return wave_batches(kernel, gemm, trace)[0]


def wave_elements(kernel, gemm, trace):
    """{tensor: Counter of the elements (batch, column, row) the lanes that are on read}.

    The layout must have room (``has_room``), or padding counts as an element. Padding inside
    the matrix, which the tail loop reads with its slab, counts for nothing; a load that leaves
    the matrix is not left out: it raises.
    """
    problem = outside_matrix(kernel, gemm, trace)
    if problem:
        raise AssertionError(problem)
    counts = {"A": Counter(), "B": Counter()}
    for read in trace.reads:
        size = element_bytes(kernel, read.tensor)
        for start, on in zip(read.addresses, read.active):
            for byte in range(0, read.nbytes if on else 0, size):
                element = coordinate(gemm, read.tensor, start + byte, size)
                if real(gemm, read.tensor, element):
                    counts[read.tensor][element] += 1
    return counts


def first_difference(kernel, reference, reference_trace, tested, tested_trace, lines=True):
    """How the tested wave departs from the reference wave, as text; None when it does not.

    The reference layout has room, so the address of a reference lane names one
    (batch, column, row): an element, or padding behind its matrix where the tail loop reads a
    whole slab. A tested lane that is on must be on in the reference and read the address the
    tested layout gives that (batch, column, row). A reference lane that reads an element must
    be on in the tested wave. ``lines`` False compares the reads alone, for two requests that
    differ in more than their layout.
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
        for lane, (on, expected_on) in enumerate(zip(read.active, expected.active)):
            if not (on or expected_on):
                continue
            there, here = expected.addresses[lane], read.addresses[lane]
            element = ("no element", 0, 0) if there is UNKNOWN else coordinate(reference, read.tensor, there, size)
            wanted = None if element[0] == "no element" else address(tested, read.tensor, element, size)
            if on and expected_on and here == wanted:
                continue
            if expected_on and not on and not real(reference, read.tensor, element):
                continue
            return "%s\n  reference: address %s, (batch, column, row) = %s, lane %s\n" \
                   "  tested:    address %s, lane %s; the tested layout has that (batch, column, row) at %s" % (
                       _where(read, lane), there if there is UNKNOWN else "%#x" % there, element,
                       "on" if expected_on else "off", here if here is UNKNOWN else "%#x" % here,
                       "on" if on else "off", wanted if wanted is None else "%#x" % wanted)
    return None


def launch_traces(kernel, solution, gemm, **options):
    """{(work-group, wave): trace} of every wave of every work-group of the launch of ``gemm``."""
    return {(group, wave): trace(kernel, solution, gemm, group, wave, **options)
            for group in range(work_groups(solution, gemm)) for wave in range(kernel.waves)}


def _span(indices):
    return "%d to %d (%d)" % (min(indices), max(indices), len(indices)) if indices else "none"


def launch_problem(kernel, solution, gemm, traces):
    """What is wrong with the reads of a whole launch, as text; None when nothing is.

    ``traces`` holds every wave of every work-group (``launch_traces``) and the layout has room
    (``has_room``). Over the lanes that are on:
    - no load leaves the matrix of the batch its wave reads, and none is left out for it;
    - a work-group reads A and B of one batch, and the same K indices of both;
    - together the work-groups read every element of A once for each tile of N and every
      element of B once for each tile of M: exactly so for whole tiles, at least so with an
      edge tile, whose shifted pointer reads elements again.
    """
    if not has_room(solution, gemm) or set(traces) != set(
            product(range(work_groups(solution, gemm)), range(kernel.waves))):
        raise ValueError("a layout with room and every wave of every work-group are needed")
    counts = {"A": Counter(), "B": Counter()}
    for group in range(work_groups(solution, gemm)):
        batches, indices = {"A": set(), "B": set()}, {"A": set(), "B": set()}
        for wave in range(kernel.waves):
            problem, wave_batch = wave_batches(kernel, gemm, traces[group, wave])
            if problem:
                return "work-group %d, wave %d: %s" % (group, wave, problem)
            for tensor, elements in wave_elements(kernel, gemm, traces[group, wave]).items():
                counts[tensor].update(elements)
                batches[tensor].update([wave_batch[tensor]] if tensor in wave_batch else [])
                # The K index is the row where K leads the operand, else the column.
                leads = gemm.transpose_a if tensor == "A" else not gemm.transpose_b
                indices[tensor].update(element[2 if leads else 1] for element in elements)
        if len(batches["A"] | batches["B"]) > 1:
            return "work-group %d reads A of batch %s and B of batch %s" % (
                group, sorted(batches["A"]), sorted(batches["B"]))
        if indices["A"] != indices["B"]:
            return "work-group %d reads the K indices %s of A and %s of B" % (
                group, _span(indices["A"]), _span(indices["B"]))
    whole = gemm.m % solution["MacroTile0"] == 0 and gemm.n % solution["MacroTile1"] == 0
    other_tiles = {"A": -(-gemm.n // solution["MacroTile1"]), "B": -(-gemm.m // solution["MacroTile0"])}
    for tensor, tiles_of_other in other_tiles.items():
        matrices = len({gemm.first(tensor, batch, element_bytes(kernel, tensor)) for batch in range(gemm.batches)})
        times = tiles_of_other * gemm.batches // matrices     # batches at one address read one matrix
        rows, columns = gemm.shape(tensor)
        for element in product(range(matrices), range(columns), range(rows)):
            if counts[tensor][element] != times if whole else counts[tensor][element] < times:
                return "%s (batch, column, row) = %s is read %d times, not %s%d" % (
                    tensor, element, counts[tensor][element], "" if whole else "at least ", times)
    return None


def differential(kernel, solution, reference, tested, work_group=0, wave=0, lines=True, **options):
    """Trace one wave for ``reference`` and for ``tested``: (the first problem as text or None, the two traces).

    No problem: the tested wave reads what the reference wave reads (``first_difference``) and
    neither leaves the matrix of its batch. The reference must have room (``has_room``).
    """
    if not has_room(solution, reference):
        raise ValueError("the reference layout needs room behind its rows and columns")
    traces = [trace(kernel, solution, gemm, work_group, wave, **options) for gemm in (reference, tested)]
    problem = first_difference(kernel, reference, traces[0], tested, traces[1], lines)
    for name, gemm, wave_trace in zip(("reference", "tested"), (reference, tested), traces):
        if not problem and outside_matrix(kernel, gemm, wave_trace):
            problem = "the %s wave leaves its matrix: %s" % (name, outside_matrix(kernel, gemm, wave_trace))
    return problem, traces
