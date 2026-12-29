# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The floor of a zero-shot library: the sizes no kernel TensileLite derives for it can serve
leave its size domain, by the generator's own answers, and nothing else changes."""

import json
from types import SimpleNamespace

import pytest
from kintsugi.advisor import models
from kintsugi.advisor.zeroshot import coverage, floor, mx, oracle, shapes, synth

from .advisor_cases import needs_generator
from .test_zeroshot import needs_scorer

A, B = floor.READS
NT = {"TransposeA": False, "TransposeB": True}
DEVICE = {"N_CU": 80, "totalGlobalMem": 16 << 30}
# The generator's words for one 4-bit element (SolutionStructs/Solution.py).
HALF_BYTE = "invalid local write block width (nwcv=1, bpe=0.5, bpr=4, localWriteWidth=0.125)"
NO_FLAT_LOADS = "BufferLoad=0 does not support UseBias due to no suppress no load."
NO_FLAT_STORES = "GlobalSplitU requires BufferStore (flat store workspace addressing not supported)"


def _types(a="F8", b="F4", d="S"):
    return models.Types(a, b, d, "S")


def _floor(kernel=None, problem_type=NT, types=None, **evidence):
    """A floor as ``floor.derive`` records it, around ``kernel``."""
    found = {
        "kernel": dict(
            {
                A: 1,
                B: 2,
                "DepthU": 128,
                "MacroTile0": 16,
                "MacroTile1": 32,
                "BufferLoad": True,
                "BufferStore": True,
                "AssertFree0ElementMultiple": 1,
                "AssertFree1ElementMultiple": 1,
            },
            **(kernel or {}),
        ),
        "problem_type": dict(problem_type),
        "types": vars(types or _types()).copy(),
        "evidence": {
            A: {"narrower": []},
            B: {"narrower": [{"asked": 1, "requests": 27, "refused": {HALF_BYTE: 27}}]},
            "BufferLoad": {"refused": {NO_FLAT_LOADS: 9}},
            "BufferStore": {"refused": {NO_FLAT_STORES: 6}},
            **evidence,
        },
    }
    found["no_kernel"] = floor.no_kernel(found)
    return found


def _domain(found=None, types=None, budget=16 << 30):
    profile = {"N_CU": 80, "totalGlobalMem": budget}
    return shapes.domain("test", types or _types(), profile=profile, floor=found)


@pytest.fixture(autouse=True)
def _no_override(request, monkeypatch):
    """The unit tests name their own budgets; a real synthesis keeps the session's setting."""
    if "ready" not in request.fixturenames:
        monkeypatch.delenv(shapes.MEMORY_SETTING, raising=False)


# --- the one implementation of the offset predicates ------------------------------------------


def test_the_buffer_offset_limit_is_the_predicate_of_the_runtime_model():
    types = models.Types("F8", "F8", "S", "S")
    nn = {"TransposeA": False, "TransposeB": False}
    kernel = {"BufferLoad": True, "BufferStore": True, "MacroTile0": 32, "MacroTile1": 32}
    kernel.update(DepthU=128, GlobalReadVectorWidthA=16, GlobalReadVectorWidthB=16)
    small = {"m": 64, "n": 64, "k": 64, "batch": 1}
    loads = {"m": 92242306, "n": 5, "k": 64, "batch": 1}  # 92242306 * 64 bytes of A
    stores = {"m": 132031048, "n": 12, "k": 32, "batch": 1}  # 132031048 * 12 * 4 bytes of D
    assert models.offset_limit(kernel, small, nn, types) is None
    assert models.offset_limit(kernel, loads, nn, types) == "BufferLoadOffsetLimitCheck A"
    assert models.offset_limit(kernel, stores, nn, types) == "BufferStoreOffsetLimitCheck"
    for size in (small, loads, stores):
        assert models.runtime_predicates(kernel, size, nn, types) == models.offset_limit(
            kernel, size, nn, types
        )
    # The limit holds whatever else the kernel asserts: its leading free size is checked first.
    short = {"m": 8, "n": 5, "k": 1 << 30, "batch": 1}
    refused = models.runtime_predicates(kernel, short, nn, types)
    assert refused == "LeadingFree0SizesGreaterOrEqual 16"
    assert models.offset_limit(kernel, short, nn, types) == "BufferLoadOffsetLimitCheck B"
    assert models.offset_limit(dict(kernel, BufferLoad=False), loads, nn, types) is None


# --- the domain with a floor ------------------------------------------------------------------


