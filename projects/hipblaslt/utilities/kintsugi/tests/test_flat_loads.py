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
    # (floor, layout, types): the step each size's operand reads per column and its shift
    cases = [
        (_floor(), "NN", single, {"m": (16, 0, 4), "k": (16, 0, 4)}),
        (_floor(), "NN", double, {"m": (16, 0, 8), "k": (16, 0, 8)}),
        (_floor(), "NN", half, {"m": (16, 0, 2), "k": (16, 0, 2)}),
        # a plain A reads DepthU columns, a plain B MacroTile1
        (_floor(DepthU=32, MacroTile1=64), "NN", single, {"m": (32, 0, 4), "k": (64, 0, 4)}),
        # a transposed B reads DepthU, a transposed A MacroTile0
        (_floor(DepthU=8, MacroTile0=48), "NT", double, {"m": (8, 0, 8), "n": (8, 0, 8)}),
        (_floor(DepthU=8, MacroTile0=48), "TT", double, {"k": (48, 0, 8), "n": (8, 0, 8)}),
        # one size leads both operands: the kernel must address both, so the lower limit
        (_floor(MacroTile0=32), "TN", single, {"k": (32, 0, 4)}),
        (_floor(MacroTile1=128), "TN", single, {"k": (128, 0, 4)}),
        # a read wider than the size multiple can shift the pointer by its width
        (_floor(GlobalReadVectorWidthA=16), "NN", single, {"m": (16, 16, 4), "k": (16, 0, 4)}),
        (
            _floor(GlobalReadVectorWidthA=16, AssertFree0ElementMultiple=16),
            "NN",
            single,
            {"m": (16, 0, 4), "k": (16, 0, 4)},
        ),
        (_floor(GlobalReadVectorWidthB=16), "NT", single, {"m": (16, 0, 4), "n": (16, 16, 4)}),
    ]
    for floor, layout, types, expected in cases:
        found = far_sizes(floor, _layout(layout), types)
        assert set(found) == set(expected), (floor, layout)
        for size, (step, shift, element) in expected.items():
            limit = found[size]
            # the runtime's predicate at the limit and one above it, with the other size large
            assert (
                (limit * step + shift) * element < LIMIT <= ((limit + 1) * step + shift) * element
            )
    assert far_sizes(_floor(), _layout("NN"), single) == {"m": (1 << 26) - 1, "k": (1 << 26) - 1}
    assert far_sizes(_floor(), _layout("NN"), double) == {"m": (1 << 25) - 1, "k": (1 << 25) - 1}
    # an operand no size of the index range takes past the offset has no limit
    byte = models.Types("I8", "I8", "I", "I")
    assert far_sizes(_floor(DepthU=1, MacroTile1=1), _layout("NN"), byte) == {}
    # without a kernel's extents there is nothing to be past
    assert far_sizes({}, _layout("NN"), single) == {}


def test_the_limit_is_the_offset_predicate_of_the_buffer_load_kernel():
    from kintsugi.advisor.zeroshot.synth import far_sizes

    single, layout = models.Types("S", "S", "S", "S"), _layout("NN")
    floor = _floor(DepthU=32, MacroTile1=16)
    kernel = dict(floor, BufferLoad=True, BufferStore=True)
    limits = far_sizes(floor, layout, single)

    def refusal(**sizes):
        problem = dict({"m": 8, "n": 8, "k": 64, "batch": 1}, **sizes)
        return models.not_applicable(kernel, problem, single, layout)

    # at the limit the kernel addresses A whatever K is; one above it, it does not
    assert refusal(m=limits["m"]) is None and refusal(m=limits["m"], k=1 << 20) is None
    assert refusal(m=limits["m"] + 1) == "BufferLoadOffsetLimitCheck A"
    assert refusal(k=limits["k"], n=4096) is None
    assert refusal(k=limits["k"] + 1, n=4096) == "BufferLoadOffsetLimitCheck B"
    # a flat-load kernel has no load limit; the predicate of its size is what confines it
    flat = dict(kernel, BufferLoad=False, AssertSizeGreaterThan={0: limits["m"]})
    far = {"m": limits["m"] + 1, "n": 8, "k": 64, "batch": 1}
    assert models.not_applicable(flat, far, single, layout) is None
    assert models.not_applicable(flat, dict(far, m=limits["m"]), single, layout) == (
        f"AssertSizeGreaterThan 0>{limits['m']}"
    )
    # the store offset bounds it like any kernel
    assert models.not_applicable(flat, dict(far, m=1 << 28, n=4096), single, layout) == (
        "BufferStoreOffsetLimitCheck"
    )


