# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot search over a made-up generator and a scripted model, for the tests of open-ended
rounds, the stop request, carried kernels, known defects and the phase times.

``search`` runs ``synth.synthesize`` over ``Search``. Its kernels come from ``Rules``, an oracle
whose generator is a rule on the tuning parameters of a matrix-instruction kernel, through the
real ``Synthesis.add`` and ``Synthesis.map_elites``. What a round finds follows a ``Script``.
No TensileLite, no scorer and no GPU.
"""

import contextlib
import hashlib
import json
import random
import types
from pathlib import Path

import numpy as np
from kintsugi.advisor import models
from kintsugi.advisor.zeroshot import genes, launch, select, shapes, synth
from kintsugi.advisor.zeroshot import oracle as oracle_module

ARCH, LABEL, LAYOUT = "gfxX", "f16->f16/f32", "NN"
INSTRUCTION = [16, 16, 4, 1]
# What the catalog lists for the parameters a required setting may pin (``genes.PINNABLE``).
REGISTRY = {"StreamK": [0, 3, 4, 5], "UseDualFMAC": [False, True]}
ASSIGNMENT = {3: "StaticGrid", 4: "DynamicWorkQueue", 5: "Hybrid"}
# The kernels a search starts from. The last one is refused (its depth is no power of two).
SEEDS = (
    dict(wt0=1, wt1=1, wg0=1, wg1=1, du=16, pgr=2, lds1=0, sk=0),
    dict(wt0=1, wt1=2, wg0=1, wg1=1, du=16, pgr=2, lds1=0, sk=0),
    dict(wt0=2, wt1=1, wg0=1, wg1=1, du=32, pgr=2, lds1=0, sk=0),
    dict(wt0=1, wt1=1, wg0=1, wg1=1, du=24, pgr=2, lds1=0, sk=0),
)
# The kernel ``synth.KNOWN_DEFECTS`` names for gfx950 fp32 TN, as a search asks for it.
DEFECT = dict(wt0=1, wt1=1, wg0=1, wg1=1, du=16, pgr=2, lds1=0, sk=0, mi=[4, 4, 1, 16])
DEFECT_OF = ("gfx950", "f32->f32/f32", "TN")


class Rules(oracle_module.Oracle):
    """An oracle whose generator is a rule on the tuning parameters of a matrix-instruction
    kernel (``synth.mi_params``), with no TensileLite.

    A depth that is no power of two is refused. The macro tile is the instruction's block times
    the wave tile and the wave group, as TensileLite derives it. A kernel of one LDS buffer is
    derived without Stream-K, whatever was asked. ``asked`` lists every request, in order.
    """

    def _generator(self):
        return contextlib.nullcontext()

    def _setup(self):
        self.problem = types.SimpleNamespace(state=dict(self.requested_type))
        self.problem_name = "Rules"
        self.facts = {"rules": True}
        self.asked = []

    def _derive(self, params):
        self.derived += 1
        self.asked.append(params)
        m, n, k, blocks, block_m, wt0, wt1, wg0, wg1 = params["MatrixInstruction"]
        depth = params["DepthU"]
        if depth & (depth - 1):
            why = f"rules: DepthU {depth} is no power of two"
            return oracle_module.Certificate(params, False, [why])
        self.codegens += 1
        stream = 0 if params["1LDSBuffer"] else params.get("StreamK", 0)
        state = {
            "MatrixInstruction": [m, n, k, blocks],
            "MIWaveTile": [wt0, wt1],
            "MIWaveGroup": [wg0, wg1],
            "MacroTile0": m * block_m * wt0 * wg0,
            "MacroTile1": n * (blocks // block_m) * wt1 * wg1,
            "DepthU": depth,
            "PrefetchGlobalRead": params["PrefetchGlobalRead"],
            "1LDSBuffer": params["1LDSBuffer"],
            "TileProcessingStrategy": "StreamK" if stream else "None",
            "WorkAssignment": ASSIGNMENT.get(stream, "StaticGrid"),
        }
        digest = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
        state["SolutionNameMin"] = f"rules_{digest[:12]}"
        return oracle_module.Certificate(params, True, [], state, object(), digest)


class Script:
    """What the made-up model answers in the rounds of a search. A sequence is read by round,
    and its last entry repeats.

    ``above`` is how many sizes the worst-case search of a round finds above the limit (0
    passes the round) and ``losses`` its worst-case loss then. ``fresh`` says whether those
    sizes are new ones, or the ones of round 0 again, which a later round has trained on
    already. ``explore`` says whether the MAP-Elites search before the rounds derives new
    kernels, and ``finds`` whether the search a round aims at its failing sizes does.
    ``final_loss`` is the loss at every size of the final test sample. ``events`` maps a round
    to a callable run with the search when the worst-case search of that round starts.
    ``in_search`` maps ``(search, generations)`` to one run when MAP-Elites search number
    ``search`` of the library (0 is the one before the rounds) has made the children of that
    many generations.
    """

    def __init__(
        self,
        above=(0,),
        losses=(0.5,),
        fresh=(True,),
        explore=True,
        finds=(True,),
        final_loss=0.0,
        events=None,
        in_search=None,
    ):
        self.above, self.losses, self.finds = tuple(above), tuple(losses), tuple(finds)
        self.fresh, self.explore, self.final_loss = tuple(fresh), explore, final_loss
        self.events, self.in_search = dict(events or {}), dict(in_search or {})

    @staticmethod
    def at(values, round_):
        return values[min(round_, len(values) - 1)]


def size(index, stratum):
    return {"m": index + 1, "n": 1, "k": 1, "batch": 1, "stratum": stratum, "regime": "r"}


def domain():
    """A size domain as ``shapes.domain`` gives one, without a scorer."""
    device = {"N_CU": 80, "totalGlobalMem": 16 << 30}
    return shapes.domain("test", models.Types("H", "H", "H", "S"), profile=device)


def worth(state):
    """The made-up utility of a kernel at every size, which grows with its macro tile's
    second side and stays below 1."""
    return 1.0 - 1.0 / (2.0 + state["MacroTile1"] / 16.0)


class Search(synth.Synthesis):
    """A ``Synthesis`` over ``Rules`` whose rounds follow a ``Script``.

    ``add``, ``add_sizes``, ``map_elites``, ``shortlist``, ``_utility`` and the final test are
    the real ones, over the utility ``worth``. The selection takes the best kernel of the
    shortlist, and the losses and the worst-case search of a round are the script's.
    ``searches`` lists what each MAP-Elites search was asked for and ran, and ``given`` holds
    what the search was made with beside its seed, limits and pins. ``floor_seeds`` and
    ``floor_known`` are what the floor of a real search is given when the sizes are made: the
    seeds it asks itself, and the kernels the generator had derived by then (their states).
    """

    script = Script()
    made = None  # the searches ``search`` has made, in order

    def __init__(self, arch, label, layout, *, seed, limits=None, pins=None, **given):
        self.arch, self.label, self.layout, self.seed = arch, label, layout, seed
        self.given = given
        if given.get("attach_in_search"):
            # As a real search that runs under the published type says which features it
            # derives every candidate with.
            self.searched_with = tuple(given.get("post_selection") or ())
        self.pins = dict(pins or {})
        self.rng = random.Random(seed)
        self.limits = dict(synth.DEFAULT_LIMITS, **(limits or {}))
        self.oracle = Rules(arch, {"label": label, "layout": layout})
        self.scorer = types.SimpleNamespace(
            module_path="fake",
            calls=0,
            compute_units=304,
            profile=types.SimpleNamespace(digest=lambda: "0" * 64),
            undecided={},
        )
        self.epilogue, self.notes, self.bands = True, [], {}
        self.mode, self.instruction = "mi", list(INSTRUCTION)
        self.kernels, self.index, self.refused, self.refusals = [], {}, 0, {}
        self.last_unserved = self.last_missing_scores = 0
        self.last_unscored = np.zeros(0, dtype=bool)
        self.domain, self.excluded_strata, self.observed = domain(), {}, {}
        order_on = types.SimpleNamespace(policy={"uniform_summation_order": True})
        self.launch = launch.record(arch, order_on)
        self.train, self.unseen, self.routing, self.final_test = [], [], [], []
        self.lat = np.zeros((0, 0))
        self.adm = np.zeros((0, 0), dtype=bool)
        self.can = np.zeros((0, 0), dtype=bool)
        self.util = np.zeros((0, 0))
        self.round = -1  # the round whose worst-case search ran last
        self.fresh = 0  # the kernels mutation has made up
        self.children = self.offspring = 0  # of the MAP-Elites search that is running
        self.searches, self.calls = [], []
        if self.made is not None:
            self.made.append(self)

    def choose_mode(self):
        return {"family": "mi", "matrix_instruction": list(INSTRUCTION), "refused": []}

    def open_space(self):  # no generator, so no gene space, no feature seeds and no swap
        return {}

    def starting_seeds(self):
        return [dict(genome) for genome in SEEDS]

    def make_sizes(self):
        self.floor_seeds = list(self.seeds)
        self.floor_known = [known.certificate.state for known in self.known_kernels()]
        self.train = [size(i, "sobol") for i in range(8)]
        self.unseen = [size(100 + i, "unseen") for i in range(40)]
        self.routing = []
        self.final_test = [size(1000 + i, "final_test") for i in range(40)]

    def ridge(self):
        return 1.0

    def _annotate(self, found):
        for shape in found:
            shape.setdefault("regime", "r")
        return found

    def _score(self, certificates, found):
        count = (len(certificates), len(found))
        self.scorer.calls += count[0] * count[1]
        each = np.array([worth(c.state) for c in certificates], dtype=float).reshape(-1, 1)
        utility = each * np.ones(count)
        admitted = np.ones(count, dtype=bool)
        return (1.0 / utility, admitted, utility, admitted.copy()), ({}, {}, {})

    def map_elites(self, generations, offspring, **options):
        self.children, self.offspring = 0, offspring
        archive, history = super().map_elites(generations, offspring, **options)
        self.searches.append(
            {
                "asked": generations,
                "ran": len(history),
                "focus": sorted(options.get("focus") or ()),
                "round": self.round,
            }
        )
        return archive, history

    def choose(self, shortlist):
        count = len(self.train)
        summary = select.stats(np.ones(count), [s["regime"] for s in self.train])
        summary.update(
            unservable_sizes=0, unservable_examples=[], missing_scores=0, unadmitted_sizes=0
        )
        # The kernel of the largest utility, the earlier one of two that tie.
        best = max(range(len(shortlist)), key=lambda i: (self.util[shortlist[i], 0], -i))
        return {
            "rows": [shortlist[best]],
            "local": [best],
            "E": np.ones((len(shortlist), count)),
            "weights": np.full(count, 1 / count),
            "servable": np.ones(count, bool),
            "saturate": [],
            "refine": [],
            "train_loss": summary,
            "floor": 1 - self.limits["worst_loss"],
        }

    def loss_on(self, found, chosen_rows, shortlist):
        stratum = found[0]["stratum"]
        self.calls.append(stratum)
        self.last_unserved = self.last_missing_scores = 0
        self.last_unscored = np.zeros(len(found), bool)
        self.last_member_best = np.ones(len(found))
        loss = np.full(len(found), self.script.final_loss if stratum == "final_test" else 0.0)
        return loss, np.ones(len(found), bool), 1 - loss, np.ones(len(found))

    def dispatched_train(self, rows, shortlist):
        return np.ones(len(self.train)), np.ones(len(self.train), bool), None

    def worst_case_search(self, rows, shortlist):
        self.round += 1
        self.calls.append("worst_case")
        event = self.script.events.get(self.round)
        if event is not None:
            event(self)
        count = self.script.at(self.script.above, self.round)
        loss = self.script.at(self.script.losses, self.round)
        first = 5000 + (100 * self.round if self.script.at(self.script.fresh, self.round) else 0)
        above = [dict(size(first + i, "worst_case"), loss=loss) for i in range(count)]
        searched = [size(2000 + 100 * self.round + i, "worst_case") for i in range(4)] + above
        return {
            "distinct_above_limit": len(above),
            "above_limit_by_sample": {"dense": len(above), "local": 0},
            "unserved": 0,
            "missing_scores": 0,
            "searched": len(searched),
            "sizes": [shapes.key(found) for found in searched],
            "worst": loss if above else 0.0,
            "above_limit": above,
            "uncovered": 0,
            "uncovered_sizes": [],
            "unscored_sizes": [],
            "unservable_sizes": [],
        }

    def write(self, rows, out_dir, **_):
        return Path(out_dir) / "library.yaml", b"x: 1\n", {}, [f"uid {row}" for row in rows]


def moved(genome, mode, rng, frozen=(), space=None):
    """In place of ``synth.mutate``. Where the script says a search derives new kernels, a
    kernel no search has derived yet (a wave tile wider than any before), else the parent
    again."""
    search = Search.made[-1]
    script = search.script
    finds = script.explore if search.round < 0 else script.at(script.finds, search.round)
    child = dict(genome)
    if finds:
        search.fresh += 1
        child["wt1"] = 8 + search.fresh
    search.children += 1
    if search.children % search.offspring == 0:
        done = search.children // search.offspring
        event = script.in_search.get((len(search.searches), done))
        if event is not None:
            event(search)
    return child


def catalog_free(monkeypatch):
    """Type the pins without the generator's catalog. ``genes.typed_pins`` asks its registry
    for the parameters a required setting may pin; this is what it lists for them."""
    monkeypatch.setattr(genes, "registry", lambda name, arch=None: REGISTRY[name])


def install(monkeypatch, script=None):
    """Put ``Search`` with ``script`` in place of ``synth.Synthesis`` and the made-up loader
    and build check in place of TensileLite's, for whatever calls ``synth.synthesize`` next
    (``search`` does, and a test that runs a worker or a job)."""

    def publish(path, data):
        path.write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    monkeypatch.setattr(Search, "script", script or Script())
    monkeypatch.setattr(Search, "made", [])
    monkeypatch.setattr(synth, "Synthesis", Search)
    monkeypatch.setattr(synth, "mutate", moved)
    catalog_free(monkeypatch)
    monkeypatch.setattr(synth.advisor_library, "validate", lambda *_: {"status": "accepted"})
    monkeypatch.setattr(synth.advisor_library, "publish", publish)
    monkeypatch.setattr(synth.oracle_module, "logic_check", lambda *_: {"status": "accepted"})


def search(monkeypatch, out, script=None, *, target=(ARCH, LABEL, LAYOUT), **options):
    """``synth.synthesize`` of ``target`` (architecture, type, layout) over ``Search`` with
    ``script``, into ``out``. ``options`` are ``synthesize``'s. Returns ``(record, search)``.
    A search that raises leaves its ``Search`` as ``Search.made[-1]``."""
    install(monkeypatch, script)
    Path(out).mkdir(parents=True, exist_ok=True)
    options.setdefault("progress", lambda _message: None)
    record = synth.synthesize(*target, out, **options)
    return record, Search.made[-1]


def bare(arch=ARCH, label=LABEL, layout=LAYOUT, pins=None):
    """A ``Synthesis`` over ``Rules`` with only what ``add`` reads, and no scorer. Every
    kernel scores 1 at the one training size."""
    found = object.__new__(synth.Synthesis)
    found.arch, found.label, found.layout = arch, label, layout
    found.mode, found.instruction, found.pins = "mi", list(INSTRUCTION), dict(pins or {})
    found.train = [size(0, "sobol")]
    found.kernels, found.index, found.refused, found.refusals = [], {}, 0, {}
    found.lat = found.util = np.zeros((0, 0))
    found.adm = found.can = np.zeros((0, 0), dtype=bool)
    found.oracle = Rules(arch, {"label": label, "layout": layout})
    found._utility = lambda new, sizes: (
        np.ones((len(new), len(sizes))),
        np.ones((len(new), len(sizes)), dtype=bool),
        np.ones((len(new), len(sizes))),
    )
    return found
