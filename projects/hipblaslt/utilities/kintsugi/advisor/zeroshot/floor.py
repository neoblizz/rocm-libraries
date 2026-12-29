# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The floor of a zero-shot library: the least its kernels assert of a size.

Every kernel TensileLite derives carries size predicates: a leading free size is at least the
kernel's global read width, and the operands lie within its 32-bit buffer load and store
offsets. Each predicate only grows with the read widths, the loop depth and the macro tile.
The floor is a short list of floor kernels holding the least values of the kernels the
generator derived in the requests recorded here: each of those kernels asserts at least as
much as one of them. A size every floor kernel refuses is refused by each of them: the
hipBLASLt API accepts the request and no kernel derived serves it. ``shapes.domain`` leaves
such sizes out and records the floor with the generator's words.

The generator is asked, never copied, and what a floor may claim is held to a standard:

E1. Every exclusion rests on requests made of the generator. Each answer is kept with what
    was asked, and the record (``evidence``) is written from them after the last request,
    whatever the order they were made in: the counts, the generator's refusal texts, and
    for a read that leaves sizes out the refusals of the widths below the least derived.
E2. The requests, all of the oracle of the problem type the library is published with:
    (a) seeds: every seed the search starts from, as the search asks it
        (``Synthesis.requests``); a narrow-read seed also with every pair of reads a kernel
        of its family was derived with that is narrower, in an operand, than the family's
        kernels read unasked, and with the family's least reads;
    (b) reads, of each operand, family by family: every registry width below the least the
        family derives, alone and, where no kernel derives it alone, beside every registry
        width of the other operand; on every kernel the family was tried on that derives,
        on its reference, on its smallest tile kernels and, for an operand whose read bounds
        a size, on every kernel the family's narrow-read seeds are placed on;
    (c) tiles, family by family, on its reference as the generator reads it by default:
        every pair of tile and group products from 1 x 1 up to the reference's (at least
        ``TILE_SIDE`` a side) that is not above a pair already derived, in every
        factorization the gene space admits; at the reference's depth and twice it, then,
        while none derives, at every depth of the seed lattice (``genes.SEED_OCTAVES``) and
        every registry depth below it; at each as it is, then, while none derives, with the
        family's least reads that are narrower than its kernels read unasked, each alone
        and both together;
    (d) depth, family by family: the powers of two below the least it derives, on the seed
        lattice of tiles (with the smallest groups the gene space admits and the
        reference's, at the prefetch of the seeds and at the reference's), until one
        derives; then every registry depth below the least, on the smallest tile kernels,
        the reference and the lattice kernel found, and on the first of them with the reads
        of (c), until one derives;
    (e) buffers: ``BufferLoad`` and ``BufferStore`` off beside every value of what the
        generator ties to them (``LOAD_PREFETCH``, ``STORE_SPLITS``, a persistent kernel),
        on the kernels of (b) but the seeds': six requests a kernel, all of them made;
    (f) families: every instruction shape of the generator's tables for the types, ranked by
        the search or not, on its probe kernel, the one an MX plan assembled and the others
        the coverage probe tries (``Synthesis.floor_families``). A shape is no family only
        when the first refusal is the tables' or, by the assembler, of the instruction
        itself, or when none of its kernels derives and assembles.
    (a) to (e) ask by what was derived so far. They are run again until a round makes no
    request that was not made before, so each list above is whole for the kernels the floor
    is built from. Should that take more than ``ROUNDS`` rounds, nothing is claimed of
    reads, tiles and depth.
E3. An enumeration that runs out of its request budget claims nothing of its field (a 1 x 1
    tile, a read of one element), and a floor asked before the seeds are known claims
    nothing of reads, tiles and depth.
E4. One collection. The kernels these requests derive count with every kernel the oracle had
    derived before, for whoever asked (the mode probes and the gene-space probes of the
    search). Nothing of the floor is decided while requests are still made: the floor
    kernels are built once, from all of them, after the last one, and no floor is returned
    that is above one of them. The certificate holds every kernel the search's oracle
    derives afterwards, scored or not, and every kernel the library publishes against the
    floor (``Synthesis.floor_breaches``): one that asserts less than every floor kernel
    fails it, and the job reports what the floor leaves out as unverified. The domain is not
    widened after its sizes were drawn. Two kinds of derivation are no kernel, at both
    times: one of an instruction shape that is no family by (f), and one below the floor
    that the assembler refuses, whose refusal is kept.
