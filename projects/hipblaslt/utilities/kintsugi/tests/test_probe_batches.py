# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The feature probe of a gene space, answered in batches on a library's helpers: the census,
the domains, the counters and the cache are those of the probe that asks one request at a time,
with any number of helpers. The helpers are real spawned processes; the generator is a stub
(``probe_cases``), and TensileLite's where it is available."""

import contextlib
import json
from pathlib import Path

import pytest
from kintsugi.advisor import jobs
from kintsugi.advisor.zeroshot import coverage, freeze, guard, helpers
from kintsugi.advisor.zeroshot import oracle as oracle_module

from . import probe_cases as cases
from .advisor_cases import needs_generator
from .parallel_harness import stage_facts
from .test_zeroshot import needs_scorer

pytestmark = needs_generator  # a gene space reads TensileLite's parameter catalog


def space_of(mode):
    from kintsugi.advisor.zeroshot import genes

    return genes.Space(mode, shapes=cases.SHAPES if mode == "mi" else ())


def pools(space):
    """``(references, wider)`` of a probe, chosen as ``Synthesis.open_space`` chooses them
    from a spread of the seed grid: the references have a small first tile and groups of both
    orientations, and the spread also holds large tiles."""
    seeds = space.seeds()
    spread = seeds[:: max(1, len(seeds) // 40)]
    small = [genome for genome in spread if cases.tile(genome)[0] < 8]
    tall = [genome for genome in small if genome["wg0"] > genome["wg1"]][:3]
    flat = [genome for genome in small if genome["wg0"] <= genome["wg1"]][:3]
    assert len(tall) == len(flat) == 3 and any(cases.tile(genome)[0] >= 8 for genome in spread)
    return [genome for genome in small if genome in tall or genome in flat], spread


def view(certificates):
    return [(c.legal, c.reasons, c.state, c.digest, c.genome) for c in certificates]


def outcome(space, oracle):
    """Everything a probe leaves, in the space and in the oracle that answered it. The census
    and the record are compared as text: the order of their keys is part of them."""
    return {
        "census": json.dumps(space.census),
        "record": json.dumps(space.record(), default=str),
        "domains": sorted(space.domains.items()),
        "inactive": dict(space.inactive),
        "seed_values": dict(space.seed_values),
        "companions": list(space.companions.items()),
        "fragile": sorted(space.fragile, key=str),
        "counters": (oracle.derived, oracle.codegens),
        "cache": list(oracle.cache),
        "certificates": view(oracle.cache.values()),
    }


def same(found, expected):
    """Compare two outcomes part by part, so that a failure names the part."""
    assert list(found) == list(expected)
    for name in expected:
        assert found[name] == expected[name], name


def serial(mode, cached):
    """The outcome of the probe that asks one request at a time, on an oracle without
    helpers. ``cached``: the spread is derived first, as ``open_space`` derives it."""
    space, oracle = space_of(mode), cases.oracle()
    references, wider = pools(space)
    if cached:
        oracle.derive_many(wider)
    cases.serial_probe(space, references, oracle.derive_many, oracle.assembles, wider)
    return outcome(space, oracle)


def search_of(mode, pool=None, batched=False):
    """A synthesis that is only what a probe and ``add`` read, on the stub generator.
    ``batched`` without a pool: its probe asks in batches of an oracle that derives alone."""
    np = pytest.importorskip("numpy")
    from kintsugi.advisor.zeroshot import synth

    state = object.__new__(synth.Synthesis)
    state.mode, state.instruction = mode, cases.SHAPES[0] if mode == "mi" else None
    state.pins, state.train = {}, []
    state.kernels, state.index, state.refused, state.refusals = [], {}, 0, {}
    state.lat = state.adm = state.can = state.util = np.zeros((0, 0))
    state.params = lambda genomes, instruction, search=False: [dict(g) for g in genomes]
    state._utility = lambda new, sizes: (np.ones((len(new), 1)),) * 3
    state._launchable = lambda admitted: admitted
    state.oracle = cases.oracle()
    state.space = space_of(mode)
    if pool is not None:
        state.oracle.use_helpers(pool)
    if pool is not None or batched:
        state.helpers = pool or False
    return state


def mapped(monkeypatch):
    """The name and arguments of every ``HelperPool.map`` from here on."""
    calls = []
    plain = helpers.HelperPool.map

    def record(self, name, arguments, local=None):
        arguments = list(arguments)
        calls.append((name, arguments))
        return plain(self, name, arguments, local)

    monkeypatch.setattr(helpers.HelperPool, "map", record)
    return calls


def assembled(maps):
    """The batches of kernels the helpers were given to assemble."""
    return [
        arguments for name, arguments in maps if name == "derive" and type(arguments[0]) is tuple
    ]


def assembling(monkeypatch):
    """How many kernels each ``Oracle.assemble_many`` from here on had to assemble."""
    counts = []
    plain = oracle_module.Oracle.assemble_many

    def record(self, certificates, assembles=None):
        counts.append(len({oracle_module.genome_key(c.genome) for c in certificates}))
        return plain(self, certificates, assembles)

    monkeypatch.setattr(oracle_module.Oracle, "assemble_many", record)
    return counts


# --- the stub generator ------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ("mi", "mac"))
def test_the_stub_target_takes_a_probe_through_every_outcome(mode):
    space, oracle = space_of(mode), cases.oracle()
    references, wider = pools(space)
    census = cases.serial_probe(space, references, oracle.derive_many, oracle.assembles, wider)
    statuses = {entry["status"] for found in census.values() for entry in found.values()}
    assert statuses >= {"same kernel", "legal", "not assembled", "refused"}
    assert census["tlds"]["1"]["status"] == "same kernel"
    # refused on every reference, taken on the wider genomes
    wide = census["tlds"]["2"]
    assert wide["status"] == "legal" and wide["tried"] == len(wider) > len(references)
    assert 0 < wide["carried"] < len(wider) and space.domains["tlds"] == (-1, 0, 2)
    # some kernels that carry it assemble and others do not: kept, and fragile
    swap = census["swap"]["True"]
    assert swap["status"] == "legal" and 0 < swap["not_assembled"] < swap["carried"]
    # no kernel that carries it assembles, alone or beside the first companion
    split = census["lsu"]["4"]
    assert split["status"] == "not assembled" and split["not_assembled"] == split["carried"]
    assert split["not_assembled_beside"]["dtva"] is True and 4 not in space.domains["lsu"]
    assert {("lsu", 4), ("swap", True), ("subtile", True)} <= space.fragile
    # taken beside the first companion, and beside a later one: the others were not asked
    assert census["dtvb"]["True"]["beside"] == {"dtva": True}
    assert census["dtvb"]["True"]["alone"] == "the generator derives the kernel without the value"
    assert census["ldstr"]["True"]["beside"] == {"sk": 3}
    assert census["ldstr"]["True"]["alone"] == "LDSTrInst needs a persistent kernel"
    assert space.companions[("ldstr", True)] == (("sk", 3),)
    # refused beside everything, in the generator's most frequent words
    assert all(entry["status"] == "refused" for entry in census["dtl"].values())
    assert census["dtl"]["1"]["reason"].startswith("DirectToLds 1 is not supported on")
    assert census["lsu"]["8"]["status"] == "refused" and space.inactive.keys() >= {"dtl"}
    subtile = census["subtile"]["True"]
    if mode == "mi":  # not assembled beside a feature, taken on another shape beside it
        assert subtile["status"] == "legal" and subtile["beside"] == {
            "mi": cases.SHAPES[1],
            "sk": 3,
        }
        assert space.companions[("subtile", True)] == (("mi", tuple(cases.SHAPES[1])), ("sk", 3))
    else:
        assert subtile["status"] == "dropped" and "subtile" in space.inactive
        assert subtile["not_assembled_beside"] == {
            "sk": 3,
            "reason": f"{cases.NOT_ASSEMBLED}: a subtile of a 16-deep instruction",
        }
    assert space.seed_values == {"dual": True}


@pytest.mark.parametrize("mode", ("mi", "mac"))
def test_a_probe_without_helpers_asks_as_it_always_did(mode):
    """Plain callables carry nothing to batch with: the same calls of ``derive`` and
    ``assembles``, with the same arguments, in the same order."""
    calls, found = {}, {}
    probes = {
        "then": cases.serial_probe,
        "now": lambda space, *arguments, **options: space.probe(*arguments, **options),
    }
    for name, probe in probes.items():
        space, oracle = space_of(mode), cases.oracle()
        references, wider = pools(space)
        log = calls[name] = []

        def derive(genomes, log=log, oracle=oracle):
            log.append(("derive", [oracle_module.genome_key(genome) for genome in genomes]))
            return oracle.derive_many(genomes)

        def assembles(certificate, log=log, oracle=oracle):
            log.append(("assembles", oracle_module.genome_key(certificate.genome)))
            return oracle.assembles(certificate)

        probe(space, references, derive, assembles, wider=wider)
        found[name] = outcome(space, oracle)
    assert len(calls["then"]) > 60 and calls["now"] == calls["then"]
    same(found["now"], found["then"])


@pytest.mark.parametrize("count", (0, 1, 2, 4))
@pytest.mark.parametrize("mode, cached", [("mi", True), ("mac", True), ("mi", False)])
def test_a_batched_probe_leaves_what_the_serial_probe_leaves(mode, cached, count, monkeypatch):
    """Batches are derived in another order than one request at a time, by other processes:
    the census, the counters, the certificates and the order of the cache do not show it."""
    expected = serial(mode, cached)
    maps, wanted = mapped(monkeypatch), assembling(monkeypatch)
    pool = helpers.HelperPool(count) if count else None
    try:
        search = search_of(mode, pool, batched=True)
        references, wider = pools(search.space)
        if cached:
            search._derive(wider)
        derive, assembles = search._probing()
        assert derive.settle and assembles.many
        search._probe_space(references, wider)
        found = outcome(search.space, search.oracle)
    finally:
        report = pool.close() if pool else None
    same(found, expected)
    # the requests went out as batches: far fewer of them than requests one at a time
    batches = [arguments for name, arguments in maps if name == "derive"]
    if not count:
        assert not maps
        return
    assert report["clean"] and [row["exit"] for row in report["helpers"]] == [0] * count
    assert 2 < len(batches) < 80 and max(map(len, batches)) > 60
    # helpers derived and assembled: their certificates carry no Solution, and this process
    # assembled fewer kernels than were to be assembled
    assert any(c.legal and c.solution is None for c in search.oracle.cache.values())
    kernels = assembled(maps)
    assert kernels and all(len(batch) > 1 for batch in kernels)
    assert all(request[0] == oracle_module.ASSEMBLE for batch in kernels for request in batch)
    assert len(search.oracle.assembled) < sum(wanted)


# Domains no registry gives: a value twice, and values that are equal with another text (True
# and 1). The serial loops ask a later one only where the first left it untaken.
ODD = {
    "dtva": (False, True, 1),  # the second is kept: its equal is never asked
    "dtvb": (False, True, 1),  # dropped alone, so both are asked, with different genomes
    "lsu": (1, 2, 2, 4, 4, 8),  # 2 is kept; 4 never assembles and is asked again each time
    "tlds": (-1, 0, 1, 2, 2),  # 2 is taken on the wider genomes: its repeat is not asked there
}


@pytest.mark.parametrize("count", (0, 2))
def test_repeated_and_equal_values_are_asked_as_the_serial_probe_asks_them(count):
    space, oracle = space_of("mac"), cases.oracle()
    space.domains.update(ODD)
    references, wider = pools(space)
    census = cases.serial_probe(space, references, oracle.derive_many, oracle.assembles, wider)
    expected = outcome(space, oracle)
    assert census["dtva"].keys() == {"True"} and census["dtvb"].keys() == {"True", "1"}
    assert census["dtvb"]["1"]["beside"] == {"dtva": True}
    assert space.domains["dtvb"] == (False, True, 1) and space.domains["lsu"] == (1, 2)
    pool = helpers.HelperPool(count) if count else None
    try:
        search = search_of("mac", pool, batched=True)
        search.space.domains.update(ODD)
        search._probe_space(references, wider)
        same(outcome(search.space, search.oracle), expected)
    finally:
        if pool is not None:
            pool.close()


def trapped(references, wider, at, how):
    """The pools of a probe with the reference ``at`` trapped (``probe_cases.ProbeOracle``)."""
    marked = dict(references[at], trap=how)
    return [
        [marked if genome == references[at] else genome for genome in pool]
        for pool in (references, wider)
    ]


def rewinds(monkeypatch):
    """The ``derived`` counter of an oracle at each ``Oracle.alone`` from here on."""
    seen = []
    plain = cases.ProbeOracle.alone

    def record(self, start, counters):
        seen.append(self.derived)
        return plain(self, start, counters)

    monkeypatch.setattr(cases.ProbeOracle, "alone", record)
    return seen


# The assembler fails on the last kernel of the first pass, which the library's own process
# assembles whatever the helpers do; the generator fails on a request of the third pass.
@pytest.mark.parametrize(
    "how, at, count", [("assemble", -1, 0), ("assemble", -1, 2), ("derive", 0, 0)]
)
def test_a_probe_that_fails_in_batches_fails_as_the_serial_probe_fails(how, at, count, monkeypatch):
    """A batch has derived more than the serial probe derives before the failure. The probe
    is asked again one request at a time by the library's process alone, from where it began:
    the same error, counters and cache as without helpers."""
    space, oracle = space_of("mac"), cases.oracle()
    references, wider = trapped(*pools(space), at, how)
    error = oracle_module.ToolError if how == "assemble" else RuntimeError
    with pytest.raises(error, match="trapped") as serial:
        cases.serial_probe(space, references, oracle.derive_many, oracle.assembles, wider)
    expected = (str(serial.value), oracle.derived, oracle.codegens, list(oracle.cache))
    assert expected[1] > 100
    rewound = rewinds(monkeypatch)
    pool = helpers.HelperPool(count) if count else None
    try:
        search = search_of("mac", pool, batched=True)
        with pytest.raises(error, match="trapped") as batched:
            search._probe_space(references, wider)
    finally:
        if pool is not None:
            pool.close()
    oracle = search.oracle
    assert (str(batched.value), oracle.derived, oracle.codegens, list(oracle.cache)) == expected
    assert len(rewound) == 1 and rewound[0] > expected[1]  # what the batches had derived


def test_a_failure_of_the_helpers_or_the_end_of_the_job_is_not_asked_again(monkeypatch):
    references, wider = trapped(*pools(space_of("mac")), 0, "helper")
    rewound = rewinds(monkeypatch)
    # the first genome of a batch goes to a helper, and only a helper fails on this one
    with helpers.HelperPool(2) as pool:
        search = search_of("mac", pool)
        with pytest.raises(helpers.HelperError, match="failed: RuntimeError: the stub generator"):
            search._probe_space(references, wider)
        assert search.oracle._helpers is pool
    with helpers.HelperPool(2, cancelled=lambda: True) as pool:
        search = search_of("mac", pool)
        with pytest.raises(jobs.Cancelled):
            search._probe_space(*pools(search.space))
        assert search.oracle._helpers is pool and not search.oracle.cache
    assert not rewound


def test_a_probe_without_an_assembler_is_batched_the_same(monkeypatch):
    space, oracle = space_of("mac"), cases.oracle()
    references, wider = pools(space)
    cases.serial_probe(space, references, oracle.derive_many, None, wider)
    expected = outcome(space, oracle)
    assert not space.fragile and space.domains["lsu"] == (1, 2, 4)
    maps = mapped(monkeypatch)
    with helpers.HelperPool(2) as pool:
        search = search_of("mac", pool)
        derive, _ = search._probing()
        search.space.probe(references, derive, None, wider=wider)
        same(outcome(search.space, search.oracle), expected)
    assert maps and not assembled(maps)


def test_assembling_many_gives_each_kernel_its_own_verdict_once():
    plain = cases.oracle()
    genomes = [dict(genome, swap=True) for genome in pools(space_of("mac"))[1][:12]]
    expected = [plain.assembles(certificate) for certificate in plain.derive_many(genomes)]
    assert None in expected and any(expected)
    with helpers.HelperPool(2) as pool:
        shared = cases.oracle()
        shared.use_helpers(pool)
        certificates = shared.derive_many(genomes)
        remote = [c for c in certificates if c.solution is None]
        assert remote and len(remote) < len(certificates)
        counters, cache = (shared.derived, shared.codegens), list(shared.cache)

        def assembles(certificate):  # as Synthesis._assembles: derived again, counted once
            if certificate.solution is None:
                certificate = shared._derive(certificate.genome)
                shared.derived, shared.codegens = counters
            return shared.assembles(certificate)

        # in the order asked, a kernel listed twice assembled once, nothing counted or cached
        twice = [*certificates, *certificates[:5]]
        assert shared.assemble_many(twice, assembles) == [*expected, *expected[:5]]
        assert (shared.derived, shared.codegens) == counters and list(shared.cache) == cache
        assert len(shared.assembled) < len(certificates)
        # one kernel is not shared, and without the caller's way a helper's is refused
        assert shared.assemble_many(remote[:1], assembles) == [
            expected[certificates.index(remote[0])]
        ]
        with pytest.raises(ValueError, match="no Solution to assemble"):
            shared.assemble_many(remote[:1])
    assert plain.assemble_many([]) == []


def test_the_cache_takes_the_order_of_requests_made_one_at_a_time():
    oracle = cases.oracle()
    seeds = pools(space_of("mac"))[1]
    oracle.derive_many(seeds[:4])
    start, early = len(oracle.cache), list(oracle.cache)
    rounds = [seeds[4:8], [dict(genome, sk=3) for genome in seeds[:6]]]
    oracle.derive_many([genome for pair in zip(*rounds) for genome in pair])  # round by round
    oracle.derive_many(rounds[1][4:])
    counters = (oracle.derived, oracle.codegens)
    # one at a time: the first list, then the second, with repeats and a genome cached before
    turn = [*rounds[0], seeds[1], *rounds[1], rounds[0][2]]
    oracle.in_order(start, turn)
    wanted = [oracle_module.genome_key(genome) for genome in (*rounds[0], *rounds[1])]
    assert list(oracle.cache) == early + wanted
    assert (oracle.derived, oracle.codegens) == counters == (14, 14)
    # what the order does not name stays where it was, before what it names
    oracle.derive_many([dict(seeds[0], sk=4), dict(seeds[0], sk=5)])
    oracle.in_order(start + 10, [dict(seeds[0], sk=4)])
    assert list(oracle.cache)[-2:] == [
        oracle_module.genome_key(dict(seeds[0], sk=value)) for value in (5, 4)
    ]


def added(search):
    """What ``add`` leaves of two batches that hold fragile kernels, after the probe: rows,
    kernels, the refusals in their order, counters and cache."""
    references, wider = pools(search.space)
    search._derive(wider)
    search._probe_space(references, wider)
    assert search.space.fragile
    base = wider[::5]
    batch = [dict(genome, swap=True) for genome in base]
    batch += [dict(genome, lsu=4) for genome in base[:3]] + base[:2]
    batch += [dict(genome, subtile=True, sk=3) for genome in base[:3]]
    batch += [dict(genome, dtl=1) for genome in base[:2]] + batch[:4]
    rows = [search.add(batch), search.add(batch[3:] + [dict(g, swap=True, sk=4) for g in base])]
    return {
        "rows": rows,
        "kernels": [(c.digest, c.genome_compact) for c in search.kernels],
        "index": dict(search.index),
        "refused": search.refused,
        "refusals": list(search.refusals.items()),
        "counters": (search.oracle.derived, search.oracle.codegens),
        "cache": list(search.oracle.cache),
    }


@pytest.mark.parametrize("count", (0, 2))
def test_fragile_kernels_of_a_batch_are_assembled_side_by_side(count, monkeypatch):
    expected = added(search_of("mac"))
    refusals = dict(expected["refusals"])
    assert sum(count for why, count in refusals.items() if why.startswith("assembler: ")) > 12
    assert len(expected["kernels"]) > 5 and len(refusals) >= 4
    maps, wanted = mapped(monkeypatch), assembling(monkeypatch)
    pool = helpers.HelperPool(count) if count else None
    try:
        search = search_of("mac", pool, batched=True)
        same(added(search), expected)
    finally:
        report = pool.close() if pool else None
    assert len(wanted) > 4  # the probe's batches, and one of each ``add``
    if count:
        assert report["clean"] and assembled(maps)
        assert len(search.oracle.assembled) < sum(wanted)


# --- TensileLite's generator -------------------------------------------------------------------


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


def opened(arch, label, layout, count):
    """The gene space of a library opened with ``count`` helpers, as a build opens it."""
    from kintsugi.advisor.zeroshot import synth

    search = synth.Synthesis(arch, label, layout, progress=lambda _message: None)
    search.choose_mode()
    pool = helpers.HelperPool(count) if count else None
    try:
        if pool is not None:
            search.oracle.use_helpers(pool)
            search.helpers = pool
        record = search.open_space()
    finally:
        report = pool.close() if pool else None
    found = outcome(search.space, search.oracle)
    assert json.loads(found["record"]) == json.loads(json.dumps(record, default=str))
    return search, found, report


SUBTILE = ("subtile", True)


# gfx950 fp16 TN: the subtile implementation is fragile (its kernel of the 16-deep instruction
# does not assemble) and is taken on another instruction shape beside Stream-K. gfx950 fp64:
# two values are taken beside another feature. gfx1201 fp32: vector kernels, nothing beside.
@pytest.mark.slow
@needs_scorer
@pytest.mark.parametrize(
    "arch, label, layout, mode, beside, fragile",
    [
        ("gfx950", "f16->f16/f32", "TN", "mi", {SUBTILE}, {SUBTILE}),
        ("gfx950", "f64->f64/f64", "NN", "mi", {("dtl", 2), ("ldstr", True)}, set()),
        ("gfx1201", "f32->f32/f32", "NT", "mac", set(), set()),
    ],
)
def test_a_gene_space_opens_the_same_with_helpers(
    ready, monkeypatch, arch, label, layout, mode, beside, fragile
):
    ready(arch)
    plain, expected, _ = opened(arch, label, layout, 0)
    assert plain.mode == mode and set(plain.space.companions) == beside
    assert plain.space.fragile == fragile and plain.oracle.derived > 400
    maps = mapped(monkeypatch)
    shared, found, report = opened(arch, label, layout, 2)
    assert report["clean"] and report["failed"] is None and len(report["helpers"]) == 2
    same(found, expected)
    assert any(c.legal and c.solution is None for c in shared.oracle.cache.values())
    # the assembler ran in the helpers too, and gave the census the same words
    kernels = assembled(maps)
    assert kernels and sum(map(len, kernels)) > 8
    assert len([arguments for name, arguments in maps if name == "derive"]) < 200


def built(out, arch, label, layout, count):
    """One small library built under a guard, with ``count`` helpers under the same guard,
    and what must not depend on ``count`` (as ``test_helpers._library``, for any
    architecture): its record without times, paths, audits and solution UIDs, and its logic
    file with the UIDs masked."""
    from kintsugi.advisor.zeroshot import synth

    out.mkdir()
    active = guard.LibraryFree(allowed_roots=[out], log_path=out / "audit" / "library.json")
    pool = helpers.HelperPool(count, guard=active) if count else None
    with pool or contextlib.nullcontext(), active:
        record = synth.synthesize(
            arch,
            label,
            layout,
            out,
            progress=lambda _message: None,
            helpers=pool,
            generations=2,
            offspring=8,
            targets={"hole_rounds": 0},
        )
    assert not active.violations and record["outcome"] == "accepted", record.get("validation")
    if pool is not None:
        summary = {"file": str(active.log_path), "violations": 0, "library_free": True}
        audit = helpers.fold(summary, pool.report())
        assert audit["library_free"] and len(audit["helpers"]) == count
        assert helpers.unaccounted(audit) is None
    uids = [kernel.pop("solution_uid") for kernel in record["kernels"]]
    assert freeze._solution_uids(record["logic_file"]) == uids and len(set(uids)) == len(uids)
    text = Path(record["logic_file"]).read_text()
    for uid in uids:
        assert text.count(str(uid)) == 1
        text = text.replace(str(uid), "UID")
    for volatile in ("elapsed_s", "logic_file"):
        record.pop(volatile)
    record["timing"] = stage_facts(record["timing"])
    record["validation"].pop("sha256")  # covers the solution UIDs
    record["build_check"].pop("tail")  # the checker's progress bar prints a rate
    return json.loads(json.dumps(record, default=str).replace(str(out), "OUT")), text


@pytest.mark.slow
@needs_scorer
def test_a_library_with_a_fragile_value_is_the_same_with_helpers(ready, tmp_path, monkeypatch):
    """The whole record of a library whose probe finds a fragile value taken beside
    companions. The floor of its size domain is in it: that reads the kernels the oracle
    derived in the order of its cache, the probe's among them. Each candidate that carries
    the fragile value is assembled, by the library's process alone or in batches."""
    from kintsugi.advisor.zeroshot import synth

    ready("gfx950")
    full = synth.seed_genomes
    monkeypatch.setattr(synth, "seed_genomes", lambda mode: full(mode)[::48])  # a short search
    plain, plain_logic = built(tmp_path / "plain", "gfx950", "f16->f16/f32", "TN", 0)
    maps, wanted = mapped(monkeypatch), assembling(monkeypatch)
    shared, shared_logic = built(tmp_path / "shared", "gfx950", "f16->f16/f32", "TN", 2)
    subtile = plain["genes"]["genes"]["subtile"]
    assert subtile["probe"]["True"]["beside"] == {"mi": [16, 16, 32, 1], "sk": 3}
    assert subtile["searched"] and True in subtile["domain"]
    stages = {stage["stage"]: stage for stage in plain["timing"]["stages"]}
    assert stages["sizes"]["derivations"] > 400
    assert plain["certificate"]["domain"] and assembled(maps) and sum(wanted) > 8
    differ = sorted(key for key in set(plain) | set(shared) if plain.get(key) != shared.get(key))
    assert not differ
    assert shared_logic == plain_logic
