# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The floor of a zero-shot library: the least its kernels assert of a size.

Every kernel TensileLite derives carries size predicates: a leading free size is at least the
kernel's global read width, and the operands lie within its 32-bit buffer load and store
offsets. Each predicate only grows with the read widths, the loop depth and the macro tile.
The floor is a short list of floor kernels holding the least values the generator derives:
every kernel it derives for the library asserts at least as much as one of them. A size every
floor kernel refuses is refused by every kernel: the hipBLASLt API accepts the request and no
kernel serves it. ``shapes.domain`` leaves such sizes out and records the floor with the
generator's words.

The generator is asked, never copied, and what a floor may claim is held to a standard:

E1. Every exclusion rests on requests made of the generator, recorded with their counts and
    the generator's refusal texts (``evidence``).
E2. The requests, all of the oracle of the problem type the library is published with, cover
    (a) every seed the search starts from, as the search asks it (``Synthesis.requests``),
        the narrow-read ones also as a search without a floor asks them;
    (b) reads, of each operand whose read bounds a size: every registry width below the
        least a kernel family derives, on the family's smallest tile kernel, on its reference
        kernel and, for the family of the seeds, on every kernel the narrow-read seeds are
        placed on; alone and beside every registry width of the other operand. The read of
        an operand that bounds no size excludes nothing: its narrower widths are asked on
        the family's two kernels only, for the tiles they may allow;
    (c) tiles: every pair of tile and group products of a family, from 1 x 1 up to the
        reference kernel's (at least ``TILE_SIDE`` a side), that is not above a pair already
        derived, in every factorization the gene space admits; at the reference kernel's
        depth and twice it and, while none derives, at every depth of the seed lattice
        (``genes.SEED_OCTAVES``) and every registry depth below it; as the generator reads
        the tile by default and with each of the family's narrowest reads;
    (d) depth: every registry depth below the least a family derives; the powers of two on
        the seed lattice of tiles, with the smallest groups and the reference's, at the
        prefetch of the seeds and at the reference's; then all of them on the family's
        kernels;
    (e) buffers: ``BufferLoad`` and ``BufferStore`` off beside every value of what the
        generator ties to them (``LOAD_PREFETCH``, ``STORE_SPLITS``, a persistent kernel);
    (f) every instruction shape of the generator's tables for the types, as a kernel family
        of its own, ranked by the search or not: a shape is none only when the tables refuse
        it, the assembler has no such instruction, or every kernel of it the coverage probe
        tries is refused (``Synthesis.floor_families``).
    The kernels these requests derive land in one collection, with every kernel the oracle
    had derived before for whoever asked (the mode probes and the gene-space probes of the
    search). Nothing of the floor is decided while requests are still made: the floor
    kernels are built once, from the whole collection, after the last one, and no floor is
    returned that is above a kernel of it. Two kinds of earlier derivation are no kernel:
    one of an instruction shape that is no family by (f), and one below the floor of all
    the others that the assembler refuses, with the refusal kept.
E3. An enumeration that runs out of its request budget claims nothing of its field (a 1 x 1
    tile, a read of one element), and a floor asked before the seeds are known claims
    nothing of reads, tiles and depth.
E4. Every kernel the search's oracle derives afterwards, scored or not, and every kernel the
    library publishes is held against the floor by the same rule (``Synthesis.floor_breaches``):
    one that asserts less than every floor kernel fails the certificate, and the job then
    reports what the floor leaves out as unverified. The domain is not widened after its
    sizes were drawn.
E5. A library published as another problem type than the floor was asked of fails the same
    way: nothing was asked of that type.

The limit: a kernel TensileLite derives only for a combination of genes outside E2 (a tile
at a depth that is neither on the seed lattice nor below it, a read on a kernel no seed
uses) is not excluded by evidence. E4 catches it if a search finds it.