def test_a_floor_raises_the_least_size_and_names_the_rule():
    plain, domain = _domain(), _domain(_floor())
    assert shapes.FLOOR not in plain and domain[shapes.FLOOR] == _floor()
    # B is transposed and read two elements at a time: N = 1 has no kernel. A reads one.
    assert [domain["box"][axis][0] for axis in shapes.AXES] == [1, 2, 1, 1]
    size = {"m": 5, "n": 1, "k": 9, "batch": 153}
    assert shapes.outside_reason(size, plain) is None
    assert shapes.outside_reason(size, domain) == "no kernel: LeadingFree1SizesGreaterOrEqual 2"
    assert shapes.outside_reason(dict(size, n=2), domain) is None
    assert shapes.outside_reason(dict(size, m=1, n=2), domain) is None
    # What the API itself refuses keeps its own reason, below the floor or not.
    high = domain["box"]["n"][1]
    assert shapes.outside_reason(dict(size, n=0), domain) == f"n outside [2, {high}]"
    assert shapes.outside_reason(dict(size, n=high + 1), domain) == f"n outside [2, {high}]"
    assert "m outside [1, " in shapes.outside_reason(dict(size, m=0), domain)
    assert "budget" in shapes.outside_reason(dict(size, m=1 << 28, k=1 << 10, batch=1), domain)
    assert "stride" in shapes.outside_reason(dict(size, m=1 << 28, k=1 << 10), domain)
    # Neither operand's leading size is free when A is transposed and B is not.
    tn = _domain(_floor(problem_type={"TransposeA": True, "TransposeB": False}))
    assert [tn["box"][axis][0] for axis in "mn"] == [1, 1]
    assert shapes.outside_reason(size, tn) is None


def test_sizes_beyond_the_offsets_of_the_floor_have_no_kernel():
    plain, domain = _domain(), _domain(_floor())
    cases = {
        # (M * min(DepthU, K)) bytes of A; (N * min(DepthU, K)) / 2 bytes of the transposed B;
        # M * min(MacroTile1, N) * 4 bytes of D.
        (92242306, 6, 50, 1): "BufferLoadOffsetLimitCheck A",
        (2, 70000000, 128, 1): "BufferLoadOffsetLimitCheck B",
        (35264320, 96, 9, 1): "BufferStoreOffsetLimitCheck",
    }
    for size, rule in cases.items():
        shape = dict(zip(shapes.AXES, size))
        assert shapes.outside_reason(shape, plain) is None, size
        assert shapes.outside_reason(shape, domain) == f"no kernel: {rule}", size
        assert shapes.no_kernel_reason(shape, domain[shapes.FLOOR]) == rule
    # A kernel without buffer loads has no load limit; the store limit of D still holds.
    flat = _domain(_floor({"BufferLoad": False}))
    reasons = [shapes.outside_reason(dict(zip(shapes.AXES, size)), flat) for size in cases]
    assert reasons == [None, None, "no kernel: BufferStoreOffsetLimitCheck"]
    # The box is the projection of what is left: with N at its least value of 2, M ends at
    # the store offset of D (M * 2 * 4 bytes).
    assert plain["box"]["m"][1] > domain["box"]["m"][1] == (0xFFFFF000 - 1) // 8
    for axis in shapes.AXES:
        low, high = domain["box"][axis]
        corner = {a: domain["box"][a][0] for a in shapes.AXES}
        assert shapes.outside_reason(dict(corner, **{axis: high}), domain) is None
        if high < shapes.INDEX_MAX and axis != "batch":
            assert shapes.outside_reason(dict(corner, **{axis: high + 1}), domain)


def test_a_recorded_floor_decides_from_its_json_alone():
    domain = _domain(_floor())
    recorded = json.loads(json.dumps(domain))
    assert recorded == domain
    sample = shapes.sobol(256, 9, domain) + shapes.boundary_strata(9, 8, domain)
    assert sample == shapes.sobol(256, 9, recorded) + shapes.boundary_strata(9, 8, recorded)
    for size in ((5, 1, 9, 153), (92242306, 6, 50, 1), (35264320, 96, 9, 1), (7, 3, 11, 2)):
        shape = dict(zip(shapes.AXES, size))
        assert shapes.outside_reason(shape, recorded) == shapes.outside_reason(shape, domain)
    # The caps of a challenge keep the floor and start from its least sizes.
    capped = shapes.capped(recorded, max_mnk=1 << 40, max_elements=1 << 30)
    assert capped[shapes.FLOOR] == domain[shapes.FLOOR] and capped["box"]["n"][0] == 2
    assert all(s["n"] >= 2 for s in shapes.sobol(64, 5, capped))
    with pytest.raises(ValueError, match="cannot hold a 1x2x1 GEMM"):
        shapes.capped(recorded, max_elements=4)