def test_flat_requests_carry_the_predicate_of_their_size():
    from kintsugi.advisor.zeroshot.synth import Synthesis

    fake = SimpleNamespace(far_gates=lambda: {"m": 1000, "k": 2000}, refused=0, refusals={})
    usual = [{"far": 0}, {"du": 16}]
    params = [{"DepthU": 32}, {"DepthU": 16}]
    # a batch without flat loads is passed on as it is: the same lists, nothing written
    kept, requests = Synthesis.confined(fake, usual, params)
    assert kept is usual and requests is params and fake.refused == 0
    assert usual == [{"far": 0}, {"du": 16}] and params == [{"DepthU": 32}, {"DepthU": 16}]
    narrow = {"AssertAnySizeLessThan": {0: 4}}
    gate = {"AssertSizeGreaterThan": {0: 255, 1: 255}}
    genomes = [
        {"far": 0},
        {"far": "m"},
        {"far": "k"},
        {"far": "m", "gate": 1},  # a vector kernel's own gate is kept beside it
        {"far": "k", "gate": 1},
        {"far": "m", "gate": 4},
        {"far": "k", "grvw": 1},  # a narrow read on another size
        {"far": "m", "grvw": 1},  # M below 4 and above 1000: no such request
        {"far": "m", "grvw": 2},  # M or N below 4: N can be
        {"far": "n"},  # no operand of this layout is led by N
    ]
    params = [
        {},
        {},
        {},
        dict(gate),
        dict(gate),
        {"AssertSizeGreaterThan": {0: 4095, 1: 4095}},
        dict(narrow),
        dict(narrow),
        {"AssertAnySizeLessThan": {0: 4, 1: 4}},
        {},
    ]
    kept, requests = Synthesis.confined(fake, genomes, params)
    assert kept == genomes[:7] + genomes[8:9]
    assert requests == [
        {},
        {"AssertSizeGreaterThan": {0: 1000}},
        {"AssertSizeGreaterThan": {3: 2000}},
        {"AssertSizeGreaterThan": {0: 1000, 1: 255}},
        {"AssertSizeGreaterThan": {0: 255, 1: 255, 3: 2000}},
        {"AssertSizeGreaterThan": {0: 4095, 1: 4095}},
        {"AssertAnySizeLessThan": {0: 4}, "AssertSizeGreaterThan": {3: 2000}},
        {"AssertAnySizeLessThan": {0: 4, 1: 4}, "AssertSizeGreaterThan": {0: 1000}},
    ]
    assert fake.refused == 2 and fake.refusals == {
        "flat loads: no m is above 1000 and below a narrow read": 1,
        "flat loads: no buffer-load offset to be past on n": 1,
    }


def test_a_flat_load_kernel_exists_only_as_asked():
    from kintsugi.advisor.zeroshot.synth import Synthesis

    stray = Synthesis.stray_loads
    assert stray({"du": 16}, {"BufferLoad": True}) is None
    assert stray({"far": 0}, {"BufferLoad": True}) is None and stray({"far": 0}, {}) is None
    assert stray({"far": "m"}, {"BufferLoad": False}) is None
    # the generator turning the buffer loads back on leaves a kernel no size reaches
    assert stray({"far": "k"}, {"BufferLoad": True}) == (
        "flat loads: the generator derives the kernel with buffer loads"
    )
    # and flat loads nobody asked for would carry no size predicate
    assert stray({"du": 16}, {"BufferLoad": False}) == (
        "flat loads: the generator derives them for a kernel that did not ask"
    )