A vector library has the one family of its seeds. Where TensileLite derives a
matrix-instruction shape for its type, the vector kernels do not bound those kernels, and no
floor is claimed. A matrix-instruction library whose type also has vector kernels: those the
oracle derived are kernels of the type and count, as a family of their own, so the floor is
at or below them. That family is not enumerated: no tile, depth or read of a vector kernel
is asked beyond the ones derived.
"""

from __future__ import annotations

import dataclasses

from .. import models
from . import genes as gene_module
from . import shapes as shape_module

READS = tuple(shape_module.READS.values())
TILES = ("MacroTile0", "MacroTile1")
EXTENT = ("DepthU", *TILES)
BUFFERS = ("BufferLoad", "BufferStore")
# The element multiples decide the pointer shift of the load offsets: the largest one derived
# gives the least shift.
MULTIPLES = ("AssertFree0ElementMultiple", "AssertFree1ElementMultiple")
# The gene that makes a macro tile side with the group side: wave tile or thread tile.
TILE_GENE = {"mi": "wt", "mac": "tt"}
TILE_SIDE = 4  # the tile and group products of a side are asked at least up to here
TILE_REQUESTS = 8192  # requests spent on the tiles of a family before it claims nothing
READ_REQUESTS = 8192  # requests spent on the reads of an operand before it claims nothing
DEPTH_BATCH = 16  # registry depths asked at once, while all of them are refused
LATTICE_BATCH = 8  # kernels of the tile lattice asked at once for a power-of-two depth
# What the generator ties to the buffers: the prefetching read path to loads, the split and
# persistent execution to stores.
LOAD_PREFETCH = (0, 1, 2)
STORE_SPLITS = ({}, {"GlobalSplitU": 1})
PERSISTENT = 3
# The parameters of a request that say how a buffer was turned off.
BUFFER_KEYS = (*BUFFERS, "PrefetchGlobalRead", "GlobalSplitU", "StreamK")
KEPT_ON = "asked for it off, TensileLite derives the kernel with it on"
# What a kernel with each buffer checks of a size: in words, and the predicate.
OFFSETS = {
    "BufferLoad": ("the load of A or B", "BufferLoadOffsetLimitCheck"),
    "BufferStore": ("the store of D", "BufferStoreOffsetLimitCheck"),
}
# The family of the vector kernels TensileLite derived for a matrix-instruction library.
VECTOR = ("vector",)
UNCLAIMED = (
    "the seeds of the search were not given: nothing is claimed of the reads, the tiles and "
    "the depth"
)
SOURCE = (
    "TensileLite's generator, asked through the library's oracle with its pins "
    "(advisor/zeroshot/floor.py)"
)
RULE = (
    "a size is outside only when every one of these kernels refuses it "
    "(models.runtime_predicates): each predicate only grows with these fields, and every "
    "kernel TensileLite derives for the library asserts at least as much as one of them"
)


def _why(certificates):
    """``{reason: count}`` of the generator's first reason for each refused certificate."""
    counts = {}
    for certificate in certificates:
        if not certificate.legal:
            text = str((certificate.reasons or ["refused without a reason"])[0])[:300]
            counts[text] = counts.get(text, 0) + 1
    return counts


def _merge(counts, more):
    for text, count in more.items():
        counts[text] = counts.get(text, 0) + count


def _top(counts, limit=3):
    """The most frequent reasons first; ties in text order, whatever the hash seed."""
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit])