def test_a_floor_that_asserts_nothing_changes_no_sample():
    """A library whose kernels read one element and need neither buffer keeps today's domain
    byte for byte: no key, the same Sobol and Halton draws in every split."""
    plain = _domain()
    empty = _floor({A: 1, B: 1, "BufferLoad": False, "BufferStore": False})
    assert empty["no_kernel"] == []
    for found in (None, {}, empty):
        domain = _domain(found)
        assert domain == plain and json.dumps(domain) == json.dumps(plain)
        assert shapes.floored(plain, found) is plain
    excluded, same = {}, {}
    assert synth.split_sizes(11, _domain(empty), excluded) == synth.split_sizes(11, plain, same)
    assert excluded == same
    # A wide read of an operand whose leading size is not free asserts nothing either.
    nn = _floor({A: 1, B: 16, "BufferLoad": False, "BufferStore": False}, {"TransposeB": False})
    assert _domain(nn) == plain


def test_every_stratum_is_kept_and_starts_at_the_least_size():
    """Raising a lower bound drops no stratum: one whose literal corner is below the bound is
    drawn from the bound, and a tiny value below it is named and passed over."""
    found = _floor({A: 4, B: 2})
    plain, domain = _domain(budget=1 << 50), _domain(found, budget=1 << 50)
    assert [domain["box"][axis][0] for axis in "mn"] == [4, 2]
    before, after = {}, {}
    old = shapes.boundary_strata(3, 32, plain, excluded=before)
    new = shapes.boundary_strata(3, 32, domain, excluded=after)
    assert not before
    assert {s["stratum"] for s in new} == {s["stratum"] for s in old} == set(shapes.STRATA)
    counts = lambda sample: {  # noqa: E731
        name: sum(1 for s in sample if s["stratum"] == name) for name in shapes.STRATA
    }
    assert counts(new) == counts(old)
    assert all(shapes.outside_reason(s, domain) is None for s in new)
    assert min(s["m"] for s in new) == 4 and min(s["n"] for s in new) == 2
    assert min(s["m"] for s in old) == 1 and min(s["n"] for s in old) == 1
    # Each tiny value below the bound is named with the rule; the others keep their place.
    rule = "no kernel: LeadingFree{}SizesGreaterOrEqual {}"
    assert after == {
        "tiny_m = 1": rule.format(0, 4),
        "tiny_m = 2": rule.format(0, 4),
        "tiny_m = 3": rule.format(0, 4),
        "tiny_n = 1": rule.format(1, 2),
    }
    tiny = (1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33)
    for axis, least in (("m", 4), ("n", 2)):
        values = {s[axis] for s in new if s["stratum"] == f"tiny_{axis}"}
        assert values == {value for value in tiny if value >= least}
    # A value keeps the draws of its own place in the list.
    partners = lambda sample, value: [  # noqa: E731
        shapes.key(s) for s in sample if s["stratum"] == "tiny_n" and s["n"] == value
    ]
    assert partners(new, 33)[:2] == partners(old, 33)[:2]
    # Strata whose literal corner has M or N of 1 start at the bound instead.
    low = ("long_k", "skinny_m", "skinny_n", "large_k", "large_batch", "batch_saturation")
    assert any(s["m"] < 4 or s["n"] < 2 for s in old if s["stratum"] in low)
    for name in low:
        assert all(s["m"] >= 4 and s["n"] >= 2 for s in new if s["stratum"] == name), name
    # Fewer draws than tiny values: the first values that are left get them.
    few = shapes.boundary_strata(3, 4, domain)
    assert sorted(s["n"] for s in few if s["stratum"] == "tiny_n") == [2, 3, 4, 5]
    assert sorted(s["m"] for s in few if s["stratum"] == "tiny_m") == [4, 5, 7, 8]


def test_draws_and_local_neighbours_stay_above_the_least_size():
    domain = _domain(_floor({A: 4, B: 2}))
    sample = shapes.sobol(512, 7, domain)
    assert min(s["m"] for s in sample) >= 4 and min(s["n"] for s in sample) >= 2
    assert min(s["n"] for s in sample) < 4 < 64 < max(s["n"] for s in sample)
    assert all(shapes.outside_reason(s, domain) is None for s in sample)
    base = {"m": 4, "n": 2, "k": 3, "batch": 2}
    near = list(shapes.refinements(base, domain))
    assert all(shapes.outside_reason(s, domain) is None for s in near)
    assert {s["m"] for s in near} >= {4, 5} and min(s["n"] for s in near) == 2
    # Beside a size at an offset limit the neighbours stop at the limit.
    far = {"m": 30000000, "n": 96, "k": 9, "batch": 1}  # 30000000 * 32 * 4 bytes of D
    assert shapes.outside_reason(far, domain) is None
    near = list(shapes.refinements(far, domain))
    assert all(shapes.outside_reason(s, domain) is None for s in near)
    assert max(s["m"] for s in near) == (0xFFFFF000 - 1) // (32 * 4)