def test_the_limits_are_those_of_one_buffer_load_kernel_of_the_library():
    from kintsugi.advisor.zeroshot.synth import Synthesis, far_sizes

    def kernel(depth, tile0, tile1, load=True, width=4):
        state = dict(DepthU=depth, MacroTile0=tile0, MacroTile1=tile1, BufferLoad=load)
        state.update(GlobalReadVectorWidthA=width, GlobalReadVectorWidthB=width)
        state.update(AssertFree0ElementMultiple=1, AssertFree1ElementMultiple=1)
        return SimpleNamespace(state=state)

    single = models.Types("S", "S", "S", "S")

    def search(kernels, layout="NN"):
        fake = SimpleNamespace(kernels=kernels, logic_type=_layout(layout), types=single, _far=None)
        fake.load_floor = lambda: Synthesis.load_floor(fake)
        return fake

    # no buffer-load kernel yet: nothing to take the offsets from
    empty = search([kernel(16, 16, 16, load=False)])
    assert Synthesis.load_floor(empty) is None and Synthesis.far_gates(empty) == {}
    # the shallowest kernel has a wide tile and the narrowest tile a deep loop: the floor is
    # one kernel's extents, the narrowest tile first (the store offset grows with it)
    mixed = search([kernel(8, 16, 64), kernel(32, 16, 16), kernel(64, 16, 16, width=1)])
    floor = Synthesis.load_floor(mixed)
    assert (floor["DepthU"], floor["MacroTile0"], floor["MacroTile1"]) == (32, 16, 16)
    assert floor["GlobalReadVectorWidthA"] == 4  # of the kernels with those extents
    limits = Synthesis.far_gates(mixed)
    assert (
        limits
        == far_sizes(floor, _layout("NN"), single)
        == {
            "m": LIMIT // 4 // 32 - 1,
            "k": LIMIT // 4 // 16 - 1,
        }
    )
    assert mixed._far == {"kernel": floor, "above": limits}
    # taken once: a kernel found later does not move the predicates of the earlier ones
    mixed.kernels.append(kernel(4, 16, 16))
    assert Synthesis.far_gates(mixed) == limits
    # flat-load kernels are not what the offsets are taken from
    assert (
        Synthesis.load_floor(search([kernel(4, 16, 16, load=False), kernel(32, 16, 16)])) == floor
    )


# --- the gene ---------------------------------------------------------------------------------------


