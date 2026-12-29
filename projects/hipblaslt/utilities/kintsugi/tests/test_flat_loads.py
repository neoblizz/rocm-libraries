# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Flat-load kernels of a zero-shot search: the gene that turns buffer loads off where a target
takes it, the size predicate that keeps such a kernel to the requests no buffer-load kernel
addresses, and the patterns a library keeps."""

import math
import random
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from kintsugi.advisor import models

from .advisor_cases import needs_generator
from .test_zeroshot import needs_scorer

LIMIT = 1 << 32  # BufferLoadOffsetLimitCheck: an operand's byte offset stays below 2^32
AHEAD = "BufferLoad=0 does not support PrefetchGlobalRead>=2"
BIAS = "BufferLoad=0 does not support UseBias due to no suppress no load."


def _floor(**fields):
    floor = {"DepthU": 16, "MacroTile0": 16, "MacroTile1": 16}
    floor.update(GlobalReadVectorWidthA=1, GlobalReadVectorWidthB=1)
    floor.update(AssertFree0ElementMultiple=1, AssertFree1ElementMultiple=1)
    return dict(floor, **fields)


def _layout(layout):
    return {"TransposeA": layout[0] == "T", "TransposeB": layout[1] == "T"}


# --- the size predicate ----------------------------------------------------------------------------


def test_a_flat_load_kernel_starts_where_the_smallest_buffer_load_kernel_ends():
    from kintsugi.advisor.zeroshot.synth import far_sizes, leading_sizes

    # the size that leads each operand's stored shape, and so its offset
    assert leading_sizes(_layout("NN")) == {"a": "m", "b": "k"}
    assert leading_sizes(_layout("NT")) == {"a": "m", "b": "n"}
    assert leading_sizes(_layout("TN")) == {"a": "k", "b": "k"}
    assert leading_sizes(_layout("TT")) == {"a": "k", "b": "n"}
    single, double = models.Types("S", "S", "S", "S"), models.Types("D", "D", "D", "D")
    half = models.Types("H", "H", "H", "S")
    # (kernel, layout, types): per size, the step its operand reads per column, its pointer
    # shift, its element bytes, and the other size of the operand
    cases = [
        (_floor(), "NN", single, {"m": (16, 0, 4, "k"), "k": (16, 0, 4, "n")}),
        (_floor(), "NN", double, {"m": (16, 0, 8, "k"), "k": (16, 0, 8, "n")}),
        (_floor(), "NN", half, {"m": (16, 0, 2, "k"), "k": (16, 0, 2, "n")}),
        # a plain A reads DepthU columns, a plain B MacroTile1
        (
            _floor(DepthU=32, MacroTile1=64),
            "NN",
            single,
            {"m": (32, 0, 4, "k"), "k": (64, 0, 4, "n")},
        ),
        # a transposed B reads DepthU, a transposed A MacroTile0
        (
            _floor(DepthU=8, MacroTile0=48),
            "NT",
            double,
            {"m": (8, 0, 8, "k"), "n": (8, 0, 8, "k")},
        ),
        (
            _floor(DepthU=8, MacroTile0=48),
            "TT",
            double,
            {"k": (48, 0, 8, "m"), "n": (8, 0, 8, "k")},
        ),
        # one size leads both operands: the kernel must address both, so the lower limit
        (_floor(MacroTile0=32), "TN", single, {"k": (32, 0, 4, "m")}),
        (_floor(MacroTile1=128), "TN", single, {"k": (128, 0, 4, "n")}),
        # a read wider than the size multiple can shift the pointer by its width
        (
            _floor(GlobalReadVectorWidthA=16),
            "NN",
            single,
            {"m": (16, 16, 4, "k"), "k": (16, 0, 4, "n")},
        ),
        (
            _floor(GlobalReadVectorWidthA=16, AssertFree0ElementMultiple=16),
            "NN",
            single,
            {"m": (16, 0, 4, "k"), "k": (16, 0, 4, "n")},
        ),
        (
            _floor(GlobalReadVectorWidthB=16),
            "NT",
            single,
            {"m": (16, 0, 4, "k"), "n": (16, 16, 4, "k")},
        ),
    ]
    every = ("m", "n", "k")
    for kernel, layout, types, expected in cases:
        found = far_sizes(kernel, _layout(layout), types, every)
        assert set(found) == {"above", "beside"}
        assert set(found["above"]) == set(found["beside"]) == set(expected), (kernel, layout)
        for size, (step, shift, element, other) in expected.items():
            limit = found["above"][size]
            # the runtime's predicate at the limit and one above it, with the other size large
            assert (
                (limit * step + shift) * element < LIMIT <= ((limit + 1) * step + shift) * element
            )
            # one above the limit the operand is past the offset from a whole step on
            assert found["beside"][size] == {other: step}, (kernel, layout, size)
    limits = lambda types: far_sizes(_floor(), _layout("NN"), types, every)["above"]  # noqa: E731
    assert limits(single) == {"m": (1 << 26) - 1, "k": (1 << 26) - 1}
    assert limits(double) == {"m": (1 << 25) - 1, "k": (1 << 25) - 1}
    # the far sizes of the gene are the summation size alone: an operand a free size leads
    # is no flat-load kernel's (TensileLite steps it in 32 bits), and NT has no other
    assert far_sizes(_floor(), _layout("NN"), single) == {
        "above": {"k": (1 << 26) - 1},
        "beside": {"k": {"n": 16}},
    }
    nothing = {"above": {}, "beside": {}}
    assert far_sizes(_floor(), _layout("NT"), single) == nothing
    assert set(far_sizes(_floor(), _layout("TT"), single)["above"]) == {"k"}
    # the free sizes are asked for the step of a flat-load kernel's other operand
    free = far_sizes(_floor(), _layout("NN"), single, ("m", "n"))
    assert free == {"above": {"m": (1 << 26) - 1}, "beside": {"m": {"k": 16}}}
    # two operands at one limit: the other size of each
    both = far_sizes(_floor(), _layout("TN"), single)
    assert both == {"above": {"k": (1 << 26) - 1}, "beside": {"k": {"m": 16, "n": 16}}}
    # an operand no size of the index range takes past the offset has no limit
    byte = models.Types("I8", "I8", "I", "I")
    assert far_sizes(_floor(DepthU=1, MacroTile1=1), _layout("NN"), byte, every) == nothing
    # without a kernel's extents there is nothing to be past
    assert far_sizes({}, _layout("NN"), single, every) == nothing


def test_the_leading_sizes_a_read_bounds_are_those_of_the_layout():
    from kintsugi.advisor.zeroshot.synth import leading_free

    single = models.Types("S", "S", "S", "S")
    assert leading_free(_layout("NN"), single) == ["m"]
    assert leading_free(_layout("NT"), single) == ["m", "n"]
    assert leading_free(_layout("TN"), single) == []
    assert leading_free(_layout("TT"), single) == ["n"]


def test_the_limit_is_the_offset_predicate_of_the_buffer_load_kernel():
    from kintsugi.advisor.zeroshot.synth import far_sizes

    single, layout = models.Types("S", "S", "S", "S"), _layout("NN")
    floor = _floor(DepthU=32, MacroTile1=16)
    kernel = dict(floor, BufferLoad=True, BufferStore=True)
    limits = far_sizes(floor, layout, single, ("m", "n", "k"))["above"]

    def refusal(**sizes):
        problem = dict({"m": 8, "n": 8, "k": 64, "batch": 1}, **sizes)
        return models.not_applicable(kernel, problem, single, layout)

    # at the limit the kernel addresses A whatever K is; one above it, it does not
    assert refusal(m=limits["m"]) is None and refusal(m=limits["m"], k=1 << 20) is None
    assert refusal(m=limits["m"] + 1) == "BufferLoadOffsetLimitCheck A"
    assert refusal(k=limits["k"], n=4096) is None
    assert refusal(k=limits["k"] + 1, n=4096) == "BufferLoadOffsetLimitCheck B"
    # a flat-load kernel has no load predicate; the ones of its request confine it: K above
    # the limit, and M where a buffer-load kernel of its depth still addresses A
    flat = dict(
        kernel,
        BufferLoad=False,
        AssertSizeGreaterThan={3: limits["k"]},
        AssertSizeLessThan={0: limits["m"] + 1},
    )
    far = {"m": 8, "n": 4096, "k": limits["k"] + 1, "batch": 1}
    assert models.not_applicable(flat, far, single, layout) is None
    assert models.not_applicable(flat, dict(far, k=limits["k"]), single, layout) == (
        f"AssertSizeGreaterThan 3>{limits['k']}"
    )
    assert models.not_applicable(flat, dict(far, m=limits["m"]), single, layout) is None
    assert models.not_applicable(flat, dict(far, m=limits["m"] + 1), single, layout) == (
        f"AssertSizeLessThan 0<{limits['m'] + 1}"
    )
    # so the step of A, lda * DepthU * bytes, stays in 32 bits at every size it admits
    assert limits["m"] * 32 * 4 < LIMIT <= (limits["m"] + 1) * 32 * 4
    # the store offset bounds it like any kernel
    wide = dict(flat, MacroTile1=64)
    assert models.not_applicable(wide, dict(far, m=1 << 24), single, layout) == (
        "BufferStoreOffsetLimitCheck"
    )


def test_flat_requests_carry_the_predicates_of_their_size():
    from kintsugi.advisor.zeroshot.synth import NO_FLAT_LOOP, Synthesis

    fake = SimpleNamespace(far_gates=lambda: {"k": 2000}, refused=0, refusals={})
    fake.far_steps = lambda depth: {0: 64000 // depth}
    usual = [{"far": 0}, {"du": 16}]
    params = [{"DepthU": 32}, {"DepthU": 16}]
    # a batch without flat loads is passed on as it is: the same lists, nothing written
    kept, requests = Synthesis.confined(fake, usual, params)
    assert kept is usual and requests is params and fake.refused == 0
    assert usual == [{"far": 0}, {"du": 16}] and params == [{"DepthU": 32}, {"DepthU": 16}]
    narrow = {"DepthU": 16, "AssertAnySizeLessThan": {0: 4}}
    gate = {"DepthU": 32, "AssertSizeGreaterThan": {0: 255, 1: 255}}
    genomes = [
        {"far": 0},
        {"far": "k"},
        {"far": "k", "gate": 1},  # a vector kernel's own gate is kept beside it
        {"far": "k", "grvw": 1},  # and so is a narrow read's predicate
        {"far": "m"},  # a size without a limit: nothing to be past
        {"far": "k", "sk": 3},  # a Stream-K mode: TensileLite's flat loads are not for one
        {"far": "k", "sk": 1},  # (the mode's older value)
        {"far": 0, "sk": 3},  # a buffer-load kernel takes the mode as before
    ]
    params = [{"DepthU": 8}, {"DepthU": 64}, dict(gate), dict(narrow), {"DepthU": 8}]
    params += [{"DepthU": 8, "StreamK": 3} for _ in range(3)]
    kept, requests = Synthesis.confined(fake, genomes, params)
    assert kept == [*genomes[:4], genomes[7]]
    # no split from the caller: it would multiply the step the bound on M is taken for
    own = {"InternalSupportParams": {"SupportUserGSU": False}}
    assert requests == [
        {"DepthU": 8},
        # K above the limit; M below the bound of the request's own depth
        dict(
            {"DepthU": 64, "AssertSizeGreaterThan": {3: 2000}, "AssertSizeLessThan": {0: 1000}},
            **own,
        ),
        {
            "DepthU": 32,
            "AssertSizeGreaterThan": {0: 255, 1: 255, 3: 2000},
            "AssertSizeLessThan": {0: 2000},
            **own,
        },
        {
            "DepthU": 16,
            "AssertAnySizeLessThan": {0: 4},
            "AssertSizeGreaterThan": {3: 2000},
            "AssertSizeLessThan": {0: 4000},
            **own,
        },
        {"DepthU": 8, "StreamK": 3},
    ]
    assert fake.refused == 3 and fake.refusals == {
        "flat loads: no buffer-load offset to be past on m": 1,
        NO_FLAT_LOOP: 2,
    }
    # a layout whose other operand is led by K too has no step to bound
    fake.far_steps = lambda depth: {}
    _, requests = Synthesis.confined(fake, [{"far": "k"}], [{"DepthU": 64}])
    assert requests == [dict({"DepthU": 64, "AssertSizeGreaterThan": {3: 2000}}, **own)]


@needs_generator  # the gene catalog
def test_the_step_of_the_other_operand_is_bounded_as_for_a_buffer_load_kernel():
    from kintsugi.advisor.zeroshot import genes
    from kintsugi.advisor.zeroshot.synth import Synthesis

    widest = lambda name, arch: [1, 2, 4, 8, -1]  # noqa: E731
    for layout, types, bounded in (
        ("NN", models.Types("D", "D", "D", "D"), {0: 8}),  # A is led by M
        ("TT", models.Types("S", "S", "S", "S"), {1: 4}),  # B is led by N
        ("TN", models.Types("D", "D", "D", "D"), {}),  # K leads both: each steps by its depth
        ("NT", models.Types("D", "D", "D", "D"), {0: 8, 1: 8}),
    ):
        fake = SimpleNamespace(arch=None, logic_type=_layout(layout), types=types)
        for depth in (4, 16, 256):
            with pytest.MonkeyPatch.context() as patch:
                patch.setattr(genes, "registry", widest)
                steps = Synthesis.far_steps(fake, depth)
            assert set(steps) == set(bounded), (layout, depth)
            for index, element in bounded.items():
                bound = steps[index]
                # TensileLite's step of that operand, leading size * DepthU * bytes, stays
                # below 2^32 at every size under the bound, with the widest read's shift
                assert ((bound - 1) * depth + 8) * element < LIMIT <= (bound * depth + 8) * element
                assert (bound - 1) * depth * element < LIMIT


def test_a_flat_load_kernel_exists_only_as_asked(monkeypatch):
    from kintsugi.advisor.zeroshot import launch
    from kintsugi.advisor.zeroshot.synth import NO_FLAT_LOOP, NO_FLAT_SPLIT, Synthesis

    stray = Synthesis.stray_loads
    assert stray({"du": 16}, {"BufferLoad": True}) is None
    assert stray({"far": 0}, {"BufferLoad": True}) is None and stray({"far": 0}, {}) is None
    assert stray({"far": "k"}, {"BufferLoad": False}) is None
    # the generator turning the buffer loads back on leaves a kernel no size reaches
    assert stray({"far": "k"}, {"BufferLoad": True}) == (
        "flat loads: the generator derives the kernel with buffer loads"
    )
    # and flat loads nobody asked for would carry no size predicate
    assert stray({"du": 16}, {"BufferLoad": False}) == (
        "flat loads: the generator derives them for a kernel that did not ask"
    )
    # a kernel the generator derives deeper than asked steps further than its request bound
    double = models.Types("D", "D", "D", "D")
    fake = SimpleNamespace(logic_type=_layout("NN"), types=double, domain={"compute_units": 304})
    bound = LIMIT // 8 // 16  # the least M a buffer-load kernel of depth 16 does not address
    state = dict(_floor(), BufferLoad=False, AssertSizeLessThan={0: bound})
    state["InternalSupportParams"] = {"SupportUserGSU": False}
    # TensileLite's own test of a persistent kernel, on a stand-in for a derived state
    monkeypatch.setattr(launch, "carries", lambda found: not found.get("persistent"))
    assert Synthesis.loose_steps(fake, {"far": "k"}, state) is None
    # a persistent loop, or a split the caller may set: neither is a flat-load kernel's
    looping = dict(state, persistent=True)
    assert Synthesis.loose_steps(fake, {"far": "k"}, looping) == NO_FLAT_LOOP
    assert Synthesis.loose_steps(fake, {"far": 0}, looping) is None
    for support in ({"SupportUserGSU": True}, {}, None):
        split = dict(state, InternalSupportParams=support)
        assert Synthesis.loose_steps(fake, {"far": "k"}, split) == NO_FLAT_SPLIT
    assert Synthesis.loose_steps(fake, {"far": "k"}, dict(state, DepthU=32)) == (
        "flat loads: the generator derives a loop whose step the predicate does not bound"
    )
    assert Synthesis.loose_steps(fake, {"far": "k"}, dict(state, AssertSizeLessThan={})) == (
        "flat loads: the generator derives a loop whose step the predicate does not bound"
    )
    assert Synthesis.loose_steps(fake, {"far": 0}, dict(state, DepthU=32)) is None
    # the runtime's split multiplies the step: at most the compute units over the work groups,
    # so with a split the leading size is within that many tiles of MacroTile0
    wide = dict(state, MacroTile0=512, DepthU=256, AssertSizeLessThan={0: LIMIT // 8 // 256})
    assert 512 * 304 * 256 * 8 < LIMIT and Synthesis.loose_steps(fake, {"far": "k"}, wide) is None
    fake.domain = {"compute_units": 8192}
    assert 512 * 8192 * 256 * 8 >= LIMIT
    assert Synthesis.loose_steps(fake, {"far": "k"}, wide) == (
        "flat loads: the runtime's split could wrap the step of an operand"
    )
    # K leads both operands of TN: no step to bound, and no predicate to carry
    fake.logic_type = _layout("TN")
    assert Synthesis.loose_steps(fake, {"far": "k"}, dict(state, AssertSizeLessThan={})) is None


def _floor_search(steps, least_depth, derives, layout="NN", **fields):
    """A stand-in for a synthesis whose floor (``floor.derive``) holds the tile ``steps`` of
    one family; ``derives(genome)`` is the least depth its generator derives a genome at."""
    from kintsugi.advisor.zeroshot.synth import Synthesis

    tile = lambda g: (16 * g["wt0"] * g["wg0"], 16 * g["wt1"] * g["wg1"])  # noqa: E731
    family = {
        "instruction": [16, 16, 4, 1],
        "tiles": {
            "steps": [
                dict(zip(("MacroTile0", "MacroTile1"), tile(genome)), genome=genome)
                for genome in steps
            ]
        },
        "DepthU": {"derived": least_depth},
    }
    asked = {"asked_of": "Cijk_Ailk_Bljk_D_B_Bias", "refused": {BIAS: 6, AHEAD: 3}}
    floor = {"kernels": [], "evidence": {"families": [family], "BufferLoad": asked}}
    asked_for = []

    def derive(request):
        asked_for.append(request["du"])
        if request["du"] < derives(request):
            return SimpleNamespace(state=None)
        state = dict(zip(("MacroTile0", "MacroTile1"), tile(request)), DepthU=request["du"])
        state.update(GlobalReadVectorWidthA=2, GlobalReadVectorWidthB=4)
        return SimpleNamespace(state=state)

    fake = SimpleNamespace(mode="mi", instruction=[16, 16, 4, 1], arch=None, post_selection=())
    fake.logic_type, fake.types = _layout(layout), models.Types("D", "D", "D", "D")
    fake._far, fake._no_far, fake.asked_for = False, None, asked_for
    fake.oracle = SimpleNamespace(derive=derive)
    fake.params = lambda genomes, instruction: [dict(genome) for genome in genomes]
    fake.kernel_floor = lambda: floor
    fake.derives_without = lambda name: True
    fake.piecemeal = lambda: False
    fake.loads = lambda certificate: True
    fake.far_kernel = lambda: Synthesis.far_kernel(fake)
    fake.far_record = lambda: Synthesis.far_record(fake)
    for name, value in fields.items():
        setattr(fake, name, value)
    return fake


@needs_generator  # the registry of depths
def test_the_far_limits_are_those_of_one_kernel_the_generator_derives():
    from kintsugi.advisor.zeroshot.synth import LOAD_EXTENTS, LOAD_MULTIPLES, Synthesis, far_sizes

    wide = dict(wt0=1, wt1=2, wg0=1, wg1=1, du=32)  # 16 x 32, derived from a depth of 4
    narrow = dict(wt0=2, wt1=1, wg0=1, wg1=1, du=32)  # 32 x 16, from a depth of 8 only
    search = _floor_search([wide, narrow], 4, lambda g: 4 if g["wt1"] == 2 else 8)
    record = Synthesis.far_record(search)
    kernel = record["kernel"]
    # the least of each field (a depth of 4 on a 16 x 16 tile) is no kernel: the limits are
    # those of the tile with the least MacroTile1, at the shallowest depth it is derived with
    assert kernel["genome"] == dict(narrow, du=8)
    assert set(kernel) == {"genome", *LOAD_EXTENTS, *LOAD_MULTIPLES}
    assert (kernel["DepthU"], kernel["MacroTile0"], kernel["MacroTile1"]) == (8, 32, 16)
    assert kernel["GlobalReadVectorWidthA"] == 2 and kernel["AssertFree0ElementMultiple"] == 1
    assert search.asked_for == [4, 5, 6, 7, 8]  # that tile alone, from the family's least depth
    # K leads B, which a kernel reads MacroTile1 columns of: the one far size of NN
    assert record["above"] == {"k": LIMIT // 8 // 16 - 1}
    assert record["beside"] == {"k": {"n": 16}} and record["leading"] == ["m"]
    assert {key: record[key] for key in ("above", "beside")} == far_sizes(
        kernel, _layout("NN"), search.types
    )
    assert Synthesis.far_gates(search) == record["above"] and search._no_far is None
    assert Synthesis.far_record(search) is record and search.asked_for == [4, 5, 6, 7, 8]
    # of two tiles with the least MacroTile1, the one that addresses the most: K leads both
    # operands of TN, and a transposed A is read MacroTile0 rows at a time
    deep = dict(wt0=4, wt1=1, wg0=1, wg1=1, du=32)  # 64 x 16, from a depth of 4
    derives = lambda g: 4 if g["wt0"] == 4 else 8  # noqa: E731
    search = _floor_search([deep, narrow], 4, derives, layout="TN")
    record = Synthesis.far_record(search)
    assert record["kernel"]["genome"] == dict(narrow, du=8)
    assert record["above"] == {"k": LIMIT // 8 // 32 - 1} and record["leading"] == []
    # where they address the same, the first
    search = _floor_search([deep, narrow], 4, derives)
    assert Synthesis.far_record(search)["kernel"]["genome"] == dict(deep, du=4)
    # a layout no operand of which K leads has no far size, and nothing is asked for it
    search = _floor_search([wide, narrow], 4, lambda g: 4, layout="NT")
    assert Synthesis.far_record(search) is None and search.asked_for == []
    assert search._no_far == "no operand of this layout is led by the summation size"
    # a depth whose kernel the library loader invalidates is no kernel of a library: the next
    refused = lambda certificate: certificate.state["DepthU"] != 8  # noqa: E731
    search = _floor_search([narrow], 4, lambda g: 8, loads=refused)
    assert Synthesis.far_record(search)["kernel"]["genome"] == dict(narrow, du=9)
    assert search.asked_for == [4, 5, 6, 7, 8, 9]
    # the tiles of a family the search has no kernel of are not asked
    search = _floor_search([wide, narrow], 4, lambda g: 4)
    search.kernel_floor()["evidence"]["families"][0]["unsearched"] = "no latency in the profile"
    assert Synthesis.far_record(search) is None and search.asked_for == []
    assert search._no_far == "no buffer-load kernel to take the offsets from"
    # nor is a tile the generator derives only beside a read width set by hand: no genome of
    # the search asks for that kernel as it is, so the next tile gives the limits
    search = _floor_search([wide, narrow], 4, lambda g: 4)
    steps = search.kernel_floor()["evidence"]["families"][0]["tiles"]["steps"]
    steps[1]["with"] = {"GlobalReadVectorWidthA": 1}  # the 32 x 16 tile
    kernel = Synthesis.far_record(search)["kernel"]
    assert kernel["genome"] == dict(wide, du=4) and kernel["MacroTile1"] == 32
    # no flat loads, and why: the generator's answer for the published type, a planned type
    # it refuses as a whole, no floor, no derived tile
    refusing = _floor_search([wide], 4, lambda g: 4, derives_without=lambda name: False)
    assert Synthesis.far_record(refusing) is None and Synthesis.far_gates(refusing) == {}
    assert refusing._no_far == "published as Cijk_Ailk_Bljk_D_B_Bias: " + BIAS
    assert refusing.asked_for == []
    piecemeal = _floor_search([wide], 4, lambda g: 4, piecemeal=lambda: True)
    assert Synthesis.far_record(piecemeal) is None and "one by one" in piecemeal._no_far
    nothing = _floor_search([wide], 4, lambda g: 4, kernel_floor=lambda: None)
    nothing.derives_without = lambda name: False
    assert Synthesis.far_record(nothing) is None and "has no floor" in nothing._no_far
    underived = _floor_search([wide], 4, lambda g: 64)
    assert Synthesis.far_record(underived) is None
    assert underived._no_far == "no buffer-load kernel to take the offsets from"


# --- the far strata of the training sizes -----------------------------------------------------------

# The far record of an fp64 NN library: K leads B, and a global read bounds M.
FAR = {
    "kernel": {"genome": {"wt0": 1, "wt1": 1, "wg0": 1, "wg1": 1, "du": 16}, "MacroTile1": 16},
    "above": {"k": (1 << 25) - 1},
    "beside": {"k": {"n": 16}},
    "leading": ["m"],
}


def _fp64_domain(budget=16 << 30):
    from kintsugi.advisor.zeroshot import shapes

    profile = {"N_CU": 80, "totalGlobalMem": budget}
    return shapes.domain("test", models.Types("D", "D", "D", "D"), profile=profile)


def test_far_strata_are_training_sizes_of_a_domain_with_far_limits(monkeypatch):
    import json

    from kintsugi.advisor.zeroshot import shapes
    from kintsugi.advisor.zeroshot.synth import split_sizes

    monkeypatch.delenv(shapes.MEMORY_SETTING, raising=False)  # the profile's memory is the budget
    plain = _fp64_domain()
    # no record, or one without a limit: the same domain, so the same samples
    for nothing in (None, {}, {"above": {}}, dict(FAR, above={})):
        assert shapes.with_far(plain, nothing) is plain
    domain = shapes.with_far(plain, FAR)
    assert shapes.FAR not in plain and domain[shapes.FAR] == FAR
    assert domain[shapes.FAR] is not FAR and json.loads(json.dumps(domain)) == domain
    assert {k: v for k, v in domain.items() if k != shapes.FAR} == plain
    left, usual = {}, {}
    splits, before = split_sizes(11, domain, left), split_sizes(11, plain, usual)
    # the far strata are training sizes: the other splits and every other stratum are as before
    for name in ("heldout", "validation", "final_test"):
        assert splits[name] == before[name], name
    near = [size for size in splits["train"] if not size["stratum"].startswith("far_")]
    assert near == before["train"] and left == usual
    limit, tiny = (1 << 25) - 1, {1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33}
    assert {s["stratum"] for s in splits["train"]} - {s["stratum"] for s in near} == {"far_k"}
    drawn = [size for size in splits["train"] if size["stratum"] == "far_k"]
    assert len(drawn) == 32 and len({shapes.key(size) for size in drawn}) == 32
    for size in drawn:
        # inside the domain, B's other size at least a whole tile, one batch
        assert shapes.outside_reason(size, domain) is None, size
        assert size["k"] >= limit and size["n"] >= 16 and size["batch"] == 1
    # a fifth sits at the limit, the last size the buffer-load kernel serves; the sizes past
    # it are drawn apart, so the proposals the budget refuses there cost them nothing
    edge = sum(size["k"] == limit for size in drawn)
    assert edge == 32 // shapes.FAR_EDGE == 6
    assert max(size["k"] for size in drawn) > 2 * limit  # up to what the domain holds
    # beside a far K the free leading size goes through the tiny values, 1 included
    leading = {size["m"] for size in drawn}
    assert leading <= tiny and {1, 2, 3} <= leading and len(leading) >= 6
    # the same draws again: the strata are a function of the seed and the domain
    assert split_sizes(11, domain) == splits and split_sizes(12, domain) != splits
    # another sample of the recorded domain (a challenge set) draws no far stratum
    assert shapes.boundary_strata(11, 8, domain) == shapes.boundary_strata(11, 8, plain)
    asked = {size["stratum"] for size in shapes.boundary_strata(11, 8, domain, far=True)}
    assert "far_k" in asked


def test_a_size_that_leads_both_operands_is_far_where_either_is_past_its_offset(monkeypatch):
    from kintsugi.advisor.zeroshot import shapes
    from kintsugi.advisor.zeroshot.synth import split_sizes

    monkeypatch.delenv(shapes.MEMORY_SETTING, raising=False)
    # TN: K leads A and B. 6 GiB hold one operand past its offset, not both at once
    limit = (1 << 25) - 1
    both = {"kernel": {}, "above": {"k": limit}, "beside": {"k": {"m": 16, "n": 16}}, "leading": []}
    plain = _fp64_domain(budget=6 << 30)
    domain = shapes.with_far(plain, both)
    assert shapes.outside_reason({"m": 16, "n": 16, "k": limit + 1, "batch": 1}, domain)
    assert shapes.outside_reason({"m": 1, "n": 16, "k": limit + 1, "batch": 1}, domain) is None
    left = {}
    drawn = [s for s in split_sizes(11, domain, left)["train"] if s["stratum"] == "far_k"]
    assert "far_k" not in left and 24 <= len(drawn) <= 32
    # this budget refuses most proposals past the limit, and fewer of those at it: the
    # sizes past the limit still have their whole count
    assert sum(size["k"] > limit for size in drawn) == 32 - 32 // shapes.FAR_EDGE
    for size in drawn:
        assert shapes.outside_reason(size, domain) is None, size
        assert size["k"] >= limit and (size["m"] >= 16 or size["n"] >= 16), size
    # each operand in turn: some draws put only A past its offset, some only B
    assert any(size["m"] >= 16 > size["n"] for size in drawn)
    assert any(size["n"] >= 16 > size["m"] for size in drawn)


def test_a_far_stratum_the_domain_cannot_hold_is_recorded_with_its_reason(monkeypatch):
    from kintsugi.advisor.zeroshot import shapes
    from kintsugi.advisor.zeroshot.synth import split_sizes

    monkeypatch.delenv(shapes.MEMORY_SETTING, raising=False)
    # 2 GiB of operands: an operand past a 32-bit offset alone is more
    plain = _fp64_domain(budget=2 << 30)
    domain = shapes.with_far(plain, FAR)
    left, usual = {}, {}
    splits, before = split_sizes(11, domain, left), split_sizes(11, plain, usual)
    assert splits == before
    assert {name: left[name] for name in left if name not in usual} == {
        "far_k": "packed operands exceed the memory budget"
    }
    # a limit above the index range: the stratum is named with the box it does not fit
    beyond = shapes.with_far(_fp64_domain(), dict(FAR, above={"k": shapes.INDEX_MAX}))
    left = {}
    split_sizes(11, beyond, left)
    assert left["far_k"].startswith("k outside [1, ")


# --- the gene ---------------------------------------------------------------------------------------


@needs_generator
def test_buffer_loads_are_a_gene_of_both_families_and_buffer_stores_stay_pinned():
    from kintsugi.advisor.zeroshot import genes
    from kintsugi.advisor.zeroshot.synth import mac_params, mi_params, seed_genomes

    roles = genes.classify()
    assert roles["BufferLoad"] == {"role": "gene", "genes": ["far"], "modes": ["mac", "mi"]}
    assert roles["AssertSizeGreaterThan"]["genes"] == ["far", "gate"]
    # the bound of the other operand's step is the gene's too, no longer a pinned predicate
    assert roles["AssertSizeLessThan"] == {"role": "gene", "genes": ["far"], "modes": ["mac", "mi"]}
    assert "BufferLoad" not in genes.MODEL_PINNED
    for name in ("BufferLoad", "AssertSizeLessThan"):
        assert not any(name in names for names in genes._PINNED_FAMILIES.values())
    # the summation size alone: TensileLite steps an operand a free size leads in 32 bits
    assert genes.FAR_SIZES == ("k",)
    store = roles["BufferStore"]
    assert store["role"] == "pinned" and store["value"] == genes.DEFAULT
    assert store["reason"] == genes.MODEL_PINNED["BufferStore"]
    assert "GlobalSplitU requires BufferStore" in store["reason"]
    assert sorted(genes.registry("BufferLoad")) == [False, True]
    assert genes.default_of("BufferLoad") is True
    for mode in genes.MODES:
        build = mac_params if mode == "mac" else lambda genome: mi_params(genome, [16, 16, 16, 1])
        space, seed = genes.Space(mode), seed_genomes(mode)[0]
        item = space.genes["far"]
        assert space.domains["far"] == (0, "k") and item.default == 0
        assert item.feature and item.confined and item.beside == (("pgr", 1),)
        assert item.parameters == ("BufferLoad", "AssertSizeGreaterThan", "AssertSizeLessThan")
        assert space.moves(item, seed) == ["k"]
        assert space.moves(item, dict(seed, far="k")) == [0]
        # a seed asks for nothing about its loads: the generator's default
        usual = build(seed)
        assert "BufferLoad" not in usual and build(dict(seed, far=0)) == usual
        for size in genes.FAR_SIZES:
            assert build(dict(seed, far=size)) == dict(usual, BufferLoad=False)
        # the derived field shows flat loads, not the size they are for
        assert space.read(item, {"BufferLoad": True}, "k") == 0 == space.read(item, {}, "k")
        assert space.read(item, {"BufferLoad": False}, "k") == "k"
        # flat loads no size was asked for read as what the field says, not as the default
        assert space.read(item, {"BufferLoad": False}) is False
        assert space.read(item, {"BufferLoad": False}, 0) is False
        assert space.departures(seed) == space.departures(dict(seed, far="k")) - 1


def _generator(bias, log=None):
    """A stand-in for TensileLite. Flat loads are refused in its order: beside a read-ahead of
    2 or more, then with a bias. Stream-K and the local split are taken, a source swap only
    beside flat loads, and every other feature is dropped."""

    def derive(genomes):
        out = []
        for genome in genomes:
            if log is not None:
                log.append(dict(genome))
            flat, why = bool(genome.get("far")), None
            if flat and genome["pgr"] >= 2:
                why = AHEAD
            elif flat and bias:
                why = BIAS
            elif genome.get("swap") and not flat:
                why = "SourceSwap needs flat loads here"
            if why:
                out.append(SimpleNamespace(legal=False, state={}, reasons=[why], digest=""))
                continue
            state = {
                "BufferLoad": not flat,
                "PrefetchGlobalRead": genome["pgr"],
                "SourceSwap": bool(genome.get("swap")),
                "LocalSplitU": genome.get("lsu", 1),
                "TileProcessingStrategy": "StreamK" if genome.get("sk") else "None",
                "WorkAssignment": {4: "DynamicWorkQueue", 5: "Hybrid"}.get(
                    genome.get("sk"), "StaticGrid"
                ),
            }
            tile = sorted((k, v) for k, v in genome.items() if k[:2] in ("wt", "tt", "wg", "du"))
            digest = repr((sorted(state.items()), tile, genome.get("grvw")))
            out.append(SimpleNamespace(legal=True, state=state, reasons=[], digest=digest))
        return out

    return derive


def _probed(genes, mode, bias, without=False, log=None):
    """A probed space of ``mode``; ``without``: as it was before buffer loads were a gene."""
    space = genes.Space(mode, shapes=[[16, 16, 16, 1]] if mode == "mi" else ())
    if without:
        del space.genes["far"], space.domains["far"]
    seeds = space.seeds()
    references = seeds[:: len(seeds) // 8][:8]
    space.probe(
        references, _generator(bias, log), lambda _c: None, wider=seeds[:: len(seeds) // 24]
    )
    return space


@needs_generator
def test_a_target_takes_flat_loads_beside_a_short_read_ahead_and_seeds_them():
    from kintsugi.advisor.zeroshot import genes

    mi = _probed(genes, "mi", bias=False)
    # matrix-instruction seeds read two ahead: refused alone, taken beside a read-ahead of 1
    for size in genes.FAR_SIZES:
        entry = mi.census["far"][size]
        assert entry == dict(tried=8, carried=8, status="legal", beside={"pgr": 1}, alone=AHEAD)
        assert mi.companions[("far", size)] == (("pgr", 1),)
    assert mi.domains["far"] == (0, "k") and "far" in mi.active()
    parents = mi.seeds()
    seeded = [genome for genome in mi.feature_seeds(parents) if genome.get("far")]
    assert {genome["far"] for genome in seeded} == set(genes.FAR_SIZES)
    assert {genome["pgr"] for genome in seeded} == {1}
    tile = lambda g: (g["wt0"], g["wt1"], g["wg0"], g["wg1"], g["du"])  # noqa: E731
    spread = parents[:: len(parents) // genes.FEATURE_SEEDS][: genes.FEATURE_SEEDS]
    for size in genes.FAR_SIZES:
        found = [genome for genome in seeded if genome["far"] == size]
        assert len(found) == len({repr(sorted(genome.items())) for genome in found}) <= 64
        # the parents every feature is seeded on, spread over the seeds
        assert [dict(parent, far=size, pgr=1) for parent in spread] == found[: len(spread)]
        # and 32 with the narrowest read, spread over the narrow-read seeds: a size past an
        # offset can have a leading size below a wide read
        narrowest = found[len(spread) :]
        assert {genome["grvw"] for genome in narrowest} == {1}
        assert 24 <= len({tile(genome) for genome in narrowest}) == len(narrowest) <= 32
        # no part of the narrow seed grid is left out: its 4 tiles, 8 wave groups and 3 depths
        for part, values in ((("wt0", "wt1"), 4), (("wg0", "wg1"), 8), (("du",), 3)):
            counts = {}
            for genome in narrowest:
                key = tuple(genome[name] for name in part)
                counts[key] = counts.get(key, 0) + 1
            assert len(counts) == values, (part, counts)
            assert max(counts.values()) <= 2 * min(counts.values()) + 2, (part, counts)
    # every seed of another feature is a buffer-load kernel
    others = [genome for genome in mi.feature_seeds(parents) if not genome.get("far")]
    assert others and not any("far" in genome for genome in others)

    mac = _probed(genes, "mac", bias=False)
    # vector seeds read one ahead: taken alone
    for size in genes.FAR_SIZES:
        assert mac.census["far"][size] == dict(tried=8, carried=8, status="legal")
        assert ("far", size) not in mac.companions
    seeded = [genome for genome in mac.feature_seeds(mac.seeds()) if genome.get("far")]
    assert {genome["grvw"] for genome in seeded} == {1, 4}
    # a gene confined to sizes of its own is no companion: the swap this generator takes only
    # beside flat loads stays untaken
    for space in (mi, mac):
        assert space.census["swap"]["True"]["status"] == "refused" and "swap" in space.inactive
        assert not any(k == "far" for found in space.companions.values() for k, _ in found)
    # usage counts the size a kernel was asked for where the generator derived flat loads
    flat = dict(parents[0], far="k", pgr=1)
    asked = [flat, dict(flat, du=2 * flat["du"]), parents[0]]
    certificates = _generator(False)(asked)
    for genome, certificate in zip(asked, certificates):
        certificate.genome_compact = genome
    certificates[1].state["BufferLoad"] = True  # as if the generator had turned them back on
    assert mi.usage(certificates)["far"] == {
        "requested": {"0": 1, "k": 2},
        "derived": {"0": 2, "k": 1},
    }
    certificates[2].state["BufferLoad"] = False  # and off where none was asked
    assert mi.usage(certificates)["far"]["derived"] == {"0": 1, "False": 1, "k": 1}


@needs_generator
@pytest.mark.parametrize("mode", ["mi", "mac"])
def test_a_target_that_refuses_flat_loads_is_searched_as_before(mode):
    from kintsugi.advisor.zeroshot import genes

    asked, before = [], []
    space = _probed(genes, mode, bias=True, log=asked)
    old = _probed(genes, mode, bias=True, without=True, log=before)
    # the census keeps the generator's words: beside the read-ahead it could take, and alone
    for size in genes.FAR_SIZES:
        entry = space.census["far"][size]
        assert entry["status"] == "refused" and entry["reason"] == BIAS
        assert entry["beside"] == {"pgr": 1} and entry["alone"] == (AHEAD if mode == "mi" else BIAS)
    assert space.domains["far"] == (0,)
    assert space.inactive["far"] == "the target takes no other value"
    record = space.record()["genes"]["far"]
    assert record["searched"] is False and record["domain"] == [0] and record["probe"]
    # everything else is what a space without the gene has: the same requests in the same
    # order, the same census, domains, seeds, feature seeds and moves
    assert [genome for genome in asked if not genome.get("far")] == before
    assert len(asked) > len(before)
    without = lambda table: {k: v for k, v in table.items() if k != "far"}  # noqa: E731
    assert without(space.census) == old.census and without(space.domains) == old.domains
    assert without(space.inactive) == old.inactive and space.companions == old.companions
    assert space.seed_values == old.seed_values and space.fragile == old.fragile
    assert space.active() == old.active() and "far" not in space.active()
    seeds = space.seeds()
    assert seeds == old.seeds() and not any("far" in genome for genome in seeds)
    featured = space.feature_seeds(seeds)
    assert featured == old.feature_seeds(seeds) and featured
    assert not any("far" in genome for genome in featured)
    for seed in (3, 11):
        rng, old_rng = random.Random(seed), random.Random(seed)
        children = [space.mutate(rng.choice(seeds), rng) for _ in range(400)]
        assert children == [old.mutate(old_rng.choice(seeds), old_rng) for _ in range(400)]
        assert not any(child.get("far") for child in children)
        assert [space.departures(child) for child in children] == [
            old.departures(child) for child in children
        ]


@needs_generator
def test_a_withdrawn_gene_is_recorded_as_refused_and_no_longer_seeded():
    from kintsugi.advisor.zeroshot import genes

    space = _probed(genes, "mi", bias=False)
    why = "published with UseBias: TensileLite: Cijk_x: " + BIAS
    space.withdraw("far", why)
    assert space.domains["far"] == (0,) and space.inactive["far"] == why
    assert not any(key == "far" for key, _ in space.companions)
    for size in genes.FAR_SIZES:
        entry = space.census["far"][size]
        assert entry["status"] == "refused" and entry["reason"] == why and entry["alone"] == AHEAD
    assert not any(genome.get("far") for genome in space.feature_seeds(space.seeds()))
    assert "far" not in space.active()
    record = space.record()["genes"]["far"]
    assert record["searched"] is False and record["why_not"] == why


@needs_generator
def test_the_family_holds_the_far_kernel_and_its_narrow_form_for_each_size():
    from kintsugi.advisor.zeroshot import genes
    from kintsugi.advisor.zeroshot.synth import Synthesis

    def search(bias, reached=False, **kernel):
        space, asked = _probed(genes, "mi", bias), []
        parents = space.seeds()[::7]
        fake = SimpleNamespace(space=space, asked=asked)
        fake.kernels = [SimpleNamespace(genome_compact=genome) for genome in parents]
        record = {"kernel": dict({"genome": dict(parents[0])}, **kernel), "above": {"k": 1}}
        fake.far_record = lambda: asked.append(1) or record
        fake.floor_parents = lambda: Synthesis.floor_parents(fake)
        fake.reached = lambda: reached
        return fake, parents

    fake, parents = search(bias=False)
    seeded = Synthesis.feature_seeds(fake)
    # the kernel the limits are taken from, with its wide and its narrowest read, is a
    # flat-load parent: what the smallest tile stores, a flat-load kernel stores
    tile = lambda g: (g["wt0"], g["wt1"], g["wg0"], g["wg1"], g["du"])  # noqa: E731
    smallest = [g for g in seeded if g.get("far") and tile(g) == tile(parents[0])]
    assert sorted((g["far"], g["grvw"]) for g in smallest) == [("k", 0), ("k", 1)]
    assert all(genome["pgr"] == 1 for genome in seeded if genome.get("far"))
    usual = fake.space.feature_seeds(parents)
    narrow = dict(parents[0], grvw=1)
    assert seeded[: len(usual)] == usual and len(seeded) == len(usual) + 3
    # no seed kernel addresses the operands up to the limits: that kernel and its narrow form
    # are seeds as they are, with buffer loads, each before its flat-load form
    assert seeded[len(usual) :] == [parents[0], narrow, dict(narrow, far="k", pgr=1)]
    # where a seed kernel reaches them, the search is given no buffer-load kernel it lacked
    held, _ = search(bias=False, reached=True)
    assert Synthesis.feature_seeds(held) == [g for g in seeded if g not in (parents[0], narrow)]
    # a kernel that reads the narrowest already is its own narrow form
    fake.far_record = lambda: {"kernel": {"genome": dict(narrow)}}
    assert Synthesis.floor_parents(fake) == [narrow]
    # a target that takes no flat loads is seeded as its space says, and asks for no kernel
    fake, parents = search(bias=True)
    assert Synthesis.feature_seeds(fake) == fake.space.feature_seeds(parents)
    assert fake.asked == []


def test_a_seed_kernel_reaches_the_limit_only_with_a_tile_no_wider_than_its_kernel():
    from kintsugi.advisor.zeroshot.synth import Synthesis, far_sizes

    single = models.Types("S", "S", "S", "S")
    kernel = lambda **fields: SimpleNamespace(  # noqa: E731
        state=dict(_floor(**fields), BufferLoad=True)
    )

    def search(layout, **fields):
        gates = far_sizes(_floor(**fields), _layout(layout), single)["above"]
        assert gates == {"k": (1 << 26) - 1}
        return SimpleNamespace(
            far_gates=lambda: gates, logic_type=_layout(layout), types=single, kernels=[]
        )

    fake = search("NN", DepthU=8)
    assert Synthesis.reached(fake) is False  # nothing derived yet
    # NN: K leads B, which a kernel reads MacroTile1 columns at a time. A wider tile ends
    # before the limit, whatever its depth
    fake.kernels = [kernel(DepthU=4, MacroTile1=32), kernel(DepthU=8, MacroTile1=64)]
    assert Synthesis.reached(fake) is False
    # a flat-load kernel addresses nothing through an offset: it does not count
    flat = kernel(DepthU=8)
    flat.state["BufferLoad"] = False
    fake.kernels.append(flat)
    assert Synthesis.reached(fake) is False
    # the tile of the limit reaches it at any depth, tile of A and read of A: none of them
    # is in the offset of the operand K leads
    fake.kernels.append(kernel(DepthU=64, MacroTile0=64, GlobalReadVectorWidthA=16))
    assert Synthesis.reached(fake) is True
    fake.kernels = [kernel(MacroTile1=4)]  # one that reaches further
    assert Synthesis.reached(fake) is True
    # TN: K leads both operands, so both tiles count
    fake = search("TN")
    fake.kernels = [kernel(MacroTile0=64), kernel(MacroTile1=32)]
    assert Synthesis.reached(fake) is False
    fake.kernels.append(kernel(DepthU=64, MacroTile0=8))
    assert Synthesis.reached(fake) is True


@needs_generator  # the gene catalog
def test_a_flat_load_kernel_is_asked_for_no_stream_k_mode():
    from kintsugi.advisor.zeroshot import genes, synth

    search = object.__new__(synth.Synthesis)
    search.mode = "mi"
    one = dict(wt0=1, wt1=1, wg0=1, wg1=1, du=128, pgr=2, lds1=0, sk=0, grvw=1)
    flat = dict(one, wt1=2, pgr=1, far="k")
    search.kernels = [SimpleNamespace(genome_compact=genome) for genome in (one, flat)]
    space = genes.Space("mi", None, shapes=[[16, 16, 128, 1], [32, 32, 64, 1]], wavefront=64)
    space.domains["sk"] = (0, 3)
    search.space = space
    # the narrow kernels are seeded in every launch form; the flat-load one takes none
    assert search.narrow_forms() == [dict(one, sk=3)]
    search.kernels.reverse()
    assert search.narrow_forms() == [dict(one, sk=3)]


@needs_generator
def test_flat_loads_are_searched_exactly_where_the_size_domain_counts_on_them():
    from kintsugi.advisor.zeroshot import genes
    from kintsugi.advisor.zeroshot.synth import Synthesis

    def search(bias, record, why=None):
        fake = SimpleNamespace(space=_probed(genes, "mi", bias), _far=record, _no_far=why)
        fake.far_record = lambda: fake._far
        return fake

    record = {"above": {"k": 2000}}
    # before the space is open nothing is settled: sizes made first get no far stratum
    unopened = SimpleNamespace(space=None, far_record=lambda: record, _far=record)
    assert Synthesis.settle_far(unopened) is None and unopened._far is record
    # the gene keeps the size that has a limit
    fake = search(False, record)
    assert Synthesis.settle_far(fake) is record and fake.space.domains["far"] == (0, "k")
    assert "far" in fake.space.active()
    # a library that holds no flat-load kernel: the gene the probe took is withdrawn, for why
    why = "published as Cijk_Ailk_Bljk_S_B_Bias: " + BIAS
    fake = search(False, None, why)
    assert Synthesis.settle_far(fake) is None
    assert fake.space.domains["far"] == (0,) and fake.space.inactive["far"] == why
    assert fake.space.census["far"]["k"]["reason"] == why
    fake = search(False, None)
    assert Synthesis.settle_far(fake) is None
    assert fake.space.inactive["far"] == "no size it is for has a limit"
    # a probe that took none: no flat-load kernel, so no record and no far stratum
    fake = search(True, record)
    assert Synthesis.settle_far(fake) is None and fake._far is None
    assert fake._no_far == "the target takes no other value"
    assert fake.space.census["far"]["k"]["reason"] == BIAS  # the census keeps the generator's words


@needs_generator
def test_a_library_published_as_another_type_asks_its_search_type_after_the_floor(monkeypatch):
    from kintsugi.advisor.zeroshot import genes, synth
    from kintsugi.advisor.zeroshot.synth import FAR_PENDING, Synthesis

    # patterns planned for the published library: it is then no library of the search's type
    plans = {"key": {"fields": {"UseBias": {"UseBias": 1}}}, "bare": {"fields": {}}}
    monkeypatch.setattr(synth.always_on_module, "type_key", lambda state: state)
    monkeypatch.setattr(synth.always_on_module, "plan", lambda arch, key, names: plans[key])
    oracle = SimpleNamespace(problem=SimpleNamespace(state="key"))
    job = SimpleNamespace(arch="gfx950", post_selection=("UseBias",), oracle=oracle)
    job.planned = lambda: Synthesis.planned(job)
    assert Synthesis.planned(job) is True
    job.published_oracle = lambda: object()  # TensileLite takes the type with its patterns
    assert Synthesis.piecemeal(job) is False
    job.published_oracle = lambda: oracle  # it refuses that type as a whole
    assert Synthesis.piecemeal(job) is True
    for unplanned in (
        dict(post_selection=()),
        dict(oracle=SimpleNamespace(problem=SimpleNamespace(state="bare"))),
    ):
        other = SimpleNamespace(**{**vars(job), **unplanned})
        other.planned = lambda other=other: Synthesis.planned(other)
        assert Synthesis.planned(other) is False and Synthesis.piecemeal(other) is False

    def waiting(record, why=None):
        """A search whose space was probed with flat loads left out, as ``open_space``
        leaves them where patterns are planned."""
        log = []
        space = genes.Space("mi", shapes=[[16, 16, 16, 1]])
        space.inactive["far"] = FAR_PENDING
        seeds = space.seeds()
        pools = seeds[:: len(seeds) // 8][:8], seeds[:: len(seeds) // 24]
        derive = _generator(False, log)
        space.probe(pools[0], derive, lambda _c: None, wider=pools[1])
        assert space.inactive["far"] == FAR_PENDING and "far" not in space.census
        entry = space.record()["genes"]["far"]
        assert entry["searched"] is False and entry["why_not"] == FAR_PENDING
        fake = SimpleNamespace(space=space, _far=record, _no_far=why, _probe_pools=pools)
        fake._derive, fake._assembles, fake.far_record = derive, lambda _c: None, lambda: fake._far
        return fake, log

    # the published type derives a flat kernel: the search's type is asked now, and the gene
    # is what a probe among the others makes of it
    record = {"above": {"k": 2000}}
    fake, log = waiting(record)
    assert not any(genome.get("far") for genome in log)  # nothing was asked before the floor
    assert Synthesis.settle_far(fake) is record
    usual = _probed(genes, "mi", bias=False)
    assert fake.space.census == usual.census and fake.space.domains == usual.domains
    assert fake.space.inactive == usual.inactive and fake.space.companions == usual.companions
    assert fake.space.domains["far"] == (0, "k") and "far" in fake.space.active()
    assert any(genome.get("far") for genome in log)
    # it refuses one: the gene is withdrawn in its words, and the search's type, which would
    # derive a flat kernel, is asked nothing of them
    why = "published as Cijk_Ailk_Bljk_S_B_Bias: " + BIAS
    fake, log = waiting(None, why)
    assert Synthesis.settle_far(fake) is None
    assert fake.space.domains["far"] == (0,) and fake.space.inactive["far"] == why
    assert "far" not in fake.space.census and not any(genome.get("far") for genome in log)
    entry = fake.space.record()["genes"]["far"]
    assert entry["searched"] is False and entry["why_not"] == why and "probe" not in entry
    without = lambda table: {k: v for k, v in table.items() if k != "far"}  # noqa: E731
    assert without(fake.space.census) == without(usual.census)
    assert without(fake.space.domains) == without(usual.domains)


@needs_generator
@pytest.mark.parametrize("mode", ["mi", "mac"])
@pytest.mark.parametrize("bias", [False, True])
def test_a_gene_asked_after_the_others_is_asked_as_among_them(mode, bias):
    from kintsugi.advisor.zeroshot import genes

    full = []
    usual = _probed(genes, mode, bias, log=full)
    log = []
    space = genes.Space(mode, shapes=[[16, 16, 16, 1]] if mode == "mi" else ())
    space.inactive["far"] = "asked later"
    seeds = space.seeds()
    references, wider = seeds[:: len(seeds) // 8][:8], seeds[:: len(seeds) // 24]
    derive = _generator(bias, log)
    space.probe(references, derive, lambda _c: None, wider=wider)
    assert not any(genome.get("far") for genome in log) and "far" not in space.census
    # the others are probed as in a space without the gene, and stay as they are afterwards
    assert log == [genome for genome in full if not genome.get("far")]
    held = [dict(space.census), dict(space.domains), dict(space.companions)]
    held += [dict(space.seed_values), {k: v for k, v in space.inactive.items() if k != "far"}]
    space.fragile.add(("sk", 3))  # what an earlier probe found of another gene is kept
    first = len(log)
    assert space.probe_one("far", references, derive, lambda _c: None, wider) is space.census["far"]
    # (the companions are keyed by gene and value, the other tables by gene)
    without = lambda table: {k: v for k, v in table.items() if "far" not in (k, k[0])}  # noqa: E731
    after = [space.census, space.domains, space.companions]
    assert [without(table) for table in after] == [without(table) for table in held[:3]]
    assert space.seed_values == held[3] and without(space.inactive) == held[4]
    assert space.fragile == {("sk", 3)}
    # the gene itself is what the probe of all genes makes of it
    assert space.census["far"] == usual.census["far"]
    assert space.domains["far"] == usual.domains["far"]
    assert space.inactive.get("far") == usual.inactive.get("far")
    assert {k: v for k, v in space.companions.items() if k[0] == "far"} == {
        k: v for k, v in usual.companions.items() if k[0] == "far"
    }
    # asked of it: the requests the whole probe makes of it alone, beside its companions and
    # on the wider kernels, in that order; of the others only the kernels it is set on
    late = log[first:]
    flat = [genome for genome in late if genome.get("far")]
    whole = [genome for genome in full if genome.get("far")]
    assert flat and flat == whole[: len(flat)]
    assert all(genome in references or genome in wider for genome in late if not genome.get("far"))


# --- vector libraries: arithmetic-intensity bands ---------------------------------------------------


def _vector_search(kernels, train, efficiency, validation, validation_efficiency, admitted):
    """A stand-in for a vector synthesis at its band choice: ``kernels`` are frontier genomes,
    sizes carry their intensity, and the runtime launches the first admitted member."""
    size = lambda ai: {"m": 1, "n": 1, "k": 1, "batch": 1, "ai": ai}  # noqa: E731
    fake = SimpleNamespace(
        kernels=[
            SimpleNamespace(state={"BufferLoad": not genome.get("far")}) for genome in kernels
        ],
        train=[size(ai) for ai in train],
        validation=[size(ai) for ai in validation],
        targets={"flat": 1e-3},
        adm=np.array(admitted, dtype=bool),
        _fallback_local=list(range(len(kernels))),
    )
    served = np.array(validation_efficiency, dtype=float)
    ok = served.max(axis=0) > 0
    fake._validation_cache = (None, (served, ok, None, served > 0))
    fake.intensity = lambda shapes: np.array([shape["ai"] for shape in shapes], dtype=float)
    fake.validation_efficiency = lambda frontier: (served, ok)
    fake.fallback_validation = lambda frontier, found: {"mean": 0.6, "worst_regret": 0.8}
    fake.stored = lambda rows: list(rows)
    fake.picked = []

    def picks(solutions, problems, allowed, members):
        fake.picked.append(list(members))
        return np.array(
            [next((k for k in members if allowed[k, x]), -1) for x in range(len(problems))]
        )

    fake.scorer = SimpleNamespace(picks=picks)
    return fake, np.array(efficiency, dtype=float)


def test_the_bands_are_of_the_buffer_load_kernels_and_far_kernels_stay_beside_them():
    from kintsugi.advisor.zeroshot.synth import Synthesis

    low, high = {"tt0": 2}, {"tt0": 8}
    # two buffer-load kernels, one better at low intensity and one at high
    usual, E = _vector_search(
        [low, high],
        train=[1, 2, 3, 10, 20, 30],
        efficiency=[[1, 1, 1, 0.2, 0.2, 0.2], [0.2, 0.2, 0.2, 1, 1, 1]],
        validation=[1.5, 2.5, 15, 25],
        validation_efficiency=[[1, 1, 0.2, 0.2], [0.2, 0.2, 1, 1]],
        admitted=np.ones((2, 6)),
    )
    before = Synthesis.choose_bands(usual, [0, 1], E, np.ones(6, dtype=bool))
    edge = math.sqrt(3 * 10)
    assert before["local"] == [0, 1] and before["bands"] == [(-1, edge), (edge, -1)]
    assert before["beyond"] == [] and before["f"].tolist() == [1.0] * 6
    assert not usual.picked  # no far kernel: the band table alone, as before
    # the same library with a far kernel, the only one that serves two more sizes, each
    # inside a band by its intensity
    near = [[1, 1, 0, 1, 0.2, 0, 0.2, 0.2], [0.2, 0.2, 0, 0.2, 1, 0, 1, 1]]
    beyond = [0, 0, 1, 0, 0, 1, 0, 0]
    search, E = _vector_search(
        [low, high, dict(low, far="k")],
        train=[1, 2, 2.5, 3, 10, 15, 20, 30],
        efficiency=[*near, beyond],
        validation=[1.5, 2.5, 15, 25],
        validation_efficiency=[[1, 1, 0.2, 0.2], [0.2, 0.2, 1, 1], [0, 0, 0, 0]],
        admitted=[[v > 0 for v in row] for row in (*near, beyond)],
    )
    found = Synthesis.choose_bands(search, [0, 1, 2], E, np.ones(8, dtype=bool))
    # the buffer-load kernels keep their bands, the far kernel has none and serves its sizes
    assert found["local"] == [0, 1] and found["bands"] == before["bands"]
    assert found["beyond"] == [2] and found["f"].tolist() == [1.0] * 8
    # every candidate was judged by the runtime's order over its band kernels and the far one
    assert search.picked[-1] == [0, 1, 2] and all(members[-1] == 2 for members in search.picked)
    for name in ("bands", "validation_mean", "validation_worst_regret"):
        assert found["chosen"][name] == before["chosen"][name], name
    # a far kernel is no band's kernel even where it serves most of the sizes
    mostly, E = _vector_search(
        [low, dict(low, far="k")],
        train=[1, 2, 3, 4],
        efficiency=[[1, 0, 0, 0], [0, 1, 1, 1]],
        validation=[1, 2],
        validation_efficiency=[[1, 1], [0, 0]],
        admitted=[[True, False, False, False], [False, True, True, True]],
    )
    found = Synthesis.choose_bands(mostly, [0, 1], E, np.ones(4, dtype=bool))
    assert found["local"] == [0] and found["bands"] == [(-1, -1)] and found["beyond"] == [1]
    # and a frontier of far kernels alone has nothing to band
    only, E = _vector_search([dict(low, far="k")], [1, 2], [[1, 1]], [1], [[1]], np.ones((1, 2)))
    assert Synthesis.choose_bands(only, [0], E, np.ones(2, dtype=bool)) is None


@needs_generator
def test_an_attachment_that_would_turn_buffer_loads_back_on_is_refused():
    from kintsugi.advisor.zeroshot import always_on

    class Oracle:
        """Beside an activation this generator derives a flat-load request with buffer loads."""

        def __init__(self, arch, ptype):
            self.requested_type, self.problem_name = dict(ptype), "Cijk_S"
            state = {"DataType": 0, "DestDataType": 0, "ComputeDataType": 0}
            self.problem = SimpleNamespace(state=state)

        def derive_many(self, requests):
            flat = lambda r: r.get("BufferLoad") is False  # noqa: E731
            on = bool(self.requested_type.get("Activation"))
            return [
                SimpleNamespace(
                    legal=True,
                    reasons=[],
                    genome=request,
                    state={"MacroTile0": 16, "BufferLoad": on or not flat(request)},
                )
                for request in requests
            ]

    assert "BufferLoad" in always_on.TILE_FIELDS
    base = Oracle("gfx950", {"DataType": "S"})
    state = {"MacroTile0": 16, "BufferLoad": True, "SolutionNameMin": "usual"}
    usual = SimpleNamespace(genome={"DepthU": 16}, state=state)
    flat = SimpleNamespace(
        genome={"DepthU": 16, "BufferLoad": False},
        state=dict(state, BufferLoad=False, SolutionNameMin="flat"),
    )
    # buffer-load kernels have them before and after: the attachment is what it was
    _, derived, report = always_on.attach("gfx950", base, [usual], ["Activation"])
    assert report["attached"] == ["Activation"] and not report["refused"] and len(derived) == 1
    oracle, derived, report = always_on.attach("gfx950", base, [usual, flat], ["Activation"])
    assert oracle is None and derived is None and report["attached"] == []
    assert report["refused"] == {"Activation": "TensileLite: flat would change ['BufferLoad']"}


# --- with the generator and the scorer -------------------------------------------------------------


def _has_profile(arch):
    from kintsugi.advisor.zeroshot import scoring

    return scoring.probe_native(arch=arch)["available"]


def _opened(arch, label, layout, references=4, **options):
    """A synthesis with its space open and its sizes made, in a job's order: the space, the
    seeds the floor asks, the sizes. Returns it with the record of its space."""
    from kintsugi.advisor.zeroshot import synth

    search = synth.Synthesis(arch, label, layout, progress=lambda _m: None, **options)
    search.choose_mode()
    search.open_space(references)
    search.seeds = search.starting_seeds()
    search.make_sizes()
    return search, search.space.record()


def _library(record):
    """``(header, solutions)`` of the logic file a synthesis wrote."""
    import yaml

    document = yaml.safe_load(Path(record["logic_file"]).read_text())
    if isinstance(document, list):
        return document[4], document[5]
    return document["ProblemType"], document["Solutions"]


@pytest.mark.slow
@needs_generator
@needs_scorer
def test_gfx950_fp64_kernels_take_flat_loads_for_the_sizes_past_their_offsets():
    if not _has_profile("gfx950"):
        pytest.skip("the scorer has no gfx950 profile")
    from kintsugi.advisor.zeroshot import launch, shapes, synth

    search, record = _opened("gfx950", "f64->f64/f64", "NN")
    assert search.epilogue is False  # the kernel writer refuses the epilogue of fp64: no bias
    entry = record["genes"]["far"]
    assert entry["searched"] and entry["domain"] == [0, "k"]  # K leads B
    probe = entry["probe"]["k"]
    assert probe["status"] == "legal" and probe["beside"] == {"pgr": 1}
    assert "PrefetchGlobalRead" in probe["alone"]
    # the size domain counts on them: the kernel the limits are taken from is one of the
    # floor's smallest tiles, as the generator derives it
    far = search.far_record()
    assert search.domain["far"] == far
    kernel, limits, beside = far["kernel"], far["above"], far["beside"]
    assert set(limits) == {"k"} and set(beside["k"]) == {"n"} and far["leading"] == ["m"]
    floor = search.kernel_floor()
    assert search.derives_without("BufferLoad") and not floor["kernels"][0]["BufferLoad"]
    assert kernel["MacroTile1"] == min(k["MacroTile1"] for k in floor["kernels"])
    assert {key: far[key] for key in ("above", "beside")} == synth.far_sizes(
        kernel, search.logic_type, search.types
    )
    # a part of the seed grid, every seed of the narrowest read and that kernel: buffer loads
    seeds = search.starting_seeds()
    narrowest = [genome for genome in seeds if genome["grvw"] == 1]
    (own,) = search.add([kernel["genome"]])
    assert all(search.kernels[own].state[name] == kernel[name] for name in synth.LOAD_EXTENTS)
    search.add(seeds[::4] + narrowest)
    usual = list(search.kernels)
    assert all(found.state["BufferLoad"] is True for found in usual)
    # the flat-load family on them: each kernel is for K above its limit
    rows = search.add([genome for genome in search.feature_seeds() if genome.get("far")])
    flat = [search.kernels[row] for row in rows]
    assert flat and {found.genome_compact["far"] for found in flat} == {"k"}
    bounds = []
    for found in flat:
        state = found.state
        assert state["BufferLoad"] is False and state["BufferStore"] is True
        assert state["PrefetchGlobalRead"] == 1 and not state["DirectToLds"]
        assert models._sizes(state["AssertSizeGreaterThan"]) == {3: limits["k"]}
        # TensileLite steps A, which M leads, by M * DepthU * bytes in 32 bits: the kernel
        # asserts M below the least value at which that step would wrap
        ((index, bound),) = models._sizes(state["AssertSizeLessThan"]).items()
        assert index == 0 and (bound - 1) * state["DepthU"] * 8 < LIMIT
        bounds.append(bound)
        # no persistent loop, and no split from the caller, which would multiply that step
        assert launch.carries(state)
        assert state["InternalSupportParams"]["SupportUserGSU"] is False
    # a Stream-K mode on a flat-load kernel is not asked of the generator
    asked = search.oracle.derived
    assert search.add([dict(flat[0].genome_compact, sk=3)]) == []
    assert search.oracle.derived == asked and search.refusals[synth.NO_FLAT_LOOP] == 1
    # and no size of the domain is lost to that bound: with K past the offset, an M at the
    # least bound is an operand the budget does not hold
    at_bound = dict(m=min(bounds), n=1, k=limits["k"] + 1, batch=1)
    assert shapes.outside_reason(at_bound, search.domain) == (
        "packed operands exceed the memory budget"
    )
    # the family holds the limits' own tile, also with the narrow read
    own_tile = lambda f: all(f.state[n] == kernel[n] for n in synth.TILE_EXTENTS[1:])  # noqa: E731
    narrow = [found for found in flat if found.genome_compact.get("grvw")]
    assert any(own_tile(found) for found in flat) and any(own_tile(found) for found in narrow)
    # a flat-load kernel asserts no less than the floor: none is a breach of it
    assert search.floor_breaches() == []

    def refusals(kernels, **sizes):
        problem = dict(sizes, batch=1)
        return [
            models.not_applicable(search._stored(k), problem, search.types, search.logic_type)
            for k in kernels
        ]

    # past B's limit with M of 1 and N of a whole tile: no buffer-load kernel addresses B,
    # and a kernel that is both flat and narrow serves
    far_b = dict(m=1, n=beside["k"]["n"], k=limits["k"] + 1)
    assert all(why is not None for why in refusals(usual, **far_b))
    assert "BufferLoadOffsetLimitCheck B" in refusals(usual, **far_b)
    assert None in refusals(narrow, **far_b)
    # at the limit the buffer-load kernels serve, and no flat-load kernel is admitted
    assert None in refusals(usual, **dict(far_b, k=limits["k"]))
    assert set(refusals(flat, **dict(far_b, k=limits["k"]))) <= {
        f"AssertSizeGreaterThan 3>{limits['k']}",
        "AssertAnySizeLessThan",
    }
    # the predicate is one size and the runtime's a product: with N below the tile a
    # buffer-load kernel still addresses B there, and both kinds are admitted
    band = dict(far_b, n=1)
    assert None in refusals(usual, **band) and None in refusals(narrow, **band)
    # a size past A's offset is a size of the domain without a kernel: M leads A, and no
    # flat-load kernel is offered for a free size
    past_a = synth.far_sizes(kernel, search.logic_type, search.types, ("m",))["above"]["m"] + 1
    far_a = dict(m=past_a, n=2, k=kernel["DepthU"])
    assert "BufferLoadOffsetLimitCheck A" in refusals(usual, **far_a)
    assert all(why is not None for why in refusals(usual + flat, **far_a))
    # both corners are sizes of the domain, and Origami scores a flat-load kernel past B
    sizes = [dict(size, batch=1, stratum="probe") for size in (far_a, far_b)]
    assert all(shapes.outside_reason(size, search.domain) is None for size in sizes)
    _latency, admitted, utility = search._utility(flat, search._annotate(sizes))
    assert not admitted[:, 0].any() and (utility * admitted)[:, 1].max() > 0
    # buffer stores stay: the generator refuses a kernel without them, in these words
    report = search.audit_pins(names={"BufferStore"})
    assert report["BufferStore"]["False"]["verdict"] == "refused"
    assert "GlobalSplitU requires BufferStore" in report["BufferStore"]["False"]["reason"]


@pytest.mark.slow
@needs_generator
@needs_scorer
def test_a_library_published_with_a_bias_keeps_it_and_holds_no_flat_load_kernel(
    tmp_path, monkeypatch
):
    if not _has_profile("gfx950"):
        pytest.skip("the scorer has no gfx950 profile")
    from kintsugi.advisor.zeroshot import synth

    held, final = {}, synth.Synthesis.evaluate_final_test

    def keep(self, rows, frontier):  # the job's own synthesis, as it stands at its end
        held["search"] = self
        return final(self, rows, frontier)

    monkeypatch.setattr(synth.Synthesis, "evaluate_final_test", keep)
    record = synth.synthesize(
        "gfx950",
        "f32->f32/f32",
        "NN",
        tmp_path,
        progress=lambda _m: None,
        generations=1,
        offspring=8,
        targets={"hole_rounds": 0},
        always_on={"post_selection": ["UseBias"]},
    )
    assert record["outcome"] == "accepted", record.get("validation")
    # searched without the bias, published with it
    post = record["always_on"]["post"]
    assert post["attached"] == ["UseBias"] and not post["refused"] and record["epilogue"] is True
    header, solutions = _library(record)
    assert header["UseBias"] == 1 and len(solutions) == record["kernel_count"] > 0
    # the published problem type refuses flat loads, in TensileLite's words to the floor of
    # the size domain; the search's own type, which would take them, is not asked
    entry = record["genes"]["genes"]["far"]
    assert entry["searched"] is False and entry["domain"] == [0] and "predicate" not in entry
    assert entry["why_not"] == f"published as {record['problem_type']}: {BIAS}"
    assert "probe" not in entry
    assert "far" not in record["sizes"] and "far" not in record["certificate"]["domain"]
    assert not any(name.startswith("far_") for name in record["sizes"]["strata"])
    # a flat kernel of the search's type would count for that floor and bring it down: in
    # the whole job none was asked for, and the floor keeps its buffer loads
    search = held["search"]
    assert search.published_oracle() is not search.oracle
    assert not any('"BufferLoad":false' in key for key in search.oracle.cache)
    floor = search.kernel_floor()
    assert not search.derives_without("BufferLoad")
    assert all(kernel["BufferLoad"] is True for kernel in floor["kernels"])
    assert floor["evidence"]["asked_of"] == record["problem_type"]
    # so no kernel of the search, and none of the library, has flat loads
    usage = record["genes"]["usage"]
    for part in ("legal", "selected"):
        assert set(usage[part]["far"]["requested"]) == set(usage[part]["far"]["derived"]) == {"0"}
    assert not any(kernel["genome"].get("far") for kernel in record["kernels"])
    assert all(solution.get("BufferLoad", True) is True for solution in solutions)


@pytest.mark.slow
@needs_generator
@needs_scorer
def test_a_written_vector_library_holds_banded_and_far_kernels(tmp_path):
    if not _has_profile("gfx1250"):
        pytest.skip("the scorer has no gfx1250 profile")
    from kintsugi.advisor import library

    search, record = _opened("gfx1250", "f64->f64/f64", "NN")
    assert search.mode == "mac" and record["genes"]["far"]["domain"] == [0, "k"]
    usual = search.add(search.starting_seeds()[::12])[:2]
    assert len(usual) == 2
    beyond = search.add([genome for genome in search.feature_seeds() if genome.get("far")][:6])
    assert beyond and all(search.kernels[row].state["BufferLoad"] is False for row in beyond)
    # two buffer-load kernels with a band each, and a far kernel beside them
    search.bands = {usual[0]: (-1, 4.0), usual[1]: (4.0, -1)}
    target, data, logic, _uids = search.write([*usual, beyond[0]], tmp_path)
    first, second, far = logic["Solutions"]
    assert first["AssertAILessThanEqual"] == 4.0 and second["AssertAIGreaterThanEqual"] == 4.0
    # the far kernel keeps its own size predicates and gets no band
    assert not any(name.startswith("AssertAI") for name in far)
    assert far["BufferLoad"] is False
    assert set(models._sizes(far["AssertSizeGreaterThan"])) >= {3}
    assert set(models._sizes(far["AssertSizeLessThan"])) == {0}
    assert far["InternalSupportParams"]["SupportUserGSU"] is False
    assert first.get("BufferLoad", True) is True and second.get("BufferLoad", True) is True
    for usual_kernel in (first, second):  # a buffer-load kernel takes a caller's split as before
        assert (usual_kernel.get("InternalSupportParams") or {}).get("SupportUserGSU", True)
    # TensileLite's loader takes the file with both kinds of kernel in it
    staged = tmp_path / target.name
    staged.write_bytes(data)
    verdict = library.validate(staged, None, None)
    assert verdict["status"] == "accepted", verdict


@pytest.mark.slow
@needs_generator
@needs_scorer
def test_a_layout_no_operand_of_which_k_leads_is_offered_no_flat_load_kernel():
    from kintsugi.advisor.zeroshot import synth

    # NT: M leads A and N leads B. TensileLite derives flat-load kernels for the type, and
    # steps both operands in 32 bits: none is asked for
    search = synth.Synthesis("gfx950", "f64->f64/f64", "NT", progress=lambda _m: None)
    search.choose_mode()
    before = search.oracle.derived
    entry = search.open_space(4)["genes"]["far"]
    assert entry["searched"] is False and entry["domain"] == [0] and "probe" not in entry
    assert entry["why_not"] == "no operand of this layout is led by the summation size"
    assert not any('"BufferLoad":false' in key for key in search.oracle.cache)
    assert search.oracle.derived > before  # the other features were probed
    search.seeds = search.starting_seeds()
    search.make_sizes()
    assert search.far_record() is None and "far" not in search.domain
    assert not any(genome.get("far") for genome in search.feature_seeds())