def test_a_floor_that_leaves_no_size_is_an_error():
    types = _types(d="Z")
    assert _domain(types=types, budget=64)["box"]["n"] == [1, 3]
    # A read of 32 elements of B needs 32 columns of D, and 64 bytes hold three.
    with pytest.raises(ValueError, match="leaves no size in the domain"):
        _domain(_floor({B: 32}, types=types), types=types, budget=64)


def test_the_sizes_left_out_are_listed_with_the_generators_words():
    found = _floor()
    assert found["no_kernel"] == [
        {
            "sizes": "N < 2",
            "rule": "LeadingFree1SizesGreaterOrEqual 2",
            "why": HALF_BYTE,
            "api": "accepted",
        },
        {
            "sizes": "A or B beyond the 32-bit buffer load offsets of the shallowest loop "
            "(DepthU 128) and the smallest macro tile (16 x 32)",
            "rule": "BufferLoadOffsetLimitCheck",
            "why": NO_FLAT_LOADS,
            "api": "accepted",
        },
        {
            "sizes": "D beyond the 32-bit buffer store offset of the smallest macro tile "
            "(MacroTile1 32)",
            "rule": "BufferStoreOffsetLimitCheck",
            "why": NO_FLAT_STORES,
            "api": "accepted",
        },
    ]
    flat = _floor({B: 1, "BufferLoad": False})
    assert [item["rule"] for item in flat["no_kernel"]] == ["BufferStoreOffsetLimitCheck"]


# --- asking the generator ---------------------------------------------------------------------


class Generator:
    """A stand-in for TensileLite: it answers each request by rules of its own, in its own
    words, and counts what it was asked. Requests are the genomes with the parameters set."""

    problem_name = "Cijk_fake"
    facts = {"wave32": False}

    def __init__(self, **rules):
        self.rules = dict(
            depth=128,  # the instruction sums 128 K per call
            tile1=32,  # one 4-bit element per lane is no read
            reads={A: (8, ()), B: (16, (1, 3, 6))},  # (default width, widths refused)
            loads=NO_FLAT_LOADS,
            stores="kept",
        )
        self.rules.update(rules)
        self.asked = []

    def derive_many(self, requests):
        self.asked += requests
        return [self._derive(request) for request in requests]

    def _derive(self, request):
        why = self._refusal(request)
        if why:
            return oracle.Certificate(request, False, [why])
        state = {
            "DepthU": request["du"],
            "MacroTile0": 16 * request["wt0"] * request["wg0"],
            "MacroTile1": 16 * request["wt1"] * request["wg1"],
            "BufferLoad": request.get("BufferLoad", True),
            # Asked for flat stores of an unsplit kernel, the generator turns them back on.
            "BufferStore": request.get("BufferStore", True) or self.rules["stores"] == "kept",
            "AssertFree0ElementMultiple": 1,
            "AssertFree1ElementMultiple": 1,
        }
        for name, (default, _) in self.rules["reads"].items():
            state[name] = request.get(name, default)
        return oracle.Certificate(request, True, [], state, None, json.dumps(state))

    def _refusal(self, request):
        rules = self.rules
        if request["du"] % rules["depth"]:
            return "LoopIters need to greater than 0"
        if 16 * request["wt1"] * request["wg1"] < rules["tile1"]:
            return "Could not find valid memory instruction for operation=LocalRead"
        for name, (_, refused) in rules["reads"].items():
            if request.get(name) in refused:
                return HALF_BYTE if request[name] == 1 else f"{name} {request[name]} is odd"
        if request.get("BufferLoad") is False and rules["loads"]:
            return rules["loads"]
        if request.get("BufferStore") is False and rules["stores"] != "kept":
            if rules["stores"] and (request.get("sk") or request.get("GlobalSplitU") != 1):
                return rules["stores"]
        return None


def _search(generator, layout=NT, types=None, pins=None):
    """What ``floor.derive`` reads of a synthesis, over ``generator``."""
    pins = dict(pins or {})
    return SimpleNamespace(
        mode="mi",
        arch=None,
        instruction=[16, 16, 128, 1],
        oracle=generator,
        logic_type=dict(layout),
        types=types or _types(),
        params=lambda genomes, instruction: [dict(genome, **pins) for genome in genomes],
    )


PROBE = dict(wt0=2, wt1=2, wg0=2, wg1=2, du=256, pgr=2, lds1=0, sk=0)