E5. A library published as another problem type than the floor was asked of fails the same
    way: nothing was asked of that type.

The limit: the floor is the least of the kernels derived in these requests, not of every
kernel TensileLite could derive. One it derives only for a combination of genes outside E2
(a tile at a depth that is neither on the seed lattice nor below it, a read on a kernel no
family was tried on and no seed is placed on) is not excluded by evidence; E4 fails the
certificate when a search derives it.

A vector library has the one family of its seeds. Where TensileLite derives a
matrix-instruction shape for its type, the vector kernels do not bound those kernels, and no
floor is claimed. A matrix-instruction library whose type also has vector kernels: those the
oracle derived are kernels of the type and count, as a family of their own, so the floor is
at or below them. That family is not enumerated: no tile, depth or read of a vector kernel
is asked beyond the ones derived.
"""

from __future__ import annotations

import collections
import dataclasses

from .. import models
from . import genes as gene_module
from . import oracle as oracle_module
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
ROUNDS = 6  # times the passes are run until one round asks nothing new, else nothing is claimed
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
SEEDS = ("seed",)  # the pass that asks the seeds
UNCLAIMED = (
    "the seeds of the search were not given: nothing is claimed of the reads, the tiles and "
    "the depth"
)
UNSETTLED = (
    f"the requests did not settle in {ROUNDS} rounds: nothing is claimed of the reads, the "
    "tiles and the depth"
)
SOURCE = (
    "TensileLite's generator, asked through the library's oracle with its pins "
    "(advisor/zeroshot/floor.py)"
)
RULE = (
    "a size is outside only when every one of these kernels refuses it "
    "(models.runtime_predicates): each predicate only grows with these fields, and every "
    "kernel TensileLite derived for the library in the requests recorded asserts at least "
    "as much as one of them; a kernel derived later that asserts less fails the certificate"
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


_Answer = collections.namedtuple("_Answer", "family genome extra named certificate")


class _Probe:
    """Requests of one library's generator, and the one collection of the kernels derived
    for it. Every request goes to one oracle, that of the problem type the library is
    published with, and is made once: a pass that asks it again is given the answer kept.

    Each answer is kept with what was asked (``answers``) and each pass with the requests it
    asked (``passes``), so the record of a floor is written from them after the last
    request, whatever the order the passes ran in. The collection (``kernels``) is every
    legal answer, and what the oracle had derived before (``_join``). The passes look at it
    only to choose what to ask next; the floor is read from it once, at the end.
    """

    def __init__(self, search, oracle=None):
        self.search = search
        self.oracle = oracle or search.oracle
        self.instruction = search.instruction if search.mode == "mi" else None
        self.space = gene_module.Space(
            search.mode, search.arch, wavefront=32 if search.oracle.facts["wave32"] else 64
        )
        self.tile = TILE_GENE[search.mode]
        self.answers = {}  # request -> _Answer
        self.passes = {}  # pass -> the requests it asked, in the order it first asked them
        self.kernels = []  # (family, state, whether its request named a read; None: not ours)
        self.cut = {}  # pass -> where it ran out of requests: its field claims nothing

    @property
    def requests(self):
        return len(self.answers)

    @property
    def states(self):
        return [(family, state) for family, state, _ in self.kernels]

    def family(self, genome):
        """The kernel family of a genome: its instruction shape, and ``()`` for the search's
        own shape (the family of the seeds) and for a vector kernel."""
        shape = tuple(genome.get("mi") or ())
        return () if shape == tuple(self.instruction or ()) else shape

    def base(self, genome):
        """``genome`` as the generator reads it by default: a narrow-read genome of a
        matrix-instruction library without its read gene."""
        if self.instruction and genome.get("grvw"):
            return {key: value for key, value in genome.items() if key != "grvw"}
        return genome

    def _made(self, tag, genomes, params, extra=None, limit=None):
        """The certificates of ``params``, asked for pass ``tag``; None, with nothing asked,
        when the pass would then have asked more than ``limit`` requests."""
        keys = [oracle_module.genome_key(item) for item in params]
        asked = self.passes.setdefault(tag, {})
        if limit is not None and len({*asked, *keys}) > limit:
            return None
        fresh = {key: item for key, item in zip(keys, params) if key not in self.answers}
        found = dict(zip(fresh, self.oracle.derive_many(list(fresh.values()))))
        for key, genome in zip(keys, genomes):
            if key in found and key not in self.answers:
                named = any(name in (extra or {}) for name in READS)
                named = named or bool(self.instruction and genome.get("grvw"))
                answer = _Answer(self.family(genome), genome, extra, named, found[key])
                self.answers[key] = answer
                if answer.certificate.legal:
                    self.kernels.append((answer.family, answer.certificate.state, named))
        asked.update(dict.fromkeys(keys))
        return [self.answers[key].certificate for key in keys]

    def ask(self, tag, genomes, extra=None, limit=None):
        """Certificates of ``genomes`` with ``extra`` set as asked, after the pins. A genome
        that names an instruction shape is asked as a kernel of that shape."""
        params = [
            self.search.params([genome], genome.get("mi") or self.instruction)[0]
            for genome in genomes
        ]
        if extra:
            params = [dict(item, **extra) for item in params]
        return self._made(tag, genomes, params, extra, limit)

    def ask_seeds(self, genomes, reads=None):
        """``(genome, certificate)`` of seed genomes, asked as the search asks them
        (``Synthesis.requests``): a narrow-read one with ``reads`` where they are given."""
        if not genomes:
            return []
        asked, params = self.search.requests(genomes, reads)
        return list(zip(asked, self._made(SEEDS, asked, params, reads)))

    def asked(self, tag):
        """The answers to the requests of a pass, in the order it asked them."""
        return [self.answers[key] for key in self.passes.get(tag, ())]

    def drop(self, family):
        """Take what derived of a shape that is no family out of the collection."""
        self.kernels = [kernel for kernel in self.kernels if kernel[0] != family]

    def least(self, name, family=None, named=None):
        """The least value of a field among the kernels (of one family; ``named`` False:
        among those whose request named no read)."""
        values = [
            state[name]
            for owner, state, how in self.kernels
            if type(state.get(name)) is int
            and (family is None or family == owner)
            and (named is None or named is how)
        ]
        return min(values, default=None)

    def pairs(self, family):
        """Every pair of reads a kernel of ``family`` was derived with that is narrower, in
        an operand, than its kernels read unasked; in order."""
        default = [self.least(name, family, named=False) for name in READS]
        found = {
            tuple(state.get(name) for name in READS)
            for owner, state, _ in self.kernels
            if owner == family
        }
        return sorted(
            pair
            for pair in found
            if all(type(width) is int for width in pair)
            and any(wide is None or width < wide for width, wide in zip(pair, default))
        )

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

    def groups(self):
        """The smallest groups the gene space admits: one wave a side where it takes that,
        else the least thread grids of the registry (no vector kernel has a group of one)."""
        if self.space.admits(self.space.genes["wg"], (1, 1)):
            return [(1, 1)]
        grids = sorted(self.space.grids)
        return [
            g for g in grids if not any(o != g and o[0] <= g[0] and o[1] <= g[1] for o in grids)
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
            for group0, group1 in _once([*self.groups(), (genome["wg0"], genome["wg1"])]):
                for tile0 in sides:
                    for tile1 in sides:
                        request = dict(genome, wg0=group0, wg1=group1, pgr=prefetch)
                        request[f"{self.tile}0"], request[f"{self.tile}1"] = tile0, tile1
                        if self.admits(request):
                            out.append(request)
        return out


# --- the passes: each only asks, and may be run again -----------------------------------------


def _family(probe, owner, kernels, assembles, final):
    """``(reference, legal, refused)`` of the kernels a family is tried on, in order: the
    first that derives and that the assembler takes (``assembles(certificate)`` is None), the
    genomes that derive, and ``{reason: count}`` of the others. All are asked, unless the
    first one's refusal is final (``final(reason, by_assembler)``): the generator's, by its
    instruction tables, or the assembler's, of the instruction itself."""
    reference, legal, refused = None, [], {}
    for first, batch in ((True, kernels[:1]), (False, kernels[1:])):
        found = probe.ask(("family", owner), batch) if batch else ()
        for genome, certificate in zip(batch, found):
            if certificate.legal:
                legal.append(genome)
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