@needs_generator
def test_buffer_loads_are_a_gene_of_both_families_and_buffer_stores_stay_pinned():
    from kintsugi.advisor.zeroshot import genes
    from kintsugi.advisor.zeroshot.synth import mac_params, mi_params, seed_genomes

    roles = genes.classify()
    assert roles["BufferLoad"] == {"role": "gene", "genes": ["far"], "modes": ["mac", "mi"]}
    assert roles["AssertSizeGreaterThan"]["genes"] == ["far", "gate"]
    assert "BufferLoad" not in genes.MODEL_PINNED
    assert not any("BufferLoad" in names for names in genes._PINNED_FAMILIES.values())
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
        assert space.domains["far"] == (0, "m", "n", "k") and item.default == 0
        assert item.feature and item.confined and item.beside == (("pgr", 1),)
        assert item.parameters == ("BufferLoad", "AssertSizeGreaterThan")
        assert space.moves(item, seed) == ["m", "n", "k"]
        assert space.moves(item, dict(seed, far="n")) == [0, "m", "k"]
        # a seed asks for nothing about its loads: the generator's default
        usual = build(seed)
        assert "BufferLoad" not in usual and build(dict(seed, far=0)) == usual
        for size in genes.FAR_SIZES:
            assert build(dict(seed, far=size)) == dict(usual, BufferLoad=False)
        # the derived field shows flat loads, not the size they are for
        assert space.read(item, {"BufferLoad": True}, "m") == 0 == space.read(item, {}, "k")
        assert space.read(item, {"BufferLoad": False}, "k") == "k"
        # flat loads no size was asked for read as what the field says, not as the default
        assert space.read(item, {"BufferLoad": False}) is False
        assert space.read(item, {"BufferLoad": False}, 0) is False
        assert space.departures(seed) == space.departures(dict(seed, far="m")) - 1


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
    assert mi.domains["far"] == (0, "m", "n", "k") and "far" in mi.active()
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
    asked = [dict(parents[0], far="m", pgr=1), dict(parents[0], far="k", pgr=1), parents[0]]
    certificates = _generator(False)(asked)
    for genome, certificate in zip(asked, certificates):
        certificate.genome_compact = genome
    certificates[1].state["BufferLoad"] = True  # as if the generator had turned them back on
    assert mi.usage(certificates)["far"] == {
        "requested": {"0": 1, "k": 1, "m": 1},
        "derived": {"0": 2, "m": 1},
    }
    certificates[2].state["BufferLoad"] = False  # and off where none was asked
    assert mi.usage(certificates)["far"]["derived"] == {"0": 1, "False": 1, "m": 1}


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
def test_the_family_holds_the_smallest_kernel_and_its_narrow_form_for_each_size():
    from kintsugi.advisor.zeroshot import genes
    from kintsugi.advisor.zeroshot.synth import Synthesis

    def certificate(genome):
        state = dict(DepthU=genome["du"], BufferLoad=True)
        state.update(MacroTile0=16 * genome["wt0"] * genome["wg0"])
        state.update(MacroTile1=16 * genome["wt1"] * genome["wg1"])
        state.update(GlobalReadVectorWidthA=genome["grvw"] or 4, GlobalReadVectorWidthB=4)
        return SimpleNamespace(state=state, genome_compact=genome)

    def search(bias):
        space = _probed(genes, "mi", bias)
        if not bias:
            space.domains["far"] = (0, "m", "k")  # as open_space leaves it for NN
        kernels = [certificate(genome) for genome in space.seeds()[::7]]
        fake = SimpleNamespace(space=space, kernels=kernels, logic_type=_layout("NN"), _far=None)
        fake.types = models.Types("S", "S", "S", "S")
        fake.load_floor = lambda: Synthesis.load_floor(fake)
        fake.far_gates = lambda: Synthesis.far_gates(fake)
        fake.floor_parents = lambda: Synthesis.floor_parents(fake)
        return fake, [kernel.genome_compact for kernel in kernels]

    fake, parents = search(bias=False)
    seeded = Synthesis.feature_seeds(fake)
    floor = fake._far["kernel"]
    assert (floor["DepthU"], floor["MacroTile0"], floor["MacroTile1"]) == (16, 16, 16)
    # the kernel the size predicates are taken from, with its wide and its narrowest read,
    # is a flat-load parent of each size: what the smallest tile stores, a flat-load kernel
    # of either size stores
    tile = lambda g: (g["wt0"], g["wt1"], g["wg0"], g["wg1"], g["du"])  # noqa: E731
    smallest = [
        genome for genome in seeded if genome.get("far") and tile(genome) == (1,) * 4 + (16,)
    ]
    assert sorted((g["far"], g["grvw"]) for g in smallest) == [
        ("k", 0),
        ("k", 1),
        ("m", 0),
        ("m", 1),
    ]
    assert all(genome["pgr"] == 1 for genome in seeded if genome.get("far"))
    usual = fake.space.feature_seeds(parents)
    assert seeded[: len(usual)] == usual and len(seeded) == len(usual) + 2
    # a target that takes no flat loads is seeded as its space says, and asks for no floor
    fake, parents = search(bias=True)
    assert Synthesis.feature_seeds(fake) == fake.space.feature_seeds(parents)
    assert fake._far is None


# --- vector libraries: arithmetic-intensity bands ---------------------------------------------------


def _vector_search(kernels, train, efficiency, validation, validation_efficiency, admitted):
    """A stand-in for a vector synthesis at its band choice: ``kernels`` are frontier genomes,
    sizes carry their intensity, and the runtime launches the first admitted member."""
    size = lambda ai: {"m": 1, "n": 1, "k": 1, "batch": 1, "ai": ai}  # noqa: E731
    fake = SimpleNamespace(
        kernels=[SimpleNamespace(genome_compact=genome) for genome in kernels],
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
        [low, high, dict(low, far="m")],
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
        [low, dict(low, far="m")],
        train=[1, 2, 3, 4],
        efficiency=[[1, 0, 0, 0], [0, 1, 1, 1]],
        validation=[1, 2],
        validation_efficiency=[[1, 1], [0, 0]],
        admitted=[[True, False, False, False], [False, True, True, True]],
    )
    found = Synthesis.choose_bands(mostly, [0, 1], E, np.ones(4, dtype=bool))
    assert found["local"] == [0] and found["bands"] == [(-1, -1)] and found["beyond"] == [1]
    # and a frontier of far kernels alone has nothing to band
    only, E = _vector_search([dict(low, far="m")], [1, 2], [[1, 1]], [1], [[1]], np.ones((1, 2)))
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
    from kintsugi.advisor.zeroshot import synth

    search = synth.Synthesis(arch, label, layout, progress=lambda _m: None, **options)
    search.choose_mode()
    search.make_sizes()
    return search, search.open_space(references)