@needs_generator
def test_the_floor_is_what_the_generator_derives_and_says():
    generator = Generator()
    found = floor.derive(_search(generator, pins={B: 16}), [PROBE])
    assert found["kernel"] == {
        A: 1,
        B: 2,
        "DepthU": 128,
        "MacroTile0": 16,
        "MacroTile1": 32,
        "BufferLoad": True,
        "BufferStore": True,
        "AssertFree0ElementMultiple": 1,
        "AssertFree1ElementMultiple": 1,
    }
    assert found["problem_type"] == NT and found["types"] == vars(_types())
    evidence = found["evidence"]
    # A reads one element at once; B is refused at one and derived at two, as asked.
    assert evidence[A]["default"] == 8 and evidence[A]["narrower"][0]["derived_with"] == {A: 1}
    one, two = evidence[B]["narrower"]
    assert one["asked"] == 1 and list(one["refused"]) == [HALF_BYTE]
    assert two["asked"] == 2 and two["derived_with"] == {B: 2}
    # Every registry depth below 128 was asked and refused in the generator's words.
    asked = {request["du"] for request in generator.asked}
    assert set(range(2, 128)) <= asked and evidence["DepthU"]["derived_at"] == 128
    assert list(evidence["DepthU"]["refused"]) == ["LoopIters need to greater than 0"]
    # The smaller tile of side 1 was asked beside every partner, also with the narrow reads.
    assert evidence["MacroTile0"]["derived_at"] == 1
    assert evidence["MacroTile1"]["derived_at"] == 2
    assert "LocalRead" in next(iter(evidence["MacroTile1"]["refused"]))
    narrow = evidence["MacroTile1"]["with_narrow_reads"]
    assert len(narrow) == 2 and not any("derived_at" in entry for entry in narrow)
    # Flat loads are refused; flat stores come back on, which is no kernel without them.
    assert evidence["BufferLoad"]["refused"] == {NO_FLAT_LOADS: 6}
    assert evidence["BufferLoad"]["asked_of"] == "Cijk_fake"
    assert evidence["BufferStore"]["kept_on"] == 6 and not evidence["BufferStore"]["refused"]
    assert {r.get("pgr") for r in generator.asked if r.get("BufferLoad") is False} == {0, 1, 2}
    assert [item["rule"] for item in found["no_kernel"]] == [
        "LeadingFree1SizesGreaterOrEqual 2",
        "BufferLoadOffsetLimitCheck",
        "BufferStoreOffsetLimitCheck",
    ]
    assert found["no_kernel"][0]["why"] == HALF_BYTE
    assert json.loads(json.dumps(found)) == found
    # Asked again, the generator is asked the same and the floor is the same.
    again = Generator()
    assert floor.derive(_search(again, pins={B: 16}), [PROBE]) == found
    assert again.asked == generator.asked and evidence["requests"] == len(generator.asked)
    domain = _domain(found)
    assert domain["box"]["n"][0] == 2 and domain["box"]["m"][0] == 1
    size = {"m": 583, "n": 1, "k": 66, "batch": 281}
    assert shapes.outside_reason(size, domain) == "no kernel: LeadingFree1SizesGreaterOrEqual 2"


@needs_generator
def test_a_buffer_the_generator_derives_off_bounds_nothing():
    plain = Generator(loads=None, stores=None, reads={A: (8, ()), B: (8, ())}, tile1=16, depth=4)
    found = floor.derive(_search(plain), [dict(PROBE, du=32)])
    assert found["kernel"]["BufferLoad"] is False and found["kernel"]["BufferStore"] is False
    assert found["evidence"]["BufferLoad"]["derived_off_with"] == {"BufferLoad": False}
    assert found["kernel"]["DepthU"] == 4 and found["evidence"]["DepthU"]["derived_at"] == 4
    assert [found["kernel"][name] for name in (A, B, "MacroTile0", "MacroTile1")] == [1, 1, 16, 16]
    assert found["no_kernel"] == [] and _domain(found) == _domain()
    # Flat stores need an unsplit kernel that is not persistent: asked beside each.
    split = Generator(loads=None, stores=NO_FLAT_STORES, tile1=16)
    found = floor.derive(_search(split), [PROBE])
    assert found["kernel"]["BufferStore"] is False
    assert found["evidence"]["BufferStore"]["derived_off_with"] == {
        "BufferStore": False,
        "GlobalSplitU": 1,
    }
    stores = [r for r in split.asked if r.get("BufferStore") is False]
    assert {(r.get("GlobalSplitU"), r["sk"]) for r in stores} == {(None, 0), (1, 0)}
    # The buffers are asked of the problem type the library is published with.
    published = Generator()
    published.problem_name = "Cijk_fake_Bias"
    found = floor.derive(_search(Generator(loads=None, stores=None)), [PROBE], published)
    assert found["kernel"]["BufferLoad"] is True and found["kernel"]["BufferStore"] is True
    assert found["evidence"]["BufferLoad"]["asked_of"] == "Cijk_fake_Bias"
    assert published.asked and all(
        request.get("BufferLoad") is False or request.get("BufferStore") is False
        for request in published.asked
    )
    again = floor.buffers(_search(Generator(loads=None, stores=None)), [PROBE], published)
    assert again == {"BufferLoad": False, "BufferStore": False}