def _variants(probe, owner):
    """The reads a family's tiles and depths are also asked with: each least read of the
    family that is narrower than its kernels read unasked, alone, and both together."""
    narrow = {}
    for name in READS:
        least = probe.least(name, owner)
        if type(least) is int and least != probe.least(name, owner, named=False):
            narrow[name] = least
    return [{name: width} for name, width in narrow.items()] + [narrow] * (len(narrow) == 2)


def _stairs(probe, family):
    """The smallest macro tiles of a family: the pairs of side products (tile gene times
    group gene) the generator derives a kernel for with no smaller pair derived, found by
    asking every pair from the smallest up to the reference kernel's (``TILE_SIDE`` a side
    at least), on the reference as the generator reads it by default.

    Each pair is asked at the near depths (``_Probe.depths``), then, while none derives, at
    the far ones; at each as it is, then, while none derives, with each of ``_variants``.
    Returns the steps: per pair its products, a genome and the derived tile. None when the
    requests ran out first (``TILE_REQUESTS``): the family then claims nothing of its tile.
    """
    tag = ("tile", family["owner"])
    if tag in probe.cut:
        return None
    genome, variants = probe.base(family["reference"]), _variants(probe, family["owner"])
    sides = [max(product, TILE_SIDE) for product in probe.products(genome)]
    steps, below = [], sides[1] + 1  # a pair is a step only with a smaller second side
    for first in range(1, sides[0] + 1):
        for second in range(1, below):
            asks = [
                (requests, extra)
                for requests in probe.tiles(genome, (first, second))
                for extra in (None, *variants)
                if requests
            ]
            for requests, extra in asks:
                found = probe.ask(tag, requests, extra, limit=TILE_REQUESTS)
                if found is None:
                    probe.cut[tag] = [first, second]
                    return None
                legal = [(g, c.state) for g, c in zip(requests, found) if c.legal]
                if legal:
                    step = {"products": [first, second], "genome": legal[0][0]}
                    step.update({name: legal[0][1][name] for name in TILES})
                    if extra:
                        step["with"] = extra
                    steps.append(step)
                    below = second
                    break
            if below == second:
                break
        if below == 1:
            break
    return steps


