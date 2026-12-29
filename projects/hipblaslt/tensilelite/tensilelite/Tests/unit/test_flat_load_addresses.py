# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""The addresses a kernel without buffer loads reads, measured on the CPU.

A kernel with ``BufferLoad: False`` is the one that serves operands past 4 GiB of offsets.
Most tests emit such a kernel for gfx950 and trace every wave of every work-group of a request
twice (flat_load_trace): once with a small reference layout that has room behind its rows and
columns, and once with the layout under test. The oracle is flat_load_request's:

- a tested lane that is on reads the address its layout gives the (batch, column, row) the
  reference lane reads, and is on in the reference; a reference lane that reads an element is
  on in the tested wave; no load of either leaves the matrix its work-group reads;
- the lanes that are on in the reference launch read every element of A and of B as often as
  GEMM needs it, the tail included, each work-group one batch and the same K of both.

A difference is a wrong address or a wrong lane mask. The other address tests check a whole
launch of one layout alone. The last section holds diagnostics of the instrument and of the
present shape of the generated code, apart from the address assertions.
"""

import contextlib
import io
from itertools import product

import pytest

from emit_test_helpers import emit_asm
from flat_load_request import (Gemm, Matrix, differential, launch_problem, launch_traces, split, trace, wave_elements,
                               work_groups)
from flat_load_trace import Kernel

pytestmark = pytest.mark.unit

# name: what differs from fp64, DepthU 32, not transposed, automatic split.
_KERNELS = {
    "fp64 NN": {},
    "fp64 TN": {"transpose_a": True},
    "fp64 NT": {"transpose_b": True},
    "fp64 TT": {"transpose_a": True, "transpose_b": True},
    "fp32 NN, split 1": {"data_type": "s", "depth_u": 16, "GlobalSplitU": 1},
    "fp64 NN, DepthU 16": {"depth_u": 16},
    "fp64 NN, split 4": {"GlobalSplitU": 4},
    "fp64 NN, coalesced split": {"GlobalSplitU": 4, "GlobalSplitUCoalesced": True},
    "fp64 NN, persistent": {"StreamK": 3},
}
# Kernels the flat path does not serve, and why Solution refuses them where it does.
_REFUSABLE = {
    "fp64 NN, coalesced split": "BufferLoad=0 does not support GlobalSplitUCoalesced",
    "fp64 NN, persistent": "BufferLoad=0 does not support a persistent TileProcessingStrategy",
}
_A, _B, _C, _D, _WORKSPACE = 0x100000001000, 0x500000002000, 0x900000003000, 0xD00000004000, 0xF00000005000


def _parameters(iim, data_type="d", depth_u=32, transpose_a=False, transpose_b=False, **more):
    from tensilelite.Common.Architectures import gfxToIsa
    from tensilelite.SolutionStructs.Validators.MatrixInstruction import matrixInstructionToMIParameters

    isa, mi = gfxToIsa("gfx950"), [16, 16, 4, 1, 1, 2, 2, 2, 2]
    problem = {
        "OperationType": "GEMM", "DataType": data_type, "DestDataType": data_type, "ComputeDataType": data_type,
        "HighPrecisionAccumulate": False, "TransposeA": transpose_a, "TransposeB": transpose_b, "UseBeta": True,
        "Batched": True, "UseBias": 0,
    }
    parameters = {
        "ProblemType": problem, "ISA": isa, "MatrixInstruction": mi, "WorkGroup": [16, 16, 1], "WavefrontSize": 64,
        "DepthU": depth_u, "KernelLanguage": "Assembly", "PrefetchGlobalRead": 1, "1LDSBuffer": 0,
        "GlobalSplitU": -1, "BufferLoad": False, "SourceSwap": False,
    }
    parameters.update(more)
    parameters.update(matrixInstructionToMIParameters(mi, isa, 64, problem, parameters["WorkGroup"], iim))
    return parameters


@pytest.fixture(scope="module")
def emitted(gp_gfx950, gfx950_iim, assembler):
    """name -> (solution, kernel), each kernel emitted once. The kernel is None when Solution
    refuses the parameters; ``refusals[name]`` is then what Solution printed."""
    cache = {}

    def emit(name):
        if name not in cache:
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                solution, text = emit_asm(gfx950_iim, assembler, _parameters(gfx950_iim, **_KERNELS[name]))
            assert text is not None or name in _REFUSABLE, "Solution refuses %s: %s" % (name, printed.getvalue())
            cache[name] = solution, None if text is None else Kernel(text)
            emit.refusals[name] = printed.getvalue()
        return cache[name]

    emit.refusals = {}
    return emit


def _gemm(name, m, n, k, lda=None, ldb=None, stride_a=None, stride_b=None, room=0, **more):
    """The request (m, n, k) for the kernel ``name``. Without more, leading dimensions equal to
    the rows and batches packed. ``room`` adds spare rows and columns to A and B, so that what
    lies behind a matrix is not an element of the next column or batch."""
    transpose_a, transpose_b = (_KERNELS[name].get(key, False) for key in ("transpose_a", "transpose_b"))
    (rows_a, columns_a), (rows_b, columns_b) = ((k, m) if transpose_a else (m, k)), ((n, k) if transpose_b else (k, n))
    lda, ldb = lda or rows_a + room, ldb or rows_b + room
    return Gemm(m, n, k,
                Matrix(_A, lda, lda * (columns_a + room) if stride_a is None else stride_a),
                Matrix(_B, ldb, ldb * (columns_b + room) if stride_b is None else stride_b),
                Matrix(_C, m, m * n), Matrix(_D, m, m * n),
                transpose_a=transpose_a, transpose_b=transpose_b, workspace=_WORKSPACE, **more)


def _reference(name, m, n, k, **more):
    """The reference layout of a request: small, with a tile of room behind the rows and the
    columns of A and B, so that each of its addresses names one (batch, column, row)."""
    return _gemm(name, m, n, k, room=64, **more)


def _assert_same_reads(emitted, name, tested, **options):
    """Every wave of every work-group reads with ``tested`` what it reads with the reference
    layout of the same request, no wave leaves its matrices, and the lanes that are on in the
    reference launch read every element of A and of B, the tail included."""
    solution, kernel = emitted(name)
    reference = _reference(name, tested.m, tested.n, tested.k, batches=tested.batches, split=tested.split)
    assert work_groups(solution, reference) == work_groups(solution, tested)
    traces = {}
    for group, wave in product(range(work_groups(solution, reference)), range(kernel.waves)):
        problem, (traces[group, wave], _) = differential(kernel, solution, reference, tested, group, wave, **options)
        assert problem is None, "work-group %d, wave %d: %s" % (group, wave, problem)
    problem = launch_problem(kernel, solution, reference, traces)
    assert problem is None, "the reference launch: %s" % problem


def _assert_launch_reads_every_element(emitted, name, gemm):
    solution, kernel = emitted(name)
    problem = launch_problem(kernel, solution, gemm, launch_traces(kernel, solution, gemm))
    assert problem is None, problem


# ---- the start address -------------------------------------------------------------------------

@pytest.mark.parametrize("ld", [(1 << 28) + 5, (1 << 32) - 1])
def test_first_slab_of_every_wave(emitted, ld):
    """fp64 NN, M = N = 64, K = 32: one slab, read by the prefetch; lda = ldb = 2^28 + 5 (2 GiB a
    column) or 2^32 - 1, the largest the host admits.

    The first address of every lane is the product of offset and stride in 64 bits: no step is used yet.
    """
    _assert_same_reads(emitted, "fp64 NN", _gemm("fp64 NN", 64, 64, 32, lda=ld, ldb=ld))


def test_edge_tiles_shift_their_pointer(emitted):
    """fp64 NN, M = N = 70, K = 32: 2 x 2 tiles, the last of each dimension 6 wide; lda = ldb = 2^28 + 5.

    Every work-group reads inside the matrix (the pointer shift of the edge tile) and at the
    elements it reads with small leading dimensions.
    """
    _assert_same_reads(emitted, "fp64 NN", _gemm("fp64 NN", 70, 70, 32, lda=(1 << 28) + 5, ldb=(1 << 28) + 5))


@pytest.mark.parametrize("k", [64, 65])
def test_two_batches(emitted, k):
    """fp64 NN, M = N = 64, K = 64 or 65, two batches; lda = 2^23, so the second batch of A starts
    2^23 * K elements (4 GiB and more) behind the first; ldb tight.

    The batch offset is a 64-bit product. With K = 65 the tail loop of each batch reads column
    64 of its own A and row 64 of its own B, and nothing of the other batch.
    """
    _assert_same_reads(emitted, "fp64 NN", _gemm("fp64 NN", 64, 64, k, batches=2, lda=1 << 23))


def test_last_tile_of_a_matrix_of_2_to_the_32_rows(emitted):
    """fp64 NN, M = lda = 2^32 - 1, N = 64, K = 32: 2^26 tiles of M, the last one 63 rows high.
    The largest leading dimension the host admits leaves no room; one slab without a tail
    reads no padding.

    The row offset of a lane is work-group * 64 + its offset in the tile, in 32 bits. The last
    work-group reads rows 2^32 - 64 to 2^32 - 2 of the 32 columns of A, and all of B.
    """
    m = (1 << 32) - 1
    gemm = _gemm("fp64 NN", m, 64, 32)
    solution, kernel = emitted("fp64 NN")
    last = work_groups(solution, gemm) - 1
    assert last == (1 << 26) - 1
    counts = [wave_elements(kernel, gemm, trace(kernel, solution, gemm, last, wave)) for wave in range(kernel.waves)]
    assert set().union(*(wave["A"] for wave in counts)) == set(product([0], range(32), range(m - 63, m)))
    assert sum((wave["B"] for wave in counts), start=type(counts[0]["B"])()) == dict.fromkeys(
        product([0], range(64), range(32)), 1)


def test_pointer_array_batch(emitted):
    """fp64 NN, M = N = 64, K = 65, three batches given as arrays of matrix pointers (argument
    type 3) with a batch offset of 256 bytes. The matrices of an operand lie 2^28 + 64 bytes
    times 0, 2 and 5 behind the first: no batch stride describes them, and the strides the
    request states are those of packed batches.

    Each work-group reads the matrix the pointer of its batch names, at the elements the
    strided reference batch reads. The first pointer plus a strided offset is elsewhere.
    """
    tested = _gemm("fp64 NN", 64, 64, 65, batches=3, pointer_arrays=0x7E0000000000, pointer_gap=(1 << 28) + 64,
                   batch_offset=256)
    _assert_same_reads(emitted, "fp64 NN", tested, lines=False)


# ---- the loop step -----------------------------------------------------------------------------

@pytest.mark.parametrize("lda", [(1 << 24) - 1, 1 << 24, (1 << 24) + 1, (1 << 32) - 1])
def test_plain_a_steps_by_its_leading_dimension(emitted, lda):
    """fp64 NN, M = N = 64, K = 64: two slabs; ldb tight. The step of A is lda * DepthU * 8 bytes:
    2^32 - 256 for lda = 2^24 - 1, 2^32 for 2^24, 2^32 + 256 for 2^24 + 1, 2^40 - 256 for 2^32 - 1.

    The second slab of A is read one step behind the first, also when the step does not fit 32 bits.
    """
    _assert_same_reads(emitted, "fp64 NN", _gemm("fp64 NN", 64, 64, 64, lda=lda))


def test_plain_b_steps_by_bytes(emitted):
    """fp64 NN, M = N = 64, K = 64; lda tight, ldb = 2^28 + 5.

    K leads a plain B: its step is DepthU * 8 bytes whatever ldb is.
    """
    _assert_same_reads(emitted, "fp64 NN", _gemm("fp64 NN", 64, 64, 64, ldb=(1 << 28) + 5))


@pytest.mark.parametrize("name, lds", [("fp64 TN", ("lda", "ldb")), ("fp64 TT", ("lda",))])
def test_transposed_a_steps_by_bytes(emitted, name, lds):
    """fp64 TN and TT, M = N = 64, K = 64; the leading dimensions of the operands K leads (a
    transposed A, a plain B) are 2^28 + 5, the other tight.

    An operand K leads steps by DepthU * 8 bytes whatever its leading dimension is.
    """
    _assert_same_reads(emitted, name, _gemm(name, 64, 64, 64, **dict.fromkeys(lds, (1 << 28) + 5)))


@pytest.mark.parametrize("name, operand", [("fp64 NT", "A"), ("fp64 NT", "B"), ("fp64 TT", "B")])
def test_transposed_b_steps_by_its_leading_dimension(emitted, name, operand):
    """fp64 NT and TT, M = N = 64, K = 64; the leading dimension of one operand a free size
    leads (a plain A, a transposed B) is 2^24 + 1, the other tight.

    Such an operand steps by its leading dimension * DepthU * 8 = 2^32 + 256 bytes.
    """
    _assert_same_reads(emitted, name, _gemm(name, 64, 64, 64, **{"ld" + operand.lower(): (1 << 24) + 1}))


def test_single_precision_step(emitted):
    """fp32 NN with DepthU 16 and the fixed split 1, M = N = 64, K = 32: two slabs; lda = 2^26 + 1.

    The step of A is lda * 16 * 4 = 2^32 + 64 bytes.
    """
    name = "fp32 NN, split 1"
    _assert_same_reads(emitted, name, _gemm(name, 64, 64, 32, lda=(1 << 26) + 1))


def test_last_work_group_steps(emitted):
    """fp64 NN, M = N = 70, K = 64; lda = 2^24 + 1.

    The edge tile, whose pointer is shifted, steps like the first tile.
    """
    _assert_same_reads(emitted, "fp64 NN", _gemm("fp64 NN", 70, 70, 64, lda=(1 << 24) + 1))


# ---- the split ---------------------------------------------------------------------------------

@pytest.mark.parametrize("lda", [(1 << 22) - 1, 1 << 22])
def test_automatic_split_multiplies_the_step(emitted, lda):
    """fp64 NN with the automatic split, M = N = 64, K = 384 on 64 compute units: the host splits
    the 12 slabs over 4 work-groups, 3 each. The step is lda * 4 * DepthU * 8 bytes: 2^32 - 1024
    for lda = 2^22 - 1 and 2^32 for 2^22.

    Each of the four work-groups reads its three slabs four slabs apart.
    """
    tested = _gemm("fp64 NN", 64, 64, 384, lda=lda)
    assert split(emitted("fp64 NN")[0], tested) == 4
    _assert_same_reads(emitted, "fp64 NN", tested)


@pytest.mark.parametrize("lda", [(1 << 22) - 1, 1 << 22])
def test_callers_split_multiplies_the_step(emitted, lda):
    """fp64 NN with the automatic split, M = N = 64, K = 256, a caller's split of 4 (GemmTuning
    splitK) in place of the automatic 2: two slabs for each work-group. The step is
    lda * 4 * DepthU * 8 bytes: 2^32 - 1024 for lda = 2^22 - 1 and 2^32 for 2^22.
    """
    assert split(emitted("fp64 NN")[0], _gemm("fp64 NN", 64, 64, 256)) == 2
    _assert_same_reads(emitted, "fp64 NN", _gemm("fp64 NN", 64, 64, 256, split=4, lda=lda))


def test_fixed_split_multiplies_the_step(emitted):
    """fp64 NN with the fixed split 4, M = N = 64, K = 256; lda = 2^22.

    The host passes the kernel's own split: the step is lda * 4 * DepthU * 8 = 2^32 bytes.
    """
    name = "fp64 NN, split 4"
    _assert_same_reads(emitted, name, _gemm(name, 64, 64, 256, lda=1 << 22))


def test_split_remainder_and_empty_work_groups(emitted):
    """fp64 NN, M = N = 64, K = 197, a caller's split of 4: six slabs and a tail of five; lda =
    2^20, ldb tight: no step and no batch stride passes 2^32.

    Two work-groups read two slabs, two read one, and the one behind them reads the tail.
    """
    _assert_same_reads(emitted, "fp64 NN", _gemm("fp64 NN", 64, 64, 197, split=4, lda=1 << 20))


def test_fewer_slabs_than_parts_of_the_split(emitted):
    """fp64 NN, M = N = 64, K = 64, a caller's split of 4; lda = 2^20, ldb tight: two slabs for
    four work-groups.

    Two work-groups read a slab each and two read nothing: none reads behind K.
    """
    _assert_same_reads(emitted, "fp64 NN", _gemm("fp64 NN", 64, 64, 64, split=4, lda=1 << 20))


# ---- the tail loop -----------------------------------------------------------------------------

@pytest.mark.parametrize("name, lds", [("fp64 NN", ("lda",)), ("fp64 NT", ("lda", "ldb")), ("fp64 TT", ("ldb",))])
def test_tail_loop_of_an_operand_a_free_size_leads(emitted, name, lds):
    """fp64, M = N = 64, K = 33: one slab and a tail of one; the leading dimensions of the
    operands a free size leads (a plain A, a transposed B) are 2^20, the other tight: every
    offset and the batch stride 2^20 * 33 fit 32 bits.

    The tail loop reads the last column of such an operand and masks the columns behind it.
    """
    _assert_same_reads(emitted, name, _gemm(name, 64, 64, 33, **dict.fromkeys(lds, 1 << 20)))


@pytest.mark.parametrize("name, operand", [("fp64 NN", "B"), ("fp64 TN", "A")])
def test_tail_loop_stays_inside_an_operand_the_summation_leads(emitted, name, operand):
    """fp64, M = N = 64, K = 33; the operand K leads (a plain B, a transposed A) has the leading
    dimension 64, 31 rows more than K; everything else is tight. No size is near 32 bits.

    The tail loop reads a whole slab of 32 rows from row 32 on. Behind row 32 of the last
    column there is no element of the operand: those lanes are off.
    """
    _assert_same_reads(emitted, name, _gemm(name, 64, 64, 33, **{"ld" + operand.lower(): 64}))


@pytest.mark.parametrize("name, m, n, k, batches, padding", [
    ("fp64 NN", 2, 1, 1, 2, 1),               # a 2 x 1 A: its tail loads are two elements wide
    ("fp64 NN", 64, 64, 33, 3, 3),
    ("fp64 TN", 64, 64, 33, 2, 5),
    ("fp32 NN, split 1", 64, 64, 17, 3, 3),   # tail loads of A four elements wide
])
def test_tail_loop_of_a_batch_stays_inside_its_matrix(emitted, name, m, n, k, batches, padding):
    """Several batches, K not a multiple of DepthU, tight leading dimensions; the matrices of A
    and of B lie ``padding`` elements apart (batch stride = the elements of a matrix + padding).

    The tail loop reads a whole slab. Behind the matrix of the work-group's own batch lie the
    padding and the next batch: every load, all of its bytes, stays inside that matrix, and no
    load of an element is masked.
    """
    packed = _gemm(name, m, n, k, batches=batches)
    tested = _gemm(name, m, n, k, batches=batches, stride_a=packed.a.batch_stride + padding,
                   stride_b=packed.b.batch_stride + padding)
    _assert_same_reads(emitted, name, tested)


@pytest.mark.parametrize("name, k", [("fp64 NN", 33), ("fp32 NN, split 1", 17)])
def test_batches_at_one_address(emitted, name, k):
    """M = N = 64, K not a multiple of DepthU, three batches whose batch stride is 0 for A and B:
    every batch reads the same two matrices.

    Each work-group reads what it reads of a batch of its own, in the one matrix: the tail loop
    masks none of its elements.
    """
    _assert_same_reads(emitted, name, _gemm(name, 64, 64, k, batches=3, stride_a=0, stride_b=0))


def test_tail_guard_with_a_batch_stride_past_32_bits(emitted):
    """fp64 TN, M = N = 64, K = 33, one batch; lda = ldb = 2^28: A and B each span 2^34 elements,
    and that batch stride reaches the kernel as 0 (the host passes strides as uint32).

    K leads both operands, so no step is past 2^32: the tail loop alone is under test. It reads
    the elements, with the lanes, of the reference.
    """
    tested = _gemm("fp64 TN", 64, 64, 33, lda=1 << 28, ldb=1 << 28)
    assert tested.a.batch_stride == tested.b.batch_stride == 1 << 34
    _assert_same_reads(emitted, "fp64 TN", tested)


def test_tail_guard_of_a_plain_a_past_32_bits(emitted):
    """fp32 NN with DepthU 16 and the fixed split 1, M = N = 64, K = 81: five slabs and a tail of
    one; lda = 2^26 - 64, ldb tight. The step of A, 2^32 - 4096 bytes, fits; A spans lda * 81
    elements, a batch stride that reaches the kernel as its low 32 bits.
    """
    name = "fp32 NN, split 1"
    tested = _gemm(name, 64, 64, 81, lda=(1 << 26) - 64)
    assert tested.a.batch_stride >> 32 == 1
    _assert_same_reads(emitted, name, tested)


@pytest.mark.parametrize("name", ["fp64 NN, DepthU 16", "fp32 NN, split 1"])
def test_tail_guard_without_a_batch_stride(emitted, name):
    """DepthU 16, M = 8, N = 1, K = 17, one batch, lda = 8, ldb = 17; the batch strides of A and B
    are 0, as for a caller that never set them (the layout's default).

    One batch never uses its batch stride: the reads are those of any other layout.
    """
    _assert_same_reads(emitted, name, _gemm(name, 8, 1, 17, stride_a=0, stride_b=0))


# ---- a whole launch of one layout --------------------------------------------------------------

@pytest.mark.parametrize("round_robin", [False, True])
def test_the_split_work_groups_read_every_element_once(emitted, round_robin):
    """fp64 NN, M = 128, N = 64, K = 197, a caller's split of 4, with and without the round-robin
    mapping of work-groups: 2 tiles x 4 parts, six slabs and a tail of five.

    The parts of a tile read disjoint slabs that together are all of K, the same K of A and of
    B: every element of A is read once (one tile of N) and every element of B twice (two tiles
    of M).
    """
    gemm = _reference("fp64 NN", 128, 64, 197, split=4, split_round_robin=round_robin)
    _assert_launch_reads_every_element(emitted, "fp64 NN", gemm)


def test_the_coalesced_split_reads_every_element_once(emitted):
    """fp64 NN with the fixed split 4 and GlobalSplitUCoalesced, M = N = 64, K = 197: each part
    takes consecutive slabs. Either Solution refuses the kernel for what its flat start
    ignores, or its parts read every element of A and of B once."""
    name = "fp64 NN, coalesced split"
    if emitted(name)[1] is None:
        assert _REFUSABLE[name] in emitted.refusals[name]
    else:
        _assert_launch_reads_every_element(emitted, name, _reference(name, 64, 64, 197))


def test_two_batches_of_several_tiles_read_every_element(emitted):
    """fp64 TN, M = 128, N = 192, K = 97 (the automatic split is 1 for 2 x 3 x 2 work-groups on
    64 compute units), two batches: every element of A is read once per tile of N and every
    element of B once per tile of M, by a work-group that reads A and B of the same batch, the
    last row of K by the tail loop."""
    gemm = _reference("fp64 TN", 128, 192, 97, batches=2)
    solution = emitted("fp64 TN")[0]
    assert (split(solution, gemm), work_groups(solution, gemm)) == (1, 12)
    _assert_launch_reads_every_element(emitted, "fp64 TN", gemm)


# ---- diagnostics: the instrument, and the present shape of the generated code -------------------

def _reads(emitted, name, gemm, group, wave, **options):
    solution, kernel = emitted(name)
    wave_trace = trace(kernel, solution, gemm, group, wave, **options)
    return wave_trace, [(read.line, read.addresses, read.active) for read in wave_trace.reads]


def test_both_entries_of_the_kernel_agree(emitted):
    """fp64 NN, M = N = 200, K = 65, work-group 13 of 16. A loader that preloads the first
    arguments into SGPRs enters behind the compatibility prologue; the reads are the same."""
    gemm = _gemm("fp64 NN", 200, 200, 65, lda=1 << 20)
    symbol, preload = (_reads(emitted, "fp64 NN", gemm, 13, 2, entry=entry)[1] for entry in ("symbol", "preload"))
    assert symbol == preload and sum(sum(active) for _, _, active in symbol) > 64


def test_the_trace_does_not_depend_on_how_the_reciprocal_rounds(emitted):
    """fp64 NN, M = N = 200, K = 384 (automatic split 4), every work-group of the 4 x 4 x 4. The
    kernel divides work-group ids and loop counts through reciprocals; the lines it runs and
    the addresses it reads are the same whichever neighbour of 1/x the hardware returns. No
    lane mask is written while a lane is off, so the trace does not rest on what such a mask
    holds for that lane."""
    gemm = _gemm("fp64 NN", 200, 200, 384, lda=1 << 20)
    solution = emitted("fp64 NN")[0]
    assert (split(solution, gemm), work_groups(solution, gemm)) == (4, 64)
    for group in range(64):
        first, nearest = _reads(emitted, "fp64 NN", gemm, group, 1)
        assert first.masks_under_partial_exec == 0 and {"v_rcp_iflag_f32", "v_rcp_f64"} <= set(first.mnemonics)
        assert any(any(active) for _, _, active in nearest)
        for rounding in ("below", "above"):
            other, reads = _reads(emitted, "fp64 NN", gemm, group, 1, reciprocal=rounding)
            assert (other.lines, reads) == (first.lines, nearest), (group, rounding)


@pytest.mark.parametrize("name", [name for name in sorted(_KERNELS) if name not in _REFUSABLE])
def test_the_upper_half_of_a_sum_takes_the_carry_of_its_lower_half(emitted, name):
    """M = N = 70 (edge tiles), every wave of every work-group: K = 2 * DepthU + 1 in one batch
    and in two (start addresses, a loop step, the tail loop, the batch offset); where the kernel
    splits, K = 12 * DepthU + 1 with a split of 4; for fp64 NN also three batches by pointer.

    A diagnostic of the code as it is generated now, apart from the address assertions: the
    kernel schedules other instructions between v_add_co_u32 of the lower half of an address
    and v_addc_co_u32 of its upper half, and none of them writes VCC. A kernel that forms its
    sums another way needs another check."""
    solution, kernel = emitted(name)
    k = 2 * solution["DepthU"] + 1
    requests = [_gemm(name, 70, 70, k, split=1), _gemm(name, 70, 70, k, split=1, batches=2)]
    if solution["GlobalSplitU"] != 1 and solution["_GlobalAccumulation"] == "MultipleBuffer":
        requests.append(_gemm(name, 70, 70, 12 * solution["DepthU"] + 1, split=4))
    if name == "fp64 NN":
        requests.append(_gemm(name, 70, 70, k, split=1, batches=3, pointer_arrays=0x7E0000000000,
                              pointer_gap=(1 << 28) + 64, batch_offset=256))
    for gemm in requests:
        for wave_trace in launch_traces(kernel, solution, gemm).values():
            assert wave_trace.mnemonics["v_addc_co_u32"] and wave_trace.stray_carries == []


@pytest.mark.parametrize("name", sorted(_KERNELS))
def test_a_kernel_defines_every_register_it_names(emitted, name):
    """A register operand names its register through ``.set`` symbols; the assembler refuses one
    that is not defined where it is used. A kernel the flat path does not serve is either
    refused by Solution, for the reason stated, or defines what it names."""
    kernel = emitted(name)[1]
    if kernel is None:
        assert _REFUSABLE[name] in emitted.refusals[name]
    else:
        assert kernel.undefined == []