@needs_generator
def test_no_legal_reference_kernel_is_no_floor(monkeypatch):
    """A library whose every kernel the generator refuses has nothing to bound: no floor is
    invented, and its domain stays as it was."""
    refuses = Generator(depth=1 << 20)
    assert floor.derive(_search(refuses), [PROBE, dict(PROBE, du=512)]) is None
    assert len(refuses.asked) == 2
    # A side whose smaller tiles could not all be asked claims nothing.
    monkeypatch.setattr(floor, "TILE_REQUESTS", 4)
    found = floor.derive(_search(Generator()), [PROBE])
    assert found["kernel"]["MacroTile1"] == 1 and found["kernel"]["MacroTile0"] == 16
    assert found["evidence"]["MacroTile1"]["cut_short_at"] == 1


def test_a_kernel_below_the_floor_is_a_breach():
    found = _floor()
    kernel = dict(found["kernel"])
    assert floor.breaches(found, [kernel, dict(kernel, DepthU=256, MacroTile1=64)]) == []
    assert floor.breaches(found, [dict(kernel, DepthU=64), dict(kernel, DepthU=32)]) == [
        "a derived kernel has DepthU 32, below the floor's 128"
    ]
    below = dict(kernel, BufferLoad=False, MacroTile1=16)
    below[B] = 1
    assert floor.breaches(found, [below]) == [
        "a derived kernel has BufferLoad False, below the floor's True",
        f"a derived kernel has {B} 1, below the floor's 2",
        "a derived kernel has MacroTile1 16, below the floor's 32",
    ]
    # A larger element multiple undoes the pointer shift the floor counts for B.
    lattice = dict(kernel, AssertFree1ElementMultiple=32)
    assert floor.breaches(found, [lattice]) == [
        "a derived kernel has AssertFree1ElementMultiple 32, above the floor's 1"
    ]
    assert floor.breaches(found, [dict(kernel, AssertFree0ElementMultiple=32)]) == []


# --- the synthesis ----------------------------------------------------------------------------


def _bare(found=False, mode="mi"):
    search = object.__new__(synth.Synthesis)
    search.types, search.mode, search._floor = _types(), mode, found
    search.seed, search.kernels = 11, []
    search.domain = shapes.domain("test", search.types, profile=DEVICE)
    search._annotate = lambda found: found
    return search


def test_the_sizes_of_a_synthesis_are_drawn_from_the_floored_domain():
    plain, search = _bare(None), _bare(_floor())
    plain.make_sizes()
    search.make_sizes()
    assert shapes.FLOOR not in plain.domain and search.domain[shapes.FLOOR] == _floor()
    for name in ("train", "heldout", "validation", "final_test"):
        sizes = getattr(search, name)
        assert sizes and all(shapes.outside_reason(s, search.domain) is None for s in sizes)
        assert min(s["n"] for s in sizes) >= 2
        assert any(s["n"] == 1 for s in getattr(plain, name))
    assert search.excluded_strata["tiny_n = 1"].startswith("no kernel: LeadingFree1")
    assert "tiny_n = 1" not in plain.excluded_strata
    # Before the mode is chosen nothing is asked, and nothing is left out.
    early = _bare(mode=None)
    assert early.kernel_floor() is None and not early.derives_without("BufferLoad")
    early.make_sizes()
    assert early.domain == plain.domain and early.train == plain.train


def test_narrow_read_seeds_ask_for_the_floors_width():
    search = _bare()
    a, b = synth.READ_WIDTHS
    assert search.narrow_reads(1) == {a: 1, b: 2}  # whole bytes, before the floor is asked
    search._floor = _floor({A: 1, B: 4})
    assert search.narrow_reads(1) == {a: 1, b: 4} and search.narrow_reads(8) == {a: 8, b: 8}
    # An operand the floor says nothing of keeps the whole-byte rule.
    nn = _floor(problem_type={"TransposeA": False, "TransposeB": False})
    del nn["kernel"][B]
    search._floor = nn
    assert search.narrow_reads(1) == {a: 1, b: 2}
    search._floor = None
    assert search.narrow_reads(3) == {a: 3, b: 4}