def _depth(probe, family):
    """The shallower loops of a family, in two passes below the least depth it derives.

    A depth may be one only some tiles take, so the powers of two are asked first on the
    whole seed lattice of the tile genes (``_Probe.lattice`` of the reference as the
    generator reads it), a few kernels at once, until one derives. Then every registry depth
    below, ascending: on the family's smallest tile kernels, that reference and the lattice
    kernel found, and on the first of them with each of ``_variants``; a few depths at once,
    until one derives.
    """
    tag, owner = ("depth", family["owner"]), family["owner"]
    base, variants = probe.base(family["reference"]), _variants(probe, family["owner"])
    references = _once([*(step["genome"] for step in family["steps"] or ()), base])
    lattice = probe.lattice(base)
    for depth in (d for d in probe.space.domains["du"] if d & (d - 1) == 0):
        if depth >= probe.least("DepthU", owner):
            break
        for start in range(0, len(lattice), LATTICE_BATCH):
            batch = [dict(genome, du=depth) for genome in lattice[start : start + LATTICE_BATCH]]
            legal = [g for g, c in zip(batch, probe.ask(tag, batch)) if c.legal]
            if legal:
                references = _once([*references, legal[0]])
                break
    depths = [d for d in probe.space.domains["du"] if d < probe.least("DepthU", owner)]
    start, count = 0, 1
    while start < len(depths):
        batch = depths[start : start + count]
        found = probe.ask(tag, [dict(genome, du=depth) for depth in batch for genome in references])
        for extra in variants:
            found += probe.ask(tag, [dict(references[0], du=depth) for depth in batch], extra)
        if any(certificate.legal for certificate in found):
            break
        start, count = start + count, min(DEPTH_BATCH, 2 * count)


