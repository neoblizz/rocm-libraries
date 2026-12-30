# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Synthesize one Origami library from first principles. No existing library is read.

For one (architecture, data type, layout):

1. Starting kernels (``seed_genomes``) come from TensileLite's registry and what the target
   takes, never from an existing library. The searched parameters and their domains come
   from TensileLite's parameter-space catalog (``genes``). They are wave tiles, wave groups
   and depths over powers of two for each usable matrix instruction; for a data type without
   one, MAC kernels over thread tiles and wave-multiple work groups; then each kernel feature
   the target takes (``Space.probe``) on legal parents. TensileLite's generator
   (``oracle.Oracle``) certifies each one.
2. The shortlist (``map_elites``) is found by MAP-Elites over the regimes of the sizes (aspect
   x arithmetic intensity x CU saturation). Each niche keeps its best kernels by
   Origami-predicted throughput over its sizes; offspring are legal mutations of elites (one
   or two searched parameters, by the catalog's moves), kept only when the generator
   certifies them. Kernels the model cannot tell apart count once (``genes.BLIND_RULE``). The
   union of elites and of each size's champion is the shortlist. The library is selected
   from it, and the throughput loss of a library at a size is measured against the
   shortlist's best kernel there.
3. The sizes (``shapes``) are a log-space Sobol sample over the practical box plus boundary
   strata (the train sizes); a Sobol sample of unseen sizes with another seed decides when
   the rounds stop but is never selected on; a final test sample with its own seed is
   evaluated once, after the rounds stop.
4. Selection (``select``) runs Saturate to a worst-case floor, then facility-location greedy
   with DRO up-weighting of failing regimes until every regime is within the throughput-loss
   limits and one more kernel gains less than ``min_gain``; the exact minimum cover and the
   online submodular bound certify it.
5. The worst-case search uses dense Sobol plus local refinement of the worst sizes to look
   for the largest throughput loss; the failing sizes (above the limit, without a kernel or
   without a model score) become train sizes and targets of more MAP-Elites, and the loop
   repeats until the certificate passes or stalls, for at most ``extra_rounds`` more rounds.

In this code a searched parameter is a gene and the values one kernel was derived from are
its genome; records and reports say searched parameters.

A type whose kernels Origami cannot rank is built explicitly as ``not_ranked_by_origami``.
That is a type with no matrix instruction on the target, where the runtime model rejects a
kernel without one, except at M < 3, and the runtime otherwise launches by its fallback
order, tile arithmetic intensity. Its kernels are compared with the advisor's roofline model
and chosen under the runtime's real fallback order, and the result says so.
"""

from __future__ import annotations

import contextlib
import dataclasses
import functools
import hashlib
import itertools
import json
import math
import random
import tempfile
import time
from pathlib import Path

import numpy as np

from .. import library as advisor_library
from .. import models
from ..jobs import Cancelled
from . import always_on as always_on_module
from . import axes, coverage
from . import floor as floor_module
from . import genes as gene_module
from . import helpers as helpers_module
from . import launch as launch_module
from . import oracle as oracle_module
from . import score_helpers
from . import select as selection
from . import shapes as shape_module
from . import stages as stages_module
from . import stop as stop_module
from .scoring import RuntimeScorer, runtime_fields

SCHEMA = "kintsugi.zero-shot/1"
# LDS bytes a CU reads per clock. RDNA's LDS serves 128 bytes per clock to a work-group processor
# (two CUs), so 64 per CU. A vector kernel reads ThreadTile0 + ThreadTile1 operands from LDS for
# ThreadTile0 x ThreadTile1 FMAs, so small thread tiles are LDS bound.
LDS_BYTES_PER_CLOCK = 64
# The fixed limits of a library. They are the throughput loss allowed at any sampled size and
# at the 95th percentile of sizes, the mean gain below which selection adds no further kernel
# or routing band, and the rounds a library may run after its first selection.
DEFAULT_LIMITS = {"worst_loss": 0.05, "p95_loss": 0.03, "min_gain": 1e-3, "extra_rounds": 4}
# Seed offset of the final test sample, far from the unseen sizes (7919), the routing sizes
# (31337) and the worst-case search's samples (104729 + training size count).
FINAL_TEST_SEED = 1000003
# An open-ended search (``synthesize``'s ``open_ended``) has no round limit and no stop on a
# plateau. It ends its rounds when the round check passes or when the caller asks (``stop``): a
# file appears (``STOP_FILE_ENV`` names it) or a time is reached (``STOP_AT_ENV``, seconds since
# the epoch). The library is then written from what the search holds, and its record carries
# the searched parameters of its shortlist, which the next search of the same library starts
# from (``carry``), so the search goes on where this one stopped.
STOP_FILE_ENV = stop_module.FILE_ENV
STOP_AT_ENV = stop_module.AT_ENV
STOP_REQUESTED = stop_module.REQUESTED
SLICE_ENDED = stop_module.SLICE_ENDED
stop_requested = stop_module.requested
# What the record of a search says of the kernels it carried in (``carry``).
CARRIED_NOTE = (
    "shortlisted by earlier searches of this library on their own training sizes, which this "
    "record does not hold: the unseen and the final test sizes of this search are new to "
    "this search's selection and may have been training sizes of an earlier one"
)
# Kernels TensileLite derives and that are known to compute wrong results on a target. They
# are refused as candidates, by the reason given, until TensileLite is fixed. Each entry is
# (architecture, type label, layout, fields of the derived kernel, reason). The type is the
# one a label is of (``coverage.base``), so a library of a form of the type refuses them too.
KNOWN_DEFECTS = (
    (
        "gfx950",
        "f32->f32/f32",
        "TN",
        {"MatrixInstruction": (4, 4, 1, 16), "MacroTile0": 4, "MacroTile1": 64, "DepthU": 16},
        "known TensileLite defect on gfx950: the fp32 TN kernel of MatrixInstruction "
        "[4,4,1,16], macro tile 4x64 and DepthU 16 computes wrong results",
    ),
)
READ_WIDTHS = ("GlobalReadVectorWidthA", "GlobalReadVectorWidthB")
NARROW_FORMS = 8  # narrow-read kernels each Stream-K mode is seeded on
MODE_PROBE = {"m": 1024, "n": 1024, "k": 1024, "batch": 1}


def known_defect(arch, label, layout, state):
    """The reason a derived kernel is a known defect of the target (``KNOWN_DEFECTS``), or
    None. ``label`` may name a form of a type; the defect is of the type's kernel."""
    for target, type_label, transpose, fields, reason in KNOWN_DEFECTS:
        if (arch, coverage.base(label), layout) != (target, type_label, transpose):
            continue
        instruction = tuple((state.get("MatrixInstruction") or ())[:4])
        if instruction != fields["MatrixInstruction"]:
            continue
        rest = {name: value for name, value in fields.items() if name != "MatrixInstruction"}
        if all(state.get(name) == value for name, value in rest.items()):
            return reason
    return None


def carried_digest(carry):
    """The sha256 of carried parameter sets as they were given, in their order, which is that
    of their JSON with the keys sorted."""
    try:
        text = json.dumps(carry, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError):  # not JSON, so no file gave them
        text = repr(carry)
    return hashlib.sha256(text.encode()).hexdigest()


def switch(name, value):
    """``value`` of the option ``name`` of ``synthesize`` that is 0 or 1. ValueError for
    anything else, a truth value and a float that equal one of them included."""
    if type(value) is not int or value not in (0, 1):
        raise ValueError(f"{name} is 0 or 1")
    return value


def split_sizes(seed, domain, excluded=None):
    """The four size splits of a search seed in a sampling domain, disjoint after rounding.

    ``train`` chooses the kernels; ``unseen`` stops the rounds and is never trained on;
    ``routing`` chooses a MAC library's band count; ``final_test`` is evaluated once on the
    final set, never used for selection, stopping or feedback. ``excluded`` receives the
    boundary strata the domain cannot hold, with the reason. Synthesis records the result, and
    the challenge set excludes the recorded sizes.
    """
    train = shape_module.dedupe(
        shape_module.sobol(512, seed, domain)
        + shape_module.boundary_strata(seed, 32, domain, excluded=excluded)
    )
    splits = {"train": train}
    for name, count, offset in (
        ("unseen", 1024, 7919),
        ("routing", 512, 31337),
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
        # (LeadingFree0/1SizesGreaterOrEqual), so narrow reads are what serve M or N of 1.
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


# The searched parameters a genome names whatever else it leaves to their defaults, by kernel
# family: those ``mi_params`` and ``mac_params`` read without one.
REQUIRED_GENES = {
    "mi": ("wt0", "wt1", "wg0", "wg1", "du", "pgr", "lds1"),
    "mac": ("tt0", "tt1", "wg0", "wg1", "lsu", "du", "grvw", "vw", "pgr"),
}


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
    """Whether the refusal of an instruction shape's first kernel ends the shape. The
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
        # highest tile intensity. A size gate keeps a large tile off sizes it would leave idle,
        # and the runtime falls through to the next smaller tile there.
        tile0 = genome["tt0"] * genome["wg0"]
        tile1 = genome["tt1"] * genome["wg1"]
        params["AssertSizeGreaterThan"] = {0: gate * tile0 - 1, 1: gate * tile1 - 1}
    params.update(gene_module.feature_params(genome, "mac"))
    return params


def seed_genomes(mode):
    """The first-principles seed grid of a mode (``mi`` or ``mac``) over the base registry."""
    return gene_module.base_space(mode).seeds()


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


def selection_stop(trace):
    """Why a selection stopped, from the last entry of its trace that says so. A vector library's
    routing entry follows the stop of the fallback order, which stays the stop reported when
    routing bands replace that order's choice."""
    return next((step["stop"] for step in reversed(trace) if "stop" in step), None)


def _phased(name):
    """A method of ``Synthesis`` whose wall time counts under ``name`` (``Synthesis.phase``)."""

    def wrap(method):
        @functools.wraps(method)
        def timed(self, *arguments, **options):
            with self.phase(name):
                return method(self, *arguments, **options)

        return timed

    return wrap


def mutate(genome, mode, rng, frozen=(), space=None):
    """A legal-looking move, one or two genes moved to a neighbouring value of ``space`` (the
    base registry's without one)."""
    return (space or gene_module.base_space(mode)).mutate(genome, rng, frozen)


# --- one synthesis ---------------------------------------------------------------------------


class Synthesis:
    """The state of one (arch, type, layout) synthesis."""

    helpers = None  # helpers.HelperPool that scores large requests beside this process
    space = None  # genes.Space of this synthesis, once open_space has run
    _classes = (None, {}, [])  # (kernels, sizes) it was built for; model classes; class of each row
    # Admitted (kernel, training size) pairs the host can also launch. None means all of them.
    can = None
    _last_launchable = None
    # The size lattice of an MX plan, {axis: element multiple}. When empty, no size is moved.
    lattice = {}
    form = None  # the form a variant label names; a base label has none
    types = None  # models.Types of the problem type, once the oracle has resolved it
    mode = None  # ``mi`` or ``mac``, once choose_mode has run
    seeds = ()  # the genomes a search starts from, once known, which the floor asks too
    # Matrix-instruction shapes TensileLite derives that choose_mode could not use.
    unranked = ()
    # What choose_mode made of each shape it probed, as ``_usable`` words a verdict.
    mode_verdicts = {}
    post_selection = ()  # the epilogue patterns attached to the kernels after selection
    # The required epilogue features the search itself derives every candidate with
    # (``_search_attached``); none unless ``attach_in_search`` is set.
    searched_with = ()
    known_defects = 0  # legal candidates refused as known defects (``KNOWN_DEFECTS``)
    stop = None  # of an open-ended search, the callable that says why it is asked to stop
    stopped = None  # why it was asked to stop, from the first time ``stop`` said so
    # The worst-case samples an open-ended search moved on because a round added no training
    # size, which alone would give the next round the sample of this one.
    redraws = 0
    # Wall seconds of the search by what it was doing: ``legality`` (TensileLite derives and
    # assembles the candidates ``add`` is given) and ``prediction`` (the model scores kernels
    # at sizes for ``add``, the losses, the worst-case search and the final test, with the
    # sampling of their sizes). The mode, the search space and the floor of the size domain
    # are in neither, nor is the selection. A report of where the time went reads it; nothing
    # else does.
    phase_seconds = None
    _phase = None  # the counted block this process is in, so that a nested one is not counted twice
    _floor = False  # floor.derive of this library, or None; False until it is asked
    _floor_oracle = None  # the oracle the floor was asked of, the published type's

    @contextlib.contextmanager
    def phase(self, name):
        """Count the wall time of the block under ``name`` in ``phase_seconds``. A block inside
        a counted one counts with it, not again."""
        if self._phase is not None:
            yield
            return
        if self.phase_seconds is None:
            self.phase_seconds = {}
        self._phase = name
        started = time.monotonic()
        try:
            yield
        finally:
            self._phase = None
            spent = time.monotonic() - started
            self.phase_seconds[name] = self.phase_seconds.get(name, 0.0) + spent

    def asked(self):
        """Why this search is asked to stop (``stop``), or None. The first reason is kept, so
        a stop that was seen once holds, whatever becomes of what asked for it."""
        if self.stopped is None and self.stop is not None:
            self.stopped = self.stop() or None
        return self.stopped

    def __init__(
        self,
        arch,
        label,
        layout,
        *,
        seed=20261225,
        progress=print,
        limits=None,
        pins=None,
        epilogue=True,
        mx=None,
        observed=None,
        profile=None,
        post_selection=(),
        attach_in_search=0,
    ):
        """``profile`` is the job's recorded device and launch policy (``Profile.snapshot``);
        without it the scorer resolves them here. ``post_selection`` lists the epilogue features
        the library is published with (a required setting), which the search itself does not
        carry unless ``attach_in_search`` is set (``_search_attached``)."""
        self.post_selection = tuple(post_selection)
        self.searched_with = ()
        # Every size given to the scorer, in order, which the challenge must never reuse.
        self.observed = {} if observed is None else observed
        self.arch, self.label, self.layout = arch, label, layout
        self.pins = dict(pins or {})  # required kernel parameters, set on every candidate
        # An MX plan (``mx.plan``) holds its problem fields, the parameters its kernels need,
        # its probe kernel and the size lattice its kernels assert.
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
                    f"{label} needs {self.form.pins}, and the required kernel parameters "
                    f"set {clash}"
                )
            self.pins.update(self.form.pins)
        self.seed = seed
        self.rng = random.Random(seed)
        self.progress = progress
        self.limits = dict(DEFAULT_LIMITS, **(limits or {}))
        self.started = time.monotonic()
        self.notes = []
        self.epilogue = epilogue
        if not epilogue:
            self.notes.append(
                "epilogue: none during the search; the required epilogue features are attached "
                "after selection"
            )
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
                # Decide on the kernels the type is built from, the matrix-instruction ones if
                # any is legal without the epilogue, else every probe.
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
        if attach_in_search and self.post_selection and not self.epilogue:
            self._search_attached()
        self.logic_type = oracle_module.logic(arch, self.oracle, [])[0]["ProblemType"]
        self.types = models.Types.of(self.logic_type)
        self.scorer = RuntimeScorer(arch, self.logic_type, snapshot=profile)
        self.device = self._device()
        self.roofline = models.Roofline(self.device)
        self.mode = None
        self.instruction = None
        self.bands = {}  # for MAC kernels, kernel row -> (AI low, AI high) of its routing band
        self.kernels = []  # certificates of every legal kernel scored so far
        self.index = {}  # digest -> row
        self.refused = 0
        self.known_defects = 0
        self.refusals = {}
        self.domain = shape_module.domain(arch, self.types, profile=self.scorer.profile)
        self.launch = launch_module.record(arch, self.scorer)
        self.train, self.unseen, self.routing, self.final_test = [], [], [], []
        self.last_unserved = self.last_missing_scores = 0
        self.last_unscored = np.zeros(0, dtype=bool)
        self._routing_cache = (None, None)
        self._fallback_local = []
        self.lat = np.zeros((0, 0))
        self.adm = np.zeros((0, 0), dtype=bool)
        self.can = np.zeros((0, 0), dtype=bool)
        self.util = np.zeros((0, 0))

    def _device(self):
        """The roofline's limits on the scorer's profile, Origami's rates for that device."""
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

    def _search_attached(self):
        """Search under the problem type the library is published with.

        The required epilogue features that the shipped evidence turns on for this type are set
        on the problem type of the search, all together, as the attachment tries them first.
        Every candidate is then derived with them, so a kernel that cannot carry them is no
        candidate, and the attachment after selection finds every kernel legal. They are taken
        all or none, like the default epilogue: where TensileLite refuses the type, or every
        probe kernel, with them, the search stays without them and the attachment after
        selection decides feature by feature as before."""
        plain = self.oracle
        planned = always_on_module.plan(
            self.arch, always_on_module.type_key(plain.problem.state), self.post_selection
        )
        if not planned["fields"]:
            return
        fields = dict(plain.requested_type)
        for name in planned["fields"]:
            fields.update(planned["fields"][name])
        try:
            attached = oracle_module.Oracle(self.arch, fields)
        except Exception as error:  # the generator refused the features for this type
            self.notes.append(
                f"required epilogue features refused by TensileLite for the search ({error}); "
                "attached after selection"
            )
            return
        shapes = coverage.mi_shapes(coverage.fields(self.label))
        with_features = self._probe(attached, shapes)
        if not any(certificate.legal for certificate in with_features[: len(shapes)]):
            without = self._probe(plain, shapes)
            mi_legal = any(certificate.legal for certificate in without[: len(shapes)])
            part = slice(0, len(shapes)) if mi_legal else slice(None)
            pairs = list(zip(with_features[part], without[part]))
            if not any(refused.legal for refused, _ in pairs) and any(
                legal.legal for _, legal in pairs
            ):
                self.notes.append(
                    "required epilogue features refused by TensileLite's kernel writer for "
                    "every probe kernel that is legal without them; the search runs without "
                    "them and they are attached after selection"
                )
                return
        self.oracle = attached
        self.searched_with = tuple(planned["fields"])
        self.notes.append(
            "epilogue: the search derives every candidate with the required features "
            f"{', '.join(self.searched_with)}"
        )

    def _problem_type(self, epilogue):
        fields = oracle_module.problem_type(self.label, self.layout, epilogue)
        fields.update((self.mx or {}).get("problem") or {})
        return fields

    def probe_genome(self, instruction):
        """The small kernel that decides the mode, the MX plan's own where it names one."""
        return dict((self.mx or {}).get("probe") or mi_probe_genome(instruction))

    def _probe(self, oracle, shapes):
        """Certificates of one small kernel per matrix instruction, then the first MAC seeds."""
        return oracle.derive_many(
            [self.params([self.probe_genome(shape)], shape)[0] for shape in shapes]
            + self.params(seed_genomes("mac")[:24], None)
        )

    def params(self, genomes, instruction, search=False):
        """Tuning parameters of ``genomes`` (MAC ones without ``instruction``), pins set.

        ``search`` leaves out the pins that do not shape the search (``genes.shadow``), so what
        a target takes is probed as the unpinned search would see it.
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
                # After the pins, as a pinned read width is the wide read, which this one narrows.
                item.update(self.narrow_reads(genome["grvw"]))
            out.append(item)
        return out

    # --- genes -----------------------------------------------------------------------------

    def _derive(self, genomes):
        instruction = self.instruction if self.mode == "mi" else None
        return self.oracle.derive_many(self.params(genomes, instruction, search=True))

    def _usable(self, shape):
        """The verdict on another matrix-instruction shape, in the order ``choose_mode`` asks.
        TensileLite derives it, the assembler takes it, Origami's profile can rank it.

        ``unranked`` is a legal shape without a latency in Origami's profile. Its kernels would
        have no score (``_utility`` requires a known instruction), so it is not searched.
        """
        (certificate,) = self.oracle.derive_many(
            self.params([mi_probe_genome(shape)], shape, search=True)
        )
        if not certificate.legal:
            return {"status": "refused", "reason": str(certificate.reasons[:1])[:160]}
        # With helpers a certificate may be one a helper derived, without its Solution.
        assembles = self.oracle.assembles if self.helpers is None else self._assembles
        why = assembles(certificate)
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

        The space holds the catalog's genes, narrowed to what the target takes. Every other
        matrix-instruction shape of TensileLite's tables is tried as the first one was, and each
        feature value is requested on ``references`` legal seed kernels spread over the seed
        grid (then on every legal one of the spread, before it counts as not taken). Returns the
        record of the space.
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
        seeds = self.space.seeds()
        spread = seeds[:: max(1, len(seeds) // (6 * references))]
        legal = [g for g, c in zip(spread, self._derive(spread)) if c.legal]
        picks = legal[:: max(1, len(legal) // references)][:references]
        self._probe_space(picks, legal)
        return self.space.record()

    # With helpers, the loops of the probe and of ``add`` run exactly as without helpers, with
    # the same order, points, counters, caches and exceptions, produced by the same code. The
    # only difference is at an assembly point. Where a helper has a verdict for that kernel (it
    # assembles, or it does not), the loop takes it instead of running the assembler; where
    # there is none, the loop makes the library's own attempt there, as without helpers. A
    # batch sent to helpers ahead of a loop only fills those verdicts. It raises nothing,
    # changes no counter and no cache, and a helper's failure of any kind is no verdict.

    def _attempt(self, certificate):
        """This process's own attempt at a kernel (``_assembles``). It counts nothing,
        whatever it raises, so a certificate derived again for its Solution is not counted."""
        counts = self.oracle.derived, self.oracle.codegens
        try:
            return self._assembles(certificate)
        finally:
            self.oracle.derived, self.oracle.codegens = counts

    def _probe_space(self, references, wider):
        """``Space.probe`` of this search's space, asked one request at a time or, with
        helpers, with its requests derived and its kernels asked of the helpers ahead of its
        loops (the rule above; a verdict is taken once, by one request that carries the
        kernel).

        Derived ahead, a probe that fails has derived more than a probe asked one request at
        a time derives before the same failure. So it is asked again that way by this process
        alone, with the oracle and the space as they were before it, and is given at each
        assembly point what that point gave before, in turn. No kernel is assembled a second
        time, and it fails with the error, and after the derivations, of a library without
        helpers. A failure of the helpers themselves and the end of the job are not asked
        again.
        """
        oracle, space = self.oracle, self.space
        if self.helpers is None:
            space.probe(references, self._derive, oracle.assembles, wider=wider)
            return
        start, counters = len(oracle.cache), (oracle.derived, oracle.codegens)
        census, companions = dict(space.census), dict(space.companions)
        instruction = self.instruction if self.mode == "mi" else None
        ahead = {}  # kernel -> the verdicts helpers gave for it, one for each time it was asked
        gave = {}  # kernel -> what each assembly point gave for it, in turn, said or raised
        turn = {}  # kernel -> how many of those the running probe has been given

        def many(certificates):
            said = oracle.assemble_many(certificates)
            for certificate, verdict in zip(certificates, said):
                if oracle_module.answered(verdict):
                    key = oracle_module.genome_key(certificate.genome)
                    ahead.setdefault(key, []).append(verdict)
            return said

        def assembles(certificate):
            """An assembly point of the probe's loops."""
            key = oracle_module.genome_key(certificate.genome)
            given = gave.setdefault(key, [])
            turn[key] = turn.get(key, 0) + 1
            if turn[key] > len(given):
                if ahead.get(key):
                    given.append((ahead[key].pop(0), None))
                else:
                    try:
                        given.append((self._attempt(certificate), None))
                    except (Exception, SystemExit) as error:
                        given.append((None, error))
            verdict, error = given[turn[key] - 1]
            if error is not None:
                raise error
            return verdict

        def settle(genomes):
            """What the batches derived, in the order a probe that asks one request at a
            time caches it."""
            oracle.in_order(start, self.params(genomes, instruction, search=True))

        try:
            space.probe(references, self._derive, assembles, wider=wider, settle=settle, many=many)
        except (helpers_module.HelperError, Cancelled):
            raise
        except (Exception, SystemExit):  # an exit of the generator fails like an error
            oracle.rewind(start, counters)
            space.census, space.companions = census, companions
            turn.clear()
            space.probe(references, self._derive, assembles, wider=wider)
            raise

    def audit_pins(self, references=2, sizes=32, names=None, isolate=False):
        """``genes.audit_pins`` on this target, which tries every other value of each pinned
        parameter on legal seed kernels, scored at a spread of the training sizes."""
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
        """The rows of each model class in derivation order, and each row's class, as
        ``(classes, class_of)``. Rebuilt when kernels or training sizes were added, because
        kernels equal on the earlier sizes may differ on the added ones."""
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
        """The kernel the search uses for ``row``'s model class, its first-derived member, so
        the search does not depend on which variants of a kernel exist."""
        classes, class_of = self._model_classes()
        return classes[class_of[row]][0]

    def preferred(self, row):
        """The member of ``row``'s model class a library should hold (``genes.BLIND_RULE``).
        That is the one with the fewest feature genes away from their preferred value, or
        ``row`` itself if none has fewer. The class is of the training sizes alone, so no other
        sample has a say."""
        departures = lambda k: self.space.departures(self.kernels[k].genome_compact)  # noqa: E731
        genome = self.kernels[row].genome_compact
        wanted = self.space.preferring(genome)
        if wanted != genome:  # the search may never have derived the preferred variant
            self.add([wanted])
        classes, class_of = self._model_classes()
        best = min(classes[class_of[row]], key=lambda k: (departures(k), k))
        return best if departures(best) < departures(row) else row

    def settle(self, rows, shortlist):
        """``(rows, shortlist)`` with each selected kernel replaced, in place, by the member of
        its model class a library should hold. Positions do not move, so the selection's
        matrices still describe them; the AI bands follow their kernels."""
        if self.space is None:
            return rows, shortlist
        swap = {row: self.preferred(row) for row in rows}
        self.bands = {swap.get(row, row): band for row, band in self.bands.items()}
        return [swap[row] for row in rows], [swap.get(row, row) for row in shortlist]

    def feature_seeds(self):
        """Each feature value the target takes, on legal kernels found so far."""
        if self.space is None:
            return []
        return self.space.feature_seeds([c.genome_compact for c in self.kernels])

    def _assembles(self, certificate, oracle=None):
        """``oracle.assembles`` of a certificate (of this search's oracle without one). One
        a helper derived carries no Solution, so it is derived again here, without counting the
        derivation twice."""
        oracle = oracle or self.oracle
        if certificate.solution is None:
            counts = oracle.derived, oracle.codegens
            with oracle._generator():
                certificate = oracle._derive(certificate.genome)
            oracle.derived, oracle.codegens = counts
        return oracle.assembles(certificate)

    def blind(self):
        """Where the cost model could not tell kernels apart. It gives the classes with more
        than one member and, per gene, the classes whose members differ in it."""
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
        """The kernel families the floor asks about, the search's own first. Each has its
        ``instruction`` shape (none for vector kernels), the ``kernels`` to try in order (the
        mode probe's own, then those the coverage probe tries, ``alternatives``), why the
        search has no kernel of it (``unsearched``, in the words of the verdict the search
        has of the shape, the open space's or else the mode probe's; ``unsearched_probe`` where
        the verdict is one of the probe kernel), and ``foreign`` for a matrix-instruction
        shape of a vector library. Nothing is derived here, and which of the families
        TensileLite derives is not decided here. The floor asks that, of the problem type the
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
        """The oracle of the problem type the library is to be published with, which is the
        search's own, or its type with the required epilogue features shipped logic carries
        (``always_on.plan``). Which of them TensileLite takes is known only once the kernels
        are chosen, and ``floor_published`` compares the type that was published with it."""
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
        library without a legal reference kernel, where nothing is known or claimed. Asked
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
        (``derived_kernels``), as ``floor.Known``, each with the assembler of the oracle it
        came from, and whether that is the floor's. A kernel of the search's type is not one
        of the published type; it counts all the same, which can only bring the floor down.
        Assembling one whose oracle kept no solution derives it again there to assemble it,
        which asks the generator nothing new and is no request of the floor."""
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
        search's own without one, whoever asked for it and whether or not it was scored,
        a vector kernel with no shape. An oracle keeps each answer it gave (its cache), so
        no place that derives can be left out."""
        return [
            (list(certificate.genome.get("MatrixInstruction") or ())[:4], certificate)
            for certificate in (oracle or self.oracle).cache.values()
            if certificate.legal
        ]

    def derives_without(self, name):
        """Whether TensileLite derives a kernel of this library that carries ``name``
        (``BufferLoad`` or ``BufferStore``) false, for the problem type it is published with.
        That is whether the oracle of that type derived one, in the requests the floor of the
        size domain rests on or before them. It speaks only where a floor is claimed. Without
        one (before the mode is chosen, no kernel of the search's own family, a vector library
        whose type has a matrix-instruction kernel) nothing is known here, and it says
        False. The floor's own flag is also off for such a kernel of the search's type,
        where that is another one, which is the cautious side for a size and no answer to this."""
        floor = self.kernel_floor()
        return floor is not None and bool(floor["evidence"][name].get("without"))

    def floor_least(self):
        """The least each field takes over the floor kernels (``floor.least``), or None. It is
        what every kernel of this library asserts at least. A size gate built from it is a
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
        (``oracle``), of which nothing was asked. What the floor leaves out is then not
        established, and ``drift`` says so. No part of the floor is asked again. The two
        types are compared by their resolved fields; their names are for the reader."""
        floor = self._floor or None
        if floor is None:
            return None
        asked, published = floor["evidence"].get("asked_type") or {}, self.resolved_type(oracle)
        canonical = lambda fields: json.dumps(fields, sort_keys=True, default=str)  # noqa: E731
        # A field only one of the two carries differs, whatever its value, as none is no value.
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
        (``floor.breaches``). The kernels are every kernel its search's oracle and the floor's
        own derived, scored or not (``known_kernels``), and the certificates ``written`` in
        place of the selected ones, which an attachment derives again. As when the floor was
        built, a kernel is judged by itself. One below the floor that the assembler refuses is
        none, scored or not, and a note keeps every such refusal; only where the assembler does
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
        splits = split_sizes(self.seed, self.domain, self.excluded_strata)
        self.train = self._annotate(splits["train"])
        self.unseen = self._annotate(splits["unseen"])
        self.routing = self._annotate(splits["routing"])
        self.final_test = self._annotate(splits["final_test"])

    # --- scoring ---------------------------------------------------------------------------

    def _stored(self, certificate):
        return {**certificate.state, "CUCount": None, "SolutionIndex": 0}

    @_phased("prediction")
    def _utility(self, certificates, shapes):
        """``(latency, admitted, utility)``, where utility is ideal/latency (0 where not usable).

        ``admitted`` says the runtime may select the kernel there. The pairs the host can also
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
        kernels at sizes. They are the arrays, and the pairs counted by Origami's reason for
        giving no score, by launch outcome (``launch.OUTCOMES``) and by the selection clause the
        scorer could not decide.

        A helper process scores a block of a request with this method (``score_helpers``). It
        therefore reads only ``score_helpers.VIEW`` of this synthesis and changes nothing but
        the scorer's call count. What it counts, it returns.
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
        """The fraction of the vector FMA peak a MAC kernel can issue, bound by its LDS operands."""
        tile = solution.get("ThreadTile") or [1, 1]
        t0, t1 = max(1, int(tile[0])), max(1, int(tile[1]))
        element = models.TYPE_BYTES.get(self.types.a, 4)
        peak = self.device.peak(self.types.a, self.types.b, self.types.compute) * 1e12
        fma_per_clock = peak / (2 * self.device.compute_units * self.device.clock_ghz * 1e9)
        lds_fma_per_clock = LDS_BYTES_PER_CLOCK * t0 * t1 / ((t0 + t1) * element)
        return min(1.0, lds_fma_per_clock / fma_per_clock)

    def narrow_limits(self):
        """Where a narrow-read WMMA kernel may serve, a leading free size below a full vector.

        Origami's latency does not see the global read width, so a narrow copy of a tile ties
        with the wide one and the runtime's tie-break cannot tell them apart. Narrow kernels
        exist to serve M or N of 1 (LeadingFree0/1SizesGreaterOrEqual), so they carry
        AssertAnySizeLessThan on the leading free sizes at the 16-byte vector width.
        """
        # A whole number of elements, because a 4- or 6-bit type takes a fraction of a byte.
        element = max(
            models.TYPE_BYTES.get(self.types.a, 2), models.TYPE_BYTES.get(self.types.b, 2)
        )
        width = max(1, int(16 // element))
        trans_a = bool(self.logic_type.get("TransposeA"))
        trans_b = bool(self.logic_type.get("TransposeB"))
        leading = [index for index, lead in ((0, not trans_a), (1, trans_b)) if lead] or [0, 1]
        return {index: width for index in leading}

    def narrow_reads(self, width):
        """The global read widths of a narrow-read genome, ``width`` elements of each operand,
        raised to a whole number of bytes (a read of one 4-bit element is half a byte, which
        TensileLite refuses)."""
        out = {}
        for name, char in zip(READ_WIDTHS, (self.types.a, self.types.b)):
            # The fewest elements that fill whole bytes, 1 of 8 bits or more, 2 of 4, 4 of 6.
            group = 8 // math.gcd(8, int(8 * models.TYPE_BYTES.get(char, 1)))
            out[name] = -(-width // group) * group
        return out

    def placed(self, seeds):
        """``seeds`` with the narrow-read ones at depths the matrix instruction takes.

        The seed grid puts them at its smallest depths. An instruction that sums more K per
        call than such a depth derives no kernel there (TensileLite reports no loop iteration), and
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
        """The genomes a search starts from, which are the seed grid of its mode with the
        preferred feature values the open space found, the narrow-read ones placed."""
        seeds = seed_genomes(self.mode)
        if self.space is not None:
            seeds = self.space.seeded(seeds)
        return self.placed(seeds)

    def narrow_forms(self):
        """Every Stream-K mode the target takes on a spread of at most ``NARROW_FORMS`` of
        the narrowest-read kernels derived so far. The mode is set on the kernel as it is, and
        beside whatever the gene space's probe only took the mode beside (``Space.beside``,
        as for the feature seeds). The probe ran on wide kernels, and what it needed beside a
        mode there, a narrow kernel may not need, or may not take.

        A narrow read serves a leading free size below the wide read, and a persistent
        kernel is what the host launches on a grid above its work-item limit, so a size that
        is both needs a kernel that is both. The feature seeds put each mode on a spread of
        all the legal kernels, which may hold no narrow one.
        """
        if self.mode != "mi" or self.space is None or "sk" in self.space.inactive:
            return []
        narrow = [c.genome_compact for c in self.kernels if c.genome_compact.get("grvw")]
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
        """The pins the derived ``state`` of ``genome`` does not carry. Two do not count as
        dropped, a pinned read width by a narrow-read genome, which asks for a narrower one,
        and a pinned split by a persistent kernel, which has none (the generator derives 0)."""
        seen = runtime_fields(state)
        free = READ_WIDTHS if self.mode == "mi" and genome.get("grvw") else ()
        if not launch_module.carries(state):  # a persistent kernel does not split
            free += ("GlobalSplitU",)
        return [
            name
            for name, pinned in self.pins.items()
            if name not in free and seen.get(name) != pinned
        ]

    def unfit(self, genome):
        """Why ``genome`` is no searched parameter set of this search's kernel family and
        space, or None.

        It names the genes of the family and no other key, with those ``mi_params`` or
        ``mac_params`` cannot do without. Each value has the type of its gene (a truth value is
        no number, and a number no truth value). A gene with a domain holds a value the opened
        space takes (``Space.admits``): an instruction shape the search does not use, a feature
        value the target did not take and a value outside a gene's registry are unfit. A gene
        the space reaches only by moves (a wave tile, a wave or thread group) holds a size, 1
        or more, which the generator bounds kernel by kernel. Before the space is opened only
        the names, the types and the sizes are held to it."""
        if type(genome) is not dict:
            return "not a mapping of searched parameters"
        genes = gene_module.genes_of(self.mode)
        names = {key for name in genes for key in (("wg0", "wg1") if name == "wg" else (name,))}
        unknown = sorted(str(key) for key in genome if key not in names)
        if unknown:
            return f"names {unknown[0][:40]!r}, which no kernel of this family searches"
        missing = [key for key in REQUIRED_GENES[self.mode] if key not in genome]
        if missing:
            return f"leaves out {missing[0]}"
        for name, item in genes.items():
            if name == "wg":
                value = (genome["wg0"], genome["wg1"])
                typed = all(type(side) is int for side in value)
            elif name not in genome:
                continue
            elif name == "mi":
                value = genome[name]
                typed = (
                    type(value) in (list, tuple)
                    and len(value) == 4
                    and all(type(side) is int for side in value)
                )
            else:
                value = genome[name]
                typed = type(value) is type(item.default)
            if not typed:
                return f"{name} has not the type of the searched parameter"
            if item.select in ("positive", "waves", "threads"):  # no domain: reached by moves
                if min(value if name == "wg" else (value,)) < 1:
                    return f"{name} is no size"
            elif self.space is not None and not self.space.admits(item, value):
                return f"{name} has a value this search does not take"
        return None

    def carried(self, genomes):
        """``(taken, unfit)`` of the searched parameter sets earlier searches of this library
        recorded (``synthesize``'s ``carry``). ``taken`` are those that are parameter sets of
        this search's space (``unfit``), in their order and each once, with the pins that
        shape the search set as ``requests`` sets them, so none is held to a value a pin
        replaces. ``unfit`` counts the others by why. Those are never derived, so one that is
        malformed, of another family or outside the space cannot fail the library."""
        shaping = {k: v for k, v in self.pins.items() if k not in gene_module.shadow(self.pins)}
        taken, left_out, seen = [], {}, set()
        for genome in genomes:
            if type(genome) is dict:
                genome = gene_module.pinned_genome(dict(genome), shaping)
            why = self.unfit(genome)
            if why is None and oracle_module.genome_key(genome) in seen:
                why = "given more than once"
            if why is not None:
                left_out[why] = left_out.get(why, 0) + 1
                continue
            seen.add(oracle_module.genome_key(genome))
            taken.append(genome)
        return taken, left_out

    def requests(self, genomes):
        """``(genomes, parameters)`` as ``add`` asks the generator for them, with the shaping
        pins on the genomes and the size gate on a narrow-read kernel. The floor asks the seeds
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
        with self.phase("legality"):
            new, rows = self._derive_new(genomes)
        if new:
            latency, admitted, utility = self._utility(new, self.train)
            launchable = self._launchable(admitted)
            self.kernels += new
            self.lat = np.vstack([self.lat, latency]) if self.lat.size else latency
            self.adm = np.vstack([self.adm, admitted]) if self.adm.size else admitted
            self.can = np.vstack([self.can, launchable]) if self.can.size else launchable
            self.util = np.vstack([self.util, utility]) if self.util.size else utility
        return sorted(set(rows))

    def _derive_new(self, genomes):
        """``(new, rows)`` of ``add``: the certificates of the legal kernels not held yet, and
        the rows of every legal one."""
        genomes, params = self.requests(genomes)
        certificates = self.oracle.derive_many(params)
        assembles = self._assembles
        if self.helpers is not None and self.space is not None and self.space.fragile:
            # Ahead of the loop below, the helpers are asked for the kernels it has assembled
            # (``wanted`` collects them). The loop is the same (the rule above ``_attempt``).
            # At a kernel it takes a verdict a helper gave, one for each time the kernel is
            # listed, and where there is none it assembles the kernel itself, there.
            wanted = []
            try:
                for certificate in certificates:
                    if certificate.legal:
                        self.space.unassembled(certificate, wanted.append)
            except (Exception, SystemExit):  # ahead of the loop nothing is raised, and the
                wanted = []  # loop meets this at its own point, with no helper asked
            ahead = {}
            for certificate, verdict in zip(wanted, self.oracle.assemble_many(wanted)):
                if oracle_module.answered(verdict):
                    ahead.setdefault(id(certificate), []).append(verdict)

            def taken(certificate):
                given = ahead.get(id(certificate))
                return given.pop(0) if given else self._attempt(certificate)

            assembles = taken
        new, rows = [], []
        for genome, certificate in zip(genomes, certificates):
            reasons = certificate.reasons
            unassembled = None
            if certificate.legal and self.space is not None and self.space.fragile:
                unassembled = self.space.unassembled(certificate, assembles)
            if unassembled:
                self.refused += 1
                self.refusals[unassembled[:90]] = self.refusals.get(unassembled[:90], 0) + 1
                continue
            if certificate.legal and self.pins:
                # A pin is never dropped. A kernel the generator derives without it is no candidate.
                lost = self.dropped_pins(genome, certificate.state)
                reasons = [f"the generator dropped the pinned {name}" for name in lost]
            if not certificate.legal or (self.pins and reasons):
                self.refused += 1
                reason = (reasons or ["refused"])[0][:90]
                self.refusals[reason] = self.refusals.get(reason, 0) + 1
                continue
            defect = known_defect(self.arch, self.label, self.layout, certificate.state)
            if defect:
                self.refused += 1
                self.known_defects += 1
                self.refusals[defect[:90]] = self.refusals.get(defect[:90], 0) + 1
                continue
            if certificate.digest in self.index:
                rows.append(self.index[certificate.digest])
                continue
            certificate.genome_compact = genome
            self.index[certificate.digest] = len(self.kernels) + len(new)
            rows.append(self.index[certificate.digest])
            new.append(certificate)
        return new, rows

    def add_sizes(self, shapes):
        """Append training sizes (a round's failing sizes) and score every kernel on them."""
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
                    "family": "mi",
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
        return {"family": "mac", "matrix_instruction": None, "refused": tried}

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
                # Ties go to the earlier kernel, so the elites are the best of every kernel
                # seen, whatever else happens to be in the pool.
                archive[name] = [int(rows[i]) for i in np.lexsort((rows, -fit))[:elites]]
        history = []
        for generation in range(generations):
            parents = [k for members in archive.values() for k in members] or list(
                range(len(self.kernels))
            )
            if not parents:
                break
            if self.asked():
                break  # an open-ended search was asked to stop: the archive is what it holds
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

    def shortlist(self, archive):
        """The kernels kept of all legal ones, the archive's elites and each size's champion."""
        rows = {k for members in archive.values() for k in members}
        champions = np.argmax(self.util, axis=0)
        rows |= {int(k) for k, best in zip(champions, self.util.max(axis=0)) if best > 0}
        return sorted({self.representative(k) for k in rows})

    # --- selection ---------------------------------------------------------------------------

    def efficiency(self, shortlist, util=None):
        util = self.util if util is None else util
        sub = util[shortlist]
        best = sub.max(axis=0)
        servable = best > 0
        E = np.where(servable[None, :], sub / np.where(servable, best, 1.0)[None, :], 0.0)
        return E, servable

    def choose(self, shortlist):
        E, servable = self.efficiency(shortlist)
        regimes = [shape["regime"] for shape in self.train]
        weights = np.where(servable, 1.0, 0.0)
        weights = weights / max(weights.sum(), 1)
        floor = 1.0 - self.limits["worst_loss"]
        if self.mode == "mi":
            seed_set, sat_trace = selection.saturate(E, weights, floor)
            chosen, fl_trace = selection.refine(
                E[:, servable],
                weights[servable],
                [r for r, ok in zip(regimes, servable) if ok],
                seed_set,
                worst_loss_limit=self.limits["worst_loss"],
                p95_loss_limit=self.limits["p95_loss"],
                min_gain=self.limits["min_gain"],
            )
            f = selection.coverage(E, chosen)
        else:
            chosen, sat_trace, fl_trace, f = self.choose_fallback(shortlist, E)
            self._fallback_local = list(chosen)
            self.bands = {}
            banded = self.choose_bands(shortlist, E, servable)
            entry = {"routing": "arithmetic-intensity bands"}
            if banded is not None:
                entry.update(
                    fallback_at_routing_sizes=banded["fallback_at_routing_sizes"],
                    chosen=banded["chosen"],
                    per_band_count=banded["trace"],
                )
            if banded is not None and banded["chosen"] is not None:
                chosen, f = banded["local"], banded["f"]
                self.bands = {shortlist[i]: band for i, band in zip(chosen, banded["bands"])}
                entry["used"] = True
            else:
                entry["used"] = False
                entry["why_not"] = (
                    "no band count beat the runtime's fallback order on the routing sizes"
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
        # Unservable sizes are told apart. Either a shortlist kernel could launch there but has
        # no model score, or none could.
        launchable = self.adm if self.can is None else self.can
        unscored = launchable[shortlist].any(axis=0) & ~servable
        summary["missing_scores"] = int(unscored.sum())
        summary["unadmitted_sizes"] = int((~servable & ~unscored).sum())
        return {
            "rows": [shortlist[i] for i in chosen],
            "local": chosen,
            "E": E,
            "weights": weights,
            "servable": servable,
            "saturate": sat_trace,
            "refine": fl_trace,
            "train_loss": summary,
            "floor": floor,
        }

    def choose_fallback(self, shortlist, E):
        """Greedy selection of MAC kernels, which the runtime launches by its rejected-kernel
        order (tile intensity)."""
        solutions = self.stored(shortlist)
        adm = self.adm[shortlist]
        problems = shape_module.to_problems(self.train)
        trials = score_helpers.Trials(self.helpers, self.scorer, (solutions, problems, adm), E)
        chosen, trace = [], []
        current = np.zeros(E.shape[1])
        while True:
            best, best_value, best_f = None, float(np.mean(current)), None
            # Trials may be computed side by side; they are compared in the kernels' order.
            candidates = [k for k in range(len(shortlist)) if k not in chosen]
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

    def choose_bands(self, shortlist, E, servable, max_bands=24, cut_points=160):
        """Route sizes to MAC kernels by problem arithmetic intensity.

        Origami rejects every MAC kernel, so the runtime launches the first kernel of its
        tile-intensity order whose predicates admit the size. The AI predicates
        (``AssertAIGreaterThanEqual`` and ``AssertAILessThanEqual``) partition the AI axis into
        bands with one kernel each. Every size is admitted by exactly one kernel's band, so the
        runtime's pick is that kernel. An exact dynamic program finds, for each band count, the
        partition (over ``cut_points`` quantile cut candidates) and kernels that maximize the
        summed efficiency; the band count is the smallest whose mean is within ``min_gain`` of the
        best over all counts. Kernels are distinct across bands (one solution each).
        """
        columns = np.where(servable)[0]
        if len(columns) == 0 or len(shortlist) == 0:
            return None
        ai = self.intensity([self.train[x] for x in columns])
        order = np.argsort(ai, kind="stable")
        values, Es = ai[order], E[:, columns[order]]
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
            while True:  # make kernels distinct, one solution per kernel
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
                    if not np.isfinite(block[alternative]):  # none is free, so join a neighbour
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
            return [kernel for _, _, kernel in merged], bands

        def routed(local, bands, ai, E_any):
            f = np.zeros(E_any.shape[1])
            for (low, high), kernel in zip(bands, local):
                inside = (ai >= low if low > 0 else True) & (ai <= high if high > 0 else True)
                f = np.where(inside, E_any[kernel], f)
            return f

        # The band count is chosen on a sample of its own, the routing sizes (never the unseen
        # sizes). It is the smallest count whose mean there is within ``min_gain`` of the best
        # count's, among counts whose worst there is no worse than the fallback order's.
        E_val, ok_val = self.routing_efficiency(shortlist)
        ai_val = self.intensity(self.routing)
        fallback_val = self.fallback_at_routing_sizes(shortlist, E_val)
        candidates = []
        for count in range(1, bands_max + 1):
            if not np.isfinite(totals[count - 1]):
                continue
            local, bands = partition(count)
            f_val = routed(local, bands, ai_val, E_val)[ok_val]
            candidates.append(
                {
                    "bands": len(local),
                    "train_mean": float(totals[count - 1] / n),
                    "routing_mean": float(f_val.mean()) if f_val.size else 0.0,
                    "routing_worst_loss": float(1 - f_val.min()) if f_val.size else 1.0,
                    "partition": (local, bands),
                }
            )
        trace = [{key: c[key] for key in c if key != "partition"} for c in candidates]
        fit = [
            c for c in candidates if c["routing_worst_loss"] <= fallback_val["worst_loss"] + 1e-9
        ]
        if not fit:
            return {"trace": trace, "fallback_at_routing_sizes": fallback_val, "chosen": None}
        best = max(c["routing_mean"] for c in fit)
        chosen = min(
            (c for c in fit if c["routing_mean"] >= best - self.limits["min_gain"]),
            key=lambda c: c["bands"],
        )
        if chosen["routing_mean"] <= fallback_val["mean"] + self.limits["min_gain"]:
            return {"trace": trace, "fallback_at_routing_sizes": fallback_val, "chosen": None}
        local, bands = chosen["partition"]
        f = routed(local, bands, self.intensity(self.train), E) * servable
        return {
            "local": local,
            "bands": bands,
            "f": f,
            "mean": float(np.mean(f[servable])),
            "chosen": {key: chosen[key] for key in chosen if key != "partition"},
            "fallback_at_routing_sizes": fallback_val,
            "trace": trace,
        }

    def routing_efficiency(self, shortlist):
        """Efficiency of the shortlist's kernels at the routing sizes (vs its best there)."""
        key = tuple(shortlist)
        if self._routing_cache[0] != key:
            certificates = [self.kernels[k] for k in shortlist]
            latency, admitted, utility = self._utility(certificates, self.routing)
            best = utility.max(axis=0)
            ok = best > 0
            E = np.where(ok[None, :], utility / np.where(ok, best, 1.0)[None, :], 0.0)
            self._routing_cache = (key, (E, ok, latency, admitted))
        E, ok, _, _ = self._routing_cache[1]
        return E, ok

    def fallback_at_routing_sizes(self, shortlist, E_val):
        """The fallback order's mean efficiency and worst throughput loss at the routing
        sizes."""
        _, ok, latency, admitted = self._routing_cache[1]
        local = self._fallback_local
        picks = self.scorer.picks(
            self.stored(shortlist), shape_module.to_problems(self.routing), admitted, local
        )
        f = np.array([E_val[p, x] if p >= 0 else 0.0 for x, p in enumerate(picks)])[ok]
        return {
            "mean": float(f.mean()) if f.size else 0.0,
            "worst_loss": float(1 - f.min()) if f.size else 1.0,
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

    # --- verification and the worst-case search ------------------------------------------------

    def stored(self, rows):
        """The kernels ``rows`` as a library stores them, for the scorer's ``picks``."""
        return [self._stored(self.kernels[k]) for k in rows]

    def dispatched_train(self, chosen_rows, shortlist):
        """Efficiency at the training sizes of the kernel the runtime dispatches from the set."""
        position = {k: i for i, k in enumerate(shortlist)}
        rows = list(chosen_rows)
        local = [position[k] for k in rows]
        adm, util = self.adm[shortlist], self.util[shortlist]
        if self.bands:
            adm[local] &= self.band_mask(rows, self.train)
        picks = self.scorer.picks(
            self.stored(shortlist), shape_module.to_problems(self.train), adm, local
        )
        best = util.max(axis=0)
        servable = best > 0
        got = np.array([util[p, x] if p >= 0 else 0.0 for x, p in enumerate(picks)])
        f = np.where(servable, got / np.where(servable, best, 1.0), 0.0)
        return f, servable, picks

    @_phased("prediction")
    def loss_on(self, shapes, chosen_rows, shortlist):
        """Throughput loss of the chosen set at ``shapes`` against the shortlist's best there."""
        certificates = [self.kernels[k] for k in shortlist]
        latency, admitted, utility = self._utility(certificates, shapes)
        launchable = self._launchable(admitted)
        best = utility.max(axis=0)
        shortlist_admits = launchable.any(axis=0)
        position = {k: i for i, k in enumerate(shortlist)}
        local = [position[k] for k in chosen_rows]
        # The kernel the runtime dispatches from the set (its order and the size predicates),
        # for MI and MAC libraries alike; the best member's efficiency is kept for comparison.
        if self.bands:
            admitted = admitted.copy()
            admitted[local] &= self.band_mask(list(chosen_rows), shapes)
        picks = self.scorer.picks(
            self.stored(shortlist), shape_module.to_problems(shapes), admitted, local
        )
        # A selected kernel whose launch the host refuses serves nothing.
        refused = ~launchable[np.maximum(picks, 0), np.arange(len(shapes))]
        picks = np.where(refused, -1, picks)
        got = np.array([utility[p, x] if p >= 0 else 0.0 for x, p in enumerate(picks)])
        servable = best > 0
        self.last_member_best = utility[local].max(axis=0) if local else np.zeros(len(shapes))
        # A size the shortlist serves but the chosen set does not has throughput loss 1 (served
        # by nothing at run time), counted separately as ``unserved``.
        self.last_unserved = int((servable & (picks < 0)).sum())
        # Unscored means a shortlist kernel admits the size but no admitted kernel has a finite
        # model score. Such a size is not servable, and not uncovered either (the runtime would
        # launch a kernel).
        self.last_unscored = shortlist_admits & ~servable
        self.last_missing_scores = int(self.last_unscored.sum())
        loss = np.where(servable, 1.0 - got / np.where(servable, best, 1.0), np.nan)
        return loss, servable, got, best

    @_phased("prediction")
    def worst_case_search(self, chosen_rows, shortlist, count=4096, refine_top=24):
        """Search for the largest throughput loss with a dense Sobol sample, then local refinement.

        ``above_limit`` lists the sizes above the ``worst_loss`` limit, worst first, and
        ``above_limit_by_sample`` counts them by sample (``dense``, ``local``); ``unserved``
        and ``missing_scores`` (``loss_on``) are summed over both samples. A size that is not
        servable is ``uncovered`` (no shortlist kernel admits it) or unscored (one admits it
        without a model score); ``unservable_sizes`` lists both in sample order.
        """
        reserved = self.unseen + self.routing + self.final_test
        # A round that adds training sizes moves the sample on. ``redraws`` does where an
        # open-ended round added none; it stays 0 in a search with a round limit.
        sample = shape_module.sobol(
            count,
            self.seed + 104729 + len(self.train) + self.redraws,
            self.domain,
            stratum="worst_case",
        )
        dense = self._annotate(shape_module.exclude(sample, reserved))
        loss, servable, _, _ = self.loss_on(dense, chosen_rows, shortlist)
        unserved, unscored = self.last_unserved, self.last_unscored
        order = [i for i in np.argsort(-np.nan_to_num(loss, nan=-1)) if servable[i]][:refine_top]
        local = [s for i in order for s in shape_module.refinements(dense[i], self.domain)]
        # One sample, so refinements that repeat a dense size or a reserved size are dropped.
        local = self._annotate(shape_module.exclude(shape_module.dedupe(local), dense + reserved))
        loss2, servable2, _, _ = (
            self.loss_on(local, chosen_rows, shortlist)
            if local
            else (np.array([]), np.array([], bool), None, None)
        )
        if local:
            unserved += self.last_unserved
            unscored = np.concatenate([unscored, self.last_unscored])
        self.last_unserved, self.last_unscored = unserved, unscored
        self.last_missing_scores = int(unscored.sum())
        shapes = dense + local
        losses = np.concatenate([loss, loss2])
        valid = np.concatenate([servable, servable2])
        # Sizes of throughput loss 1, both fed to the next round and counted apart. At an
        # uncovered size no shortlist kernel admits the size, so the runtime finds no solution.
        # At an unscored one a kernel admits it, but the model has no score to rank the launch by.
        unservable = [
            dict(shapes[i], loss=1.0, **{"unscored" if unscored[i] else "uncovered": True})
            for i in np.where(~valid)[0]
        ]
        uncovered = [size for size in unservable if size.get("uncovered")]
        above_limit = [
            dict(shapes[i], loss=float(losses[i]))
            for i in np.argsort(-np.nan_to_num(losses, nan=-1))
            if valid[i] and losses[i] > self.limits["worst_loss"]
        ]
        worst = float(np.nanmax(np.where(valid, losses, np.nan))) if valid.any() else 0.0
        if unservable:
            worst = 1.0
        above = valid & (np.nan_to_num(losses, nan=-1) > self.limits["worst_loss"])
        return {
            "distinct_above_limit": len({shape_module.key(size) for size in above_limit}),
            "above_limit_by_sample": {
                "dense": int(above[: len(dense)].sum()),
                "local": int(above[len(dense) :].sum()),
            },
            "unserved": unserved,
            "missing_scores": self.last_missing_scores,
            "searched": len(shapes),
            "sizes": [shape_module.key(s) for s in shapes],
            "worst": worst,
            "above_limit": above_limit,
            "uncovered": len(uncovered),
            "uncovered_sizes": uncovered,
            "unscored_sizes": [size for size in unservable if size.get("unscored")],
            "unservable_sizes": unservable,
        }

    @_phased("prediction")
    def evaluate_final_test(self, chosen_rows, shortlist):
        """Throughput loss of the final set on the untouched test sample. Call it once, after the
        rounds."""
        loss, servable, _, _ = self.loss_on(self.final_test, chosen_rows, shortlist)
        regimes = [s["regime"] for s, ok in zip(self.final_test, servable) if ok]
        summary = selection.stats(1 - loss[servable], regimes)
        return selection.final_verdict(
            summary,
            self.limits,
            sizes=len(self.final_test),
            unserved=self.last_unserved,
            uncovered=int((~servable & ~self.last_unscored).sum()),
            missing_scores=self.last_missing_scores,
        )

    # --- writing -----------------------------------------------------------------------------

    def write(self, rows, out_dir, taken_uids=(), oracle=None, certificates=None):
        """The logic of ``rows``; ``oracle`` and ``certificates`` replace the synthesized ones
        (attaching a required epilogue feature re-derives the same kernels under another
        problem type)."""
        oracle = oracle or self.oracle
        certificates = certificates or [self.kernels[k] for k in rows]
        if self.bands:
            certificates = [
                dataclasses.replace(
                    certificate,
                    state={
                        **certificate.state,
                        "AssertAIGreaterThanEqual": self.bands[k][0],
                        "AssertAILessThanEqual": self.bands[k][1],
                    },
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
        "searched_parameters": certificate.genome_compact,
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
    limits=None,
    seed=20261225,
    generations=40,
    offspring=48,
    open_ended=0,
    attach_in_search=0,
    taken_uids=(),
    always_on=None,
    profile=None,
    mx=None,
    stages=None,
    carry=None,
):
    """Synthesize, verify and write one library. Returns the result record (JSON-ready).

    ``open_ended``, ``attach_in_search`` (each 0 or 1) and ``carry`` are extensions. A search
    that sets none of them is the search it was without them, and so is its record, which
    names an extension only where it is set.

    ``open_ended`` lifts the round limit. With 1 the rounds have no limit and do not stop when
    the worst-case loss stops falling or a targeted search finds nothing new. They end when
    the round check passes or when the caller asks (``stop.requested``, a stop file or a stop
    time; the first reason seen is kept), and the library is written from what the search
    holds then. The stop is asked between generations and after each round's check, so a
    search that is asked still finishes the generation it is in, selects once more and checks
    that selection, which is what its record states. Such a search needs ``offspring`` of 1
    or more. Its record also holds ``shortlist_parameters``, the searched parameters of its
    shortlist, and ``phase_seconds``.

    An open-ended search keeps everything it has seen until it ends. Each round adds its
    worst-case sample (about 4,100 sizes) to the record, its failing sizes to the training
    sizes and its new kernels to the pool, and a round costs more than the one before it. The
    caller bounds that with the stop time. Nothing here does.

    ``carry`` is a list of searched parameter sets (the ``shortlist_parameters`` of earlier
    records of this library) that join the starting kernels, so a search goes on where an
    earlier one stopped. Each set is first held to this search's kernel family and space
    (``Synthesis.carried``): one that is no parameter set of it is counted and left out, never
    derived, and cannot fail the library. The others are derived and certified again here,
    under this search's pins and refusals, before the sizes are made, so the floor of the
    size domain counts them and no carried kernel lies below it. Nothing else of an earlier
    search is taken, and its sizes are not known here. The carried kernels were shortlisted
    on the training sizes of those searches, which may be among the unseen and the final
    test sizes of this one, so the statistics of a search with carried kernels are of its
    own selection steps only. The record says so (``carried_starting_kernels``) and holds
    the count and the sha256 of what was carried in.

    ``attach_in_search``, with required epilogue features, makes the search itself run under
    the problem type the library is published with (``Synthesis._search_attached``), so that
    no selected kernel refuses a feature at the attachment.

    ``helpers`` (``helpers.HelperPool``) are processes that derive and assemble candidates and
    score large requests (``score_helpers``) beside this one once the library's oracle is
    settled. The record is the same with or without them; the caller closes the pool.

    ``always_on`` (``always_on.parse``) holds the required settings. Its ``kernel_parameters``
    are set on every candidate; with ``epilogue`` the type is synthesized without it and the
    features are attached to the selected kernels before the library is written. ``profile``
    is the job's device and launch policy (``scoring.Profile.snapshot``), so every library of
    a job ranks on the same one. ``mx`` (``mx.plan``) makes this the library of an MX case or
    of a type with a 4- or 6-bit input. ``stages`` is a ``stages.Stages`` to record into (a
    new one if omitted); the record's ``timing`` holds it.

    An error leaves ``error.partial_record``, the sizes the scorer had seen, for the challenge,
    and the stages reached. An exit of the generator (``SystemExit``) is such an error, a
    RuntimeError that names it. It fails this library, not the process or the job around it.
    """
    observed = {}
    stages = stages or stages_module.Stages()
    # An extension is given on only where it is set, so a search without one is called, and
    # runs, as it was before there were any.
    extensions = {
        name: value
        for name, value in (
            ("open_ended", switch("open_ended", open_ended)),
            ("carry", carry),
            ("attach_in_search", switch("attach_in_search", attach_in_search)),
        )
        if value
    }
    try:
        return _synthesize(
            arch,
            label,
            layout,
            out_dir,
            observed,
            progress,
            limits,
            seed,
            generations,
            offspring,
            taken_uids,
            always_on,
            profile,
            mx,
            helpers,
            stages,
            **extensions,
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
        listed.update(map(tuple, step["worst_case_sizes"]))
        listed.update(shape_module.key(size) for size in step["feedback_sizes"])
    return [list(size) for size in observed if size not in listed]


def _synthesize(
    arch,
    label,
    layout,
    out_dir,
    observed,
    progress,
    limits,
    seed,
    generations,
    offspring,
    taken_uids,
    always_on,
    profile,
    mx,
    helpers,
    stages,
    open_ended=0,
    carry=None,
    attach_in_search=0,
):
    switch("open_ended", open_ended)
    switch("attach_in_search", attach_in_search)
    if open_ended and offspring < 1:
        # Its rounds could derive no kernel, and would check one selection again and again.
        raise ValueError("an open-ended search needs offspring of 1 or more")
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
        limits=limits,
        pins=settings.in_process,
        epilogue=not settings.post_selection,
        mx=mx,
        observed=observed,
        profile=profile,
        post_selection=settings.post_selection,
        **({"attach_in_search": attach_in_search} if attach_in_search else {}),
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
        "limits": synth.limits,
        "search": {"seed": seed, "generations": generations, "offspring": offspring},
        "notes": synth.notes,
        "required_settings": settings.as_dict(),
    }
    # An extension is recorded where it is set, as a job records it (``driver``).
    for name, value in (("open_ended", open_ended), ("attach_in_search", attach_in_search)):
        if value:
            record["search"][name] = value
    if synth.searched_with:
        record["searched_with_epilogue"] = list(synth.searched_with)
    if mx:
        record["mx"] = {key: mx.get(key) for key in ("case", "problem", "pins", "lattice")}
    # Every selected kernel must carry the required kernel parameters and the form's own.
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
    record["kernel_family"] = synth.choose_mode()
    stages.lap("sizes")
    # The search space and the starting kernels come before the sizes, because the floor of
    # the size domain asks the starting kernels themselves, so none is below it. The helpers
    # come before the space, because its probe asks them in batches, and they assemble the
    # kernels it has assembled.
    if helpers is not None:
        synth.oracle.use_helpers(helpers)
        synth.helpers = helpers
    genes = synth.open_space()
    synth.seeds = seeds = synth.starting_seeds()
    # Searched parameters earlier searches of this library recorded, those that are parameter
    # sets of this search's space. They are derived here, before the sizes are made: the floor
    # of the size domain counts every kernel the search's generator has derived
    # (``known_kernels``), so it lies at or below each of them, as below each seed it asks
    # itself. ``add`` takes the same answers again, in their place after the starting kernels.
    carried, unfit = synth.carried(carry) if carry else ([], {})
    if carried:
        with synth.phase("legality"):
            synth.oracle.derive_many(synth.requests(carried)[1])
    synth.make_sizes()
    record["sizes"] = {
        **synth.domain,
        "axes": list(shape_module.AXES),
        "splits": {
            name: [shape_module.key(s) for s in getattr(synth, name)]
            for name in ("train", "unseen", "routing", "final_test")
        },
        "train": len(synth.train),
        "unseen": len(synth.unseen),
        "routing": len(synth.routing),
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
        record["not_ranked_by_origami"] = {
            "reason": "the target has no matrix instruction for this type; Origami has no "
            "validated vector-FMA cost: its runtime model rejects a kernel without one except "
            "at M < 3 (dot2 lanes), where it returns a latency the runtime ranks by; elsewhere "
            "the runtime launches by its fallback order (tile arithmetic intensity). The "
            "dispatch replay models both; the utility is the advisor roofline",
            "selection_model": "advisor roofline (explicit, not Origami), chosen under the "
            "runtime's fallback order",
        }
    record["search_space"] = genes
    say(f"deriving {len(seeds)} starting kernels ({synth.mode})")
    stages.lap("seeds")
    synth.add(seeds)
    record["starting_kernels_legal"] = len(synth.kernels)
    record["starting_kernels_refused"] = synth.refused
    # Each feature value the target takes, on legal starting kernels, because mutation alone
    # would reach it late.
    featured = synth.feature_seeds()
    synth.add(featured)
    record["feature_starting_kernels"] = {
        "tried": len(featured),
        "legal": len(synth.kernels) - record["starting_kernels_legal"],
    }
    # A size below the wide read on a launch grid above the host's limit needs a kernel that
    # is both narrow and persistent.
    narrow, held = synth.narrow_forms(), len(synth.kernels)
    synth.add(narrow)
    record["narrow_read_starting_kernels"] = {
        "tried": len(narrow),
        "legal": len(synth.kernels) - held,
    }
    if carry:
        # Each joins the search here, like any starting kernel and after them, certified by
        # this search's generator. Nothing else of the earlier searches is read.
        held = len(synth.kernels)
        synth.add(carried)
        record["carried_starting_kernels"] = {
            "tried": len(carry),
            # of the sets as they were given, in their order
            "sha256": carried_digest(carry),
            # no parameter sets of this search's space, or given twice: never derived
            "unfit": len(carry) - len(carried),
            "unfit_reasons": dict(sorted(unfit.items(), key=lambda why: (-why[1], why[0]))[:8]),
            "legal": len(synth.kernels) - held,
            "selection": CARRIED_NOTE,
        }

    def diagnostics():
        """What the search refused as known defects, and where an open-ended one spent its
        time, for the record of a library that was written and of one that was not."""
        if synth.known_defects:
            record["known_defects_refused"] = synth.known_defects
        if open_ended and synth.phase_seconds:
            seconds = sorted(synth.phase_seconds.items())
            record["phase_seconds"] = {name: round(value, 2) for name, value in seconds}

    if not synth.kernels:
        pinned = ", ".join(f"{k}={v}" for k, v in settings.in_process.items())
        reason = "TensileLite refused every starting kernel"
        if synth.known_defects:
            # Not the generator's refusal alone: it derived these, and they are left out here.
            reason = (
                f"no starting kernel is left: TensileLite refused "
                f"{synth.refused - synth.known_defects} and {synth.known_defects} are known "
                "defects of the target"
            )
        record.update(
            outcome="failed",
            reason=reason + (f" with the required kernel parameters {pinned}" if pinned else ""),
            refusals=synth.refusals,
        )
        diagnostics()
        record["sizes"]["probes"] = _probes(observed, record)
        record["host_launch"] = synth.launch
        stages.close()
        record["timing"] = stages.record()
        return record
    say(
        f"{len(synth.kernels)} legal starting kernels; MAP-Elites search: {generations} "
        f"generations of {offspring} kernels"
    )
    stages.lap("search")
    if open_ended:
        synth.stop = stop_requested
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
    if open_ended:
        record["map_elites"]["generations_run"] = len(history)
    rounds = []
    shortlist = synth.shortlist(archive)
    choice = synth.choose(shortlist)
    # An open-ended search has no round limit: it ends on its round check or when it is asked.
    numbers = itertools.count() if open_ended else range(synth.limits["extra_rounds"] + 1)
    for round_ in numbers:
        stages.lap("round", round=round_)
        rows = choice["rows"]
        unseen_loss, servable, _, unseen_best = synth.loss_on(synth.unseen, rows, shortlist)
        unseen_unserved = synth.last_unserved
        unseen_unscored = synth.last_unscored
        member = np.where(
            servable, 1.0 - synth.last_member_best / np.where(servable, unseen_best, 1.0), np.nan
        )
        unseen_regimes = [s["regime"] for s, ok in zip(synth.unseen, servable) if ok]
        unseen = selection.stats(1 - unseen_loss[servable], unseen_regimes)
        unseen_member = selection.stats(1 - member[servable], unseen_regimes)
        train_f, train_servable, _ = synth.dispatched_train(rows, shortlist)
        train = selection.stats(
            train_f[train_servable],
            [s["regime"] for s, ok in zip(synth.train, train_servable) if ok],
        )
        worst_case = synth.worst_case_search(rows, shortlist)
        worst_case_unserved = worst_case["unserved"]
        train_split = choice["train_loss"]
        # Sizes a shortlist kernel admits without a model score, per split; they tighten the
        # certificate and are never counted as uncovered.
        missing_by_split = {
            "train": train_split["missing_scores"],
            "unseen": int(unseen_unscored.sum()),
            "worst_case": worst_case["missing_scores"],
        }
        missing_scores = sum(missing_by_split.values())
        uncovered = [
            s
            for s, ok, unscored in zip(synth.unseen, servable, unseen_unscored)
            if not ok and not unscored
        ]
        rounds.append(
            {
                "round": round_,
                "kernels": len(rows),
                "shortlist": len(shortlist),
                "train_loss": train["all"],
                "train_regimes_failing": selection.meets(
                    train, synth.limits["worst_loss"], synth.limits["p95_loss"]
                ),
                "unseen_loss": unseen["all"],
                "unseen_regimes": unseen["regimes"],
                # throughput loss if the runtime always launched the set's best member (no
                # dispatch error)
                "unseen_loss_best_member": unseen_member["all"],
                "unseen_unserved_by_set": unseen_unserved,
                "worst_case_unserved_by_set": worst_case_unserved,
                "worst_case_distinct_sizes_above_limit": worst_case["distinct_above_limit"],
                "unseen_regimes_failing": selection.meets(
                    unseen, synth.limits["worst_loss"], synth.limits["p95_loss"]
                ),
                # sizes no kernel of the shortlist admits, which are outside the statistics
                # above and fail the certificate while any remain
                "unseen_uncovered": len(uncovered),
                "unseen_uncovered_examples": [
                    {k: s[k] for k in (*shape_module.AXES, "regime")} for s in uncovered[:8]
                ],
                "train_uncovered": train_split["unadmitted_sizes"],
                "worst_case_uncovered": worst_case["uncovered"],
                "worst_case_searched": worst_case["searched"],
                "worst_case_sizes": worst_case["sizes"],
                "feedback_sizes": [],
                "worst_case_loss": worst_case["worst"],
                "sizes_above_limit": len(worst_case["above_limit"]),
                "sizes_above_limit_by_sample": dict(worst_case["above_limit_by_sample"]),
                # train, unseen and worst-case sizes admitted but without a model score
                "missing_scores": missing_scores,
                "missing_scores_by_split": missing_by_split,
                "worst_sizes": [
                    {k: h[k] for k in (*shape_module.AXES, "loss", "regime", "stratum")}
                    for h in worst_case["above_limit"][:8]
                ],
                "uncovered_sizes": [
                    {k: h[k] for k in (*shape_module.AXES, "regime", "stratum")}
                    for h in worst_case["uncovered_sizes"][:8]
                ],
                "unscored_sizes": [
                    {k: h[k] for k in (*shape_module.AXES, "regime", "stratum")}
                    for h in worst_case["unscored_sizes"][:8]
                ],
            }
        )
        unseen_worst = (unseen["all"] or {}).get("worst", float("nan"))
        say(
            f"round {round_}: {len(rows)} kernels; worst throughput loss {unseen_worst:.3f} at "
            f"unseen sizes, {worst_case['worst']:.3f} in the worst-case search; "
            f"{len(worst_case['above_limit'])} sizes above the limit; sizes without a kernel: "
            f"{train_split['unadmitted_sizes']} train / {len(uncovered)} unseen / "
            f"{worst_case['uncovered']} worst-case; {missing_scores} without a model score"
        )
        verdict_ = selection.certificate_verdict(
            train=train,
            unseen=unseen,
            limits=synth.limits,
            uncovered={
                "train sizes (shortlist)": train_split["unadmitted_sizes"],
                "unseen sizes (shortlist)": len(uncovered),
                "worst-case search (shortlist)": worst_case["uncovered"],
                "unseen sizes (selected kernels)": unseen_unserved,
                "worst-case search (selected kernels)": worst_case_unserved,
            },
            sizes_above_limit=worst_case["distinct_above_limit"],
            missing_scores=missing_scores,
        )
        rounds[-1]["selection_check_reasons"] = verdict_["reasons"]
        passed = verdict_["passes"]
        if passed:
            # The round's own check; the selection check of the library also needs the
            # final test sample, the loader and the floor (below).
            rounds[-1]["stop"] = "round check passed"
            break
        if open_ended:
            asked = synth.asked()
            if asked:
                rounds[-1]["stop"] = asked
                break
        else:
            if round_ == synth.limits["extra_rounds"]:
                rounds[-1]["stop"] = "round limit reached: failing sizes remain"
                break
            if round_ >= 2 and len(rounds) >= 3:
                recent = [r["worst_case_loss"] for r in rounds[-3:]]
                if min(recent[1:]) > recent[0] - 1e-3:
                    rounds[-1]["stop"] = (
                        "no progress: the worst-case loss did not fall in 2 rounds"
                    )
                    break
        # Unservable sizes first (at most 32), then those of largest throughput loss.
        covered_slots = 64 - min(32, len(worst_case["unservable_sizes"]))
        # Unique sizes not already trained on (a repeated size would only re-weight it).
        failing = shape_module.exclude(
            shape_module.dedupe(worst_case["unservable_sizes"][:32] + worst_case["above_limit"]),
            synth.train,
        )
        failing = failing[: 32 + covered_slots]
        rounds[-1]["feedback_sizes"] = [
            {k: h[k] for k in (*shape_module.AXES, "regime", "stratum", "loss")} for h in failing
        ]
        before = len(synth.kernels)
        synth.add_sizes(failing)
        if open_ended and not failing:
            # No training size was added, and the worst-case sample follows their count: the
            # next round would check the sample of this one again. It takes the next one.
            synth.redraws += 1
            rounds[-1]["worst_case_sample_moved_on"] = True
        focus = {}
        for failing_regime in sorted({size["regime"] for size in failing}):
            mask = np.zeros(len(synth.train), dtype=bool)
            for offset, size in enumerate(failing):
                if size["regime"] == failing_regime:
                    mask[len(synth.train) - len(failing) + offset] = True
            focus["failing:" + failing_regime] = mask
        focused, _ = synth.map_elites(max(8, generations // 4), offspring, focus=focus)
        rounds[-1]["new_kernels_from_targeted_search"] = len(synth.kernels) - before
        # The focused elites join the shortlist (and so the reference of the throughput loss).
        new_shortlist = synth.shortlist({"all": shortlist, **focused})
        rounds[-1]["focused_elites"] = len(
            {k for members in focused.values() for k in members} - set(shortlist)
        )
        if len(synth.kernels) == before and set(new_shortlist) == set(shortlist):
            if not open_ended:
                rounds[-1]["stop"] = (
                    "stalled: the search found no new kernel for the failing sizes"
                )
                break
            # An open-ended search goes on: the next round searches other worst sizes.
            rounds[-1]["found_nothing_new"] = True
        shortlist = sorted({synth.representative(k) for k in set(new_shortlist) | set(shortlist)})
        choice = synth.choose(shortlist)
    record["rounds"] = rounds
    record["sizes"]["feedback"] = len(synth.train) - record["sizes"]["train"]
    # Of kernels the model cannot tell apart, the library holds the preferred one. The rows are
    # fixed here, on the training sizes, so the test sample below cannot change the library.
    rows, shortlist = synth.settle(choice["rows"], shortlist)
    if open_ended:
        # What a later search of this library starts from (``carry``): the searched parameters
        # of the shortlist, the selected kernels among them.
        record["shortlist_parameters"] = [
            gene_module.pinned_genome(synth.kernels[k].genome_compact, settings.in_process)
            for k in sorted(set(shortlist) | set(rows))
        ]
    # The one evaluation of the untouched test sample, after selection has stopped.
    stages.lap("final_test")
    final_test = synth.evaluate_final_test(rows, shortlist)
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
    record["train_loss"] = choice["train_loss"]
    record["saturate_trace"] = choice["saturate"][-3:]
    record["refine_trace"] = choice["refine"][-3:]
    record["refine_stop"] = selection_stop(choice["refine"])
    record["refusals_top"] = dict(sorted(synth.refusals.items(), key=lambda item: -item[1])[:8])
    diagnostics()
    selected = [synth.kernels[k] for k in rows]
    always_on_module.check_pins([c.state for c in selected], pins)
    oracle = certificates = None
    if settings.post_selection:
        say(f"attaching {', '.join(settings.post_selection)}")
        stages.lap("attach")
        oracle, certificates, attached = always_on_module.attach(
            arch, synth.oracle, selected, settings.post_selection
        )
        record["required_settings"]["attachment"] = attached
        # The trials derive with oracles of their own, outside the search's counter.
        stages.note(trials=attached["trials"], trial_derivations=attached["derivations"])
        if certificates is not None:
            always_on_module.check_pins([c.state for c in certificates], pins)
            record["problem_type"] = oracle.problem_name
            record["epilogue"] = bool(attached["attached"])
    if settings.in_process:
        record["required_settings"]["kernel_parameters_verified"] = len(rows)
    # Check that the floor was asked of the type the library is written with, and that no kernel
    # undercut it, neither one the search derived nor one the attachment derived again.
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
        # Validate a staged copy in a directory of its own, because libraries of other layouts
        # may be written to the same directory at the same time.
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
        # them, which is a disagreement inside TensileLite. The library is written without them
        # instead of being lost; the certificate below fails and names them.
        withdrawn += [kernel_record(c) for slot, c in enumerate(written) if slot in bad]
        keep = [slot for slot in range(len(rows)) if slot not in bad]
        rows, selected = [rows[i] for i in keep], [selected[i] for i in keep]
        written = [written[i] for i in keep]
    if withdrawn:
        record["withdrawn_by_loader"] = withdrawn
    if record["build_check"]["status"] != "accepted":
        verdict = dict(verdict, status="rejected", reason="build_check")
    record["loader_check"] = verdict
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
            searched_parameters=gene_module.pinned_genome(held.genome_compact, settings.in_process),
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
        record["search_space"]["usage"] = {
            "legal": synth.space.usage(synth.kernels),
            "selected": synth.space.usage(written),
        }
        record["search_space"]["blind"] = synth.blind()
    record["origami_calls"] = synth.scorer.calls
    record["selection_undecided"] = dict(synth.scorer.undecided)
    record["generator_derivations"] = synth.oracle.derived
    final = rounds[-1]
    reasons = list(final.get("selection_check_reasons", []))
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
    record["selection_check"] = {
        "domain": synth.domain,
        "passes": final.get("stop") == "round check passed"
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
        "throughput_loss": "at one size, 1 - (predicted throughput of the kernel the runtime "
        "dispatches) / (predicted throughput of the shortlist's best kernel); 0: the best kernel "
        "is dispatched; a model forecast, not a measurement",
        "loss_of": "the kernel the runtime dispatches, as predicted by origami-score's ranking "
        "module",
        "unseen_worst_loss_best_member": (final.get("unseen_loss_best_member") or {}).get("worst"),
        "train_worst_loss": (final.get("train_loss") or {}).get("worst"),
        "train_p95_loss": (final.get("train_loss") or {}).get("p95"),
        "worst_loss_limit": synth.limits["worst_loss"],
        "p95_loss_limit": synth.limits["p95_loss"],
        "unseen_worst_loss": (final["unseen_loss"] or {}).get("worst"),
        "unseen_p95_loss": (final["unseen_loss"] or {}).get("p95"),
        "worst_case_loss": final["worst_case_loss"],
        "sizes_above_limit": final["sizes_above_limit"],
        "sizes_above_limit_by_sample": final["sizes_above_limit_by_sample"],
        "missing_scores": final["missing_scores"],
        "missing_scores_by_split": {
            **final["missing_scores_by_split"],
            "meaning": "sizes a shortlist kernel admits without a finite model score (the "
            "runtime would launch a kernel the model cannot rank); any one fails the "
            "certificate; never inside the throughput-loss statistics and never counted as "
            "uncovered",
        },
        "final_test": final_test,
        "uncovered": {
            "train": final["train_uncovered"],
            "unseen": final["unseen_uncovered"],
            "worst_case": final["worst_case_uncovered"],
            "meaning": "sizes no kernel of the shortlist admits (the runtime would find no "
            "solution); counted as failing sizes of throughput loss 1, never inside the "
            "throughput-loss statistics; a size admitted without a model score is in "
            "missing_scores instead",
        },
        "loss_reference": (
            "the shortlist's best kernel at each size (Origami runtime latency)"
            if synth.mode == "mi"
            else "the shortlist's best kernel at each size (roofline; Origami cannot rank these)"
        ),
    }
    # ``built`` means written and accepted by TensileLite's loader; ``written_not_loaded`` means
    # no loader is available here.
    record["outcome"] = (
        "built"
        if record["logic_file"] and verdict["status"] == "accepted"
        else ("written_not_loaded" if record["logic_file"] else "failed")
    )
    record["elapsed_s"] = round(time.monotonic() - started, 2)
    stages.close()
    record["timing"] = stages.record()
    return record