def test_the_seed_family_reads_the_probe_the_domain_rests_on():
    search = _bare(_floor())
    assert not search.derives_without("BufferLoad") and not search.derives_without("BufferStore")
    search._floor = _floor({"BufferLoad": False})
    assert search.derives_without("BufferLoad") and not search.derives_without("BufferStore")
    search._floor = None  # no legal reference kernel: nothing is known to derive
    assert not search.derives_without("BufferLoad")
    assert search.floor_breaches() == [] and search.floor_drift(SimpleNamespace()) is None


@needs_generator
def test_a_published_type_that_answers_otherwise_fails_the_certificate():
    found = _floor()
    found["evidence"]["references"] = [PROBE]
    found["evidence"]["BufferLoad"]["asked_of"] = "Cijk_fake_Bias"
    search = _bare(found)
    search.arch, search.instruction = None, [16, 16, 128, 1]
    search.logic_type = dict(NT)
    search.oracle = Generator()
    search.params = lambda genomes, instruction: [dict(genome) for genome in genomes]
    same = Generator()
    same.problem_name = "Cijk_fake_Bias"
    assert search.floor_drift(same) is None and not same.asked
    # Another type that answers as the floor does is no drift; one that derives flat loads is.
    assert search.floor_drift(Generator()) is None
    drift = search.floor_drift(Generator(loads=None))
    assert "asked of Cijk_fake_Bias" in drift and "BufferLoad" in drift
    assert "BufferStore" not in drift.split("otherwise for")[1]
    search.kernels = [SimpleNamespace(state=dict(found["kernel"], DepthU=64))]
    assert search.floor_breaches() == ["a derived kernel has DepthU 64, below the floor's 128"]


def test_the_job_names_the_sizes_without_a_kernel():
    from kintsugi.advisor.zeroshot import driver

    found = _floor()
    record = {
        "type": "f8xfp4->f32/f32",
        "layout": "NT",
        "outcome": "accepted",
        "certificate": {"passes": True, "domain": _domain(found)},
    }
    row = driver._summary(record)
    assert row["no_kernel"] == found["no_kernel"]
    plain = driver._summary(dict(record, layout="NN", certificate={"domain": _domain()}))
    assert plain["no_kernel"] is None
    failed = dict(row, layout="TT", outcome="failed")
    listed = coverage.no_kernel([row, plain, failed, dict(row, mx="case id")])
    assert listed == [
        {"type": "f8xfp4->f32/f32", "layout": "NT", "sizes": found["no_kernel"]},
        {"type": "f8xfp4->f32/f32", "layout": "NT", "mx": "case id", "sizes": found["no_kernel"]},
    ]
    # Information only: a job is judged as before.
    assert (
        driver.verdict({"libraries": [row]})["reasons"]
        == driver.verdict({"libraries": [dict(row, no_kernel=None)]})["reasons"]
    )


# --- the generator itself ---------------------------------------------------------------------

NT_CASE = "f8xfp4->f32/f32 NT none+none column/column"
NN_CASE = "f8->f32/f32 NN none+VEC32_UE8M0 column/column"


@pytest.fixture(scope="module")
def ready():
    """Skip the tests of an architecture the local ROCm compiler cannot assemble for."""
    seen = {}

    def check(arch):
        if arch not in seen:
            try:
                coverage.preflight(arch)
                seen[arch] = None
            except coverage.CoverageError as error:
                seen[arch] = str(error)
        if seen[arch]:
            pytest.skip(f"no {arch} toolchain here: {seen[arch]}")

    return check


def _asked(arch, case_id):
    """The synthesis of an MX case with its mode chosen and its floor asked."""
    wanted = mx.parse_id(case_id)
    plan = mx.plan(arch, wanted)
    assert plan, mx.verdict(arch, wanted)["reason"]
    search = synth.Synthesis(arch, wanted.label, wanted.layout, mx=plan, progress=lambda _m: None)
    assert search.choose_mode()["mode"] == "mi"
    return search, search.kernel_floor()