def _library(record):
    """``(header, solutions)`` of the logic file a synthesis wrote."""
    import yaml

    document = yaml.safe_load(Path(record["logic_file"]).read_text())
    if isinstance(document, list):
        return document[4], document[5]
    return document["ProblemType"], document["Solutions"]


@needs_generator
@needs_scorer
def test_gfx950_fp64_kernels_take_flat_loads_for_the_sizes_past_their_offsets():
    if not _has_profile("gfx950"):
        pytest.skip("the scorer has no gfx950 profile")
    from kintsugi.advisor.zeroshot import synth

    search, record = _opened("gfx950", "f64->f64/f64", "NN")
    assert search.epilogue is False  # the kernel writer refuses the epilogue of fp64: no bias
    entry = record["genes"]["far"]
    assert entry["searched"] and entry["domain"] == [0, "m", "k"]  # M leads A and K leads B
    for size in ("m", "k"):
        probe = entry["probe"][size]
        assert probe["status"] == "legal" and probe["beside"] == {"pgr": 1}
        assert "PrefetchGlobalRead" in probe["alone"]
    # a part of the seed grid, with every seed of the narrowest read: buffer-load kernels only
    seeds = search.placed(search.space.seeded(synth.seed_genomes(search.mode)))
    search.add(seeds[::4] + [genome for genome in seeds if genome["grvw"] == 1])
    usual = list(search.kernels)
    assert usual and all(kernel.state["BufferLoad"] is True for kernel in usual)
    # the flat-load family on them: each kernel is for one size, above the limit of the
    # smallest buffer-load kernel
    rows = search.add([genome for genome in search.feature_seeds() if genome.get("far")])
    flat = [search.kernels[row] for row in rows]
    limits, floor = search.far_gates(), search.load_floor()
    assert limits == synth.far_sizes(floor, search.logic_type, search.types)
    assert set(limits) == {"m", "k"}
    assert any(all(k.state[name] == floor[name] for name in synth.TILE_EXTENTS) for k in usual)
    assert {kernel.genome_compact["far"] for kernel in flat} == {"m", "k"}
    for kernel in flat:
        state, size = kernel.state, kernel.genome_compact["far"]
        assert state["BufferLoad"] is False and state["BufferStore"] is True
        assert state["PrefetchGlobalRead"] == 1 and not state["DirectToLds"]
        assert models._sizes(state["AssertSizeGreaterThan"]) == {
            synth.SIZE_INDEX[size]: limits[size]
        }
    # a narrow read below the limit of its own size serves nothing: not derived
    narrow = [kernel for kernel in flat if kernel.genome_compact["grvw"]]
    assert narrow and {kernel.genome_compact["far"] for kernel in narrow} == {"k"}
    dead = f"flat loads: no m is above {limits['m']} and below a narrow read"
    assert search.refusals[dead] >= 1

    def refusals(kernels, **sizes):
        problem = dict({"m": 64, "n": 6, "k": 64, "batch": 1}, **sizes)
        return [
            models.not_applicable(search._stored(k), problem, search.types, search.logic_type)
            for k in kernels
        ]

    of = lambda size: [k for k in flat if k.genome_compact["far"] == size]  # noqa: E731
    # one past A's limit: no buffer-load kernel addresses A, a flat-load kernel for M serves
    assert all(why is not None for why in refusals(usual, m=limits["m"] + 1))
    assert "BufferLoadOffsetLimitCheck A" in refusals(usual, m=limits["m"] + 1)
    assert None in refusals(of("m"), m=limits["m"] + 1)
    # at the limit the buffer-load kernels serve, and no flat-load kernel is admitted
    assert None in refusals(usual, m=limits["m"])
    assert set(refusals(of("m"), m=limits["m"])) == {f"AssertSizeGreaterThan 0>{limits['m']}"}
    # past B's limit with M of 1 and N of a whole tile: a kernel that is both flat and narrow
    far_b = dict(m=1, n=floor["MacroTile1"], k=limits["k"] + 1)
    assert all(why is not None for why in refusals(usual, **far_b))
    assert "BufferLoadOffsetLimitCheck B" in refusals(usual, **far_b)
    assert None in refusals(narrow, **far_b)
    assert set(refusals(of("k"), **dict(far_b, k=limits["k"]))) <= {
        f"AssertSizeGreaterThan 3>{limits['k']}",
        "AssertAnySizeLessThan",
    }
    # the predicate is one size and the runtime's a product: with N below the tile a
    # buffer-load kernel still addresses B there, and both kinds are admitted
    assert None in refusals(usual, **dict(far_b, n=6)) and None in refusals(
        narrow, **dict(far_b, n=6)
    )
    # Origami scores a flat-load kernel where it is admitted
    far = [
        {"m": limits["m"] + 1, "n": 6, "k": 64, "batch": 1, "stratum": "probe"},
        dict(far_b, batch=1, stratum="probe"),
    ]
    _latency, admitted, utility = search._utility(flat, search._annotate(far))
    assert admitted.any(axis=0).all() and (utility[admitted] > 0).all()
    assert not admitted[[k.genome_compact["far"] == "k" for k in flat], 0].any()
    # buffer stores stay: the generator refuses a kernel without them, in these words
    report = search.audit_pins(names={"BufferStore"})
    assert report["BufferStore"]["False"]["verdict"] == "refused"
    assert "GlobalSplitU requires BufferStore" in report["BufferStore"]["False"]["reason"]