def _targets(family, placed=()):
    """The kernels of a family that its reads and the buffers are asked on: every kernel it
    was tried on that derives, its reference, its smallest tile kernels, and ``placed``."""
    steps = [step["genome"] for step in family.get("steps") or ()]
    return _once([*family["legal"], family["reference"], *steps, *placed])


def _reads(probe, families, name, other, placed):
    """The narrower reads of one operand, family by family: each registry width below the
    least the family derives, ascending, on the family's kernels (``_targets``; ``placed``:
    per family, the kernels its narrow-read seeds are placed on). A width is asked alone
    and, where no kernel derives it so, beside every registry width of the other operand,
    which a narrower read may need. Should the requests run out (``READ_REQUESTS``), the
    operand claims nothing."""
    tag = ("read", name)
    registry = gene_module.registry(name, probe.search.arch)
    widths = sorted(value for value in registry if type(value) is int and value > 0)
    for family in families if tag not in probe.cut else ():
        kernels = _targets(family, placed.get(family["owner"], ()))
        for width in widths:
            least = probe.least(name, family["owner"])
            if least is not None and width >= least:
                break
            for extras in ([{name: width}], [{name: width, other: beside} for beside in widths]):
                found = []
                for extra in extras:
                    answers = probe.ask(tag, kernels, extra, limit=READ_REQUESTS)
                    if answers is None:
                        probe.cut[tag] = width
                        return
                    found += answers
                if any(c.legal and c.state.get(name) == width for c in found):
                    break


def _buffers(probe, families):
    """Each buffer off beside every value of what the generator ties to it, on every kernel
    of every family (``_targets``): six requests a kernel, all of them made. Whether a
    kernel without a buffer exists is read from everything derived, at the end."""
    for family in families:
        kernels = _targets(family)
        for prefetch in LOAD_PREFETCH:
            genomes = [dict(genome, pgr=prefetch) for genome in kernels]
            probe.ask(("buffer", "BufferLoad"), genomes, {"BufferLoad": False})
        for split in STORE_SPLITS:
            probe.ask(("buffer", "BufferStore"), kernels, {"BufferStore": False, **split})
        persistent = [dict(genome, sk=PERSISTENT) for genome in kernels]
        probe.ask(("buffer", "BufferStore"), persistent, {"BufferStore": False})


def _seed_reads(probe, owner, least):
    """The reads the narrow-read seeds of a family are asked with beside their own: every
    narrow pair of reads a kernel of the family was derived with (``_Probe.pairs``), and
    its least reads."""
    return [*(dict(zip(READS, pair)) for pair in probe.pairs(owner)), least]


def _narrowest(names, certificates):
    """Of one genome's answers under several reads, the places of the kernels to keep: for
    each least combination of the reads that bound a size (``names``), the first answer
    that derives it."""
    reads = {
        index: tuple(certificate.state.get(name) for name in names)
        for index, certificate in enumerate(certificates)
        if certificate.legal
    }
    kept = {}
    for index, mine in reads.items():
        beaten = any(o != mine and all(a <= b for a, b in zip(o, mine)) for o in reads.values())
        if not beaten:
            kept.setdefault(mine, index)
    return sorted(kept.values())


