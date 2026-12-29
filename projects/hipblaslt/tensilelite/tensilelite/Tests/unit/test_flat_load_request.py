# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""The oracles of flat_load_request on the reads of a model kernel, without a generated one.

The model reads what GEMM needs and no more: tiles of 4 x 4, slabs of 4, fp64, nothing
transposed, one wave of 16 lanes for each work-group. Each test doctors those reads the way a
wrong kernel would and requires the oracle to refuse them.
"""

from collections import Counter
from dataclasses import replace
from types import SimpleNamespace

import pytest

import flat_load_request as request
from flat_load_request import Gemm, Matrix
from flat_load_trace import Argument, Read, Trace

pytestmark = pytest.mark.unit

_SOLUTION = {"MacroTile0": 4, "MacroTile1": 4, "DepthU": 4, "GlobalSplitU": 1}
_KERNEL = SimpleNamespace(waves=1, arguments=[Argument("A", 0, 8, "global_buffer", "f64"),
                                              Argument("B", 8, 8, "global_buffer", "f64")])
_A, _B = 0x100000000000, 0x500000000000


def _gemm(m, n, k, lda=None, ldb=None, **more):
    """A request; a slab of room behind the rows of A and of B unless a leading dimension is
    given, and behind their columns."""
    lda, ldb = lda or m + 4, ldb or k + 4
    return Gemm(m, n, k, Matrix(_A, lda, lda * (k + 4)), Matrix(_B, ldb, ldb * (n + 4)),
                Matrix(0, m, m * n), Matrix(0, m, m * n), **more)


def _loads(gemm, group):
    """The loads of a work-group of the model, each (operand, [((batch, column, row), on) per lane]):
    a slab of A and a slab of B for each slab of K of its part of the split. A lane behind K is off."""
    tiles_m, tiles_n, parts = gemm.m // 4, gemm.n // 4, max(1, gemm.split)
    batch, rest = divmod(group, tiles_m * tiles_n * parts)
    part, tile = divmod(rest, tiles_m * tiles_n)
    j, i = divmod(tile, tiles_m)
    loads = []
    for slab in range(part, -(-gemm.k // 4), parts):
        lanes = [(4 * slab + c, r) for c in range(4) for r in range(4)]
        loads.append(("A", [((batch, k, 4 * i + r), k < gemm.k) for k, r in lanes]))
        loads.append(("B", [((batch, 4 * j + r, k), k < gemm.k) for k, r in lanes]))
    return loads


def _launch(gemm, doctor=lambda group, loads: loads, where=None):
    """{(work-group, wave): trace} of the model for ``gemm``. ``doctor`` changes the loads of a
    work-group; ``where`` gives the address of an element in place of the layout of ``gemm``."""
    where = where or (lambda tensor, element: request.address(gemm, tensor, element, 8))
    traces = {}
    for group in range(request.work_groups(_SOLUTION, gemm)):
        reads = [Read(index, 10 + "AB".index(tensor), "global_load_dwordx2 (model)", tensor,
                      tuple(where(tensor, element) for element, _ in lanes), 8, tuple(on for _, on in lanes))
                 for index, (tensor, lanes) in enumerate(doctor(group, _loads(gemm, group)))]
        traces[group, 0] = Trace(reads=reads, lines=[read.line for read in reads])
    return traces


def _counts(gemm, traces):
    """How often the launch reads each element, with no other check."""
    total = {"A": Counter(), "B": Counter()}
    for wave in traces.values():
        for tensor, elements in request.wave_elements(_KERNEL, gemm, wave).items():
            total[tensor].update(elements)
    return total


def _problem(gemm, traces):
    return request.launch_problem(_KERNEL, _SOLUTION, gemm, traces)


@pytest.mark.parametrize("m, n, k, more", [
    (4, 4, 8, {}),
    (8, 4, 9, {}),                            # two tiles of M, a tail of one
    (8, 12, 5, {"batches": 2}),
    (4, 8, 18, {"split": 2}),                 # four slabs and a tail over two parts
    (8, 4, 13, {"split": 3, "batches": 2}),
    (4, 4, 4, {"split": 2}),                  # fewer slabs than parts: a work-group reads nothing
])
def test_the_reads_of_the_model_have_no_problem(m, n, k, more):
    """The model's launch reads every element as often as GEMM needs it, and reads the same
    elements in a layout with a leading dimension past 4 GiB of offsets and a tight one."""
    reference = _gemm(m, n, k, **more)
    traces = _launch(reference)
    assert _problem(reference, traces) is None
    tested = _gemm(m, n, k, lda=(1 << 24) + 1, ldb=k, **more)
    for key, tested_trace in _launch(tested).items():
        assert request.first_difference(_KERNEL, reference, traces[key], tested, tested_trace) is None
        assert request.outside_matrix(_KERNEL, tested, tested_trace) is None


# ---- a wrong address ---------------------------------------------------------------------------

def test_padding_read_in_place_of_an_element_is_refused():
    """K = 8, lda = 2^24 under test. A wrong kernel reads the first slab of A where the tested
    layout has it and the second a slab of the reference layout behind it, whatever the tested
    leading dimension is: rows 32 to 35 of columns 0 to 3, which are padding inside the matrix,
    so the bounds hold. Those addresses, taken for elements of the tested layout and looked up
    in the reference layout, are the reference's own; the reference's elements, looked up in
    the tested layout, are not at those addresses."""
    reference, tested = _gemm(4, 4, 8), _gemm(4, 4, 8, lda=1 << 24)
    honest = _launch(reference)[0, 0]

    def packed_step(tensor, element):
        batch, column, row = element
        if tensor == "B":
            return request.address(tested, tensor, element, 8)
        return request.address(tested, "A", (batch, column % 4, row), 8) + column // 4 * 8 * 4 * reference.a.ld

    doctored = _launch(tested, where=packed_step)[0, 0]
    assert request.outside_matrix(_KERNEL, tested, doctored) is None
    assert request.first_difference(_KERNEL, reference, honest, tested, _launch(tested)[0, 0]) is None
    problem = request.first_difference(_KERNEL, reference, honest, tested, doctored)
    assert problem is not None and "(batch, column, row) = (0, 4, 0)" in problem


def test_a_reference_without_room_is_refused():
    """A reference whose rows are packed cannot tell a row behind a column from the next column."""
    with pytest.raises(ValueError, match="needs room"):
        request.differential(_KERNEL, _SOLUTION, _gemm(4, 4, 8, lda=4), _gemm(4, 4, 8))


# ---- a wrong lane mask -------------------------------------------------------------------------

def test_a_lane_that_is_on_where_the_reference_is_off_is_refused():
    """The reference lane is off and holds the address of an element; the tested lane reads that
    element. The addresses agree: the masks do not."""
    reference, tested = _gemm(4, 4, 8), _gemm(4, 4, 8, lda=1 << 24)
    honest = _launch(reference)[0, 0]
    masked = replace(honest.reads[0], active=(False,) + honest.reads[0].active[1:])
    expected = Trace(reads=[masked] + honest.reads[1:], lines=honest.lines)
    problem = request.first_difference(_KERNEL, reference, expected, tested, _launch(tested)[0, 0])
    assert problem is not None and "operand A, lane 0" in problem


def test_a_lane_that_is_off_where_the_reference_reads_an_element_is_refused():
    reference, tested = _gemm(4, 4, 8), _gemm(4, 4, 8, lda=1 << 24)
    read = _launch(tested)[0, 0]
    masked = replace(read.reads[1], active=read.reads[1].active[:-1] + (False,))
    doctored = Trace(reads=read.reads[:1] + [masked] + read.reads[2:], lines=read.lines)
    problem = request.first_difference(_KERNEL, reference, _launch(reference)[0, 0], tested, doctored)
    assert problem is not None and "operand B, lane 15" in problem


def test_a_launch_that_masks_every_lane_is_refused():
    """Two waves that mask every lane agree with each other. The launch reads no element."""
    reference = _gemm(4, 4, 8)

    def off(group, loads):
        return [(tensor, [(element, False) for element, _ in lanes]) for tensor, lanes in loads]

    traces = _launch(reference, off)
    assert request.first_difference(_KERNEL, reference, traces[0, 0], reference, traces[0, 0]) is None
    assert "A (batch, column, row) = (0, 0, 0) is read 0 times, not 1" in _problem(reference, traces)


def test_a_launch_without_the_tail_is_refused():
    """K = 5: a slab and a tail of one. A kernel that leaves the tail out does so in every layout."""
    reference = _gemm(4, 4, 5)
    assert _problem(reference, _launch(reference)) is None
    traces = _launch(reference, lambda group, loads: loads[:2])
    assert "A (batch, column, row) = (0, 4, 0) is read 0 times, not 1" in _problem(reference, traces)


def test_an_empty_launch_is_refused():
    """Two traces without a read agree with each other."""
    reference = _gemm(4, 4, 8)
    assert request.first_difference(_KERNEL, reference, Trace(), reference, Trace()) is None
    assert "is read 0 times, not 1" in _problem(reference, {(0, 0): Trace()})


def test_an_element_read_once_too_often_is_refused():
    reference = _gemm(4, 4, 8)
    traces = _launch(reference, lambda group, loads: loads + loads[:1])
    assert "A (batch, column, row) = (0, 0, 0) is read 2 times, not 1" in _problem(reference, traces)


# ---- the wrong batch or part of the split ------------------------------------------------------

def test_operands_of_two_batches_in_one_work_group_are_refused():
    """Two batches; each work-group reads A of its batch and B of the other. Every element is
    still read as often as GEMM needs it."""
    reference = _gemm(4, 4, 8, batches=2)

    def swapped(group, loads):
        return [(tensor, [((1 - batch if tensor == "B" else batch, column, row), on)
                          for (batch, column, row), on in lanes]) for tensor, lanes in loads]

    honest, traces = _launch(reference), _launch(reference, swapped)
    assert _problem(reference, honest) is None and _counts(reference, traces) == _counts(reference, honest)
    assert "work-group 0 reads A of batch [0] and B of batch [1]" in _problem(reference, traces)


def test_slabs_of_another_part_of_the_split_are_refused():
    """A split of 2 over four slabs; each part reads its own slabs of A and the other part's of
    B. Every element is still read once."""
    reference = _gemm(4, 4, 16, split=2)

    def swapped(group, loads):
        return [(tensor, [((batch, column, row ^ 4 if tensor == "B" else row), on)
                          for (batch, column, row), on in lanes]) for tensor, lanes in loads]

    honest, traces = _launch(reference), _launch(reference, swapped)
    assert _problem(reference, honest) is None and _counts(reference, traces) == _counts(reference, honest)
    assert "work-group 0 reads the K indices 0 to 11 (8) of A and 4 to 15 (8) of B" in _problem(reference, traces)


def test_a_load_outside_the_matrix_is_not_left_out_of_the_count():
    """The last element of A is read at the first byte behind the matrix. The count does not
    pass over the load: it fails."""
    reference = _gemm(4, 4, 8)
    behind = request.address(reference, "A", (0, 0, 0), 8) + 8 * request.matrix_elements(reference, "A")

    def where(tensor, element):
        return behind if (tensor, element) == ("A", (0, 7, 3)) else request.address(reference, tensor, element, 8)

    traces = _launch(reference, where=where)
    with pytest.raises(AssertionError, match="its matrix is"):
        request.wave_elements(_KERNEL, reference, traces[0, 0])
    assert "its matrix is" in _problem(reference, traces)