@needs_generator
@needs_scorer
def test_tensilelite_has_no_kernel_for_one_4_bit_element_of_a_transposed_b(ready):
    ready("gfx950")
    search, found = _asked("gfx950", NT_CASE)
    kernel, evidence = found["kernel"], found["evidence"]
    assert found["problem_type"] == NT
    # A is 8-bit and read one element at a time; B is 4-bit: one element is refused, two derive.
    assert kernel[A] == 1 and kernel[B] == 2
    one = evidence[B]["narrower"][0]
    assert one["asked"] == 1 and any(why.startswith(HALF_BYTE) for why in one["refused"])
    assert evidence[B]["narrower"][-1]["derived_with"][B] == 2
    first = found["no_kernel"][0]
    assert first["sizes"] == "N < 2" and first["rule"] == "LeadingFree1SizesGreaterOrEqual 2"
    assert first["why"].startswith(HALF_BYTE) and first["api"] == "accepted"
    # The library is built with the default epilogue: TensileLite refuses flat loads for a
    # bias, and flat stores for a split.
    assert kernel["BufferLoad"] is True and kernel["BufferStore"] is True
    assert "UseBias" in next(iter(evidence["BufferLoad"]["refused"]))
    # The instruction sums 128 K per call: every registry depth below was asked and refused.
    assert kernel["DepthU"] == 128 and kernel["MacroTile0"] == 16
    assert evidence["DepthU"]["requests"] >= 126 and evidence["DepthU"]["refused"]
    search.make_sizes()
    assert search.domain["box"]["n"][0] == 2 and search.domain["box"]["m"][0] == 1
    assert search.domain[shapes.FLOOR] == found
    size = {"m": 583, "n": 1, "k": 66, "batch": 281}
    assert shapes.outside_reason(size, search.domain) == (
        "no kernel: LeadingFree1SizesGreaterOrEqual 2"
    )
    for name in ("train", "heldout", "validation", "final_test"):
        assert min(s["n"] for s in getattr(search, name)) >= 2
    assert search.narrow_reads(1) == {A: 1, B: 2}
    assert not search.derives_without("BufferLoad") and not search.derives_without("BufferStore")


@needs_generator
@needs_scorer
def test_an_8_bit_operand_is_read_one_element_at_a_time(ready):
    ready("gfx1250")
    search, found = _asked("gfx1250", NN_CASE)
    # A's leading size is free and one 8-bit element is a read: M = 1 has a kernel. B is not
    # transposed, so its read bounds no size and the floor says nothing of it.
    assert found["kernel"][A] == 1 and B not in found["kernel"]
    assert [item["rule"] for item in found["no_kernel"]] == [
        "BufferLoadOffsetLimitCheck",
        "BufferStoreOffsetLimitCheck",
    ]
    search.make_sizes()
    assert [search.domain["box"][axis][0] for axis in shapes.AXES] == [1, 1, 1, 1]
    assert any(s["m"] == 1 for s in search.heldout)
    assert not any(name.startswith("tiny") for name in search.excluded_strata)
    # The size the search of this library left uncovered: beyond the load offset of A.
    far = {"m": 92242306, "n": 5, "k": 64, "batch": 1}
    assert shapes.outside_reason(far, search.domain) == "no kernel: BufferLoadOffsetLimitCheck A"


@needs_generator
@needs_scorer
def test_a_library_serves_every_size_of_its_floored_domain(ready, tmp_path):
    """The library of the case whose N = 1 TensileLite cannot read: built as the MX catalog
    test builds one, it leaves no sampled size without a kernel, and every size it recorded
    is inside the domain it recorded."""
    ready("gfx950")
    wanted = mx.parse_id(NT_CASE)
    record = synth.synthesize(
        "gfx950",
        wanted.label,
        wanted.layout,
        tmp_path,
        progress=lambda _m: None,
        targets={"hole_rounds": 0},
        generations=1,
        offspring=8,
        mx=mx.plan("gfx950", wanted),
    )
    assert record["outcome"] == "accepted", record.get("reason")
    certificate, sizes = record["certificate"], record["sizes"]
    assert certificate["uncovered"]["heldout"] == 0
    assert certificate["uncovered"]["train"] == certificate["uncovered"]["adversarial"] == 0
    assert certificate["final_test"]["uncovered"] == 0
    assert not [why for why in certificate["reasons"] if why.startswith("size domain")]
    found = certificate["domain"][shapes.FLOOR]
    assert sizes[shapes.FLOOR] == found and sizes["box"] == certificate["domain"]["box"]
    assert found["kernel"][B] == 2 and sizes["box"]["n"][0] == 2
    assert sizes["excluded_strata"]["tiny_n = 1"] == "no kernel: LeadingFree1SizesGreaterOrEqual 2"
    recorded = json.loads(json.dumps(sizes))
    for name, rows in recorded["splits"].items():
        assert len(rows) == recorded[name] and rows, name
        for row in rows:
            assert shapes.outside_reason(dict(zip(recorded["axes"], row)), recorded) is None
    for step in record["rounds"]:
        for row in step["adversarial_sizes"]:
            assert shapes.outside_reason(dict(zip(recorded["axes"], row)), recorded) is None
    # The library holds what the domain promises: a kernel that reads two elements of B.
    assert any(kernel["genome"].get("grvw") for kernel in record["kernels"])