@needs_generator
@needs_scorer
def test_a_library_published_with_a_bias_keeps_it_and_holds_no_flat_load_kernel(tmp_path):
    if not _has_profile("gfx950"):
        pytest.skip("the scorer has no gfx950 profile")
    from kintsugi.advisor.zeroshot import synth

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
    # the search's own problem type takes flat loads; the published one refuses them, and
    # the census says so in TensileLite's words
    entry = record["genes"]["genes"]["far"]
    assert entry["searched"] is False and entry["domain"] == [0]
    assert entry["why_not"] == "published with UseBias: TensileLite: " + BIAS
    assert set(entry["probe"]) == {"m", "k"}
    for probe in entry["probe"].values():
        assert probe["status"] == "refused" and probe["reason"] == entry["why_not"]
        assert probe["beside"] == {"pgr": 1} and "PrefetchGlobalRead" in probe["alone"]
    # so no kernel of the search, and none of the library, has flat loads
    usage = record["genes"]["usage"]
    for part in ("legal", "selected"):
        assert set(usage[part]["far"]["requested"]) == set(usage[part]["far"]["derived"]) == {"0"}
    assert not any(kernel["genome"].get("far") for kernel in record["kernels"])
    assert all(solution.get("BufferLoad", True) is True for solution in solutions)


@needs_generator
@needs_scorer
def test_a_written_vector_library_holds_banded_and_far_kernels(tmp_path):
    from kintsugi.advisor import library
    from kintsugi.advisor.zeroshot import synth

    search, record = _opened("gfx1201", "f64->f64/f64", "NT")
    assert search.mode == "mac" and record["genes"]["far"]["domain"] == [0, "m", "n"]
    seeds = search.placed(search.space.seeded(synth.seed_genomes("mac")))
    usual = search.add(seeds[::12])[:2]
    assert len(usual) == 2
    beyond = search.add([genome for genome in search.feature_seeds() if genome.get("far")][:6])
    assert beyond and all(search.kernels[row].state["BufferLoad"] is False for row in beyond)
    # two buffer-load kernels with a band each, and a far kernel beside them
    search.bands = {usual[0]: (-1, 4.0), usual[1]: (4.0, -1)}
    target, data, logic, _uids = search.write([*usual, beyond[0]], tmp_path)
    first, second, far = logic["Solutions"]
    assert first["AssertAILessThanEqual"] == 4.0 and second["AssertAIGreaterThanEqual"] == 4.0
    # the far kernel keeps its own size predicate and gets no band
    assert not any(name.startswith("AssertAI") for name in far)
    assert far["BufferLoad"] is False and far["AssertSizeGreaterThan"]
    assert first.get("BufferLoad", True) is True and second.get("BufferLoad", True) is True
    # TensileLite's loader takes the file with both kinds of kernel in it
    staged = tmp_path / target.name
    staged.write_bytes(data)
    verdict = library.validate(staged, None, None)
    assert verdict["status"] == "accepted", verdict