# --- the floor of the collection --------------------------------------------------------------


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
    passes have run. ``kernels()``: the floor kernels of the collection as it stands.

    The kernels of a shape that is no family are none (``counted``). A kernel below the
    floor of everything else counts only if the assembler takes it (``assembles``): one the
    toolchain cannot build is no kernel, and the refusal is kept. A vector kernel of a
    matrix-instruction library is a kernel of its type like the others: it is of a family
    of its own (``VECTOR``), of which nothing further is asked. Returns the record.
    """
    entry, refused, below = {"kernels": 0, "vector": 0, "below": 0}, {}, []
    floor = {"kernels": _minimal(kernels())}
    for shape, certificate in counted(discarded, known):
        vector = not shape and probe.instruction is not None
        family = VECTOR if vector else probe.family({"mi": shape})
        if breaches(floor, [certificate.state]):
            below.append((family, certificate))
            continue
        probe.kernels.append((family, certificate.state, None))
        entry["kernels"] += 1
        entry["vector"] += vector
    for family, certificate in below:
        why = None
        if assembles and breaches({"kernels": _minimal(kernels())}, [certificate.state]):
            why = assembles(certificate)
        if why is not None:
            refused[why[:300]] = refused.get(why[:300], 0) + 1
            continue
        probe.kernels.append((family, certificate.state, None))
        entry["kernels"] += 1
        entry["vector"] += family == VECTOR
        entry["below"] += 1
    if refused:
        entry["not_assembled"] = _top(refused)
    return entry


# --- the record: written from what was asked, after the last request ---------------------------


def _steps(probe, name, owner=None):
    """What the read requests of an operand said (of one family's kernels), width by width:
    how many asked for it, and the request that derived it or the generator's refusals."""
    steps = {}
    for answer in probe.asked(("read", name)):
        if owner is None or answer.family == owner:
            width = answer.extra[name]
            step = steps.setdefault(width, {"asked": width, "requests": 0, "refused": {}})
            step["requests"] += 1
            if answer.certificate.legal and answer.certificate.state.get(name) == width:
                step.setdefault("derived_with", answer.extra)
            _merge(step["refused"], _why([answer.certificate]))
    for step in steps.values():
        if "derived_with" in step:
            del step["refused"]
        else:
            step["refused"] = _top(step["refused"])
    return [steps[width] for width in sorted(steps)]


def _read_record(probe, name):
    """The record of one operand's read. ``narrower``: the widths below the least read any
    kernel derives, each refused by every family, and that least where a read request
    derived it; what one family was told of the other widths is in its own record."""
    least, default = probe.least(name), probe.least(name, named=False)
    entry = {"default": default, "requests": len(probe.passes.get(("read", name), ()))}
    seeds = [a.certificate for a in probe.asked(SEEDS) if a.named and a.certificate.legal]
    seeds = [certificate.state.get(name) for certificate in seeds]
    seeds = min((width for width in seeds if type(width) is int), default=None)
    if seeds is not None and seeds != default:
        entry["narrow_seeds"] = seeds
    if ("read", name) in probe.cut:
        entry["cut_short_at"] = probe.cut["read", name]
    entry["narrower"] = [
        step
        for step in _steps(probe, name)
        if least is None
        or step["asked"] < least
        or "derived_with" in step
        and step["asked"] == least
    ]
    entry["derived"] = least
    return entry


def _buffer_record(probe, name):
    answers = probe.asked(("buffer", name))
    legal = [answer.certificate for answer in answers if answer.certificate.legal]
    off = [certificate for certificate in legal if certificate.state.get(name) is False]
    entry = {"asked_of": probe.oracle.problem_name, "requests": len(answers)}
    entry["kept_on"] = len(legal) - len(off)
    if off:  # how the first request that derived a kernel without the buffer asked for it
        asked = off[0].genome
        entry["derived_off_with"] = {key: asked[key] for key in BUFFER_KEYS if key in asked}
    entry["refused"] = _top(_why(answer.certificate for answer in answers))
    return entry


def _family_record(probe, family, enumerated=True):
    """The record of one family: where it starts, what it was tried on, and what its tile
    and depth passes were told."""
    owner = family["owner"]
    entry = {"instruction": family["instruction"], "reference": family["reference"]}
    entry["tried"] = {"kernels": len(family["kernels"]), "derived": len(family["legal"])}
    if family["refused"]:
        entry["tried"]["refused"] = _top(family["refused"])
    if family.get("unsearched"):
        # Why the search has no kernel of the family. Where that is its probe kernel, the
        # family may rest on another kernel of the shape.
        entry["unsearched"] = family["unsearched"]
        if family.get("unsearched_probe") and family["reference"] != family["kernels"][0]:
            entry["unsearched"] += "; another kernel of it derives"
    if not enumerated:
        return entry
    tiles, depths = probe.asked(("tile", owner)), probe.asked(("depth", owner))
    entry["tiles"] = {
        "requests": len(tiles),
        "depths": sum(probe.depths(probe.base(family["reference"])), []),
        "steps": family["steps"],
        "refused": _top(_why(answer.certificate for answer in tiles)),
    }
    if ("tile", owner) in probe.cut:
        entry["tiles"]["cut_short_at"] = probe.cut["tile", owner]
    # The least depth of the family's kernels that another pass asked for, and what the
    # depth pass derived below it.
    only = set(probe.passes.get(("depth", owner), ()))
    for tag, asked in probe.passes.items():
        only -= set(asked) if tag != ("depth", owner) else set()
    elsewhere = [
        answer.certificate.state["DepthU"]
        for key, answer in probe.answers.items()
        if answer.family == owner and answer.certificate.legal and key not in only
    ]
    found = [a.certificate.state["DepthU"] for a in depths if a.certificate.legal]
    entry["DepthU"] = {"default": min(elsewhere, default=None), "requests": len(depths)}
    if found and (not elsewhere or min(found) < min(elsewhere)):
        entry["DepthU"]["derived_at"] = min(found)
    entry["DepthU"]["refused"] = _top(_why(answer.certificate for answer in depths))
    entry["DepthU"]["derived"] = probe.least("DepthU", owner)
    entry["narrower"] = {name: _steps(probe, name, owner) for name in READS}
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
    from. A family exists when one of its kernels derives and ``assembles(certificate)`` is
    None: the first such kernel is its reference, where its tiles and depths start, and
    every kernel of it that derives is asked for its reads and the buffers. The search's own
    family may also start from the first seed of its instruction that derives.
    ``final(reason, by_assembler)``: a refusal of a shape's first kernel after which no
    other kernel of the shape is asked.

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
    derived here (``_join``). The floor is computed once, from all of it, after the last
    request, and is checked against all of it before it is returned.
    """
    probe = _Probe(search, oracle)
    vector = probe.instruction is None
    found = []
    for family in families:
        shape = family.get("instruction") or probe.instruction
        owner = probe.family({"mi": shape})
        reference, legal, refused = _family(probe, owner, family["kernels"], assembles, final)
        if reference is None and found:  # what derived of a shape that is no family
            probe.drop(owner)
        found.append(dict(family, instruction=shape, owner=owner, legal=legal, refused=refused))
        found[-1]["reference"] = reference
    wide = [genome for genome in seeds or () if vector or not genome.get("grvw")]
    narrow = [genome for genome in seeds or () if not vector and genome.get("grvw")]
    asked = dict(zip(map(id, (*wide, *narrow)), (*probe.ask_seeds(wide), *probe.ask_seeds(narrow))))
    if found[0]["reference"] is None:
        # The search's own family: the first seed of its instruction that derives stands for
        # it, in the order of the seeds, a narrow-read one as the search asks it.
        fits = (
            genome
            for genome, certificate in (asked[id(seed)] for seed in seeds or ())
            if probe.family(genome) == ()
            and certificate.legal
            and not (assembles and assembles(certificate))
        )
        found[0]["reference"] = next(fits, None)
    families, discarded, foreign = [], {}, []
    for family in found:
        if family["reference"] is None:
            discarded[str(family["instruction"])] = family["refused"]
        elif family.get("foreign"):
            foreign.append(family["instruction"])
        else:
            families.append(family)
    why = None
    if foreign:
        why = (
            "TensileLite derives matrix-instruction kernels the search cannot use "
            f"({', '.join(map(str, foreign))}), and the vector kernels do not bound them"
        )
    elif found[0]["reference"] is None:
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

    def held(owner=None):
        """The reads the kernels of one family hold at least (of all families without one),
        where a read bounds a size: the least derived, and one element where the narrower
        widths of an operand were not all asked."""
        reads = {}
        for name in bounding:
            width = 1 if ("read", name) in probe.cut else probe.least(name, owner)
            if type(width) is int:
                reads[name] = width
        return reads

    def claims():
        """``{family: whether every smaller tile of it was asked}``; the vector kernels of a
        matrix-instruction library with every tile they have, at their least depth."""
        return {**{f["owner"]: bool(f.get("steps")) for f in families}, VECTOR: True}

    if seeds is None:
        _buffers(probe, families)
        kernels = lambda: _kernels(probe, dict.fromkeys(bounding, 1))  # noqa: E731
        joined = _join(probe, known, discarded, assembles, kernels)
        evidence = {"families": [_family_record(probe, f, False) for f in families]}
        evidence["unclaimed"] = UNCLAIMED
    else:
        # The narrow-read seeds by family, and the kernels they are placed on: the reads of
        # an operand that bounds a size are asked on those too.
        narrow_of, placed = {}, {}
        for genome, _ in probe.ask_seeds(narrow):
            narrow_of.setdefault(probe.family(genome), []).append(genome)
        for owner, genomes in narrow_of.items():
            placed[owner] = _once([probe.base(genome) for genome in genomes])
        kernels = lambda: _kernels(probe, held(), claims())  # noqa: E731
        joined, settled = None, False
        # Each pass asks by what the collection holds, so the passes are run again until a
        # round makes no request that was not made before: every list is then whole.
        for rounds in range(1, ROUNDS + 1):
            before = probe.requests
            for family in families:
                family["steps"] = _stairs(probe, family)
                _depth(probe, family)
            for name, other in zip(READS, reversed(READS)):
                _reads(probe, families, name, other, placed if name in bounding else {})
            _buffers(probe, families)
            for owner, genomes in narrow_of.items():
                for reads in _seed_reads(probe, owner, held(owner)):
                    probe.ask_seeds(genomes, reads)
            if joined is None:
                joined = _join(probe, known, discarded, assembles, kernels)
            elif probe.requests == before:
                settled = True
                break
        if not settled:  # nothing is claimed of reads, tiles and depth
            kernels = lambda: _kernels(probe, dict.fromkeys(bounding, 1))  # noqa: E731
        evidence = {name: _read_record(probe, name) for name in READS}
        evidence["families"] = [_family_record(probe, family) for family in families]
        for family, record in zip(families, evidence["families"]):
            owner = family["owner"]
            # What the narrow-read seeds of the family were asked with, and of those reads
            # the ones that gave a seed a kernel its own request did not: the search asks
            # its narrow-read genomes for them as well (``seed_reads``).
            record["reads"] = held(owner)
            record["pairs"] = [list(pair) for pair in probe.pairs(owner)]
            options = _seed_reads(probe, owner, held(owner)) if settled else []
            mine = narrow_of.get(owner, [])
            answers = [probe.ask_seeds(mine, reads) for reads in (None, *options)]
            needed = set()
            for one in zip(*answers):  # one seed: as it asks, then with each of the reads
                needed.update(_narrowest(bounding, [certificate for _, certificate in one]))
            if needed - {0}:
                record["seed_reads"] = [options[index - 1] for index in sorted(needed - {0})]
        legal = lambda found: sum(1 for _, certificate in found if certificate.legal)  # noqa: E731
        named = [answer.certificate.legal for answer in probe.asked(SEEDS) if answer.named]
        evidence["seeds"] = {
            "asked": len(seeds),
            "derived": legal(probe.ask_seeds(wide)) + legal(probe.ask_seeds(narrow)),
            "narrow": {"asked": len(narrow), "requests": len(named), "derived": sum(named)},
        }
        evidence["rounds"] = rounds
        if not settled:
            evidence["unclaimed"] = UNSETTLED
    for name in BUFFERS:
        evidence[name] = _buffer_record(probe, name)
    evidence["references"] = _once([k for family in families for k in _targets(family)])
    evidence["derived_before"] = joined
    return _floor(probe, kernels(), problem_type, types, evidence, discarded)


def counted(discarded, pairs):
    """``pairs`` (instruction shape, kernel) without the kernels of a shape that is no family
    (``discarded``, as a floor's evidence keeps it): no kernel of such a shape was found
    that the generator derives and the assembler takes."""
    return [(shape, kernel) for shape, kernel in pairs if str(list(shape)) not in discarded]


def seed_reads(floor, shape):
    """The reads a narrow-read genome of an instruction shape is asked for beside its own:
    those the floor found to give a seed of that family a kernel its own request does not.
    None for a shape the floor has no family of."""
    for family in floor["evidence"].get("families") or ():
        if family["instruction"] == (list(shape) if shape else None):
            return [dict(reads) for reads in family.get("seed_reads") or ()]
    return []


def narrowest(floor, certificates):
    """Of one genome's answers under several reads, the kernels to keep: for each least
    combination of the reads that bound a size, the first answer that derives it."""
    names = [name for name in READS if name in floor["kernels"][0]]
    return [certificates[index] for index in _narrowest(names, certificates)]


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