def _factors(product):
    return [(size, product // size) for size in range(1, product + 1) if product % size == 0]


def _once(genomes):
    return [genome for index, genome in enumerate(genomes) if genome not in genomes[:index]]


class _Probe:
    """Requests of one library's generator, and the one collection of the kernels derived
    for it: every legal answer to a request made here, and what the oracle had derived
    before (``_join``). Every request goes to one oracle: that of the problem type the
    library is published with. Nothing of a floor is read from the collection until the last
    request is made; the passes look at it only to choose what to ask next."""

    def __init__(self, search, oracle=None):
        self.search = search
        self.oracle = oracle or search.oracle
        self.instruction = search.instruction if search.mode == "mi" else None
        self.space = gene_module.Space(
            search.mode, search.arch, wavefront=32 if search.oracle.facts["wave32"] else 64
        )
        self.tile = TILE_GENE[search.mode]
        self.requests = 0
        self.states = []  # (family, derived state) of every legal kernel, in request order

    def family(self, genome):
        """The kernel family of a genome: its instruction shape, and ``()`` for the search's
        own shape (the family of the seeds) and for a vector kernel."""
        shape = tuple(genome.get("mi") or ())
        return () if shape == tuple(self.instruction or ()) else shape

    def _derive(self, genomes, params, record=True):
        self.requests += len(params)
        found = self.oracle.derive_many(params)
        if record:
            self.record(zip(genomes, found))
        return found

    def record(self, pairs):
        """Count the kernel of every legal ``(genome, certificate)`` for the floor."""
        self.states += [(self.family(genome), c.state) for genome, c in pairs if c.legal]

    def ask(self, genomes, extra=None, record=True):
        """Certificates of ``genomes`` with ``extra`` set as asked, after the pins. A genome
        that names an instruction shape is asked as a kernel of that shape."""
        params = [
            self.search.params([genome], genome.get("mi") or self.instruction)[0]
            for genome in genomes
        ]
        if extra:
            params = [dict(item, **extra) for item in params]
        return self._derive(genomes, params, record)

    def ask_seeds(self, genomes, reads=None):
        """Certificates of seed genomes, asked as the search asks them (``Synthesis.requests``):
        the search then derives nothing below what the floor was told."""
        return self._derive(*self.search.requests(genomes, reads))

    def least(self, name, family=None):
        """The least value of a field among the kernels derived (of one family)."""
        values = [
            state[name]
            for owner, state in self.states
            if type(state.get(name)) is int and (family is None or family == owner)
        ]
        return min(values, default=None)

    def products(self, genome):
        return [genome[f"{self.tile}{side}"] * genome[f"wg{side}"] for side in (0, 1)]

    def admits(self, genome):
        """Whether the tile and group genes of ``genome`` are in the gene space."""
        genes = self.space.genes
        return all(
            self.space.admits(genes[f"{self.tile}{side}"], genome[f"{self.tile}{side}"])
            for side in (0, 1)
        ) and self.space.admits(genes["wg"], (genome["wg0"], genome["wg1"]))

    def depths(self, genome):
        """``(near, far)``: the depths a smaller tile of ``genome`` is asked at. Its own and
        twice it; then the depths a search starts from (the seed lattice) and every registry
        depth below them: a tile may be one only some depths take."""
        domain = self.space.domains["du"]
        low, high = gene_module.SEED_OCTAVES[self.space.mode]["du"]
        near = [depth for depth in (genome["du"], 2 * genome["du"]) if depth in domain]
        far = [d for d in domain if d < low or (d <= high and d & (d - 1) == 0)]
        return near, [depth for depth in far if depth not in near]

    def tiles(self, genome, products):
        """The requests of ``genome`` whose tile and group genes multiply to ``products`` on
        the two sides, at each depth of ``depths``: the near ones, then the far ones."""
        shaped = []
        for tile0, group0 in _factors(products[0]):
            for tile1, group1 in _factors(products[1]):
                request = dict(genome, wg0=group0, wg1=group1)
                request[f"{self.tile}0"], request[f"{self.tile}1"] = tile0, tile1
                if self.admits(request):
                    shaped.append(request)
        return [
            [dict(request, du=depth) for request in shaped for depth in depths]
            for depths in self.depths(genome)
        ]

    def lattice(self, genome):
        """``genome`` on the seed lattice of its tile genes, with the smallest groups and with
        its own, at its own prefetch and at the seeds': where a search starts, small tiles
        first."""
        low, high = gene_module.SEED_OCTAVES[self.space.mode][self.tile]
        sides = [side for side in range(low, high + 1) if side & (side - 1) == 0]
        prefetches = _once([self.space.seeds()[0]["pgr"], genome["pgr"]])
        out = []
        for prefetch in prefetches:
            for group0, group1 in _once([(1, 1), (genome["wg0"], genome["wg1"])]):
                for tile0 in sides:
                    for tile1 in sides:
                        request = dict(genome, wg0=group0, wg1=group1, pgr=prefetch)
                        request[f"{self.tile}0"], request[f"{self.tile}1"] = tile0, tile1
                        if self.admits(request):
                            out.append(request)
        return out


def _stairs(probe, genome, variants):
    """The smallest macro tiles of the family of ``genome``: the pairs of side products
    (tile gene times group gene) the generator derives a kernel for with no smaller pair
    derived, found by asking every pair from the smallest up.

    ``(steps, entry)``: per pair its products, a genome and the derived tile. ``steps`` is
    None when the requests ran out first: the family then claims nothing of its tile. Each
    pair is asked as it is and then with each of ``variants`` (read widths as asked), at the
    depths of ``_Probe.depths``: the near ones first, the far ones while none derives.
    """
    sides = [max(product, TILE_SIDE) for product in probe.products(genome)]
    entry, refused, steps = {"requests": 0, "depths": sum(probe.depths(genome), [])}, {}, []
    below = sides[1] + 1  # a pair is a step only with a smaller second side than the last
    for first in range(1, sides[0] + 1):
        for second in range(1, below):
            derived = None
            asks = [
                (requests, extra)
                for requests in probe.tiles(genome, (first, second))
                for extra in (None, *variants)
                if requests
            ]
            for requests, extra in asks:
                if entry["requests"] + len(requests) > TILE_REQUESTS:
                    entry.update(cut_short_at=[first, second], refused=_top(refused))
                    return None, entry
                found = probe.ask(requests, extra)
                entry["requests"] += len(requests)
                legal = [(g, c.state) for g, c in zip(requests, found) if c.legal]
                if legal:
                    derived = (*legal[0], extra)
                    break
                _merge(refused, _why(found))
            if derived:
                request, state, extra = derived
                step = {"products": [first, second], "genome": request}
                step.update({name: state[name] for name in TILES})
                if extra:
                    step["with"] = extra
                steps.append(step)
                below = second
                break
        if below == 1:
            break
    entry["refused"] = _top(refused)
    return steps, entry


def _reads(probe, families, placed, name, other, default):
    """The narrower reads of one operand, family by family: each registry width below the
    least the family derived so far, ascending, as asked. On the family's kernels (its
    smallest tile kernel and its reference; for the family of the seeds also ``placed``,
    every kernel the narrow-read seeds of the search are placed on): beside the other
    operand as it is, then beside each registry width of the other operand, which a
    narrower read may need.

    The least width a family derives is what its narrow-read seeds ask for and no narrower
    one, so the evidence covers every kernel they would have tried. The least of all
    families is the floor's. Should the requests run out first (``cut_short_at``), the
    operand claims nothing. ``default``: its least read before any narrow one was asked.
    """
    widths = [
        value
        for value in gene_module.registry(name, probe.search.arch)
        if type(value) is int and value > 0
    ]
    entry = {"default": default, "requests": 0, "narrower": []}
    if probe.least(name) != default:
        entry["narrow_seeds"] = probe.least(name)
    steps = {}  # width -> what every family that asked for it was told
    for family in families:
        owner = probe.family(family["reference"])
        everywhere = _once([*family["kernels"], *(placed if owner == () else [])])
        own = probe.least(name, owner)
        for width in (value for value in widths if own is None or value < own):
            step = steps.setdefault(width, {"asked": width, "requests": 0, "refused": {}})
            asks = [{name: width}, *({name: width, other: beside} for beside in widths)]
            derived = False
            for request in asks:
                if entry["requests"] + len(everywhere) > READ_REQUESTS:
                    entry["cut_short_at"] = width
                    break
                found = probe.ask(everywhere, request)
                step["requests"] += len(found)
                entry["requests"] += len(found)
                derived = any(c.legal and c.state.get(name) == width for c in found)
                if derived:
                    step.setdefault("derived_with", request)
                    break
                _merge(step["refused"], _why(found))
            if derived or "cut_short_at" in entry:
                break
        if "cut_short_at" in entry:
            break
    least = probe.least(name)
    for width in sorted(steps):
        step = steps[width]
        if "derived_with" in step:
            del step["refused"]
            # A width one family derives above the least of another is no step to the floor.
            if least is not None and width > least:
                continue
        else:
            step["refused"] = _top(step["refused"])
        entry["narrower"].append(step)
    return entry


def _depth(probe, references, variants):
    """The shallower loops of a family, in two passes below the least depth derived so far.

    A depth may be one only some tiles take, so the powers of two are asked first on the
    whole seed lattice of the tile genes (``references[-1]`` is the family's own reference),
    a few kernels at once, until one derives. Then every registry depth below, ascending, on
    the reference kernels, the lattice kernel found, and the first reference with each of
    ``variants``, a few depths at once while all are refused.
    """
    family = probe.family(references[0])
    entry, refused = {"default": probe.least("DepthU", family), "requests": 0}, {}
    lattice = probe.lattice(references[-1])
    for depth in (d for d in probe.space.domains["du"] if d & (d - 1) == 0):
        if depth >= probe.least("DepthU", family):
            break
        for start in range(0, len(lattice), LATTICE_BATCH):
            batch = [dict(genome, du=depth) for genome in lattice[start : start + LATTICE_BATCH]]
            found = probe.ask(batch)
            entry["requests"] += len(found)
            legal = [genome for genome, c in zip(batch, found) if c.legal]
            if legal:
                references, entry["derived_at"] = _once([*references, legal[0]]), depth
                break
            _merge(refused, _why(found))
    least = probe.least("DepthU", family)
    depths = [d for d in probe.space.domains["du"] if d < least]
    start, count = 0, 1
    while start < len(depths):
        batch = depths[start : start + count]
        found = probe.ask([dict(genome, du=depth) for depth in batch for genome in references])
        for extra in variants:
            found += probe.ask([dict(references[0], du=depth) for depth in batch], extra)
        entry["requests"] += len(found)
        derived = [c.state["DepthU"] for c in found if c.legal]
        if derived:
            entry["derived_at"] = min(derived)
            break
        _merge(refused, _why(found))
        start, count = start + count, min(DEPTH_BATCH, 2 * count)
    entry["refused"] = _top(refused)
    return entry


def _buffer(probe, references, name):
    """The requests for a kernel that carries ``name`` false: off beside each value of what
    the generator ties to it, on every reference. A request that is legal and comes back
    with the buffer on is no such kernel. Every request is made, also after one derived the
    buffer off, and nothing is decided here: whether a kernel without the buffer exists is
    read from everything derived, once all of it is (``_kernels``)."""
    if name == "BufferLoad":
        requests = [
            ([dict(genome, pgr=prefetch) for genome in references], {name: False})
            for prefetch in LOAD_PREFETCH
        ]
    else:
        requests = [(references, {name: False, **split}) for split in STORE_SPLITS]
        requests.append(([dict(genome, sk=PERSISTENT) for genome in references], {name: False}))
    entry, refused = {"asked_of": probe.oracle.problem_name, "requests": 0, "kept_on": 0}, {}
    for genomes, extra in requests:
        found = probe.ask(genomes, extra)
        entry["requests"] += len(found)
        off = [c for c in found if c.legal and c.state.get(name) is False]
        if off and "derived_off_with" not in entry:
            asked = off[0].genome
            entry["derived_off_with"] = {key: asked[key] for key in BUFFER_KEYS if key in asked}
        entry["kept_on"] += sum(1 for c in found if c.legal) - len(off)
        _merge(refused, _why(found))
    entry["refused"] = _top(refused)
    return entry


def _minimal(kernels):
    """``kernels`` without repeats and without any that asserts at least as much as another:
    it refuses whatever that one refuses."""
    extents = [[kernel[name] for name in EXTENT] for kernel in kernels]
    out = []
    for kernel, extent in zip(kernels, extents):
        covered = any(
            other != extent and all(a <= b for a, b in zip(other, extent)) for other in extents
        )
        if not covered and kernel not in out:
            out.append(kernel)
    return out


def _family(probe, kernels, assembles, final):
    """``(reference, legal, refused)`` of the kernels a family is tried on, in order: the
    first that derives and that the assembler takes (``assembles(certificate)`` is None), every
    ``(genome, certificate)`` that derives, and ``{reason: count}`` of the others. All are
    asked, unless the first one's refusal is final (``final(reason, by_assembler)``): the
    generator's, by its instruction tables, or the assembler's, of the instruction itself."""
    reference, legal, refused = None, [], {}
    for first, batch in ((True, kernels[:1]), (False, kernels[1:])):
        for genome, certificate in zip(batch, probe.ask(batch, record=False) if batch else ()):
            if certificate.legal:
                legal.append((genome, certificate))
                why = assembles(certificate) if assembles and reference is None else None
                if why is None:
                    reference = reference or genome
                    continue
            else:
                why = str((certificate.reasons or ["refused without a reason"])[0])
            refused[why[:300]] = refused.get(why[:300], 0) + 1
            # Who refused decides what is final: the same words are another matter of the other.
            if first and final and final(why, certificate.legal):
                return None, legal, refused
    return reference, legal, refused


def _kernels(probe, reads, families=None):
    """The floor kernels of the whole collection: the least of everything derived, whoever
    asked for it and in whichever pass. ``reads``: the least read of each operand whose
    read bounds a size. ``families``: ``{family: whether every smaller tile of it was
    asked}``. A family whose smaller tiles were not all asked claims nothing of its tile,
    the kernels of a family that is not among them claim nothing of their depth either,
    and without ``families`` nothing is claimed of reads, tiles and depth at all."""
    derived = [state for _, state in probe.states]
    shared = dict(reads)
    for name in BUFFERS:
        shared[name] = not any(state.get(name) is False for state in derived)
    for name in MULTIPLES:
        values = [state[name] for state in derived if type(state.get(name)) is int]
        shared[name] = 1 if families is None else max(values, default=1)
    kernels = []
    for owner in dict.fromkeys(family for family, _ in probe.states):
        states = [state for family, state in probe.states if family == owner]
        depth, tiles = 1, [[1, 1]]
        if owner in (families or {}):
            depth = probe.least("DepthU", owner)
        if (families or {}).get(owner):  # every tile the generator derived for the family
            tiles = dict.fromkeys(tuple(state[name] for name in TILES) for state in states)
        for tile in tiles:
            kernel = dict(shared, DepthU=depth, **dict(zip(TILES, tile)))
            kernels.append({name: kernel[name] for name in (*reads, *EXTENT, *BUFFERS, *MULTIPLES)})
    return kernels


def _join(probe, known, discarded, assembles, kernels):
    """Count what the oracle derived before this floor was asked, for whoever asked it
    (``known``: ``(instruction shape, certificate)`` of each kernel), once the floor's own
    requests are made. ``kernels()``: the floor kernels of the collection as it stands.

    The kernels of a shape that is no family are none (``counted``). A kernel below the
    floor of everything else counts only if the assembler takes it (``assembles``): one the
    toolchain cannot build is no kernel, and the refusal is kept. A vector kernel of a
    matrix-instruction library is a kernel of its type like the others: it is of a family
    of its own (``VECTOR``), of which nothing further is asked. Returns the evidence.
    """
    entry, refused, below = {"kernels": 0, "vector": 0, "below": 0}, {}, []
    floor = {"kernels": _minimal(kernels())}
    for shape, certificate in counted(discarded, known):
        vector = not shape and probe.instruction is not None
        family = VECTOR if vector else probe.family({"mi": shape})
        if breaches(floor, [certificate.state]):
            below.append((family, certificate))
            continue
        probe.states.append((family, certificate.state))
        entry["kernels"] += 1
        entry["vector"] += vector
    for family, certificate in below:
        why = None
        if assembles and breaches({"kernels": _minimal(kernels())}, [certificate.state]):
            why = assembles(certificate)
        if why is not None:
            refused[why[:300]] = refused.get(why[:300], 0) + 1
            continue
        probe.states.append((family, certificate.state))
        entry["kernels"] += 1
        entry["vector"] += family == VECTOR
        entry["below"] += 1
    if refused:
        entry["not_assembled"] = _top(refused)
    return entry


def _floor(probe, kernels, problem_type, types, evidence, discarded):
    # The type every request was asked of, by name and by its resolved fields: a floor says
    # which one, so the published type can be told from it (``Synthesis.floor_published``).
    evidence.update(
        requests=probe.requests,
        asked_of=probe.oracle.problem_name,
        asked_type=probe.search.resolved_type(probe.oracle),
    )
    if discarded:  # the instruction shapes that are no family, in the generator's words
        evidence["discarded"] = discarded
    floor = {
        "kernels": _minimal(kernels),
        "problem_type": problem_type,
        "types": types,
        "rule": RULE,
        "source": SOURCE,
        "evidence": evidence,
    }
    # The floor is the least of its collection. Should a kernel of it be below, the floor
    # was built wrongly, and what it leaves out may have a kernel: no floor is returned.
    below = breaches(floor, [state for _, state in probe.states])
    if below:
        raise RuntimeError(f"the kernel floor is above a kernel it was built from: {below}")
    floor["no_kernel"] = no_kernel(floor)
    return floor


def derive(
    search, families, oracle=None, seeds=None, assembles=None, final=None, notes=None, known=()
):
    """The floor of ``search`` (a ``Synthesis`` whose mode is chosen), JSON-ready, or None
    when nothing is claimed: no kernel of the search's own family derives, or the library is
    a vector one whose type has a matrix-instruction kernel. ``notes`` is told why.

    ``families``: the kernel families to ask about, the search's own first. Each names its
    ``instruction`` shape (none for vector kernels), the ``kernels`` to try in order, why
    the search has no kernel of it (``unsearched``; ``unsearched_probe`` where that is said
    of its first kernel) and whether it is ``foreign`` to the kernels the library is built
    from. A family exists when one of its kernels derives and
    ``assembles(certificate)`` is None; it starts from that kernel, and every kernel of it
    that derives counts. The search's own family may also start from the first seed of its
    instruction that derives, a narrow-read one included. ``final(reason, by_assembler)``: a
    refusal of a shape's first kernel after which no other kernel of the shape is asked.

    ``oracle``: the oracle of the problem type the library is planned to be published with.
    Every request here is asked of it, whatever the search's own type: the floor is one of
    the published library. ``seeds``: the genomes the search starts from. They are asked as
    the search asks them and count like every kernel derived here, so no seed kernel is
    below the floor; the oracle keeps each answer, so the search pays nothing for them a
    second time, unless the library is published as another type than it is searched as.
    Without them (None) a floor would rest on a few kernels the search may undercut at its
    first step: nothing is then claimed of the reads, the tiles and the depth, and only the
    buffers are asked.

    ``known``: ``(instruction shape, certificate)`` of the kernels the oracle derived
    before, for whoever asked (``Synthesis.derived_kernels``). They count like those
    derived here (``_join``). The floor is computed once, from all of it, after the last request, and is
    checked against all of it before it is returned.
    """
    probe = _Probe(search, oracle)
    vector = probe.space.mode != "mi"
    wide = [genome for genome in seeds or () if vector or not genome.get("grvw")]
    narrow = [genome for genome in seeds or () if not vector and genome.get("grvw")]
    asked, unfloored = probe.ask_seeds(wide) if wide else [], None
    candidates, families, discarded, foreign = families, [], {}, []
    for index, family in enumerate(candidates):
        reference, legal, refused = _family(probe, family["kernels"], assembles, final)
        if reference is None and index == 0 and seeds:
            # The search's own family: the first of its seeds that derives stands for it, in
            # the order of the seeds, a narrow-read one as a search without a floor asks it.
            unfloored = probe.ask_seeds(narrow, {}) if narrow else []
            found = {id(g): c for g, c in (*zip(wide, asked), *zip(narrow, unfloored))}
            pairs = zip(search.requests(list(seeds), {})[0], (found[id(g)] for g in seeds))
            fits = (
                genome
                for genome, certificate in pairs
                if probe.family(genome) == ()
                and certificate.legal
                and not (assembles and assembles(certificate))
            )
            reference = next(fits, None)
        shape = family.get("instruction") or probe.instruction
        if reference is None:
            discarded[str(shape)] = refused
            continue
        if family.get("foreign"):
            foreign.append(shape)
            continue
        probe.record(legal)
        families.append({"instruction": shape, "reference": reference})
        families[-1]["tried"] = {"kernels": len(family["kernels"]), "derived": len(legal)}
        if refused:
            families[-1]["tried"]["refused"] = _top(refused)
        if family.get("unsearched"):
            # Why the search has no kernel of the family. Where that is its probe kernel, the
            # family may rest on another kernel of the shape.
            why = family["unsearched"]
            if family.get("unsearched_probe") and reference != family["kernels"][0]:
                why += "; another kernel of it derives"
            families[-1]["unsearched"] = why
    why = None
    if foreign:
        why = (
            "TensileLite derives matrix-instruction kernels the search cannot use "
            f"({', '.join(map(str, foreign))}), and the vector kernels do not bound them"
        )
    elif not families or probe.family(families[0]["reference"]) != ():
        why = "no kernel of the search's own family derives for the published problem type"
    if why:
        if notes is not None:  # a note, not a certificate reason: nothing has failed
            notes.append(f"no floor of the size domain is claimed: {why}")
        return None
    transposes = ("TransposeA", "TransposeB")
    problem_type = {name: bool(search.logic_type.get(name)) for name in transposes}
    types = dataclasses.asdict(search.types)
    unit = dict.fromkeys(shape_module.AXES, 1)
    # A read is asserted where it bounds a size: the one implementation says where.
    bounding = [
        name
        for name in READS
        if models.runtime_predicates({name: 2}, unit, problem_type, models.Types(**types))
    ]
    if seeds is None:
        references = [family["reference"] for family in families]
        evidence = {"families": families, "references": references, "unclaimed": UNCLAIMED}
        for name in BUFFERS:
            evidence[name] = _buffer(probe, references, name)
        kernels = lambda: _kernels(probe, dict.fromkeys(bounding, 1))  # noqa: E731
        evidence["derived_before"] = _join(probe, known, discarded, assembles, kernels)
        return _floor(probe, kernels(), problem_type, types, evidence, discarded)
    # The smallest tile of each family as the generator reads it by default and the family's
    # own reference: the kernels its reads and the buffers are asked on.
    for family in families:
        steps, _ = _stairs(probe, family["reference"], ())
        smallest = [step["genome"] for step in (steps or [])[:1]]
        family["kernels"] = _once([*smallest, family["reference"]])
    references = _once([kernel for family in families for kernel in family["kernels"]])
    default = {name: probe.least(name) for name in READS}
    # The narrow-read seeds as a search without a floor asks them, then each narrower width
    # on every kernel they are placed on: a floor the search follows must rest on all of them.
    if unfloored is None:
        unfloored = probe.ask_seeds(narrow, {}) if narrow else []
    placed = _once([{key: genome[key] for key in genome if key != "grvw"} for genome in narrow])
    evidence = {}
    for name, other in zip(READS, reversed(READS)):
        # A read that bounds no size excludes nothing: its widths matter for the tiles only.
        seeded = placed if name in bounding else []
        evidence[name] = _reads(probe, families, seeded, name, other, default[name])

    # A tile or a depth the default read refuses may be one a narrower read takes.
    evidence["families"] = []
    for family in families:
        owner = probe.family(family["reference"])
        narrowest = {name: probe.least(name, owner) for name in READS}
        variants = [{name: width} for name, width in narrowest.items() if type(width) is int]
        if len(variants) == 2:
            variants.append({**variants[0], **variants[1]})
        family["steps"], tiles = _stairs(probe, family["reference"], variants)
        around = [step["genome"] for step in family["steps"] or []]
        depth = _depth(probe, _once(around + [family["reference"]]), variants)
        evidence["families"].append(
            {
                **{
                    key: family[key]
                    for key in ("instruction", "reference", "tried", "unsearched")
                    if key in family
                },
                "tiles": dict(tiles, steps=family["steps"]),
                "DepthU": depth,
            }
        )
    for name in BUFFERS:
        evidence[name] = _buffer(probe, references, name)

    def held(owner=None):
        """The reads the kernels of one family hold at least (of all families without one),
        where a read bounds a size: the least derived, and one element where the narrower
        widths of an operand were not all asked."""
        found = {}
        for name in bounding:
            width = 1 if "cut_short_at" in evidence[name] else probe.least(name, owner)
            if type(width) is int:
                found[name] = width
        return found

    # What the oracle derived before joins the collection: a matrix-instruction library's
    # vector kernels with every tile they have, at their least depth.
    asked_all = {probe.family(family["reference"]): bool(family["steps"]) for family in families}
    asked_all[VECTOR] = True
    kernels = lambda: _kernels(probe, held(), asked_all)  # noqa: E731
    evidence["derived_before"] = _join(probe, known, discarded, assembles, kernels)

    # The narrow-read seeds ask for the reads of their own family, as the search asks once
    # the floor is known: again, should a kernel they derive read less than they were told.
    reads, floored = held(()), []
    while narrow:
        floored = probe.ask_seeds(narrow, reads)
        if held(()) == reads:
            break
        reads = held(())
    legal = lambda found: sum(1 for certificate in found if certificate.legal)  # noqa: E731
    evidence["seeds"] = {
        "asked": len(seeds),
        "derived": legal(asked) + legal(floored),
        "narrow_without_a_floor": {"asked": len(narrow), "derived": legal(unfloored)},
    }

    # Every request is made: the floor is the least of everything derived, whoever asked
    # for it, so no kernel among them is below it.
    for name in READS:
        evidence[name]["derived"] = probe.least(name)
    for family, found in zip(families, evidence["families"]):
        owner = probe.family(family["reference"])
        found["DepthU"]["derived"] = probe.least("DepthU", owner)
        found["reads"] = held(owner)  # what a narrow-read seed of the family asks for
    evidence["references"] = references
    return _floor(probe, kernels(), problem_type, types, evidence, discarded)


def counted(discarded, pairs):
    """``pairs`` (instruction shape, kernel) without the kernels of a shape that is no family
    (``discarded``, as a floor's evidence keeps it): no kernel of such a shape was found
    that the generator derives and the assembler takes."""
    return [(shape, kernel) for shape, kernel in pairs if str(list(shape)) not in discarded]


def family_reads(floor, shape=None):
    """The narrowest reads the kernels of one family carry, where a read bounds a size:
    what a narrow-read seed of that family asks for. ``shape``: its instruction; without
    one, the first family, which is the search's own. Empty for a shape the floor has no
    family of. The floor kernels carry the least of all families: a size a family the
    search cannot use reads is inside the domain, and no seed of another family asks for a
    read its own family refuses."""
    families = floor["evidence"].get("families") or []
    for index, family in enumerate(families):
        if (index == 0 and shape is None) or (shape and list(shape) == family["instruction"]):
            return dict(family.get("reads") or {})
    return {}


def least(floor):
    """The least value of each field over the floor kernels: what every kernel of the library
    asserts at least, field by field (a necessary condition; the kernels decide a size)."""
    kernels = floor["kernels"]
    out = dict(kernels[0])
    for name in EXTENT:
        out[name] = min(kernel[name] for kernel in kernels)
    return out


def _words(entry):
    """The generator's most frequent refusal: why no kernel asserts less."""
    refused = entry.get("refused") or {}
    return next(iter(refused), KEPT_ON if entry.get("kept_on") else "")


def no_kernel(floor):
    """The sizes a floor leaves out, in plain language: each with the predicate that refuses
    them, the generator's words for why no kernel asserts less, and what the API does."""
    kernels, evidence, out = floor["kernels"], floor["evidence"], []
    least_sizes = shape_module.least_sizes(floor)
    corner = dict(dict.fromkeys(shape_module.AXES, 1), **least_sizes)
    for axis, value in least_sizes.items():
        if value > 1:
            steps = evidence[shape_module.READS[axis]]["narrower"]
            refused = [step for step in steps if step.get("refused")]
            out.append(
                {
                    "sizes": f"{axis.upper()} < {value}",
                    "rule": shape_module.no_kernel_reason({**corner, axis: value - 1}, floor),
                    "why": _words(refused[-1]) if refused else "",
                    "api": "accepted",
                }
            )
    loops = "; ".join(
        f"DepthU {kernel['DepthU']} with macro tile {kernel['MacroTile0']} x {kernel['MacroTile1']}"
        for kernel in kernels
    )
    # One condition, as the domain applies it: each floor kernel may fail another check.
    checks = [(name, OFFSETS[name]) for name in BUFFERS if kernels[0][name]]
    if checks:
        out.append(
            {
                "sizes": "every floor kernel fails a 32-bit buffer offset check ("
                + " or ".join(what for _, (what, _) in checks)
                + f"); the floor kernels: {loops}",
                "rule": " or ".join(rule for _, (_, rule) in checks),
                "why": "; ".join(_words(evidence[name]) for name, _ in checks),
                "api": "accepted",
            }
        )
    return out


def breaches(floor, states):
    """What derived kernels (``states``) assert below ``floor``: each must assert at least as
    much, field by field, as some floor kernel. A floor the generator undercuts is no lower
    bound, and the sizes it left out may have had a kernel."""
    kernels, found = floor["kernels"], {}
    first = kernels[0]  # the reads, the buffers and the multiples are those of every kernel
    for state in states:
        for name in READS:
            lowest, value = first.get(name), state.get(name)
            if type(lowest) is int and type(value) is int and value < lowest:
                found[name] = min(value, found.get(name, value))
        for name in BUFFERS:
            if first[name] and state.get(name) is False:
                found[name] = False
        for read, name in zip(READS, MULTIPLES):
            # A larger element multiple matters only where the floor shifts the pointer.
            lowest, value = first.get(name), state.get(name)
            shifts = type(first.get(read)) is int and type(lowest) is int and lowest < first[read]
            if shifts and type(value) is int and value > lowest:
                found[name] = max(value, found.get(name, value))
        extent = [state.get(name) for name in EXTENT]
        if all(type(value) is int for value in extent) and not any(
            all(kernel[name] <= value for name, value in zip(EXTENT, extent)) for kernel in kernels
        ):
            found["tile"] = min(extent, found.get("tile", extent))
    out = [
        f"a derived kernel has {name} {value}, "
        f"{'above' if name in MULTIPLES else 'below'} the floor's {first[name]}"
        for name, value in sorted(found.items())
        if name != "tile"
    ]
    if "tile" in found:
        depth, tile0, tile1 = found["tile"]
        out.append(
            f"a derived kernel has DepthU {depth} with macro tile {tile0} x {tile1}: no floor "
            "kernel asserts as little"
        )
    return out
