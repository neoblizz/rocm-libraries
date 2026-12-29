# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Synthesize one Origami library from first principles: no existing library is read.

For one (architecture, data type, layout):

1. **Seed** (``seed_genomes``): kernels from TensileLite's registry and what the target takes,
   never from an existing library. The genes and their domains come from TensileLite's
   parameter-space catalog (``genes``): wave tiles, wave groups
   and depths over powers of two for each usable matrix instruction; for a data type without
   one, MAC kernels over thread tiles and wave-multiple work groups; then each kernel feature
   the target takes (``Space.probe``) on legal parents. TensileLite's generator
   (``oracle.Oracle``) certifies each one.
2. **Frontier** (``map_elites``): MAP-Elites over the regimes of the sizes (aspect x arithmetic
   intensity x CU saturation). Each niche keeps its best kernels by Origami-predicted
   throughput over its sizes; offspring are legal mutations of elites (one or two genes, by the
   catalog's moves), kept only when the generator certifies them. Kernels the model cannot tell
   apart count once (``genes.BLIND_RULE``). The union of elites and of each size's champion is
   the frontier.
3. **Sizes** (``shapes``): log-space Sobol over the practical box plus boundary strata; a held
   out Sobol sample with another seed decides when the rounds stop but is never selected on;
   a final test sample with its own seed is evaluated once, after the rounds stop.
4. **Selection** (``select``): Saturate to a worst-case floor, then facility-location greedy
   with DRO up-weighting of failing regimes until every regime meets the regret targets and the
   gain flattens; the exact minimum cover and the online submodular bound certify it.
5. **Holes**: dense Sobol plus local refinement of the worst sizes searches for the largest
   regret; holes become training sizes and targets of more MAP-Elites, and the loop repeats
   until the certificate passes or stalls.

A type whose kernels Origami cannot rank (no matrix instruction on the target, so the runtime
model rejects every kernel and the runtime falls back to its arithmetic-intensity order) is
built explicitly as ``origami_unscoreable``: its kernels are compared with the advisor's
roofline model and chosen under the runtime's real fallback order, and the result says so.
"""

from __future__ import annotations

import dataclasses
import json
import math
import random
import tempfile
import time
from pathlib import Path

import numpy as np

from .. import library as advisor_library
from .. import models
from . import always_on as always_on_module
from . import axes, coverage
from . import floor as floor_module
from . import genes as gene_module
from . import launch as launch_module
from . import oracle as oracle_module
from . import score_helpers
from . import select as selection
from . import shapes as shape_module
from . import stages as stages_module
from .scoring import RuntimeScorer, runtime_fields

SCHEMA = "kintsugi.zero-shot/1"
# LDS bytes a CU reads per clock: RDNA's LDS serves 128 bytes per clock to a work-group processor
# (two CUs), so 64 per CU. A vector kernel reads ThreadTile0 + ThreadTile1 operands from LDS for
# ThreadTile0 x ThreadTile1 FMAs, so small thread tiles are LDS bound.
LDS_BYTES_PER_CLOCK = 64
DEFAULT_TARGETS = {"worst": 0.05, "p95": 0.03, "flat": 1e-3, "hole_rounds": 4}
# Seed offset of the final test sample: far from held-out (7919), validation (31337) and the
# adversarial samples (104729 + training size count).
FINAL_TEST_SEED = 1000003
READ_WIDTHS = ("GlobalReadVectorWidthA", "GlobalReadVectorWidthB")
NARROW_FORMS = 8  # narrow-read kernels each Stream-K mode is seeded on
MODE_PROBE = {"m": 1024, "n": 1024, "k": 1024, "batch": 1}
# TensileLite's index of each size in a size predicate: the free indices, the batch, the sum.
SIZE_INDEX = {"m": 0, "n": 1, "batch": 2, "k": 3}
FREE_SIZES = ("m", "n")
NO_FAR_SIZE = "no operand of this layout is led by the summation size"
# Flat loads of a library published as another type than it is searched as: a flat kernel
# of the search's type would count for the floor of the published one (``known_kernels``)
# and bring it down, so the search's type is asked only once that floor has answered.
FAR_PENDING = "asked once the floor of the published problem type is known"
# What a flat-load kernel never has. TensileLite's flat loads read the split from a register
# a persistent kernel lacks, and a Stream-K start offset is a 32-bit product; a split the
# caller sets multiplies the 32-bit step of the reads.
NO_FLAT_LOOP = "flat loads: not in a persistent loop (its reads step by a register it lacks)"
NO_FLAT_SPLIT = "flat loads: the kernel would take a caller's split, which multiplies its step"
# The extents of a kernel that its buffer-load offsets grow with (models.offset_limit): its
# depth and tile, and the read widths that can shift a pointer.
TILE_EXTENTS = ("DepthU", "MacroTile0", "MacroTile1")
LOAD_EXTENTS = (*TILE_EXTENTS, *READ_WIDTHS)
# A size multiple a kernel asserts frees a leading size of the pointer shift of its read.
LOAD_MULTIPLES = ("AssertFree0ElementMultiple", "AssertFree1ElementMultiple")


def split_sizes(seed, domain, excluded=None):
    """The four size splits of a search seed in a sampling domain, disjoint after rounding.

    ``train`` chooses the kernels; ``heldout`` stops the rounds and is never trained on;
    ``validation`` chooses a MAC library's band count; ``final_test`` is evaluated once on the
    final set, never used for selection, stopping or hole feedback. ``excluded`` receives the
    boundary strata the domain cannot hold, with the reason. Synthesis records the result, and
    the challenge set excludes the recorded sizes.
    """
    train = shape_module.dedupe(
        shape_module.sobol(512, seed, domain)
        + shape_module.boundary_strata(seed, 32, domain, excluded=excluded, far=True)
    )
    splits = {"train": train}
    for name, count, offset in (
        ("heldout", 1024, 7919),
        ("validation", 512, 31337),
        ("final_test", 1024, FINAL_TEST_SEED),
    ):
        sample = shape_module.sobol(count, seed + offset, domain, stratum=name)
        reserved = [shape for split in splits.values() for shape in split]
        splits[name] = shape_module.exclude(sample, reserved)
    return splits


# --- genomes ---------------------------------------------------------------------------------


def mi_params(genome, instruction):
    """Tuning parameters of a matrix-instruction genome; its ``mi`` gene names the shape, else
    ``instruction`` does."""
    params = {
        "MatrixInstruction": [
            *(genome.get("mi") or instruction),
            1,
            genome["wt0"],
            genome["wt1"],
            genome["wg0"],
            genome["wg1"],
        ],
        "DepthU": genome["du"],
        "PrefetchGlobalRead": genome["pgr"],
        "1LDSBuffer": genome["lds1"],
    }
    if genome.get("grvw"):
        # A leading free size below the global read vector width is not admitted
        # (LeadingFree0/1SizesGreaterOrEqual): narrow reads are what serve M or N of 1.
        params["GlobalReadVectorWidthA"] = genome["grvw"]
        params["GlobalReadVectorWidthB"] = genome["grvw"]
    if genome.get("lsu", 1) > 1:
        # The generator takes the thread grid from the instruction and the split from here.
        params["WorkGroup"] = [*gene_module.default_of("WorkGroup")[:2], genome["lsu"]]
    stream_k = gene_module.stream_k(genome)
    if stream_k:
        params["StreamK"] = stream_k
    else:
        params["GlobalSplitU"] = -1  # the runtime splits a CU-starved grid (AutoGSU)
    params.update(gene_module.feature_params(genome, "mi"))
    return params


def mi_probe_genome(instruction):
    return dict(wt0=2, wt1=2, wg0=2, wg1=2, du=max(32, instruction[2]), pgr=2, lds1=0, sk=0)


def alternatives(instruction):
    """The kernels of an instruction shape the coverage probe tries before it calls the shape
    refused (``coverage._search``); the first is ``mi_probe_genome``."""
    depth = max(32, instruction[2])
    return [
        dict(wt0=tile, wt1=tile, wg0=2, wg1=2, du=du, pgr=2, lds1=0, sk=0)
        for tile in (2, 1, 4)
        for du in (depth, 2 * depth)
    ]


# The verdict on an instruction shape TensileLite derives and Origami cannot rank.
UNRANKED = "legal; Origami's profile has no such instruction"


def final_refusal(why, by_assembler):
    """Whether the refusal of an instruction shape's first kernel ends the shape: the
    generator's does by its instruction tables, the assembler's when it is of the instruction
    itself. The same words from the other one refuse that kernel only."""
    refusal = coverage._ISA_REFUSAL if by_assembler else coverage._TABLE_REFUSAL
    return bool(refusal.search(why))


def mi_probe(instruction):
    """The small kernel of one matrix instruction that decides a type's mode."""
    return mi_params(mi_probe_genome(instruction), instruction)


def mac_params(genome):
    params = {
        "MatrixInstruction": [],
        "ThreadTile": [genome["tt0"], genome["tt1"]],
        "WorkGroup": [genome["wg0"], genome["wg1"], genome["lsu"]],
        "DepthU": genome["du"],
        "GlobalReadVectorWidthA": genome["grvw"],
        "GlobalReadVectorWidthB": genome["grvw"],
        "VectorWidthA": genome["vw"],
        "VectorWidthB": genome["vw"],
        "ScheduleIterAlg": 1,
        "PrefetchGlobalRead": genome["pgr"],
        "GlobalSplitU": -1,
    }
    stream_k = gene_module.stream_k(genome)
    if stream_k:
        params["StreamK"] = stream_k
        del params["GlobalSplitU"]
    gate = genome.get("gate", 0)
    if gate:
        # Origami rejects every vector kernel, so the runtime launches the admitted kernel of
        # highest tile intensity: a size gate keeps a large tile off sizes it would leave idle,
        # and the runtime falls through to the next smaller tile there.
        tile0 = genome["tt0"] * genome["wg0"]
        tile1 = genome["tt1"] * genome["wg1"]
        params["AssertSizeGreaterThan"] = {0: gate * tile0 - 1, 1: gate * tile1 - 1}
    params.update(gene_module.feature_params(genome, "mac"))
    return params


def seed_genomes(mode):
    """The first-principles seed grid of a mode (``mi`` or ``mac``) over the base registry."""
    return gene_module.base_space(mode).seeds()


def leading_sizes(problem_type):
    """``{operand: size}``: the size (m, n or k) that leads the stored shape of A and of B,
    which is the stride its buffer-load offset grows with."""
    shape = models.stored_shape(
        *shape_module.AXES[:3],
        bool(problem_type.get("TransposeA")),
        bool(problem_type.get("TransposeB")),
    )
    return {operand: shape[operand][0] for operand in "ab"}


def leading_free(problem_type, types):
    """The output sizes a global read bounds: the leading sizes of A and of B that are free
    (``models.runtime_predicates`` says where a read is asserted)."""
    unit = dict.fromkeys(shape_module.AXES, 1)
    return [
        axis
        for axis, name in shape_module.READS.items()
        if models.runtime_predicates({name: 2}, unit, problem_type, types)
    ]


def far_sizes(kernel, problem_type, types, sizes=gene_module.FAR_SIZES):
    """Where a buffer-load kernel stops addressing an operand, per size of ``sizes`` that
    leads A or B: ``{"above": {size: limit}, "beside": {size: {other size: least}}}``.

    ``kernel`` holds the extents of a buffer-load kernel, named as a stored solution names
    them (``LOAD_EXTENTS``, ``LOAD_MULTIPLES``). ``limit`` is the largest value of the size at
    which that kernel still addresses the operands the size leads, whatever the other sizes
    are (``models.offset_limit``, the runtime's BufferLoadOffsetLimitCheck). A flat-load
    kernel asserts its size above the limit (AssertSizeGreaterThan), so at or below it the
    request is left to the buffer-load kernels. ``beside``: for each operand at that limit,
    its other size and the least value of it that puts the operand past the offset one
    above the limit. A size no request of the index range takes past the offsets has no
    limit. ``sizes`` are the far sizes of the gene, or the free sizes for the step of a
    flat-load kernel's other operand (``Synthesis.far_steps``).
    """
    kernel, top = dict(kernel, BufferLoad=True), int(shape_module.INDEX_MAX)
    names = shape_module.AXES[:3]
    trans_a, trans_b = bool(problem_type.get("TransposeA")), bool(problem_type.get("TransposeB"))
    shape = models.stored_shape(*names, trans_a, trans_b)

    def addressed(operand, **held):
        # The other sizes at their largest; a leading dimension of 1 takes the other operand
        # out of the predicate.
        apart = "b" if operand == "a" else "a"
        problem = {**dict.fromkeys(names, top), **held, f"ld{apart}": 1}
        found = models.offset_limit(kernel, problem, problem_type, types)
        return found != f"BufferLoadOffsetLimitCheck {operand.upper()}"

    def last(low, high, holds):
        """The largest value from ``low`` (where ``holds``) below ``high`` (where not)."""
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (middle, high) if holds(middle) else (low, middle)
        return low

    above, beside = {}, {}
    for operand in "ab":
        size, other = shape[operand]
        if size not in sizes or addressed(operand, **{size: top}):
            continue
        limit = last(0, top, lambda value: addressed(operand, **{size: value}))
        least = 1 + last(0, top, lambda v: addressed(operand, **{size: limit + 1, other: v}))
        if limit < above.get(size, top):
            above[size], beside[size] = limit, {}
        if limit == above[size]:
            beside[size][other] = least
    return {"above": above, "beside": beside}


def __getattr__(name):
    if name == "GENES":  # the gene tables of the base registry, by family
        return gene_module.tables()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _merge(segments):
    """Join neighbouring [low, high, kernel] segments that share a kernel."""
    merged = []
    for segment in segments:
        if merged and merged[-1][2] == segment[2]:
            merged[-1] = [merged[-1][0], segment[1], segment[2]]
        else:
            merged.append(list(segment))
    return merged


def mutate(genome, mode, rng, frozen=(), space=None):
    """A legal-looking move: one or two genes moved to a neighbouring value of ``space`` (the
    base registry's without one)."""
    return (space or gene_module.base_space(mode)).mutate(genome, rng, frozen)


# --- one synthesis ---------------------------------------------------------------------------


class Synthesis:
    """The state of one (arch, type, layout) synthesis."""

    helpers = None  # helpers.HelperPool that scores large requests beside this process
    space = None  # genes.Space of this synthesis, once open_space has run
    _classes = (None, {}, [])  # (kernels, sizes) it was built for; model classes; class of each row
    # Admitted (kernel, training size) pairs the host can also launch. None: all of them.
    can = None
    _last_launchable = None
    # The size lattice of an MX plan (axis: element multiple). Empty: no size is moved.
    lattice = {}
    form = None  # the form a variant label names; a base label has none
    types = None  # models.Types of the problem type, once the oracle has resolved it
    mode = None  # ``mi`` or ``mac``, once choose_mode has run
    seeds = ()  # the genomes a search starts from, once known: the floor asks them too
    # Matrix-instruction shapes TensileLite derives that choose_mode could not use.
    unranked = ()
    # What choose_mode made of each shape it probed, as ``_usable`` words a verdict.
    mode_verdicts = {}
    post_selection = ()  # the epilogue patterns attached to the kernels after selection
    _floor = False  # floor.derive of this library, or None; False until it is asked
    _floor_oracle = None  # the oracle the floor was asked of: the published type's
    # What the library's flat-load kernels rest on (``far_record``), or None; False until it
    # is asked. ``_no_far``: why it holds none.
    _far = False
    _no_far = None
    _probe_pools = ()  # the genomes open_space probed the features on, and the wider ones

    def __init__(
        self,
        arch,
        label,
        layout,
        *,
        seed=20261225,
        progress=print,
        targets=None,
        pins=None,
        epilogue=True,
        mx=None,
        observed=None,
        profile=None,
        post_selection=(),
    ):
        """``profile``: the job's recorded device and launch policy (``Profile.snapshot``);
        omitted, the scorer resolves them here. ``post_selection``: the epilogue patterns the
        library is published with (``always_on``), which the search itself does not carry."""
        self.post_selection = tuple(post_selection)
        # Every size given to the scorer, in order: what the challenge must never reuse.
        self.observed = {} if observed is None else observed
        self.arch, self.label, self.layout = arch, label, layout
        self.pins = dict(pins or {})  # always-on parameters set on every candidate
        # An MX plan (``mx.plan``): its problem fields, the parameters its kernels need, its
        # probe kernel and the size lattice its kernels assert.
        self.mx = dict(mx) if mx else None
        if self.mx:
            self.pins.update(self.mx.get("pins") or {})
        self.lattice = {
            axis: step for axis, step in ((self.mx or {}).get("lattice") or {}).items() if step > 1
        }
        self._lattice_seen = set()
        # A label that names a form (axes) carries its fields; its kernels need its pins.
        self.form = axes.form_of(label, layout) if axes.is_variant(label) else None
        if self.form is not None:
            if self.form.unreachable:
                raise ValueError(f"{label} {layout}: {self.form.unreachable}")
            clash = {k: self.pins[k] for k, v in self.form.pins.items() if self.pins.get(k, v) != v}
            if clash:
                raise ValueError(
                    f"{label} needs {self.form.pins}, and the always-on pins set {clash}"
                )
            self.pins.update(self.form.pins)
        self.seed = seed
        self.rng = random.Random(seed)
        self.progress = progress
        self.targets = dict(DEFAULT_TARGETS, **(targets or {}))
        self.started = time.monotonic()
        self.notes = []
        self.epilogue = epilogue
        if not epilogue:
            self.notes.append("epilogue: none in-process; attached after selection (always_on)")
        try:
            self.oracle = oracle_module.Oracle(arch, self._problem_type(epilogue))
        except Exception as error:  # the generator refused the epilogue features for this type
            if not epilogue:
                raise
            self.notes.append(f"epilogue features refused by TensileLite ({error}); built without")
            self.epilogue = False
            self.oracle = oracle_module.Oracle(arch, self._problem_type(False))
        if self.epilogue:
            shapes = coverage.mi_shapes(coverage.fields(label))
            with_epilogue = self._probe(self.oracle, shapes)
            if not any(certificate.legal for certificate in with_epilogue[: len(shapes)]):
                plain = oracle_module.Oracle(arch, self._problem_type(False))
                without = self._probe(plain, shapes)
                # Decide on the kernels the type is built from: matrix-instruction ones if any
                # is legal without the epilogue, else every probe.
                mi_legal = any(certificate.legal for certificate in without[: len(shapes)])
                part = slice(0, len(shapes)) if mi_legal else slice(None)
                pairs = list(zip(with_epilogue[part], without[part]))
                if not any(refused.legal for refused, _ in pairs) and any(
                    legal.legal for _, legal in pairs
                ):
                    # The reasons that matter are those of probes legal without the epilogue.
                    reasons = sorted(
                        {
                            str(refused.reasons[0])[:160]
                            for refused, legal in pairs
                            if legal.legal and refused.reasons
                        }
                    )
                    self.notes.append(
                        "epilogue features refused by TensileLite's kernel writer for every "
                        f"probe kernel that is legal without them ({'; '.join(reasons)}); "
                        "built without"
                    )
                    self.epilogue = False
                    self.oracle = plain
        self.logic_type = oracle_module.logic(arch, self.oracle, [])[0]["ProblemType"]
        self.types = models.Types.of(self.logic_type)
        self.scorer = RuntimeScorer(arch, self.logic_type, snapshot=profile)
        self.device = self._device()
        self.roofline = models.Roofline(self.device)
        self.mode = None
        self.instruction = None
        self.bands = {}  # MAC kernels: kernel row -> (AI low, AI high) of its routing band
        self.kernels = []  # certificates of every legal kernel scored so far
        self.index = {}  # digest -> row
        self.refused = 0
        self.refusals = {}
        self.domain = shape_module.domain(arch, self.types, profile=self.scorer.profile)
        self.launch = launch_module.record(arch, self.scorer)
        self.train, self.heldout, self.validation, self.final_test = [], [], [], []
        self.last_unserved = self.last_missing_scores = 0
        self.last_unscored = np.zeros(0, dtype=bool)
        self._validation_cache = (None, None)
        self._fallback_local = []
        self.lat = np.zeros((0, 0))
        self.adm = np.zeros((0, 0), dtype=bool)
        self.can = np.zeros((0, 0), dtype=bool)
        self.util = np.zeros((0, 0))

    def _device(self):
        """The roofline's limits on the scorer's profile: Origami's rates for that device."""
        found = self.scorer.profile
        device = models.hardware_from_origami(
            self.arch, found.hardware, self.scorer.native.instructions(self.arch, found.device)
        )
        types = self.types
        if models.type_class(types.a, types.b, types.compute) == "f64":
            if "f64" not in device.peak_tflops:
                peaks = dict(device.peak_tflops, f64=device.peak("S", "S", "S") / 32)
                device = dataclasses.replace(device, peak_tflops=peaks)
                self.notes.append(
                    "fp64 peak assumed 1/32 of fp32 (Origami lists no fp64 matrix instruction)"
                )
        return device

    def _problem_type(self, epilogue):
        fields = oracle_module.problem_type(self.label, self.layout, epilogue)
        fields.update((self.mx or {}).get("problem") or {})
        return fields

    def probe_genome(self, instruction):
        """The small kernel that decides the mode: the MX plan's own where it names one."""
        return dict((self.mx or {}).get("probe") or mi_probe_genome(instruction))

    def _probe(self, oracle, shapes):
        """Certificates of one small kernel per matrix instruction, then the first MAC seeds."""
        return oracle.derive_many(
            [self.params([self.probe_genome(shape)], shape)[0] for shape in shapes]
            + self.params(seed_genomes("mac")[:24], None)
        )

    def params(self, genomes, instruction, search=False):
        """Tuning parameters of ``genomes`` (MAC ones without ``instruction``), pins set.

        ``search`` leaves out the pins that do not shape the search (``genes.shadow``): what a
        target takes is probed as the unpinned search would see it.
        """
        held = dict(self.pins)
        for name in gene_module.shadow(held) if search else ():
            del held[name]
        out, pins = [], gene_module.typed_pins(held)
        for genome in genomes:
            genome = gene_module.pinned_genome(genome, held)
            item = mac_params(genome) if instruction is None else mi_params(genome, instruction)
            item = always_on_module.pin(item, pins)
            if instruction is not None and genome.get("grvw") and self.types is not None:
                # After the pins: a pinned read width is the wide read, which this one narrows.
                item.update(self.narrow_reads(genome["grvw"]))
            out.append(item)
        return out

    # --- genes -----------------------------------------------------------------------------

    def _derive(self, genomes):
        instruction = self.instruction if self.mode == "mi" else None
        return self.oracle.derive_many(self.params(genomes, instruction, search=True))

    def _usable(self, shape):
        """The verdict on another matrix-instruction shape, in the order ``choose_mode`` asks:
        TensileLite derives it, the assembler takes it, Origami's profile can rank it.

        ``unranked`` is a legal shape without a latency in Origami's profile. Its kernels would
        have no score (``_utility`` requires a known instruction), so it is not searched.
        """
        (certificate,) = self.oracle.derive_many(
            self.params([mi_probe_genome(shape)], shape, search=True)
        )
        if not certificate.legal:
            return {"status": "refused", "reason": str(certificate.reasons[:1])[:160]}
        why = self.oracle.assembles(certificate)
        if why is not None:
            return {"status": "not assembled", "reason": why}
        result = self.scorer.probe(runtime_fields(self._stored(certificate)), dict(MODE_PROBE))
        if result["status"] != "ok":
            return {"status": "scorer refused", "reason": str(result["detail"])[:160]}
        if not result.get("mi_known"):
            return {"status": "unranked", "reason": UNRANKED}
        return {"status": "legal"}

    def open_space(self, references=8):
        """The gene space of this synthesis (``genes.Space``); call after ``choose_mode``.

        The catalog's genes, narrowed to what the target takes: every other matrix-instruction
        shape of TensileLite's tables is tried as the first one was, and each feature value is
        requested on ``references`` legal seed kernels spread over the seed grid (then on every
        legal one of the spread, before it counts as not taken). Returns the record of the space.
        """
        shapes, tried = [], {}
        if self.mode == "mi":
            shapes = [self.instruction]
            for shape in coverage.mi_shapes(coverage.fields(self.label)):
                if shape != self.instruction:
                    tried[str(shape)] = self._usable(shape)
                    if tried[str(shape)]["status"] == "legal":
                        shapes.append(shape)
        self.space = gene_module.Space(
            self.mode,
            self.arch,
            shapes=shapes,
            wavefront=32 if self.oracle.facts["wave32"] else 64,
        )
        if tried:
            self.space.census["mi"] = tried
        for name, value in self.pins.items():
            key = gene_module.PINNABLE.get(name)
            if key is None:  # a pin of the request's form, not of a gene
                continue
            self.space.pinned[key] = value
            if key in gene_module.frozen(self.pins):  # the pin is the whole domain
                self.space.domains[key] = (value,)
                self.space.inactive[key] = "pinned"
        # Flat loads are for the far sizes that lead an operand of this layout.
        leads = set(leading_sizes(self.logic_type).values())
        self.space.domains["far"] = tuple(
            value for value in self.space.domains["far"] if not value or value in leads
        )
        if len(self.space.domains["far"]) < 2:
            self.space.inactive["far"] = NO_FAR_SIZE
        elif self.planned():
            self.space.inactive["far"] = FAR_PENDING  # asked in ``settle_far``
        seeds = self.space.seeds()
        spread = seeds[:: max(1, len(seeds) // (6 * references))]
        legal = [g for g, c in zip(spread, self._derive(spread)) if c.legal]
        picks = legal[:: max(1, len(legal) // references)][:references]
        self._probe_pools = (picks, legal)
        self.space.probe(picks, self._derive, self.oracle.assembles, wider=legal)
        return self.space.record()

    def audit_pins(self, references=2, sizes=32, names=None, isolate=False):
        """``genes.audit_pins`` on this target: every other value of each pinned parameter on
        legal seed kernels, scored at a spread of the training sizes."""
        seeds = self.space.seeds()
        spread = seeds[:: max(1, len(seeds) // (8 * references))]
        instruction = self.instruction if self.mode == "mi" else None
        requests = self.params(spread, instruction)
        legal = [r for r, c in zip(requests, self.oracle.derive_many(requests)) if c.legal]
        shapes = self.train[:: max(1, len(self.train) // sizes)]
        return gene_module.audit_pins(
            legal[:references],
            self.oracle.derive_many,
            lambda certificates: self._utility(certificates, shapes)[2],
            self.arch,
            names,
            isolate,
        )

    def _model_key(self, row):
        state = self.kernels[row].state
        return (
            self.lat[row].tobytes(),
            self.adm[row].tobytes(),
            self.can[row].tobytes(),
            self.util[row].tobytes(),
            state["MacroTile0"],
            state["MacroTile1"],
            state["DepthU"],
            max(1, int(state.get("CUOccupancy", 1) or 1)),
        )

    def _model_classes(self):
        """``(classes, class_of)``: the rows of each model class in derivation order, and each
        row's class. Rebuilt when kernels or training sizes were added: kernels equal on the
        earlier sizes may differ on new ones."""
        built = (len(self.kernels), self.util.shape)
        if self._classes[0] != built:
            classes, class_of = {}, []
            for row in range(len(self.kernels)):
                key = self._model_key(row)
                classes.setdefault(key, []).append(row)
                class_of.append(key)
            self._classes = (built, classes, class_of)
        return self._classes[1], self._classes[2]

    def representative(self, row):
        """The kernel the search uses for ``row``'s model class: its first-derived member, so
        the search does not depend on which variants of a kernel exist."""
        classes, class_of = self._model_classes()
        return classes[class_of[row]][0]

    def preferred(self, row):
        """The member of ``row``'s model class a library should hold (``genes.BLIND_RULE``): the
        one with the fewest feature genes away from their preferred value; ``row`` itself if
        none has fewer. The class is of the training sizes alone: no other sample has a say."""
        departures = lambda k: self.space.departures(self.kernels[k].genome_compact)  # noqa: E731
        genome = self.kernels[row].genome_compact
        wanted = self.space.preferring(genome)
        if wanted != genome:  # the search may never have derived the preferred variant
            self.add([wanted])
        classes, class_of = self._model_classes()
        best = min(classes[class_of[row]], key=lambda k: (departures(k), k))
        return best if departures(best) < departures(row) else row

    def settle(self, rows, frontier):
        """``(rows, frontier)`` with each selected kernel replaced, in place, by the member of
        its model class a library should hold. Positions do not move, so the selection's
        matrices still describe them; the AI bands follow their kernels."""
        if self.space is None:
            return rows, frontier
        swap = {row: self.preferred(row) for row in rows}
        self.bands = {swap.get(row, row): band for row, band in self.bands.items()}
        return [swap[row] for row in rows], [swap.get(row, row) for row in frontier]

    def feature_seeds(self):
        """Each feature value the target takes, on legal kernels found so far.

        Flat loads also on the kernel their limits are taken from and on its narrowest-read
        form: a flat-load kernel of each size then stores whatever the library's smallest
        tile stores. Those two are seeds as they are, with buffer loads, where no kernel
        derived so far addresses the operands up to the limits (``reached``): the limits
        leave every size up to them to a buffer-load kernel, so the search must hold one.
        Where a seed kernel reaches them, the search is given no kernel it did not have.
        """
        if self.space is None:
            return []
        seeds = self.space.feature_seeds([c.genome_compact for c in self.kernels])
        item = self.space.genes["far"]
        sizes = self.space.feature_values(item)
        parents = self.floor_parents() if sizes else []
        held = bool(parents) and self.reached()
        for parent in parents:
            forms = [
                self.space.beside(parent, item, size, self.space.companions.get(("far", size), ()))
                for size in sizes
            ]
            own = [] if held else [parent]
            seeds += [seed for seed in (*own, *forms) if seed not in seeds]
        return seeds

    def reached(self):
        """Whether a buffer-load kernel derived so far addresses the operands up to every
        far limit, as the kernel the limits are taken from does."""
        gates, top, seen = self.far_gates(), int(shape_module.INDEX_MAX), set()
        names = (*LOAD_EXTENTS, *LOAD_MULTIPLES)
        for certificate in self.kernels:
            state = certificate.state
            extents = tuple(state.get(name, 1) for name in names)
            if state.get("BufferLoad") is not True or extents in seen:
                continue
            seen.add(extents)
            limits = far_sizes(dict(zip(names, extents)), self.logic_type, self.types)["above"]
            if all(limits.get(size, top) >= limit for size, limit in gates.items()):
                return True
        return False

    def _assembles(self, certificate, oracle=None):
        """``oracle.assembles`` of a certificate (of this search's oracle without one). One
        a helper derived carries no Solution: it is derived again here, without counting the
        derivation twice."""
        oracle = oracle or self.oracle
        if certificate.solution is None:
            counts = oracle.derived, oracle.codegens
            with oracle._generator():
                certificate = oracle._derive(certificate.genome)
            oracle.derived, oracle.codegens = counts
        return oracle.assembles(certificate)

    def blind(self):
        """Where the cost model could not tell kernels apart: classes with more than one member
        and, per gene, the classes whose members differ in it."""
        classes, class_of = self._model_classes()
        shared = [rows for rows in classes.values() if len(rows) > 1]
        by_gene = {}
        for rows in shared:
            genomes = [self.kernels[row].genome_compact for row in rows]
            for key, item in self.space.genes.items():
                if len({str(self.space.get(genome, item)) for genome in genomes}) > 1:
                    by_gene[key] = by_gene.get(key, 0) + 1
        return {
            "kernels": len(class_of),
            "classes": len(classes),
            "classes_with_several_kernels": len(shared),
            "classes_differing_in": dict(sorted(by_gene.items())),
        }

    # --- sizes -----------------------------------------------------------------------------

    def ridge(self):
        peak = self.device.peak(self.types.a, self.types.b, self.types.compute) * 1e12
        return peak / (self.device.hbm_gbps * 1e9)

    def _annotate(self, shapes):
        if self.lattice:
            from . import mx as mx_module

            # A size moved onto the lattice keeps its batch and must stay inside the domain.
            shapes = [
                shape
                for shape in mx_module.snap(shapes, self.lattice, self._lattice_seen)
                if shape_module.outside_reason(shape, self.domain) is None
            ]
        ridge = self.ridge()
        for shape in shapes:
            shape["bytes"] = shape_module.operand_bytes(shape, self.domain)
            shape["cus"] = self.domain["compute_units"]
            shape["regime"] = shape_module.regime(shape, ridge)
            shape["ideal_us"] = models.ideal_us(shape, self.types, self.device)
        return shapes

    def floor_families(self):
        """The kernel families the floor asks about, the search's own first: for each its
        ``instruction`` shape (none for vector kernels), the ``kernels`` to try in order (the
        mode probe's own, then those the coverage probe tries, ``alternatives``), why the
        search has no kernel of it (``unsearched``, in the words of the verdict the search
        has of the shape: the open space's, else the mode probe's; ``unsearched_probe`` where
        the verdict is one of the probe kernel), and ``foreign`` for a matrix-instruction
        shape of a vector library. Nothing is derived here, and which of the families
        TensileLite derives is not decided here: the floor asks, of the problem type the
        library is published with."""

        def kernels(shape, first):
            genomes = [first, self.probe_genome(shape), *alternatives(shape)]
            return [genome for index, genome in enumerate(genomes) if genome not in genomes[:index]]

        vector = self.mode != "mi"
        if vector:
            families = [{"instruction": None, "kernels": seed_genomes("mac")[:24]}]
        else:
            own = kernels(self.instruction, self.probe_genome(self.instruction))
            families = [{"instruction": list(self.instruction), "kernels": own}]
        census = (self.space.census.get("mi") if self.space is not None else None) or {}
        shapes = [*self.unranked, *self.mode_shapes()]
        shapes += coverage.mi_shapes(coverage.fields(self.label))  # also beside an MX plan's
        for index, shape in enumerate(shapes):
            if shape == self.instruction or shape in shapes[:index]:
                continue
            # The standard probe first, then the one the MX stages assembled, then the rest.
            tried = [dict(g, mi=list(shape)) for g in kernels(shape, mi_probe_genome(shape))]
            family = {"instruction": list(shape), "kernels": tried}
            if vector:
                family["foreign"] = True
            else:
                # What the search made of the shape says why it has no kernel of it; whether
                # TensileLite derives one for the published type is the floor's to ask.
                verdict = census.get(str(shape)) or self.mode_verdicts.get(str(shape))
                if verdict is None:
                    family["unsearched"] = "the search has not tried the shape"
                elif verdict["status"] in ("refused", "not assembled"):
                    family["unsearched"] = (
                        f"the probe kernel of the shape is {verdict['status']} "
                        f"({verdict.get('reason')})"
                    )
                    family["unsearched_probe"] = True
                elif verdict["status"] != "legal":
                    family["unsearched"] = verdict.get("reason")
            families.append(family)
        return families

    def published_oracle(self):
        """The oracle of the problem type the library is to be published with: the search's
        own, or its type with the post-selection patterns shipped logic carries
        (``always_on.plan``). Which of them TensileLite takes is known only once the kernels
        are chosen: ``floor_published`` compares the type that was published with it."""
        if not self.post_selection:
            return self.oracle
        key = always_on_module.type_key(self.oracle.problem.state)
        fields = always_on_module.plan(self.arch, key, self.post_selection)["fields"]
        if not fields:
            return self.oracle
        ptype = dict(self.oracle.requested_type)
        for pattern in fields.values():
            ptype.update(pattern)
        toolchain = (self.oracle.assembler, self.oracle.capabilities)
        try:
            return type(self.oracle)(self.arch, ptype, toolchain=toolchain)
        except oracle_module.ProblemRefused:
            return self.oracle

    def kernel_floor(self):
        """The least any kernel TensileLite derives for this library asserts of a size
        (``floor.derive``), asked once the mode is chosen. None before that, and for a
        library without a legal reference kernel: nothing is then known or claimed. Asked
        before the seeds of the search are placed (``self.seeds``), it claims nothing of
        reads, tiles and depth."""
        if self.mode is None:
            return None
        if self._floor is False:
            self._floor, oracle = None, self.published_oracle()
            self._floor_oracle = oracle
            self._floor = floor_module.derive(
                self,
                self.floor_families(),
                oracle,
                self.seeds or None,
                assembles=lambda certificate: self._assembles(certificate, oracle),
                final=final_refusal,
                notes=self.notes,
                known=self.known_kernels(),
            )
        return self._floor

    def known_kernels(self):
        """Every kernel the oracle the floor is asked of and the search's own have derived
        (``derived_kernels``), as ``floor.Known``: each with the assembler of the oracle it
        came from, and whether that is the floor's. A kernel of the search's type is not one
        of the published type; it counts all the same, which can only bring the floor down.
        Assembling one whose oracle kept no solution derives it again there to assemble it:
        that asks the generator nothing new, and is no request of the floor."""
        known, oracles = [], [self._floor_oracle or self.oracle]
        oracles += [self.oracle] if self.oracle is not oracles[0] else []
        for oracle in oracles:
            mine = oracle is oracles[0]

            def judge(certificate, oracle=oracle):
                return self._assembles(certificate, oracle)

            known += [
                floor_module.Known(shape, kept, judge, mine)
                for shape, kept in self.derived_kernels(oracle)
            ]
        return known

    def derived_kernels(self, oracle=None):
        """``(instruction shape, certificate)`` of every kernel ``oracle`` has derived, the
        search's own without one: whoever asked for it and whether or not it was scored,
        a vector kernel with no shape. An oracle keeps each answer it gave (its cache), so
        no place that derives can be left out."""
        return [
            (list(certificate.genome.get("MatrixInstruction") or ())[:4], certificate)
            for certificate in (oracle or self.oracle).cache.values()
            if certificate.legal
        ]

    def derives_without(self, name):
        """Whether TensileLite derives a kernel of this library that carries ``name``
        (``BufferLoad`` or ``BufferStore``) false, for the problem type it is published with:
        whether the oracle of that type derived one, in the requests the floor of the size
        domain rests on or before them. It speaks only where a floor is claimed: without one
        (before the mode is chosen, no kernel of the search's own family, a vector library
        whose type has a matrix-instruction kernel) nothing is known here, and it says
        False. The floor's own flag is also off for such a kernel of the search's type,
        where that is another one: the cautious side for a size, and no answer to this."""
        floor = self.kernel_floor()
        return floor is not None and bool(floor["evidence"][name].get("without"))

    def floor_least(self):
        """The least each field takes over the floor kernels (``floor.least``), or None: what
        every kernel of this library asserts at least. A size gate built from it is a
        necessary condition only; the floor kernels together decide a size."""
        floor = self.kernel_floor()
        return None if floor is None else floor_module.least(floor)

    def resolved_type(self, oracle):
        """The resolved ProblemType fields of an oracle's problem type, as a logic file
        carries them. They tell two types apart where TensileLite gives both one name (two
        modes of UseScaleAlphaVec are both ``SAV``)."""
        if oracle is self.oracle:
            return self.logic_type
        return oracle_module.logic(self.arch, oracle, [])[0]["ProblemType"]

    def floor_published(self, oracle):
        """None for a library published as the problem type its floor was asked of (and
        without a floor). The floor is asked of the type planned before the search; a
        pattern TensileLite refused afterwards leaves the library with another type
        (``oracle``), of which nothing was asked: what the floor leaves out is then not
        established, and ``drift`` says so. No part of the floor is asked again. The two
        types are compared by their resolved fields; their names are for the reader."""
        floor = self._floor or None
        if floor is None:
            return None
        asked, published = floor["evidence"].get("asked_type") or {}, self.resolved_type(oracle)
        canonical = lambda fields: json.dumps(fields, sort_keys=True, default=str)  # noqa: E731
        # A field only one of the two carries differs, whatever its value: none is no value.
        differs = sorted(
            name
            for name in {*asked, *published}
            if (name in asked) != (name in published)
            or canonical(asked[name]) != canonical(published[name])
        )
        if not differs:
            return None
        name = floor["evidence"].get("asked_of")
        return {
            "asked_of": name,
            "published_as": oracle.problem_name,
            "differs": differs,
            "drift": (
                f"the size domain's floor was asked of {name}; the library is published as "
                f"{oracle.problem_name}, which differs from it in {', '.join(differs)} and "
                "of which nothing was asked: the sizes left out are not established for "
                "the published type"
            ),
        }

    def floor_breaches(self, written=()):
        """What the kernels derived for this library assert below its floor
        (``floor.breaches``): every kernel its search's oracle and the floor's own derived,
        scored or not (``known_kernels``), and the certificates ``written`` in place of the
        selected ones, which an attachment derives again. As when the floor was built, a
        kernel is judged by itself: one below the floor that the assembler refuses is none,
        scored or not, and a note keeps every such refusal; only where the assembler does
        not have the instruction of a shape is every kernel of the shape none. What is
        written is a kernel."""
        floor = self._floor or None
        if floor is None:
            return []
        unbuilt = floor["evidence"].get("unbuilt") or ()
        judge = lambda certificate: self._assembles(certificate)  # noqa: E731
        derived = [*floor_module.counted(unbuilt, self.known_kernels())]
        derived += [floor_module.Known((), certificate, judge) for certificate in self.kernels]
        seen, states, refused = set(), [], {}
        for kernel in derived:
            certificate = kernel.certificate
            if id(certificate) in seen:
                continue
            seen.add(id(certificate))
            if floor_module.breaches(floor, [certificate.state]):
                why = kernel.assembles(certificate)
                if why is not None:  # the first 300 characters of each refusal, with its count
                    refused[why[:300]] = refused.get(why[:300], 0) + 1
                    continue
            states.append(certificate.state)
        if refused:
            words = "; ".join(f"{why} ({count})" for why, count in sorted(refused.items()))
            self.notes.append(
                f"{sum(refused.values())} derived kernels below the floor of the size domain "
                f"are no kernels: the assembler does not take them ({words})"
            )
        states += [certificate.state for certificate in written]
        return floor_module.breaches(floor, states)

    def make_sizes(self):
        self.excluded_strata = {}
        # The sizes no kernel of the library serves leave its domain before any is drawn.
        self.domain = shape_module.floored(self.domain, self.kernel_floor())
        # Where the library holds flat-load kernels, the far sizes get strata of their own.
        self.domain = shape_module.with_far(self.domain, self.settle_far())
        splits = split_sizes(self.seed, self.domain, self.excluded_strata)
        self.train = self._annotate(splits["train"])
        self.heldout = self._annotate(splits["heldout"])
        self.validation = self._annotate(splits["validation"])
        self.final_test = self._annotate(splits["final_test"])

    # --- scoring ---------------------------------------------------------------------------

    def _stored(self, certificate):
        return {**certificate.state, "CUCount": None, "SolutionIndex": 0}

    def _utility(self, certificates, shapes):
        """(latency, admitted, utility): utility is ideal/latency (0 where not usable).

        ``admitted``: the runtime may select the kernel there. The pairs the host can also
        launch (``launch.apply``) are kept for ``_launchable``; the others have utility 0.
        """
        problems = shape_module.to_problems(shapes)
        self.observed.update(dict.fromkeys(map(shape_module.key, problems)))
        if score_helpers.split(self, certificates, shapes):
            arrays, tallies = score_helpers.blocks(self, certificates, shapes)
        else:
            arrays, tallies = self._score(certificates, shapes)
        reasons, launched, undecided = tallies
        for why, count in reasons.items():
            self.refusals[f"origami: {why}"] = self.refusals.get(f"origami: {why}", 0) + count
        for outcome, count in launched.items():
            self.launch["kernel_sizes"][outcome] += count
        for clause, count in undecided.items():
            self.scorer.undecided[clause] = self.scorer.undecided.get(clause, 0) + count
        latency, admitted, utility, self._last_launchable = arrays
        return latency, admitted, utility

    def _score(self, certificates, shapes):
        """``((latency, admitted, utility, launchable), (reasons, launched, undecided))`` of
        kernels at sizes: the arrays, and the pairs counted by Origami's reason for giving no
        score, by launch outcome (``launch.OUTCOMES``) and by the selection clause the scorer
        could not decide.

        A helper process scores a block of a request with this method (``score_helpers``). It
        therefore reads only ``score_helpers.VIEW`` of this synthesis and changes nothing but
        the scorer's call count: what it counts, it returns.
        """
        solutions = [self._stored(item) for item in certificates]
        problems = shape_module.to_problems(shapes)
        undecided = {}
        admitted, runs = self.scorer.admits(solutions, problems, runs=True, undecided=undecided)
        launch = dict(self.launch, kernel_sizes=dict.fromkeys(self.launch["kernel_sizes"], 0))
        admitted, launchable = launch_module.apply(admitted, solutions, problems, launch)
        launchable &= runs
        if self.mode == "mi":
            # A placeholder cost for an instruction the profile does not know is no score.
            latency, reasons = self.scorer.matrix(solutions, problems, require_known=True)
            model = latency
        else:
            latency, reasons = self.scorer.matrix(solutions, problems)
            model = np.full(latency.shape, np.inf)
            for row, solution in enumerate(solutions):
                # The execution policy, not the legacy StreamK key, says whether it is Stream-K.
                stream_k = runtime_fields(solution)["StreamK"] > 0
                geometry = models.Geometry.of(solution, self.logic_type, stream_k=stream_k)
                rate = self.vector_rate(solution)
                for column, shape in enumerate(shapes):
                    value, _ = self.roofline.latency(geometry, shape, self.types, vector_rate=rate)
                    if value is not None:
                        model[row, column] = value
        ideal = np.array([shape["ideal_us"] for shape in shapes])
        utility = np.where(launchable & np.isfinite(model), ideal[None, :] / model, 0.0)
        return (latency, admitted, utility, launchable), (
            reasons,
            launch["kernel_sizes"],
            undecided,
        )

    def _launchable(self, admitted):
        """The pairs of the ``_utility`` call just made that the host can launch."""
        found, self._last_launchable = self._last_launchable, None
        return admitted if found is None else found

    def vector_rate(self, solution):
        """The fraction of the vector FMA peak a MAC kernel can issue: LDS operand bound."""
        tile = solution.get("ThreadTile") or [1, 1]
        t0, t1 = max(1, int(tile[0])), max(1, int(tile[1]))
        element = models.TYPE_BYTES.get(self.types.a, 4)
        peak = self.device.peak(self.types.a, self.types.b, self.types.compute) * 1e12
        fma_per_clock = peak / (2 * self.device.compute_units * self.device.clock_ghz * 1e9)
        lds_fma_per_clock = LDS_BYTES_PER_CLOCK * t0 * t1 / ((t0 + t1) * element)
        return min(1.0, lds_fma_per_clock / fma_per_clock)

    def narrow_limits(self):
        """Where a narrow-read WMMA kernel may serve: a leading free size below a full vector.

        Origami's latency does not see the global read width, so a narrow copy of a tile ties
        with the wide one and the runtime's tie-break cannot tell them apart. Narrow kernels
        exist to serve M or N of 1 (LeadingFree0/1SizesGreaterOrEqual), so they carry
        AssertAnySizeLessThan on the leading free sizes at the 16-byte vector width.
        """
        # A whole number of elements: a 4- or 6-bit type takes a fraction of a byte.
        element = max(
            models.TYPE_BYTES.get(self.types.a, 2), models.TYPE_BYTES.get(self.types.b, 2)
        )
        width = max(1, int(16 // element))
        trans_a = bool(self.logic_type.get("TransposeA"))
        trans_b = bool(self.logic_type.get("TransposeB"))
        leading = [index for index, lead in ((0, not trans_a), (1, trans_b)) if lead] or [0, 1]
        return {index: width for index in leading}

    def narrow_reads(self, width):
        """The global read widths of a narrow-read genome: ``width`` elements of each operand,
        raised to a whole number of bytes (a read of one 4-bit element is half a byte, which
        TensileLite refuses)."""
        out = {}
        for name, char in zip(READ_WIDTHS, (self.types.a, self.types.b)):
            # The fewest elements that fill whole bytes: 1 of 8 bits or more, 2 of 4, 4 of 6.
            group = 8 // math.gcd(8, int(8 * models.TYPE_BYTES.get(char, 1)))
            out[name] = -(-width // group) * group
        return out

    def placed(self, seeds):
        """``seeds`` with the narrow-read ones at depths the matrix instruction takes.

        The seed grid puts them at its smallest depths. An instruction that sums more K per
        call than such a depth derives no kernel there (TensileLite: no loop iteration), and
        a type built on it would have no narrow-read seed at all. They move, in order, to the
        smallest depths of the grid that hold a call; a depth with no such place is left out.
        """
        if self.mode != "mi":
            return seeds
        grid = sorted({genome["du"] for genome in seeds})
        narrow = sorted({genome["du"] for genome in seeds if genome.get("grvw")})
        moved = dict(zip(narrow, (depth for depth in grid if depth >= self.instruction[2])))
        out = []
        for genome in seeds:
            if genome.get("grvw"):
                if genome["du"] not in moved:
                    continue
                genome = dict(genome, du=moved[genome["du"]])
            out.append(genome)
        return out

    def starting_seeds(self):
        """The genomes a search starts from: the seed grid of its mode with the preferred
        feature values the open space found, the narrow-read ones placed."""
        seeds = seed_genomes(self.mode)
        if self.space is not None:
            seeds = self.space.seeded(seeds)
        return self.placed(seeds)

    def far_kernel(self):
        """The buffer-load kernel the far limits are taken from, as TensileLite derives it:
        its genome, tile, depth, reads and size multiples; None without one.

        A floor kernel (``floor.derive``) holds the least values of its family, which need
        not be one kernel's. The limits are those of one kernel a library can hold: of the
        smallest tiles of the floor with the least MacroTile1, each at the shallowest depth
        the generator derives it with and its library loader takes (``loads``), the one with
        the largest limits. The store offset grows with MacroTile1 alone, so that kernel
        stores whatever the size domain holds, and at or below its limits it addresses both
        operands: it serves every such request.
        """
        floor = self.kernel_floor() or {}
        # Of the families the search holds, and as a genome asks for them: a tile derived
        # only beside a read width set by hand is no kernel of a search.
        steps = [
            (family, step)
            for family in floor.get("evidence", {}).get("families", ())
            if "unsearched" not in family
            for step in family.get("tiles", {}).get("steps") or ()
            if not step.get("with")
        ]
        if not steps:
            return None
        tile = min(step["MacroTile1"] for _, step in steps)
        depths = sorted(
            value
            for value in gene_module.registry("DepthU", self.arch)
            if type(value) is int and value > 0
        )
        instruction = self.instruction if self.mode == "mi" else None
        found = []
        for family, step in steps:
            least = family["DepthU"]["derived"] or 0
            for depth in depths if step["MacroTile1"] == tile else ():
                if not least <= depth <= step["genome"]["du"]:
                    continue
                genome = dict(step["genome"], du=depth)
                derived = self.oracle.derive(self.params([genome], instruction)[0])
                state = derived.state
                if state is not None and state["MacroTile1"] == tile and self.loads(derived):
                    kernel = {"genome": genome}
                    kernel.update({name: state[name] for name in LOAD_EXTENTS})
                    kernel.update({name: state.get(name, 1) for name in LOAD_MULTIPLES})
                    found.append(kernel)
                    break
        sizes, top = set(leading_sizes(self.logic_type).values()), int(shape_module.INDEX_MAX)

        def reach(kernel):
            limits = far_sizes(kernel, self.logic_type, self.types)["above"]
            return sorted(limits.get(size, top) for size in sizes)

        return max(found, key=reach, default=None)

    def loads(self, certificate):
        """Whether TensileLite's library loader takes a kernel its generator derived, alone
        in a library of this type. It invalidates some, and a library cannot hold those."""
        with tempfile.TemporaryDirectory(prefix="far-") as staging:
            target, data, _, _ = self.write([0], staging, certificates=[certificate])
            staged = Path(staging) / target.name
            staged.write_bytes(data)
            return advisor_library.validate(staged, None, None)["status"] != "refused"

    def far_record(self):
        """What the library's flat-load kernels rest on, JSON-ready, or None where it holds
        none (``_no_far`` then says why). Asked with the floor: once the mode is chosen and
        the seeds the floor asks are known.

        TensileLite must derive a kernel without buffer loads for the problem type the
        library is published with (``derives_without``, the probe the size domain rests on),
        and some size must lead an operand past the offsets of ``far_kernel``. The record is
        that kernel, ``far_sizes`` of it and the sizes a global read bounds (``leading``):
        the predicates of the flat-load kernels and the far strata of the training sizes.
        """
        if self.mode is None:
            return None
        if self._far is False:
            self._far = None
            floor = self.kernel_floor()
            asked = (floor or {}).get("evidence", {}).get("BufferLoad", {})
            kernel = None
            if not set(gene_module.FAR_SIZES) & set(leading_sizes(self.logic_type).values()):
                self._no_far = NO_FAR_SIZE
            elif floor is None:
                self._no_far = "the size domain has no floor to take TensileLite's answer from"
            elif not self.derives_without("BufferLoad"):
                refused = next(iter(asked.get("refused") or {}), floor_module.KEPT_ON)
                self._no_far = f"published as {asked.get('asked_of')}: {refused}"
            elif self.piecemeal():
                self._no_far = (
                    "TensileLite refuses the planned problem type as a whole, so its patterns "
                    "are attached one by one: nothing says which a flat-load kernel would cost"
                )
            else:
                kernel = self.far_kernel()
                self._no_far = "no buffer-load kernel to take the offsets from"
            sizes = far_sizes(kernel, self.logic_type, self.types) if kernel else {}
            if sizes.get("above"):
                leading = leading_free(self.logic_type, self.types)
                self._far, self._no_far = {"kernel": kernel, **sizes, "leading": leading}, None
            elif kernel:
                self._no_far = "no size of the index range is past a buffer-load offset"
        return self._far

    def planned(self):
        """Whether patterns are planned for the published library that its search does not
        carry: it is then published as another problem type than it is searched as."""
        if not self.post_selection:
            return False
        key = always_on_module.type_key(self.oracle.problem.state)
        return bool(always_on_module.plan(self.arch, key, self.post_selection)["fields"])

    def piecemeal(self):
        """Whether the patterns of the job would be attached one by one: some are planned,
        and TensileLite refuses the problem type that carries them all."""
        return self.planned() and self.published_oracle() is self.oracle

    def far_gates(self):
        """``{size: limit}`` of the flat-load kernels' size predicates (``far_record``)."""
        return (self.far_record() or {}).get("above", {})

    def settle_far(self):
        """``far_record`` of a library whose gene space is open, with the gene settled by it:
        flat loads are searched exactly where the size domain counts on them.

        The gene keeps the sizes that have a limit, and is withdrawn where the library holds
        no flat-load kernel. A library whose probe took no flat loads holds none either: it
        has no far record. None before the space is open: sizes made first (a tool, a test)
        get no far stratum, and their floor, asked before the seeds, names no tile to take
        limits from, so nothing is settled there.

        Where the gene waited for the floor (``FAR_PENDING``), the search's type is asked
        now, as ``open_space`` asks it, and only if the published type derives a flat kernel:
        a library whose published type refuses one has asked nothing of flat loads.
        """
        if self.space is None:
            return None
        record = self.far_record()
        if self.space.inactive.get("far") == FAR_PENDING:
            del self.space.inactive["far"]
            if record:
                picks, legal = self._probe_pools
                # ``_assembles``: by now a helper may have derived the kernel to assemble.
                self.space.probe_one("far", picks, self._derive, self._assembles, legal)
        taken = self.space.domains["far"][1:]
        limits = (record or {}).get("above", {})
        if taken and not any(size in limits for size in taken):
            self.space.withdraw("far", self._no_far or "no size it is for has a limit")
        elif taken:
            self.space.domains["far"] = (0, *(size for size in taken if size in limits))
        elif record:
            self._far, self._no_far = None, self.space.inactive.get("far")
        return self._far

    def floor_parents(self):
        """The genomes of the kernel the far limits are taken from and of its form with the
        narrowest global read."""
        record = self.far_record()
        if not record:
            return []
        genome = record["kernel"]["genome"]
        narrow = dict(genome, grvw=min(v for v in self.space.domains["grvw"] if v > 0))
        return [genome] if narrow == genome else [genome, narrow]

    def far_steps(self, depth):
        """``{size index: bound}`` for a flat-load request of ``depth``: each operand a free
        size leads, with the least value of that size at which a buffer-load kernel of that
        depth stops addressing it.

        TensileLite steps an operand without buffer loads by stride * DepthU * bytes per loop
        iteration in 32 bits. BufferLoadOffsetLimitCheck bounds that product for a buffer-load
        kernel; a flat-load kernel gets no predicate for it. So it asserts the bound itself
        (AssertSizeLessThan), taken from the same predicate with the widest read as the
        pointer shift: it never serves a request whose step would wrap.
        """
        wide = {
            name: max(v for v in gene_module.registry(name, self.arch) if type(v) is int)
            for name in READ_WIDTHS
        }
        kernel = {"DepthU": depth, **dict.fromkeys(TILE_EXTENTS[1:], 1), **wide}
        kernel.update(dict.fromkeys(LOAD_MULTIPLES, 1))
        limits = far_sizes(kernel, self.logic_type, self.types, FREE_SIZES)["above"]
        return {SIZE_INDEX[size]: limit + 1 for size, limit in limits.items()}

    def confined(self, genomes, params):
        """``(genomes, params)`` with the size predicates of each flat-load request set.

        A flat-load kernel is for requests past the offsets of the library's smallest
        buffer-load kernel: it asserts the size it is for above ``far_gates``
        (AssertSizeGreaterThan, joined with a vector kernel's own gate), and its other
        operand's leading size below ``far_steps`` (AssertSizeLessThan). It takes no split
        from the caller (SupportUserGSU, the generator's own switch), which would multiply
        the step ``far_steps`` bounds. A request for a size without a limit, or for a
        Stream-K mode (``NO_FLAT_LOOP``), is not derived; it is counted as refused.
        """
        if not any(genome.get("far") for genome in genomes):
            return genomes, params
        gates, kept = self.far_gates(), []
        for genome, item in zip(genomes, params):
            size, why = genome.get("far"), None
            if size and size not in gates:
                why = f"flat loads: no buffer-load offset to be past on {size}"
            elif size and gene_module.stream_k(genome):
                why = NO_FLAT_LOOP
            if why:
                self.refused += 1
                self.refusals[why] = self.refusals.get(why, 0) + 1
                continue
            if size:
                index, limit = SIZE_INDEX[size], gates[size]
                above = dict(item.get("AssertSizeGreaterThan") or {})
                above[index] = max(limit, above.get(index, limit))
                item["AssertSizeGreaterThan"] = above
                steps = self.far_steps(item["DepthU"])
                if steps:
                    item["AssertSizeLessThan"] = steps
                item["InternalSupportParams"] = {"SupportUserGSU": False}
            kept.append((genome, item))
        return [genome for genome, _ in kept], [item for _, item in kept]

    def loose_steps(self, genome, state):
        """Why a derived flat-load kernel could start or step its reads past 32 bits, or
        None.

        It is in no persistent loop and takes no split from the caller (``confined`` asked
        for neither; the derived kernel says what it got). ``far_steps`` set the bound for
        the depth and the widest read the request could get; the kernel's own depth and
        reads must ask for no less. The step is also multiplied by the split the runtime
        chooses, at most the device's compute units over the work groups of the request
        (AutoGSU.hpp): with more than one split the leading size is at most that many
        tiles, so a tile times the compute units must fit as well.
        """
        if not genome.get("far"):
            return None
        if not launch_module.carries(state):  # TensileLite's own test of a persistent kernel
            return NO_FLAT_LOOP
        if (state.get("InternalSupportParams") or {}).get("SupportUserGSU") is not False:
            return NO_FLAT_SPLIT
        names = (*LOAD_EXTENTS, *LOAD_MULTIPLES)
        kernel = {name: state.get(name, 1) for name in names}
        limits = far_sizes(kernel, self.logic_type, self.types, FREE_SIZES)["above"]
        held = models._sizes(state.get("AssertSizeLessThan"))
        if any(held.get(SIZE_INDEX[size], limit + 2) > limit + 1 for size, limit in limits.items()):
            return (
                "flat loads: the generator derives a loop whose step the predicate does not bound"
            )
        units = self.domain["compute_units"]
        for size, operand in zip(FREE_SIZES, (self.types.a, self.types.b)):
            split = state[f"MacroTile{SIZE_INDEX[size]}"] * units * state["DepthU"]
            if size in limits and split * models.TYPE_BYTES[operand] >= models.BUFFER_LOAD_LIMIT:
                return "flat loads: the runtime's split could wrap the step of an operand"
        return None

    @staticmethod
    def stray_loads(genome, state):
        """Why the loads of a derived ``state`` are not what ``genome`` asked for, or None. A
        flat-load kernel exists only as asked, with the size predicate ``confined`` gave its
        request: one the generator derives with buffer loads serves nothing, and one nobody
        asked for carries no predicate."""
        flat, asked = state.get("BufferLoad") is False, bool(genome.get("far"))
        if flat == asked:
            return None
        if asked:
            return "flat loads: the generator derives the kernel with buffer loads"
        return "flat loads: the generator derives them for a kernel that did not ask"

    def narrow_forms(self):
        """Every Stream-K mode the target takes on a spread of at most ``NARROW_FORMS`` of
        the narrowest-read kernels derived so far: the mode set on the kernel as it is, and
        beside whatever the gene space's probe only took the mode beside (``Space.beside``,
        as for the feature seeds). The probe ran on wide kernels: what it needed beside a
        mode there, a narrow kernel may not need, or may not take.

        A narrow read serves a leading free size below the wide read, and a persistent
        kernel is what the host launches on a grid above its work-item limit: a size that
        is both needs a kernel that is both. The feature seeds put each mode on a spread of
        all the legal kernels, which may hold no narrow one.
        """
        if self.mode != "mi" or self.space is None or "sk" in self.space.inactive:
            return []
        # A flat-load kernel takes no Stream-K mode (``confined``), so none is asked of it.
        narrow = [
            c.genome_compact
            for c in self.kernels
            if c.genome_compact.get("grvw") and not c.genome_compact.get("far")
        ]
        least = min((genome["grvw"] for genome in narrow), default=None)
        narrow = [genome for genome in narrow if genome["grvw"] == least]
        picks = narrow[:: max(1, len(narrow) // NARROW_FORMS)][:NARROW_FORMS]
        item, companions = self.space.genes["sk"], self.space.companions
        forms = []
        for mode in self.space.domains["sk"]:
            for genome in picks:
                if mode != gene_module.stream_k(genome):
                    beside = self.space.beside(genome, item, mode, companions.get(("sk", mode), ()))
                    forms += [dict(genome, sk=mode), beside]
        return [form for index, form in enumerate(forms) if form not in forms[:index]]

    def dropped_pins(self, genome, state):
        """The pins the derived ``state`` of ``genome`` does not carry. Two are not dropped:
        a pinned read width by a narrow-read genome, which asks for a narrower one, and a
        pinned split by a persistent kernel, which has none (the generator derives 0)."""
        seen = runtime_fields(state)
        free = READ_WIDTHS if self.mode == "mi" and genome.get("grvw") else ()
        if not launch_module.carries(state):  # persistent: it does not split
            free += ("GlobalSplitU",)
        return [
            name
            for name, pinned in self.pins.items()
            if name not in free and seen.get(name) != pinned
        ]

    def requests(self, genomes):
        """``(genomes, parameters)`` as ``add`` asks the generator for them: the shaping pins
        on the genomes, and the size gate on a narrow-read kernel. The floor asks the seeds
        through this, so what it was told of them is what the search derives."""
        shaping = {k: v for k, v in self.pins.items() if k not in gene_module.shadow(self.pins)}
        if shaping:
            genomes = [gene_module.pinned_genome(g, shaping) for g in genomes]
        params = self.params(genomes, self.instruction if self.mode == "mi" else None)
        if self.mode == "mi":
            for genome, item in zip(genomes, params):
                if genome.get("grvw"):
                    item["AssertAnySizeLessThan"] = self.narrow_limits()
        return genomes, params

    def add(self, genomes):
        """Derive ``genomes``; score the new legal ones on the training sizes. Returns rows."""
        genomes, params = self.confined(*self.requests(genomes))
        certificates = self.oracle.derive_many(params)
        new, rows = [], []
        for genome, certificate in zip(genomes, certificates):
            reasons = certificate.reasons
            unassembled = None
            if certificate.legal and self.space is not None and self.space.fragile:
                unassembled = self.space.unassembled(certificate, self._assembles)
            if unassembled:
                self.refused += 1
                self.refusals[unassembled[:90]] = self.refusals.get(unassembled[:90], 0) + 1
                continue
            stray = certificate.legal and (
                self.stray_loads(genome, certificate.state)
                or self.loose_steps(genome, certificate.state)
            )
            if stray:
                self.refused += 1
                self.refusals[stray] = self.refusals.get(stray, 0) + 1
                continue
            if certificate.legal and self.pins:
                # A pin is never dropped: a kernel the generator derives without it is no candidate.
                lost = self.dropped_pins(genome, certificate.state)
                reasons = [f"the generator dropped the pinned {name}" for name in lost]
            if not certificate.legal or (self.pins and reasons):
                self.refused += 1
                reason = (reasons or ["refused"])[0][:90]
                self.refusals[reason] = self.refusals.get(reason, 0) + 1
                continue
            if certificate.digest in self.index:
                rows.append(self.index[certificate.digest])
                continue
            certificate.genome_compact = genome
            self.index[certificate.digest] = len(self.kernels) + len(new)
            rows.append(self.index[certificate.digest])
            new.append(certificate)
        if new:
            latency, admitted, utility = self._utility(new, self.train)
            launchable = self._launchable(admitted)
            self.kernels += new
            self.lat = np.vstack([self.lat, latency]) if self.lat.size else latency
            self.adm = np.vstack([self.adm, admitted]) if self.adm.size else admitted
            self.can = np.vstack([self.can, launchable]) if self.can.size else launchable
            self.util = np.vstack([self.util, utility]) if self.util.size else utility
        return sorted(set(rows))

    def add_sizes(self, shapes):
        """Append training sizes (holes) and score every kernel on them."""
        shapes = self._annotate([dict(shape) for shape in shapes])
        if not self.kernels:
            self.train += shapes
            return
        latency, admitted, utility = self._utility(self.kernels, shapes)
        launchable = self._launchable(admitted)
        self.train += shapes
        self.lat = np.hstack([self.lat, latency])
        self.adm = np.hstack([self.adm, admitted])
        self.can = np.hstack([self.can, launchable])
        self.util = np.hstack([self.util, utility])

    # --- seeding ---------------------------------------------------------------------------

    def mode_shapes(self):
        """The instruction shapes ``choose_mode`` tries, in its order."""
        if self.mx and self.mx.get("instruction"):
            return [list(self.mx["instruction"])]  # the instruction its stages assembled
        first = [[16, 16, 16, 1], [16, 16, 32, 1], [32, 32, 8, 1], [16, 16, 4, 1]]
        rest = coverage.mi_shapes(coverage.fields(self.label))
        return first + [shape for shape in rest if shape not in first]

    def choose_mode(self):
        """``mi`` if the generator and Origami accept a matrix instruction, else ``mac``.

        The first four shapes are tried first; then every other shape TensileLite's tables list
        for the MAC types (``coverage.mi_shapes``). The first legal shape Origami models wins.
        """
        tried, self.unranked, self.mode_verdicts = [], [], {}
        for instruction in self.mode_shapes():
            verdict = self.mode_verdicts[str(instruction)] = {"status": "legal"}
            certificate = self.oracle.derive(
                self.params([self.probe_genome(instruction)], instruction)[0]
            )
            if not certificate.legal:
                tried.append(f"{instruction}: {str(certificate.reasons[:1])[:160]}")
                verdict.update(status="refused", reason=str(certificate.reasons[:1])[:160])
                continue
            self.observed[shape_module.key(MODE_PROBE)] = None
            stored, shape = self._stored(certificate), dict(MODE_PROBE)
            result = self.scorer.probe(stored, shape)
            if result["status"] != "ok":
                tried.append(f"{instruction}: legal, but Origami: {result['detail']}")
                verdict.update(status="scorer refused", reason=str(result["detail"])[:160])
                self.unranked.append(instruction)
                continue
            given = self.scorer.inputs(stored, shape)["problem"]
            given = {key: given[key] for key in sorted(given) if "dtype" in key or "_mx_" in key}
            if result.get("mi_known"):
                self.mode, self.instruction = "mi", instruction
                return {
                    "mode": "mi",
                    "matrix_instruction": instruction,
                    "refused": tried,
                    "scorer_inputs": given,
                }
            tried.append(
                f"{instruction}: TensileLite derives it, but Origami's {self.arch} profile has "
                f"no such instruction for {given['mi_dtype']} (placeholder latency): not used"
            )
            verdict.update(status="unranked", reason=UNRANKED)
            self.unranked.append(instruction)
        self.mode = "mac"
        return {"mode": "mac", "matrix_instruction": None, "refused": tried}

    # --- MAP-Elites --------------------------------------------------------------------------

    def niches(self):
        names = sorted({shape["regime"] for shape in self.train})
        return {name: np.array([s["regime"] == name for s in self.train]) for name in names}

    def fitness(self, rows, mask):
        """Geometric-mean efficiency (vs each size's roofline) over a niche's sizes."""
        values = np.maximum(self.util[np.ix_(rows, np.where(mask)[0])], 1e-6)
        return np.exp(np.log(values).mean(axis=1))

    def map_elites(self, generations, offspring, elites=6, focus=None):
        niches = self.niches() if focus is None else focus
        archive = {}
        rows = np.array(sorted({self.representative(k) for k in range(len(self.kernels))}), int)
        for name, mask in niches.items():
            if mask.any() and len(rows):
                fit = self.fitness(rows, mask)
                # Ties go to the earlier kernel: the elites are then the best of every kernel
                # seen, whatever else happens to be in the pool.
                archive[name] = [int(rows[i]) for i in np.lexsort((rows, -fit))[:elites]]
        history = []
        for generation in range(generations):
            parents = [k for members in archive.values() for k in members] or list(
                range(len(self.kernels))
            )
            if not parents:
                break
            children = [
                mutate(
                    self.kernels[self.rng.choice(parents)].genome_compact,
                    self.mode,
                    self.rng,
                    frozen=gene_module.frozen(self.pins),
                    space=self.space,
                )
                for _ in range(offspring)
            ]
            before = len(self.kernels)
            self.add(children)
            new = np.arange(before, len(self.kernels))
            improved = 0
            for name, mask in niches.items():
                if not mask.any():
                    continue
                both = (*archive.get(name, []), *new.tolist())
                pool = np.array(sorted({self.representative(k) for k in both}), dtype=int)
                if not len(pool):
                    continue
                fit = self.fitness(pool, mask)
                best = [int(pool[i]) for i in np.lexsort((pool, -fit))[:elites]]
                if set(best) != set(archive.get(name, [])):
                    improved += 1
                archive[name] = best
            history.append(
                {"generation": generation, "new_legal": int(len(new)), "niches_improved": improved}
            )
        return archive, history

    def frontier(self, archive):
        rows = {k for members in archive.values() for k in members}
        champions = np.argmax(self.util, axis=0)
        rows |= {int(k) for k, best in zip(champions, self.util.max(axis=0)) if best > 0}
        return sorted({self.representative(k) for k in rows})

    # --- selection ---------------------------------------------------------------------------

    def efficiency(self, frontier, util=None):
        util = self.util if util is None else util
        sub = util[frontier]
        best = sub.max(axis=0)
        servable = best > 0
        E = np.where(servable[None, :], sub / np.where(servable, best, 1.0)[None, :], 0.0)
        return E, servable

    def choose(self, frontier):
        E, servable = self.efficiency(frontier)
        regimes = [shape["regime"] for shape in self.train]
        weights = np.where(servable, 1.0, 0.0)
        weights = weights / max(weights.sum(), 1)
        floor = 1.0 - self.targets["worst"]
        if self.mode == "mi":
            seed_set, sat_trace = selection.saturate(E, weights, floor)
            chosen, fl_trace = selection.refine(
                E[:, servable],
                weights[servable],
                [r for r, ok in zip(regimes, servable) if ok],
                seed_set,
                worst_target=self.targets["worst"],
                p95_target=self.targets["p95"],
                flat=self.targets["flat"],
            )
            f = selection.coverage(E, chosen)
        else:
            chosen, sat_trace, fl_trace, f = self.choose_fallback(frontier, E)
            self._fallback_local = list(chosen)
            self.bands = {}
            banded = self.choose_bands(frontier, E, servable)
            entry = {"routing": "arithmetic-intensity bands"}
            if banded is not None:
                entry.update(
                    fallback_validation=banded["fallback_validation"],
                    chosen=banded["chosen"],
                    per_band_count=banded["trace"],
                )
            if banded is not None and banded["chosen"] is not None:
                chosen, f = banded["local"] + banded["beyond"], banded["f"]
                self.bands = {
                    frontier[i]: band for i, band in zip(banded["local"], banded["bands"])
                }
                entry["used"] = True
                if banded["beyond"]:  # far kernels, admitted by their own size predicate
                    entry["outside_the_bands"] = len(banded["beyond"])
            else:
                entry["used"] = False
                entry["why_not"] = (
                    "no band count beat the runtime's fallback order on the validation sizes"
                )
            fl_trace = fl_trace + [entry]
        mask = servable
        summary = selection.stats(f[mask], [r for r, s in zip(regimes, mask) if s])
        unservable = [
            {key: self.train[x][key] for key in (*shape_module.AXES, "stratum")}
            for x in np.where(~servable)[0][:12]
        ]
        summary["unservable_sizes"] = int((~servable).sum())
        summary["unservable_examples"] = unservable
        # Unservable sizes apart: a frontier kernel could launch there but has no model score,
        # or none could.
        launchable = self.adm if self.can is None else self.can
        unscored = launchable[frontier].any(axis=0) & ~servable
        summary["missing_scores"] = int(unscored.sum())
        summary["unadmitted_sizes"] = int((~servable & ~unscored).sum())
        return {
            "rows": [frontier[i] for i in chosen],
            "local": chosen,
            "E": E,
            "weights": weights,
            "servable": servable,
            "saturate": sat_trace,
            "refine": fl_trace,
            "train_regret": summary,
            "floor": floor,
        }

    def choose_fallback(self, frontier, E):
        """MAC kernels: the runtime launches by its rejected-kernel order (tile intensity)."""
        solutions = self.stored(frontier)
        adm = self.adm[frontier]
        problems = shape_module.to_problems(self.train)
        trials = score_helpers.Trials(self.helpers, self.scorer, (solutions, problems, adm), E)
        chosen, trace = [], []
        current = np.zeros(E.shape[1])
        while True:
            best, best_value, best_f = None, float(np.mean(current)), None
            # Trials may be computed side by side; they are compared in the kernels' order.
            candidates = [k for k in range(len(frontier)) if k not in chosen]
            for candidate, f in zip(candidates, trials.served(chosen, candidates)):
                if float(np.mean(f)) > best_value + 1e-4:
                    best, best_value, best_f = candidate, float(np.mean(f)), f
            if best is None:
                trace.append(
                    {"stop": "no kernel raises the mean under the runtime's fallback order"}
                )
                break
            chosen.append(best)
            current = best_f
            trace.append({"kernel": best, "mean": best_value})
        return chosen, [], trace, current

    def intensity(self, shapes):
        """Each size's arithmetic intensity as the runtime's AI predicates compute it (beta 0)."""
        return np.array(
            [models.arithmetic_intensity(p, self.types) for p in shape_module.to_problems(shapes)]
        )

    def choose_bands(self, frontier, E, servable, max_bands=24, cut_points=160):
        """MAC kernels: route sizes to kernels by problem arithmetic intensity.

        Origami rejects every MAC kernel, so the runtime launches the first kernel of its
        tile-intensity order whose predicates admit the size. The AI predicates
        (``AssertAIGreaterThanEqual`` and ``AssertAILessThanEqual``) partition the AI axis into
        bands with one kernel each: every size is admitted by exactly one kernel's band, so the
        runtime's pick is that kernel. An exact dynamic program finds, for each band count, the
        partition (over ``cut_points`` quantile cut candidates) and kernels that maximize the
        summed efficiency; the band count is the smallest whose mean is within ``flat`` of the
        best over all counts. Kernels are distinct across bands (one solution each).

        A band admits one kernel at each intensity, and a far kernel serves only the requests
        past an offset, whatever their intensity. So the bands are of the buffer-load kernels,
        and the far kernels the fallback selection chose stay beside them, outside any band
        (``beyond``): the runtime reaches one where the band's kernel is not admitted.
        """
        columns = np.where(servable)[0]
        if len(columns) == 0 or len(frontier) == 0:
            return None
        far = [self.kernels[k].state.get("BufferLoad") is False for k in frontier]
        near = [i for i in range(len(frontier)) if not far[i]]
        beyond = [i for i in self._fallback_local if far[i]]
        if not near:
            return None
        ai = self.intensity([self.train[x] for x in columns])
        order = np.argsort(ai, kind="stable")
        values, Es = ai[order], E[:, columns[order]]
        if len(near) < len(frontier):
            Es = Es[near]
        n = len(values)
        prefix = np.concatenate([np.zeros((Es.shape[0], 1)), np.cumsum(Es, axis=1)], axis=1)
        distinct = [i for i in range(1, n) if values[i] > values[i - 1] * (1 + 1e-9)]
        if len(distinct) > cut_points:
            picks = np.linspace(0, len(distinct) - 1, cut_points).round().astype(int)
            distinct = sorted({distinct[i] for i in picks})
        cuts = [0] + distinct + [n]
        C = len(cuts)
        gain = np.full((C, C), -np.inf)
        best_kernel = np.zeros((C, C), dtype=int)
        for i in range(C - 1):
            block = prefix[:, cuts[i + 1 :]] - prefix[:, [cuts[i]]]  # kernels x later cuts
            best_kernel[i, i + 1 :] = np.argmax(block, axis=0)
            gain[i, i + 1 :] = block.max(axis=0)
        bands_max = min(max_bands, C - 1)
        value = np.full((bands_max + 1, C), -np.inf)
        back = np.zeros((bands_max + 1, C), dtype=int)
        value[0, 0] = 0.0
        for b in range(1, bands_max + 1):
            for j in range(1, C):
                options = value[b - 1, :j] + gain[:j, j]
                i = int(np.argmax(options))
                value[b, j], back[b, j] = options[i], i
        totals = value[1:, C - 1]

        def partition(count):
            segments, j = [], C - 1
            for b in range(count, 0, -1):
                i = back[b, j]
                segments.append([cuts[i], cuts[j], int(best_kernel[i, j])])
                j = i
            segments.reverse()
            merged = _merge(segments)
            while True:  # make kernels distinct: one solution per kernel
                seen, clash = {}, None
                for index, (_, _, kernel) in enumerate(merged):
                    if kernel in seen:
                        clash = (seen[kernel], index)
                        break
                    seen[kernel] = index
                if clash is None:
                    break
                loss = []
                for index in clash:
                    lo, hi, kernel = merged[index]
                    block = prefix[:, hi] - prefix[:, lo]
                    block[[k for _, _, k in merged]] = -np.inf
                    alternative = int(np.argmax(block))
                    if not np.isfinite(block[alternative]):  # every kernel in use: join a neighbour
                        alternative = merged[index - 1][2] if index > 0 else merged[index + 1][2]
                        cost = np.inf
                    else:
                        cost = float(prefix[kernel, hi] - prefix[kernel, lo] - block[alternative])
                    loss.append((cost, index, alternative))
                _, index, alternative = min(loss)
                merged[index][2] = alternative
                merged = _merge(merged)
            bands = []
            for position, (lo, hi, _) in enumerate(merged):
                low = -1 if position == 0 else float(math.sqrt(values[lo - 1] * values[lo]))
                high = (
                    -1
                    if position == len(merged) - 1
                    else float(math.sqrt(values[hi - 1] * values[hi]))
                )
                bands.append((low, high))
            return [near[kernel] for _, _, kernel in merged], bands

        def routed(local, bands, ai, E_any):
            f = np.zeros(E_any.shape[1])
            for (low, high), kernel in zip(bands, local):
                inside = (ai >= low if low > 0 else True) & (ai <= high if high > 0 else True)
                f = np.where(inside, E_any[kernel], f)
            return f

        def dispatched(local, bands, shapes, ai, admitted, E_any):
            """``routed`` with the far kernels beside the bands: the efficiency of the kernel
            the runtime's own order launches, each band kernel admitted inside its band."""
            allowed = admitted.copy()
            for (low, high), kernel in zip(bands, local):
                allowed[kernel] &= (ai >= low if low > 0 else True) & (
                    ai <= high if high > 0 else True
                )
            picks = self.scorer.picks(
                self.stored(frontier), shape_module.to_problems(shapes), allowed, local + beyond
            )
            return np.array([E_any[p, x] if p >= 0 else 0.0 for x, p in enumerate(picks)])

        # The band count is chosen on a validation sample of its own (never the held-out one):
        # the smallest count whose validation mean is within ``flat`` of the best count's, among
        # counts whose validation worst is no worse than the fallback order's.
        E_val, ok_val = self.validation_efficiency(frontier)
        ai_val = self.intensity(self.validation)
        fallback_val = self.fallback_validation(frontier, E_val)
        candidates = []
        for count in range(1, bands_max + 1):
            if not np.isfinite(totals[count - 1]):
                continue
            local, bands = partition(count)
            if beyond:
                admitted = self._validation_cache[1][3]
                f_val = dispatched(local, bands, self.validation, ai_val, admitted, E_val)[ok_val]
            else:
                f_val = routed(local, bands, ai_val, E_val)[ok_val]
            candidates.append(
                {
                    "bands": len(local),
                    "train_mean": float(totals[count - 1] / n),
                    "validation_mean": float(f_val.mean()) if f_val.size else 0.0,
                    "validation_worst_regret": float(1 - f_val.min()) if f_val.size else 1.0,
                    "partition": (local, bands),
                }
            )
        trace = [{key: c[key] for key in c if key != "partition"} for c in candidates]
        fit = [
            c
            for c in candidates
            if c["validation_worst_regret"] <= fallback_val["worst_regret"] + 1e-9
        ]
        if not fit:
            return {"trace": trace, "fallback_validation": fallback_val, "chosen": None}
        best = max(c["validation_mean"] for c in fit)
        chosen = min(
            (c for c in fit if c["validation_mean"] >= best - self.targets["flat"]),
            key=lambda c: c["bands"],
        )
        if chosen["validation_mean"] <= fallback_val["mean"] + self.targets["flat"]:
            return {"trace": trace, "fallback_validation": fallback_val, "chosen": None}
        local, bands = chosen["partition"]
        if beyond:
            adm = self.adm[frontier]
            f = dispatched(local, bands, self.train, self.intensity(self.train), adm, E) * servable
        else:
            f = routed(local, bands, self.intensity(self.train), E) * servable
        return {
            "local": local,
            "bands": bands,
            "beyond": beyond,
            "f": f,
            "mean": float(np.mean(f[servable])),
            "chosen": {key: chosen[key] for key in chosen if key != "partition"},
            "fallback_validation": fallback_val,
            "trace": trace,
        }

    def validation_efficiency(self, frontier):
        """Efficiency of the frontier's kernels at the validation sizes (vs the frontier's best)."""
        key = tuple(frontier)
        if self._validation_cache[0] != key:
            certificates = [self.kernels[k] for k in frontier]
            latency, admitted, utility = self._utility(certificates, self.validation)
            best = utility.max(axis=0)
            ok = best > 0
            E = np.where(ok[None, :], utility / np.where(ok, best, 1.0)[None, :], 0.0)
            self._validation_cache = (key, (E, ok, latency, admitted))
        E, ok, _, _ = self._validation_cache[1]
        return E, ok

    def fallback_validation(self, frontier, E_val):
        """The fallback order's mean and worst regret at the validation sizes."""
        _, ok, latency, admitted = self._validation_cache[1]
        local = self._fallback_local
        picks = self.scorer.picks(
            self.stored(frontier), shape_module.to_problems(self.validation), admitted, local
        )
        f = np.array([E_val[p, x] if p >= 0 else 0.0 for x, p in enumerate(picks)])[ok]
        return {
            "mean": float(f.mean()) if f.size else 0.0,
            "worst_regret": float(1 - f.min()) if f.size else 1.0,
        }

    def band_mask(self, rows, shapes):
        """Admission of each of ``rows`` at ``shapes`` by its AI band (all True without bands)."""
        out = np.ones((len(rows), len(shapes)), dtype=bool)
        if not self.bands:
            return out
        ai = self.intensity(shapes)
        for r, row in enumerate(rows):
            low, high = self.bands.get(row, (-1, -1))
            if low > 0:
                out[r] &= ai >= low
            if high > 0:
                out[r] &= ai <= high
        return out

    # --- verification and holes ----------------------------------------------------------------

    def stored(self, rows):
        """The kernels ``rows`` as a library stores them, for the scorer's ``picks``."""
        return [self._stored(self.kernels[k]) for k in rows]

    def dispatched_train(self, chosen_rows, frontier):
        """Efficiency at the training sizes of the kernel the runtime dispatches from the set."""
        position = {k: i for i, k in enumerate(frontier)}
        rows = list(chosen_rows)
        local = [position[k] for k in rows]
        adm, util = self.adm[frontier], self.util[frontier]
        if self.bands:
            adm[local] &= self.band_mask(rows, self.train)
        picks = self.scorer.picks(
            self.stored(frontier), shape_module.to_problems(self.train), adm, local
        )
        best = util.max(axis=0)
        servable = best > 0
        got = np.array([util[p, x] if p >= 0 else 0.0 for x, p in enumerate(picks)])
        f = np.where(servable, got / np.where(servable, best, 1.0), 0.0)
        return f, servable, picks

    def regret_on(self, shapes, chosen_rows, frontier):
        """Regret of the chosen set at ``shapes`` against the frontier's best there."""
        certificates = [self.kernels[k] for k in frontier]
        latency, admitted, utility = self._utility(certificates, shapes)
        launchable = self._launchable(admitted)
        best = utility.max(axis=0)
        frontier_admits = launchable.any(axis=0)
        position = {k: i for i, k in enumerate(frontier)}
        local = [position[k] for k in chosen_rows]
        # The kernel the runtime dispatches from the set (its order and the size predicates),
        # for MI and MAC libraries alike; the best member's efficiency is kept for comparison.
        if self.bands:
            admitted = admitted.copy()
            admitted[local] &= self.band_mask(list(chosen_rows), shapes)
        picks = self.scorer.picks(
            self.stored(frontier), shape_module.to_problems(shapes), admitted, local
        )
        # A selected kernel whose launch the host refuses serves nothing.
        refused = ~launchable[np.maximum(picks, 0), np.arange(len(shapes))]
        picks = np.where(refused, -1, picks)
        got = np.array([utility[p, x] if p >= 0 else 0.0 for x, p in enumerate(picks)])
        servable = best > 0
        self.last_member_best = utility[local].max(axis=0) if local else np.zeros(len(shapes))
        # A size the frontier serves but the chosen set does not is a regret-1 size (served
        # by nothing at run time), counted separately as ``unserved``.
        self.last_unserved = int((servable & (picks < 0)).sum())
        # Unscored: a frontier kernel admits the size but no admitted kernel has a finite model
        # score. Not servable, and not uncovered either (the runtime would launch a kernel).
        self.last_unscored = frontier_admits & ~servable
        self.last_missing_scores = int(self.last_unscored.sum())
        regret = np.where(servable, 1.0 - got / np.where(servable, best, 1.0), np.nan)
        return regret, servable, got, best

    def hunt(self, chosen_rows, frontier, count=4096, refine_top=24):
        """Adversarial search for the worst regret: dense Sobol, then local refinement.

        ``hole_counts`` splits the holes above target by sample (``dense``, ``local``);
        ``unserved`` and ``missing_scores`` (``regret_on``) are summed over both samples. A size
        that is not servable is ``uncovered`` (no frontier kernel admits it) or unscored (one
        admits it without a model score); ``unservable_holes`` lists both in sample order.
        """
        reserved = self.heldout + self.validation + self.final_test
        sample = shape_module.sobol(
            count, self.seed + 104729 + len(self.train), self.domain, stratum="adversarial"
        )
        dense = self._annotate(shape_module.exclude(sample, reserved))
        regret, servable, _, _ = self.regret_on(dense, chosen_rows, frontier)
        unserved, unscored = self.last_unserved, self.last_unscored
        order = [i for i in np.argsort(-np.nan_to_num(regret, nan=-1)) if servable[i]][:refine_top]
        local = [s for i in order for s in shape_module.refinements(dense[i], self.domain)]
        # One sample: refinements that repeat a dense size or a reserved size are dropped.
        local = self._annotate(shape_module.exclude(shape_module.dedupe(local), dense + reserved))
        regret2, servable2, _, _ = (
            self.regret_on(local, chosen_rows, frontier)
            if local
            else (np.array([]), np.array([], bool), None, None)
        )
        if local:
            unserved += self.last_unserved
            unscored = np.concatenate([unscored, self.last_unscored])
        self.last_unserved, self.last_unscored = unserved, unscored
        self.last_missing_scores = int(unscored.sum())
        shapes = dense + local
        regrets = np.concatenate([regret, regret2])
        valid = np.concatenate([servable, servable2])
        # Regret-1 holes, both fed to the next round and counted apart. Uncovered: no frontier
        # kernel admits the size, so the runtime finds no solution. Unscored: a kernel admits
        # it, but the model has no score to rank the launch by.
        unservable = [
            dict(shapes[i], regret=1.0, **{"unscored" if unscored[i] else "uncovered": True})
            for i in np.where(~valid)[0]
        ]
        uncovered = [hole for hole in unservable if hole.get("uncovered")]
        holes = [
            dict(shapes[i], regret=float(regrets[i]))
            for i in np.argsort(-np.nan_to_num(regrets, nan=-1))
            if valid[i] and regrets[i] > self.targets["worst"]
        ]
        worst = float(np.nanmax(np.where(valid, regrets, np.nan))) if valid.any() else 0.0
        if unservable:
            worst = 1.0
        above = valid & (np.nan_to_num(regrets, nan=-1) > self.targets["worst"])
        return {
            "unique_holes": len({shape_module.key(h) for h in holes}),
            "hole_counts": {
                "dense": int(above[: len(dense)].sum()),
                "local": int(above[len(dense) :].sum()),
            },
            "unserved": unserved,
            "missing_scores": self.last_missing_scores,
            "searched": len(shapes),
            "sizes": [shape_module.key(s) for s in shapes],
            "worst": worst,
            "holes": holes,
            "uncovered": len(uncovered),
            "uncovered_holes": uncovered,
            "unscored_holes": [hole for hole in unservable if hole.get("unscored")],
            "unservable_holes": unservable,
        }

    def evaluate_final_test(self, chosen_rows, frontier):
        """Regret of the final set on the untouched test sample: call once, after the rounds."""
        regret, servable, _, _ = self.regret_on(self.final_test, chosen_rows, frontier)
        regimes = [s["regime"] for s, ok in zip(self.final_test, servable) if ok]
        summary = selection.stats(1 - regret[servable], regimes)
        return selection.final_verdict(
            summary,
            self.targets,
            sizes=len(self.final_test),
            unserved=self.last_unserved,
            uncovered=int((~servable & ~self.last_unscored).sum()),
            missing_scores=self.last_missing_scores,
        )

    # --- writing -----------------------------------------------------------------------------

    def write(self, rows, out_dir, taken_uids=(), oracle=None, certificates=None):
        """The logic of ``rows``; ``oracle`` and ``certificates`` replace the synthesized ones
        (an always-on attachment re-derives the same kernels under another problem type)."""
        oracle = oracle or self.oracle
        certificates = certificates or [self.kernels[k] for k in rows]
        if self.bands:
            # A kernel outside the bands (a far kernel) keeps its own predicates alone.
            certificates = [
                (
                    dataclasses.replace(
                        certificate,
                        state={
                            **certificate.state,
                            "AssertAIGreaterThanEqual": self.bands[k][0],
                            "AssertAILessThanEqual": self.bands[k][1],
                        },
                    )
                    if k in self.bands
                    else certificate
                )
                for k, certificate in zip(rows, certificates)
            ]
        logic, uids = oracle_module.logic(self.arch, oracle, certificates, taken_uids=taken_uids)
        name = f"{self.arch}_{oracle.problem_name}.yaml"
        target = Path(out_dir) / name
        note = (
            "Generated by hipBLASLt Kintsugi (zero-shot Origami library). Every kernel was "
            "synthesized from TensileLite's generator and Origami's model alone; no shipped or "
            "earlier library was read. The selection rests on a model's forecast, not a "
            "measurement. Rebuild the library and time it before relying on it."
        )
        data = advisor_library.render(logic, note).encode("utf-8")
        return target, data, logic, uids


def kernel_record(certificate):
    state = certificate.state
    return {
        "genome": certificate.genome_compact,
        "macro_tile": [state["MacroTile0"], state["MacroTile1"], state["DepthU"]],
        "matrix_instruction": state.get("MatrixInstruction"),
        "wave_group": state.get("MIWaveGroup"),
        "wave_tile": state.get("MIWaveTile"),
        "threads": state.get("NumThreads"),
        "global_split_u": state.get("GlobalSplitU"),
        "stream_k": state.get("TileProcessingStrategy") == "StreamK",
        "work_assignment": state.get("WorkAssignment"),
        "local_split_u": state.get("LocalSplitU"),
        # the kernel features in effect, as TensileLite derived them
        "features": {
            name: state[name]
            for name in ("DirectToLds", "DirectToVgprA", "DirectToVgprB", "SourceSwap")
            + ("UseSubtileImpl", "LDSTrInst", "UseDualFMAC")
            if state.get(name)
        },
        "lds_bytes": state.get("LdsNumBytes"),
        "certificate_sha256": certificate.digest,
        "solution_name": state.get("SolutionNameMin"),
    }


def synthesize(
    arch,
    label,
    layout,
    out_dir,
    *,
    progress=print,
    helpers=None,
    targets=None,
    seed=20261225,
    generations=40,
    offspring=48,
    taken_uids=(),
    always_on=None,
    profile=None,
    mx=None,
    stages=None,
):
    """Synthesize, verify and write one library. Returns the result record (JSON-ready).

    ``helpers`` (``helpers.HelperPool``): processes that derive candidates and score large
    requests (``score_helpers``) beside this one once the library's oracle is settled. The
    record is the same with or without them; the caller closes the pool.

    ``always_on`` (``always_on.parse``): ``in_process`` pins are set on every candidate; with
    ``post_selection`` the type is synthesized without the epilogue and the patterns are
    attached to the selected kernels before the library is written. ``profile``: the job's
    device and launch policy (``scoring.Profile.snapshot``), so every library of a job ranks
    on the same one. ``mx`` (``mx.plan``): the library of an MX case or of a type with a 4-
    or 6-bit input. ``stages``: a ``stages.Stages`` to record into (a new one if omitted);
    the record's ``timing`` holds it.

    An error leaves ``error.partial_record``: the sizes the scorer had seen, for the challenge,
    and the stages reached. An exit of the generator (``SystemExit``) is such an error, a
    RuntimeError that names it: it fails this library, not the process or the job around it.
    """
    observed = {}
    stages = stages or stages_module.Stages()
    try:
        return _synthesize(
            arch,
            label,
            layout,
            out_dir,
            observed,
            progress,
            targets,
            seed,
            generations,
            offspring,
            taken_uids,
            always_on,
            profile,
            mx,
            helpers,
            stages,
        )
    except (Exception, SystemExit) as error:
        sizes = {"axes": list(shape_module.AXES), "observed": [list(size) for size in observed]}
        stages.close()
        partial = {"sizes": sizes, "timing": stages.record()}
        if isinstance(error, SystemExit):
            error = RuntimeError(f"SystemExit: {error}")
            error.partial_record = partial
            raise error from None
        error.partial_record = partial
        raise


def _probes(observed, record):
    """Sizes the scorer saw outside the recorded splits and rounds, such as the mode probe."""
    listed = {tuple(size) for rows in record["sizes"]["splits"].values() for size in rows}
    for step in record.get("rounds") or []:
        listed.update(map(tuple, step["adversarial_sizes"]))
        listed.update(shape_module.key(size) for size in step["feedback_sizes"])
    return [list(size) for size in observed if size not in listed]


def _synthesize(
    arch,
    label,
    layout,
    out_dir,
    observed,
    progress,
    targets,
    seed,
    generations,
    offspring,
    taken_uids,
    always_on,
    profile,
    mx,
    helpers,
    stages,
):
    started = time.monotonic()
    stages.lap("setup")
    say = lambda message: progress(f"{label} {layout}: {message}")  # noqa: E731
    settings = always_on_module.parse(always_on)
    synth = Synthesis(
        arch,
        label,
        layout,
        seed=seed,
        progress=progress,
        targets=targets,
        pins=settings.in_process,
        epilogue=not settings.post_selection,
        mx=mx,
        observed=observed,
        profile=profile,
        post_selection=settings.post_selection,
    )
    record = {
        "schema": SCHEMA,
        "arch": arch,
        "type": label,
        "layout": layout,
        "problem_type": synth.oracle.problem_name,
        "requested_problem_type": synth.oracle.requested_type,
        "epilogue": synth.epilogue,
        "isa_facts": synth.oracle.facts,
        "scorer_module": synth.scorer.module_path,
        "scorer_profile_sha256": synth.scorer.profile.digest(),
        "targets": synth.targets,
        "search": {"seed": seed, "generations": generations, "offspring": offspring},
        "notes": synth.notes,
        "always_on": settings.as_dict(),
    }
    if mx:
        record["mx"] = {key: mx.get(key) for key in ("case", "problem", "pins", "lattice")}
    # Every selected kernel must carry the always-on parameters and the form's own.
    pins = dict(settings.in_process)
    if synth.form is not None:
        pins.update(synth.form.pins)
        record["form"] = {
            "name": synth.form.name,
            "class": synth.form.cls,
            "fields": synth.form.fields,
            "pins": synth.form.pins,
        }
    stages.counting(
        lambda: {"derivations": synth.oracle.derived, "scorer_calls": synth.scorer.calls}
    )
    stages.lap("mode")
    record["seeding"] = synth.choose_mode()
    stages.lap("sizes")
    # The gene space and the seeds come before the sizes: the floor of the size domain asks
    # the seeds themselves, so no seed kernel is below it. The space's probe assembles
    # kernels, which needs their Solutions: it runs before helpers derive (a helper's
    # certificate carries none).
    genes = synth.open_space()
    if helpers is not None:
        synth.oracle.use_helpers(helpers)
        synth.helpers = helpers
    synth.seeds = seeds = synth.starting_seeds()
    synth.make_sizes()
    if synth.space is not None:  # the sizes settle where flat loads are searched
        genes = synth.space.record()
    record["sizes"] = {
        **synth.domain,
        "axes": list(shape_module.AXES),
        "splits": {
            name: [shape_module.key(s) for s in getattr(synth, name)]
            for name in ("train", "heldout", "validation", "final_test")
        },
        "train": len(synth.train),
        "heldout": len(synth.heldout),
        "validation": len(synth.validation),
        "final_test": len(synth.final_test),
        "excluded_strata": synth.excluded_strata,
        "strata": {
            name: sum(1 for s in synth.train if s["stratum"] == name)
            for name in sorted({s["stratum"] for s in synth.train})
        },
        "regimes": {
            name: sum(1 for s in synth.train if s["regime"] == name)
            for name in sorted({s["regime"] for s in synth.train})
        },
        "ridge_flop_per_byte": synth.ridge(),
    }
    if synth.mode == "mac":
        record["origami_unscoreable"] = {
            "reason": "the target has no matrix instruction for this type; Origami has no "
            "validated vector-FMA cost: its runtime model rejects a kernel without one except "
            "at M < 3 (dot2 lanes), where it returns a latency the runtime ranks by; elsewhere "
            "the runtime launches by its fallback order (tile arithmetic intensity). The "
            "dispatch replay models both; the utility is the advisor roofline",
            "selection_model": "advisor roofline (explicit, not Origami), chosen under the "
            "runtime's fallback order",
        }
    record["genes"] = genes
    say(f"seeding {len(seeds)} first-principles genomes ({synth.mode})")
    stages.lap("seeds")
    synth.add(seeds)
    record["seed_legal"] = len(synth.kernels)
    record["seed_refused"] = synth.refused
    # Each feature value the target takes, on legal seeds: mutation alone would reach it late.
    featured = synth.feature_seeds()
    synth.add(featured)
    record["feature_seeds"] = {
        "tried": len(featured),
        "legal": len(synth.kernels) - record["seed_legal"],
    }
    # A size below the wide read on a launch grid above the host's limit needs a kernel that
    # is both narrow and persistent.
    narrow, held = synth.narrow_forms(), len(synth.kernels)
    synth.add(narrow)
    record["narrow_seeds"] = {"tried": len(narrow), "legal": len(synth.kernels) - held}
    if not synth.kernels:
        pinned = ", ".join(f"{k}={v}" for k, v in settings.in_process.items())
        record.update(
            outcome="failed",
            reason="TensileLite refused every seed genome"
            + (f" with the always-on pins {pinned}" if pinned else ""),
            refusals=synth.refusals,
        )
        record["sizes"]["probes"] = _probes(observed, record)
        record["host_launch"] = synth.launch
        stages.close()
        record["timing"] = stages.record()
        return record
    say(f"{len(synth.kernels)} legal seeds; MAP-Elites {generations} x {offspring}")
    stages.lap("search")
    archive, history = synth.map_elites(generations, offspring)
    record["map_elites"] = {
        "generations": generations,
        "offspring_per_generation": offspring,
        "niches": {name: len(members) for name, members in archive.items()},
        "legal_kernels": len(synth.kernels),
        "refused": synth.refused,
        "history_tail": history[-5:],
        "improving_generations": sum(1 for item in history if item["niches_improved"]),
    }
    rounds = []
    frontier = synth.frontier(archive)
    choice = synth.choose(frontier)
    for round_ in range(synth.targets["hole_rounds"] + 1):
        stages.lap("round", round=round_)
        rows = choice["rows"]
        heldout, servable, _, held_best = synth.regret_on(synth.heldout, rows, frontier)
        held_unserved = synth.last_unserved
        held_unscored = synth.last_unscored
        member = np.where(
            servable, 1.0 - synth.last_member_best / np.where(servable, held_best, 1.0), np.nan
        )
        held_regimes = [s["regime"] for s, ok in zip(synth.heldout, servable) if ok]
        held = selection.stats(1 - heldout[servable], held_regimes)
        held_member = selection.stats(1 - member[servable], held_regimes)
        train_f, train_servable, _ = synth.dispatched_train(rows, frontier)
        train = selection.stats(
            train_f[train_servable],
            [s["regime"] for s, ok in zip(synth.train, train_servable) if ok],
        )
        hunt = synth.hunt(rows, frontier)
        hunt_unserved = hunt["unserved"]
        train_split = choice["train_regret"]
        # Sizes a frontier kernel admits without a model score, per split; they tighten the
        # certificate and are never counted as uncovered.
        missing_by_split = {
            "train": train_split["missing_scores"],
            "heldout": int(held_unscored.sum()),
            "adversarial": hunt["missing_scores"],
        }
        missing_scores = sum(missing_by_split.values())
        uncovered = [
            s
            for s, ok, unscored in zip(synth.heldout, servable, held_unscored)
            if not ok and not unscored
        ]
        rounds.append(
            {
                "round": round_,
                "kernels": len(rows),
                "frontier": len(frontier),
                "train_regret": train["all"],
                "train_regimes_failing": selection.meets(
                    train, synth.targets["worst"], synth.targets["p95"]
                ),
                "heldout_regret": held["all"],
                "heldout_regimes": held["regimes"],
                # regret if the runtime always launched the set's best member (no dispatch error)
                "heldout_regret_best_member": held_member["all"],
                "heldout_unserved_by_set": held_unserved,
                "adversarial_unserved_by_set": hunt_unserved,
                "adversarial_unique_holes": hunt["unique_holes"],
                "heldout_regimes_failing": selection.meets(
                    held, synth.targets["worst"], synth.targets["p95"]
                ),
                # sizes no kernel of the frontier admits: outside the regret statistics above,
                # and a failed certificate while any remain
                "heldout_uncovered": len(uncovered),
                "heldout_uncovered_examples": [
                    {k: s[k] for k in (*shape_module.AXES, "regime")} for s in uncovered[:8]
                ],
                "train_uncovered": train_split["unadmitted_sizes"],
                "adversarial_uncovered": hunt["uncovered"],
                "adversarial_searched": hunt["searched"],
                "adversarial_sizes": hunt["sizes"],
                "feedback_sizes": [],
                "adversarial_worst_regret": hunt["worst"],
                "holes_above_target": len(hunt["holes"]),
                "holes": dict(hunt["hole_counts"]),
                # train, held-out and adversarial sizes admitted but without a model score
                "missing_scores": missing_scores,
                "missing_scores_by_split": missing_by_split,
                "worst_holes": [
                    {k: h[k] for k in (*shape_module.AXES, "regret", "regime", "stratum")}
                    for h in hunt["holes"][:8]
                ],
                "uncovered_holes": [
                    {k: h[k] for k in (*shape_module.AXES, "regime", "stratum")}
                    for h in hunt["uncovered_holes"][:8]
                ],
                "unscored_holes": [
                    {k: h[k] for k in (*shape_module.AXES, "regime", "stratum")}
                    for h in hunt["unscored_holes"][:8]
                ],
            }
        )
        say(
            f"round {round_}: {len(rows)} kernels, held-out worst regret {(held['all'] or {}).get('worst', float('nan')):.3f}, "
            f"adversarial worst {hunt['worst']:.3f}, {len(hunt['holes'])} holes, "
            f"uncovered {train_split['unadmitted_sizes']} train / {len(uncovered)} "
            f"held-out / {hunt['uncovered']} adversarial, {missing_scores} without a model score"
        )
        verdict_ = selection.certificate_verdict(
            train=train,
            heldout=held,
            targets=synth.targets,
            uncovered={
                "train (frontier)": train_split["unadmitted_sizes"],
                "heldout (frontier)": len(uncovered),
                "adversarial (frontier)": hunt["uncovered"],
                "heldout (selected set)": held_unserved,
                "adversarial (selected set)": hunt_unserved,
            },
            holes_above_target=hunt["unique_holes"],
            missing_scores=missing_scores,
        )
        rounds[-1]["certificate_reasons"] = verdict_["reasons"]
        passed = verdict_["passes"]
        if passed:
            rounds[-1]["stop"] = "certificate passes"
            break
        if round_ == synth.targets["hole_rounds"]:
            rounds[-1]["stop"] = "resource cutoff: hole rounds exhausted (certificate fails)"
            break
        if round_ >= 2 and len(rounds) >= 3:
            recent = [r["adversarial_worst_regret"] for r in rounds[-3:]]
            if min(recent[1:]) > recent[0] - 1e-3:
                rounds[-1]["stop"] = "no progress: adversarial worst regret flat for 2 rounds"
                break
        # Unservable sizes first (up to half the slots), then the worst regret holes.
        covered_slots = 64 - min(32, len(hunt["unservable_holes"]))
        # Unique sizes not already trained on (a repeated size would only re-weight it).
        holes = shape_module.exclude(
            shape_module.dedupe(hunt["unservable_holes"][:32] + hunt["holes"]), synth.train
        )
        holes = holes[: 32 + covered_slots]
        rounds[-1]["feedback_sizes"] = [
            {k: h[k] for k in (*shape_module.AXES, "regime", "stratum", "regret")} for h in holes
        ]
        before = len(synth.kernels)
        synth.add_sizes(holes)
        focus = {}
        for hole_regime in sorted({hole["regime"] for hole in holes}):
            mask = np.zeros(len(synth.train), dtype=bool)
            for offset, hole in enumerate(holes):
                if hole["regime"] == hole_regime:
                    mask[len(synth.train) - len(holes) + offset] = True
            focus["hole:" + hole_regime] = mask
        focused, _ = synth.map_elites(max(8, generations // 4), offspring, focus=focus)
        rounds[-1]["new_kernels_from_hole_search"] = len(synth.kernels) - before
        # The focused elites join the frontier (and so the regret reference).
        new_frontier = synth.frontier({"all": frontier, **focused})
        rounds[-1]["focused_elites"] = len(
            {k for members in focused.values() for k in members} - set(frontier)
        )
        if len(synth.kernels) == before and set(new_frontier) == set(frontier):
            rounds[-1]["stop"] = "stalled: hole-targeted search found no new kernel"
            break
        frontier = sorted({synth.representative(k) for k in set(new_frontier) | set(frontier)})
        choice = synth.choose(frontier)
    record["rounds"] = rounds
    record["sizes"]["feedback"] = len(synth.train) - record["sizes"]["train"]
    # Of kernels the model cannot tell apart, the library holds the preferred one. The rows are
    # fixed here, on the training sizes: the test sample below cannot change the library.
    rows, frontier = synth.settle(choice["rows"], frontier)
    # The one evaluation of the untouched test sample, after selection has stopped.
    stages.lap("final_test")
    final_test = synth.evaluate_final_test(rows, frontier)
    # certificates of the final set
    E, weights = choice["E"], choice["weights"]
    if synth.mode == "mi":
        record["facility_location"] = selection.certificate(E, weights, choice["local"])
        record["minimum_cover"] = selection.minimum_cover(E[:, choice["servable"]], choice["floor"])
    if synth.bands:
        record["routing"] = {
            "kind": "arithmetic-intensity bands (AssertAIGreaterThanEqual / AssertAILessThanEqual)",
            "why": "Origami rejects every MAC kernel, so the runtime launches the first kernel of "
            "its tile-intensity order that admits the size; the bands admit exactly one kernel "
            "at every intensity, so the runtime launches the band's kernel",
            "intensity": "flops over A, B and D bytes with beta 0, as the runtime computes it; "
            "with beta nonzero the runtime's intensity is lower, so a size near a boundary may "
            "go to the neighbouring band's kernel",
            "bands": [
                {
                    "kernel": synth.kernels[row].state.get("SolutionNameMin"),
                    "ai_low": low,
                    "ai_high": high,
                }
                for row, (low, high) in sorted(synth.bands.items(), key=lambda item: item[1][0])
            ],
        }
    record["train_regret"] = choice["train_regret"]
    record["saturate_trace"] = choice["saturate"][-3:]
    record["refine_trace"] = choice["refine"][-3:]
    record["refine_stop"] = (choice["refine"][-1] if choice["refine"] else {}).get("stop")
    record["refusals_top"] = dict(sorted(synth.refusals.items(), key=lambda item: -item[1])[:8])
    selected = [synth.kernels[k] for k in rows]
    always_on_module.check_pins([c.state for c in selected], pins)
    oracle = certificates = None
    if settings.post_selection:
        say(f"attaching {', '.join(settings.post_selection)}")
        stages.lap("attach")
        oracle, certificates, attached = always_on_module.attach(
            arch, synth.oracle, selected, settings.post_selection
        )
        record["always_on"]["post"] = attached
        # The trials derive with oracles of their own, outside the search's counter.
        stages.note(trials=attached["trials"], trial_derivations=attached["derivations"])
        if certificates is not None:
            always_on_module.check_pins([c.state for c in certificates], pins)
            record["problem_type"] = oracle.problem_name
            record["epilogue"] = bool(attached["attached"])
    if settings.in_process:
        record["always_on"]["pins_verified"] = len(rows)
    # The floor was asked of the type the library is written with, and no kernel undercut
    # it: none the search derived, none the attachment derived again.
    published = synth.floor_published(oracle or synth.oracle)
    breaches = synth.floor_breaches(certificates or ())
    floor_reasons = [(published or {}).get("drift"), *breaches]
    floor_reasons = [f"size domain: {why}" for why in floor_reasons if why]
    # write and load with TensileLite's own library creation path
    written = certificates or selected
    withdrawn = []
    while True:
        stages.lap("write")
        target, data, logic, uids = synth.write(
            rows, out_dir, taken_uids=taken_uids, oracle=oracle, certificates=written
        )
        # Validate a staged copy in a directory of its own: libraries of other layouts may be
        # written to the same directory at the same time.
        stages.lap("check")
        with tempfile.TemporaryDirectory(prefix=".staging-", dir=out_dir) as staging:
            staged = Path(staging) / target.name
            staged.write_bytes(data)
            verdict = advisor_library.validate(staged, None, None)
            record["build_check"] = oracle_module.logic_check(staged, arch)
        bad = set(verdict.get("invalid_slots") or ())
        if verdict["status"] != "refused" or not bad or len(bad) >= len(rows):
            break
        # TensileLite derived these kernels from parameters and its library loader invalidates
        # them: a disagreement inside TensileLite. The library is written without them rather
        # than lost; the certificate below fails and names them.
        withdrawn += [kernel_record(c) for slot, c in enumerate(written) if slot in bad]
        keep = [slot for slot in range(len(rows)) if slot not in bad]
        rows, selected = [rows[i] for i in keep], [selected[i] for i in keep]
        written = [written[i] for i in keep]
    if withdrawn:
        record["withdrawn_by_loader"] = withdrawn
    if record["build_check"]["status"] != "accepted":
        verdict = dict(verdict, status="rejected", reason="build_check")
    record["validation"] = verdict
    stages.lap("publish")
    if verdict["status"] in ("accepted", "unchecked"):
        verdict["sha256"] = advisor_library.publish(target, data)
        record["logic_file"] = str(target)
    else:
        record["logic_file"] = None
    # The published (re-derived, if attached) certificates; the searched one beside it.
    record["kernels"] = [
        dict(
            kernel_record(held),
            genome=gene_module.pinned_genome(held.genome_compact, settings.in_process),
            solution_uid=uid,
            **({"search_certificate_sha256": found.digest} if held is not found else {}),
        )
        for found, held, uid in zip(selected, written, uids)
    ]
    record["kernel_count"] = len(rows)
    # Which features the search produced and the library holds (requested and as TensileLite
    # derived them), and where the model could not rank them.
    if synth.space is not None:
        for certificate, found in zip(written, selected):
            compact = getattr(certificate, "genome_compact", found.genome_compact)
            certificate.genome_compact = compact
        record["genes"]["usage"] = {
            "legal": synth.space.usage(synth.kernels),
            "selected": synth.space.usage(written),
        }
        record["genes"]["blind"] = synth.blind()
        if synth.far_record():  # the kernel the flat-load predicates are taken from; the limits
            record["genes"]["genes"]["far"]["predicate"] = synth.far_record()
    record["origami_calls"] = synth.scorer.calls
    record["selection_undecided"] = dict(synth.scorer.undecided)
    record["generator_derivations"] = synth.oracle.derived
    final = rounds[-1]
    reasons = list(final.get("certificate_reasons", []))
    if not final_test["passes"]:
        reasons.append("final_test: " + "; ".join(final_test["reasons"]))
    if withdrawn:
        reasons.append(
            f"{len(withdrawn)} selected kernels withdrawn: TensileLite's library loader "
            "invalidates them; the statistics are of the selection before withdrawal"
        )
    record["sizes"]["probes"] = _probes(observed, record)
    record["host_launch"] = synth.launch
    unresolved = launch_module.unresolved_reason(synth.launch)
    if unresolved:
        reasons.append(unresolved)
    reasons += floor_reasons
    record["certificate"] = {
        "domain": synth.domain,
        "passes": final.get("stop") == "certificate passes"
        and final_test["passes"]
        and not unresolved
        and not withdrawn
        and not floor_reasons,
        "reasons": reasons,
        # kernels this search derived that assert less than every floor kernel of the domain
        "floor_breaches": breaches,
        # the type the library was published as, where the floor was asked of another
        "floor_published": published,
        "stop": final.get("stop"),
        "regret_of": "the kernel the runtime dispatches (runtime-parity Origami order)",
        "heldout_worst_best_member": (final.get("heldout_regret_best_member") or {}).get("worst"),
        "train_worst": (final.get("train_regret") or {}).get("worst"),
        "train_p95": (final.get("train_regret") or {}).get("p95"),
        "worst_target": synth.targets["worst"],
        "p95_target": synth.targets["p95"],
        "heldout_worst": (final["heldout_regret"] or {}).get("worst"),
        "heldout_p95": (final["heldout_regret"] or {}).get("p95"),
        "adversarial_worst": final["adversarial_worst_regret"],
        "residual_holes": final["holes_above_target"],
        "holes": final["holes"],
        "missing_scores": final["missing_scores"],
        "missing_scores_by_split": {
            **final["missing_scores_by_split"],
            "meaning": "sizes a frontier kernel admits without a finite model score (the "
            "runtime would launch a kernel the model cannot rank); any one fails the "
            "certificate; never inside the regret statistics and never counted as uncovered",
        },
        "final_test": final_test,
        "uncovered": {
            "train": final["train_uncovered"],
            "heldout": final["heldout_uncovered"],
            "adversarial": final["adversarial_uncovered"],
            "meaning": "sizes no kernel of the frontier admits (the runtime would find no "
            "solution); counted as regret 1 holes, never inside the regret statistics; a "
            "size admitted without a model score is in missing_scores instead",
        },
        "regret_reference": (
            "the frontier's best kernel at each size (Origami runtime latency)"
            if synth.mode == "mi"
            else "the frontier's best kernel at each size (roofline; Origami cannot rank these)"
        ),
    }
    record["outcome"] = (
        "accepted"
        if record["logic_file"] and verdict["status"] == "accepted"
        else ("unchecked" if record["logic_file"] else "failed")
    )
    record["elapsed_s"] = round(time.monotonic() - started, 2)
    stages.close()
    record["timing"] = stages.record()
    return record
