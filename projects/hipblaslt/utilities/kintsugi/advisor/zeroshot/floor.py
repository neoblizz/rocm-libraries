# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The floor of a zero-shot library: the least any of its kernels asserts of a size.

Every kernel TensileLite derives carries size predicates: a leading free size is at least the
kernel's global read width, and the operands lie within its 32-bit buffer load and store
offsets. The floor takes, field by field, the least value the generator derives for the
library (its problem type, its instruction shapes and its pins): the narrowest read of each
operand, the shallowest loop, the smallest macro tile, and whether a kernel without buffer
loads or stores exists. Each predicate only grows with those fields, so a size the floor
refuses is refused by every kernel: the hipBLASLt API accepts the request and no kernel serves
it. ``shapes.domain`` leaves such sizes out and records the floor with the generator's words.

The generator is asked, never copied. Each smaller value is requested on legal reference
kernels in a fixed order, through the library's own oracle and pins, and what the generator
derives or says decides. The least value any derived kernel carries is the floor; a field
whose smaller values were not all asked claims nothing. Nothing here reads what a search
finds: ``breaches`` is the check that a search derived no kernel below the floor.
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
REFERENCES = 3  # legal kernels the reads and the buffers are requested on
TILE_REQUESTS = 96  # requests spent on the smaller tiles of one side before it claims nothing
# What the generator ties to the buffers: the prefetching read path to loads, the split and
# persistent execution to stores.
LOAD_PREFETCH = (0, 1, 2)
STORE_SPLITS = ({}, {"GlobalSplitU": 1})
PERSISTENT = 3
# The parameters of a request that say how a buffer was turned off.
BUFFER_KEYS = (*BUFFERS, "PrefetchGlobalRead", "GlobalSplitU", "StreamK")
SOURCE = (
    "TensileLite's generator, asked through the library's oracle with its pins "
    "(advisor/zeroshot/floor.py)"
)
RULE = (
    "a size this kernel refuses (models.runtime_predicates) is refused by every kernel "
    "TensileLite derives for the library: each predicate only grows with these fields"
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


class _Probe:
    """Requests of one library's generator, and the state of every kernel it derived."""

    def __init__(self, search):
        self.search = search
        self.instruction = search.instruction if search.mode == "mi" else None
        self.space = gene_module.Space(
            search.mode, search.arch, wavefront=32 if search.oracle.facts["wave32"] else 64
        )
        self.requests = 0
        self.states = []

    def ask(self, genomes, extra=None, oracle=None):
        """Certificates of ``genomes`` with ``extra`` set as asked, after the pins."""
        params = self.search.params(genomes, self.instruction)
        if extra:
            params = [dict(item, **extra) for item in params]
        self.requests += len(params)
        asked = oracle or self.search.oracle
        found = asked.derive_many(params)
        if asked is self.search.oracle:
            self.states += [certificate.state for certificate in found if certificate.legal]
        return found

    def least(self, name):
        values = [state[name] for state in self.states if type(state.get(name)) is int]
        return min(values, default=None)

    def admits(self, genome):
        """Whether the tile and group genes of ``genome`` are in the gene space."""
        genes, tile = self.space.genes, TILE_GENE[self.space.mode]
        return all(
            self.space.admits(genes[f"{tile}{side}"], genome[f"{tile}{side}"]) for side in (0, 1)
        ) and self.space.admits(genes["wg"], (genome["wg0"], genome["wg1"]))

    def partners(self, genome, side, group):
        """The other side's (tile, group) values a smaller side is requested beside, small
        ones first. A vector work group is a registry grid, so its other side takes what the
        registry pairs with ``group``."""
        tile, other = TILE_GENE[self.space.mode], 1 - side
        own = (genome[f"{tile}{other}"], genome[f"wg{other}"])
        if self.space.mode == "mi":
            options = {(1, 1), (1, 2), (2, 1), (2, 2), own}
        else:
            paired = sorted(grid[other] for grid in self.space.grids if grid[side] == group)
            tiles = {self.space.domains[f"{tile}{other}"][0], own[0]}
            options = {(t, g) for t in tiles for g in [*paired[:2], own[1]]}
        return sorted(options, key=lambda option: (option[0] * option[1], option))

    def smaller_tiles(self, genome, side, product):
        """The requests of ``genome`` whose tile and group genes of ``side`` multiply to
        ``product``, each at the genome's depth and twice it, small partners first."""
        tile, other = TILE_GENE[self.space.mode], 1 - side
        depths = [d for d in (genome["du"], 2 * genome["du"]) if d in self.space.domains["du"]]
        for size in (t for t in range(1, product + 1) if product % t == 0):
            for partner in self.partners(genome, side, product // size):
                request = dict(genome)
                request[f"{tile}{side}"], request[f"wg{side}"] = size, product // size
                request[f"{tile}{other}"], request[f"wg{other}"] = partner
                if self.admits(request):
                    yield [dict(request, du=depth) for depth in depths]


def _tile(probe, references, side, reads=None, below=None):
    """The smaller macro tiles of ``side``: every product of its tile and group genes below
    the references' own (or ``below``), ascending, until the generator derives one.

    ``(found, genome, entry)``: True with the first genome derived, False when every smaller
    product was refused, None when the requests ran out first (the side then claims nothing).
    """
    tile = TILE_GENE[probe.space.mode]
    own = max(genome[f"{tile}{side}"] * genome[f"wg{side}"] for genome in references)
    entry, refused = {"requests": 0}, {}
    for product in range(1, below or own):
        for genome in references:
            for step in probe.smaller_tiles(genome, side, product):
                if entry["requests"] + len(step) > TILE_REQUESTS:
                    entry.update(cut_short_at=product, refused=_top(refused))
                    return None, None, entry
                found = probe.ask(step, reads)
                entry["requests"] += len(step)
                legal = [g for g, certificate in zip(step, found) if certificate.legal]
                if legal:
                    entry.update(derived_at=product, refused=_top(refused))
                    return True, legal[0], entry
                _merge(refused, _why(found))
    entry["refused"] = _top(refused)
    return False, None, entry


def _reads(probe, references, name, other):
    """The narrower reads of one operand: each registry width below the references' own,
    ascending, as asked; beside the other operand as it is, then at each of its registry
    widths. ``(request, entry)``: the parameters a narrower read was first derived with
    (None if none was), and the evidence."""
    widths = [
        value
        for value in gene_module.registry(name, probe.search.arch)
        if type(value) is int and value > 0
    ]
    own = probe.least(name)
    entry = {"default": own, "narrower": []}
    for width in (value for value in widths if own is None or value < own):
        step, refused = {"asked": width, "requests": 0}, {}
        entry["narrower"].append(step)
        for beside in (None, *widths):
            request = {name: width} if beside is None else {name: width, other: beside}
            found = probe.ask(references, request)
            step["requests"] += len(found)
            if any(c.legal and c.state.get(name) == width for c in found):
                step["derived_with"] = request
                return request, entry
            _merge(refused, _why(found))
        step["refused"] = _top(refused)
    return None, entry


def _depth(probe, references, narrow):
    """The shallower loops: every registry depth below the least one derived so far,
    ascending, on the reference kernels and the narrow-read forms of the first, until the
    generator derives one."""
    least = probe.least("DepthU")
    entry, refused = {"default": least, "requests": 0}, {}
    for depth in (d for d in probe.space.domains["du"] if least is None or d < least):
        batch = [dict(genome, du=depth) for genome in references]
        found = probe.ask(batch)
        for request in narrow:
            found += probe.ask(batch[:1], request)
        entry["requests"] += len(found)
        if any(certificate.legal for certificate in found):
            entry["derived_at"] = depth
            break
        _merge(refused, _why(found))
    entry["refused"] = _top(refused)
    return entry


def _buffer(probe, references, name, oracle):
    """Whether the generator derives a kernel that carries ``name`` false: requested off
    beside each value of what the generator ties to it. ``(derives, entry)``; a request that
    is legal and comes back with the buffer on is no such kernel."""
    if name == "BufferLoad":
        requests = [
            ([dict(genome, pgr=prefetch) for genome in references], {name: False})
            for prefetch in LOAD_PREFETCH
        ]
    else:
        requests = [(references, {name: False, **split}) for split in STORE_SPLITS]
        requests.append(([dict(genome, sk=PERSISTENT) for genome in references], {name: False}))
    entry, refused = {"asked_of": oracle.problem_name, "requests": 0, "kept_on": 0}, {}
    for genomes, extra in requests:
        found = probe.ask(genomes, extra, oracle)
        entry["requests"] += len(found)
        off = [c for c in found if c.legal and c.state.get(name) is False]
        if off:
            asked = off[0].genome
            entry["derived_off_with"] = {key: asked[key] for key in BUFFER_KEYS if key in asked}
            return True, entry
        entry["kept_on"] += sum(1 for c in found if c.legal)
        _merge(refused, _why(found))
    entry["refused"] = _top(refused)
    return False, entry


def buffers(search, references, oracle):
    """``{name: derives off}`` of ``BufferLoad`` and ``BufferStore`` for the problem type of
    ``oracle``, on ``references`` (legal genomes of the search)."""
    probe = _Probe(search)
    return {name: _buffer(probe, references, name, oracle)[0] for name in BUFFERS}


def derive(search, references, oracle=None):
    """The floor of ``search`` (a ``Synthesis`` whose mode is chosen), JSON-ready, or None
    when no reference kernel is legal: then nothing is known and nothing is claimed.

    ``references``: genomes to start from (one probe kernel per usable instruction shape, or
    the first seeds of a vector library). ``oracle``: the oracle of the problem type the
    library is published with, where it differs from the search's; the buffers are asked
    of it.
    """
    probe = _Probe(search)
    found = probe.ask(references)
    base = [genome for genome, certificate in zip(references, found) if certificate.legal]
    if not base:
        return None
    if probe.space.mode != "mi":  # vector seeds: a few stand for the family
        base = base[:REFERENCES]
    problem_type = {
        name: bool(search.logic_type.get(name)) for name in ("TransposeA", "TransposeB")
    }
    types = dataclasses.asdict(search.types)
    evidence = {}

    # Smaller tiles first: they are the references of everything else.
    small, cut = [], set()
    for side, name in enumerate(TILES):
        smaller, genome, evidence[name] = _tile(probe, base, side)
        if smaller is None:
            cut.add(name)
        elif smaller and genome not in small:
            small.append(genome)
    everywhere = small + [genome for genome in base if genome not in small]
    references = everywhere[:REFERENCES]

    # The read of an operand matters where it bounds a size: the one implementation says.
    unit, narrow = dict.fromkeys(shape_module.AXES, 1), []
    for name, other in zip(READS, reversed(READS)):
        if models.runtime_predicates({name: 2}, unit, problem_type, models.Types(**types)):
            request, evidence[name] = _reads(probe, references, name, other)
            if request is not None:
                narrow.append(request)

    # A narrower read may take a tile the wide one does not.
    for side, name in enumerate(TILES):
        for request in narrow:
            below = evidence[name].get("derived_at")
            if name in cut or below == 1:
                break
            smaller, _, entry = _tile(probe, base, side, request, below)
            evidence[name].setdefault("with_narrow_reads", []).append(entry)
            if smaller is None:
                cut.add(name)

    evidence["DepthU"] = _depth(probe, everywhere, narrow)

    kernel = {}
    asked_of = oracle or search.oracle
    for name in BUFFERS:
        off, evidence[name] = _buffer(probe, references, name, asked_of)
        kernel[name] = not off
    for name in READS:
        if name in evidence:
            kernel[name] = evidence[name]["derived"] = probe.least(name)
    for name in EXTENT:
        # A side whose smaller tiles were not all asked claims nothing.
        kernel[name] = evidence[name]["derived"] = 1 if name in cut else probe.least(name)
    for name in MULTIPLES:
        values = [state[name] for state in probe.states if type(state.get(name)) is int]
        kernel[name] = max(values, default=1)
    evidence.update(references=references, requests=probe.requests)
    floor = {
        "kernel": {
            name: kernel[name] for name in (*READS, *EXTENT, *BUFFERS, *MULTIPLES) if name in kernel
        },
        "problem_type": problem_type,
        "types": types,
        "rule": RULE,
        "source": SOURCE,
        "evidence": evidence,
    }
    floor["no_kernel"] = no_kernel(floor)
    return floor


def _words(counts):
    """The generator's most frequent refusal: why no kernel asserts less."""
    return next(iter(counts), "") if counts else ""


def no_kernel(floor):
    """The sizes a floor leaves out, in plain language: each with the predicate that refuses
    them, the generator's words for why no kernel asserts less, and what the API does."""
    kernel, evidence, out = floor["kernel"], floor["evidence"], []
    least = shape_module.least_sizes(floor)
    corner = dict(dict.fromkeys(shape_module.AXES, 1), **least)
    for axis, value in least.items():
        if value > 1:
            steps = evidence[shape_module.READS[axis]]["narrower"]
            refused = [step["refused"] for step in steps if step.get("refused")]
            out.append(
                {
                    "sizes": f"{axis.upper()} < {value}",
                    "rule": shape_module.no_kernel_reason({**corner, axis: value - 1}, floor),
                    "why": _words(refused[-1] if refused else None),
                    "api": "accepted",
                }
            )
    tile = f"{kernel['MacroTile0']} x {kernel['MacroTile1']}"
    if kernel["BufferLoad"]:
        out.append(
            {
                "sizes": "A or B beyond the 32-bit buffer load offsets of the shallowest loop "
                f"(DepthU {kernel['DepthU']}) and the smallest macro tile ({tile})",
                "rule": "BufferLoadOffsetLimitCheck",
                "why": _words(evidence["BufferLoad"].get("refused")),
                "api": "accepted",
            }
        )
    if kernel["BufferStore"]:
        out.append(
            {
                "sizes": "D beyond the 32-bit buffer store offset of the smallest macro tile "
                f"(MacroTile1 {kernel['MacroTile1']})",
                "rule": "BufferStoreOffsetLimitCheck",
                "why": _words(evidence["BufferStore"].get("refused")),
                "api": "accepted",
            }
        )
    return out


def breaches(floor, states):
    """What derived kernels (``states``) assert below ``floor``: a floor the generator
    undercuts is no lower bound, and the sizes it left out may have had a kernel."""
    kernel, found = floor["kernel"], {}
    for state in states:
        for name in (*READS, *EXTENT):
            least, value = kernel.get(name), state.get(name)
            if type(least) is int and type(value) is int and value < least:
                found[name] = min(value, found.get(name, value))
        for name in BUFFERS:
            if kernel[name] and state.get(name) is False:
                found[name] = False
        for read, name in zip(READS, MULTIPLES):
            # A larger element multiple matters only where the floor shifts the pointer.
            least, value = kernel.get(name), state.get(name)
            shifts = type(kernel.get(read)) is int and type(least) is int and least < kernel[read]
            if shifts and type(value) is int and value > least:
                found[name] = max(value, found.get(name, value))
    return [
        f"a derived kernel has {name} {value}, "
        f"{'above' if name in MULTIPLES else 'below'} the floor's {kernel[name]}"
        for name, value in sorted(found.items())
    ]
