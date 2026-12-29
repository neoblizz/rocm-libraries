# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A type's form probes cut into pieces for one pool of probe processes: the rows are those of
one process per type for any worker count and piece size, also when a probe process dies, and
no more processes than ``workers`` run at once.

The kernel search of one form is answered from names and the probe processes run in this one,
except in the last two tests: spawned processes with stub probes, and the real generator.
CPU only."""

import concurrent.futures
import copy
import json
import multiprocessing
import os
import threading
import time
import zlib
from concurrent.futures.process import BrokenProcessPool

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import axes, coverage, discovery

from . import discovery_stubs as stubs
from .advisor_cases import needs_generator

ARCH = "gfxX"
REAL_ARCH = "gfx1201"
SCORER = {"available": True}
WORKERS = (1, 2, 3, 8, 128)
SIZES = (1, 2, 5, 16, 1000)  # values of ``coverage.PIECE_PROBES``; the module's is 16
PATIENCE = 20  # seconds a process of its own waits for the others it should run beside
EVERY = coverage.LAYOUTS + coverage.CONJUGATE_LAYOUTS
BESIDE = "the rows beside the forms"  # in ``Pool.kills``: the probe of a type's unowned MX row
EACH = discovery.each  # the fixture replaces it; one test puts it back
SERVED = 5  # types of ``ROWS`` with a served layout

FORMS = (
    axes.Form("OutputAmaxD", "amax", {"OutputAmaxD": True}),
    axes.Form("UseScaleCD", "scale", {"UseScaleCD": True}, via="a request"),
    axes.Form("GroupedGemm", "grouped", {"GroupedGemm": True}),
    axes.Form("SwizzleTensorA", "swizzle", {"SwizzleTensorA": True}),
    axes.Form("UseE", "epilogue", {"UseE": True}),
    axes.Form("Gradient", "gradient", {"Gradient": True}),
    axes.Form("DataTypeA=f16", "conversion", {"DataTypeA": "H"}, via="a compute mode"),
)
OWNED = axes.Form("MXBlockA=32", "mx", {"MXBlockA": 32})  # as an owner lists one: in TN only


def listed(label, layout):
    """``axes.forms`` of the test's types: the same forms in every layout and one more in TN;
    two forms for the type ``small``."""
    return list(FORMS[:2]) if label == "small" else list(FORMS) + [OWNED] * (layout == "TN")


def verdict(arch, row, form, layout, instruction, fixed_kernel=False):
    """``coverage._variant`` answered from the names alone, as a real probe depends on nothing
    else: every status, and kernel parameters for some layouts of a form only."""
    seed = zlib.crc32(f"{row['type']} {form.name} {layout}".encode())
    status = coverage.VARIANT_STATUSES[seed % 4]
    pins = {"DepthU": 8 << seed % 3} if seed % 5 < 2 else None
    return status, f"{arch} {row['type']} {form.name} {layout} {instruction} {fixed_kernel}", pins


def refused(mac_a, mac_b, compute, xdl=False):
    return {"a rule": 2, "another rule": 1} if mac_a in ("S", "F8") else {}


def matrix_row(name, key, layouts, served=None, instruction=(16, 16, 4, 1)):
    return {
        "type": name,
        "key": list(key),
        "origami_scoreable": instruction is not None,
        "seeding": {"matrix_instruction": list(instruction) if instruction else None},
        "layouts": {
            layout: {"status": "served" if served is None or layout in served else "gap"}
            for layout in layouts
        },
    }


ROWS = [
    matrix_row("real", "SSSS", coverage.LAYOUTS),  # 29 probes, and the storage pairs refused
    matrix_row("small", "DDDD", ("NN",)),  # 2 probes
    matrix_row("complex", "CCCC", EVERY, instruction=None),  # 64 probes, MAC kernels
    matrix_row("nowhere", "ZZZZ", coverage.LAYOUTS, served=()),
    matrix_row("partly", "HHHS", coverage.LAYOUTS, served=("NT", "TN")),  # 15 probes
    # 15 probes, the storage pairs refused and, with no owner of the MX forms, an MX row
    matrix_row("mx", ("F8", "B8", "S", "S"), coverage.LAYOUTS, served=("TN", "TT")),
]
PROBES = {"real": 29, "small": 2, "complex": 64, "partly": 15, "mx": 15}
POOLED = 6  # pieces of at most 16 probes: 2 of ``real`` and 4 of ``complex``
WHOLE = 3  # the types of at most 16 probes


class Pool:
    """``discovery.each`` with the probe processes in this one: what it was asked, how many
    processes it stood for at once, and a process that dies on a probe of ``kills``."""

    def __init__(self):
        self.asked = []  # (workers, calls) of each call
        self.kills = set()  # (type, layout, form name) or (type, BESIDE): ends its process
        self.together = 0  # a process of its own waits until this many of them run at once
        self.running = self.most = self.alone = self.most_alone = 0
        self.lock = threading.Condition()

    def deadly(self, call):
        _, row, forms, unowned_mx, _ = call
        mine = {(row["type"], layout, form.name) for layout, form in probes(forms)}
        return bool(mine & self.kills) or (unowned_mx and (row["type"], BESIDE) in self.kills)

    def each(self, workers, function, calls, setup=None, args=(), tick=None):
        assert function is coverage._variants_of and setup is discovery.adopt_preflight
        assert args == (ARCH, SCORER) and calls
        processes = min(workers, len(calls))
        alone = workers == 1 and len(calls) == 1
        self.asked.append((workers, list(calls)))
        with self.lock:
            self.running += processes
            self.alone += alone
            self.most = max(self.most, self.running)
            self.most_alone = max(self.most_alone, self.alone)
            self.lock.notify_all()
            if alone:
                self.lock.wait_for(lambda: self.most_alone >= self.together, PATIENCE)
        try:
            if tick:
                tick(0, len(calls))
            values = []
            for call in calls:
                if self.deadly(call):
                    raise coverage.ProbeDied("a discovery probe process died before answering")
                values.append(function(*call))
            if tick:
                tick(len(calls), len(calls))
            return values
        finally:
            with self.lock:
                self.running -= processes
                self.alone -= alone


@pytest.fixture(params=["unowned", "owned"])
def faked(request, monkeypatch):
    """``coverage`` with the test's forms, the kernel search answered from names and the probe
    processes in this one; returns the pool. ``unowned``: no stage report owns the MX forms,
    so a type of MX inputs gets its one MX row beside the forms."""
    owners = {} if request.param == "unowned" else {"mx": lambda label, layout: []}
    monkeypatch.setattr(axes, "OWNERS", owners)
    monkeypatch.setattr(axes, "forms", listed)
    monkeypatch.setattr(axes, "api_refused", refused)
    monkeypatch.setattr(coverage, "_variant", verdict)
    monkeypatch.setattr(coverage, "_SCORER", {ARCH: SCORER})
    pool = Pool()
    monkeypatch.setattr(discovery, "each", pool.each)
    return pool


def unowned():
    return "mx" not in axes.OWNERS


def probes(forms):
    """``[(layout, form)]`` of ``forms``, in the order one process probes them."""
    return [(layout, form) for layout, found in forms.items() for form in found]


def typed(rows=ROWS):
    """``(row, forms)`` of the types with a served layout."""
    return [(row, forms) for row in rows for forms in [coverage._forms_of(row)] if forms]


def one_process_per_type(rows=ROWS):
    """The rows of the enumeration before the forms were cut, when no process dies: each type
    whole, in one ``_variants_of`` call."""
    return [
        entry
        for row, forms in typed(rows)
        for entry in coverage._variants_of(ARCH, row, forms, unowned(), True)
    ]


def one_isolated_process_per_type(rows=ROWS):
    """The rows of the enumeration before the forms were cut, whatever dies: each type whole,
    in a probe process of its own, which is probed in halves if it dies."""
    return [
        entry
        for row, forms in typed(rows)
        for entry in coverage._isolated(ARCH, row, forms, unowned(), True)
    ]


def same(found, expected):
    """Whether two lists of form rows are equal as the cache and the job's records see them:
    the entries, their order, the order of the keys inside every dict, and the digest."""

    def digest(rows):
        return coverage._payload_digest(coverage._encode(rows))

    return (
        found == expected
        and json.dumps(found) == json.dumps(expected)
        and digest(found) == digest(expected)
    )


def test_the_test_s_forms_have_every_shape_of_a_form_row(faked):
    """What the equalities below compare: every status, kernel parameters that start after a
    form's first layout, a form of one layout, and the rows beside the forms."""
    rows = one_process_per_type()
    statuses = set(coverage.VARIANT_STATUSES)
    assert {status for row in rows for status in row["layouts"].values()} == statuses
    assert {row["status"] for row in rows} == statuses
    assert any(row.get("via") for row in rows) and any("via" not in row for row in rows)
    pinned = [row for row in rows if "pins" in row]
    assert any(next(iter(row["pins"])) != next(iter(row["layouts"])) for row in pinned)
    assert any(set(row["pins"]) == set(row["layouts"]) for row in pinned)
    assert 0 < len(pinned) < len(rows)
    assert any(list(row["layouts"]) == ["TN"] and row["class"] == "mx" for row in rows)
    counted = [row for row in rows if "count" in row]
    assert [(row["type"], row["count"]) for row in counted] == [("real", 3), ("mx", 3)]
    unnamed = [row["variant"] for row in rows if "label" not in row and "count" not in row]
    assert unnamed == ["MXBlockA=32+MXBlockB=32"] * unowned()
    assert {len(row["layouts"]) for row in rows} == {1, 2, 4, 9}
    assert {row["type"]: len(probes(forms)) for row, forms in typed()} == PROBES and SERVED == 5
    # A dict with its keys in another order is equal, but not the same rows.
    moved = [dict(reversed(row.items())) for row in rows]
    assert moved == rows and not same(moved, rows) and same(copy.deepcopy(rows), rows)


@pytest.mark.parametrize("label", sorted(PROBES))
def test_pieces_are_even_runs_of_a_type_s_probes(faked, label):
    row = next(row for row in ROWS if row["type"] == label)
    forms = coverage._forms_of(row)
    listed = probes(forms)
    assert len(listed) == PROBES[label]
    for most in range(1, len(listed) + 2):
        pieces = coverage._pieces(forms, most)
        assert [probe for piece in pieces for probe in probes(piece)] == listed
        assert all(list(piece) == list(forms) for piece in pieces)  # every layout, in order
        sizes = [len(probes(piece)) for piece in pieces]
        assert len(pieces) == -(-len(listed) // most) and max(sizes) <= most
        assert max(sizes) - min(sizes) <= 1
        # A type that fits in one piece is handed over as it was listed.
        assert (pieces[0] is forms) is (len(listed) <= most)


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("workers", WORKERS)
def test_the_rows_are_those_of_one_process_per_type(faked, monkeypatch, workers, size):
    monkeypatch.setattr(coverage, "PIECE_PROBES", size)
    expected = one_process_per_type()
    given = copy.deepcopy(ROWS)
    assert same(coverage.variants(ARCH, ROWS, workers), expected)
    assert ROWS == given  # the matrix rows are only read
    # Where the pieces went: those of the types that were cut to one pool of ``workers``
    # processes, every other type whole to a process of its own, as before.
    cut = {name for name, count in PROBES.items() if count > size}
    pooled = [(asked, calls) for asked, calls in faked.asked if len(calls) > 1]
    own = [(asked, calls) for asked, calls in faked.asked if len(calls) == 1]
    assert [asked for asked, _ in pooled] == [workers] * bool(cut)
    assert faked.asked[: len(pooled)] == pooled  # the pool first
    assert all(asked == 1 for asked, _ in own)
    assert sorted(calls[0][1]["type"] for _, calls in own) == sorted(set(PROBES) - cut)
    forms = {row["type"]: forms for row, forms in typed()}
    for _, ((arch, row, piece, unowned_mx, evidence),) in own:
        assert (arch, piece, unowned_mx, evidence) == (ARCH, forms[row["type"]], unowned(), True)
        assert row is next(item for item in ROWS if item["type"] == row["type"])
    queue = pooled[0][1] if cut else []
    assert {call[1]["type"] for call in queue} == cut
    for name in cut:
        mine = [call for call in queue if call[1]["type"] == name]
        pieces = coverage._pieces(forms[name], size)
        assert [call[2] for call in mine] == pieces and len(pieces) > 1
        # Only the last piece writes the rows beside the forms.
        beside = [(False, False)] * (len(mine) - 1) + [(unowned(), True)]
        assert [call[3:] for call in mine] == beside
    # Every type's first piece, then every type's second, and so on, each in row order.
    seen, turns = {}, []
    for call in queue:
        seen[call[1]["type"]] = seen.get(call[1]["type"], 0) + 1
        turns.append(seen[call[1]["type"]])
    assert turns == sorted(turns)
    first = [call[1]["type"] for call, turn in zip(queue, turns) if turn == 1]
    assert first == [row["type"] for row in ROWS if row["type"] in cut]


DEATHS = {
    "one probe": {("complex", "TN", "GroupedGemm")},
    "a type's first probe": {("real", "NN", "OutputAmaxD")},
    "the last probe of two types": {
        ("real", "TT", "DataTypeA=f16"),
        ("mx", "TT", "DataTypeA=f16"),
    },
    "a form in every layout": {("partly", layout, "UseScaleCD") for layout in ("NT", "TN")},
    "probes of every type": {
        ("real", "NT", "UseE"),
        ("small", "NN", "UseScaleCD"),
        ("complex", "NN", "OutputAmaxD"),
        ("complex", "CC", "DataTypeA=f16"),
        ("partly", "TN", "MXBlockA=32"),
        ("mx", "TN", "Gradient"),
    },
    "the rows beside the forms": {("mx", BESIDE), ("real", "TN", "SwizzleTensorA")},
}


def check_what_died(expected, alive, kills):
    """``expected`` holds the forms of ``alive`` (the rows when nothing dies), with the probes
    ``kills`` unresolved because their process died and every other verdict, reason and
    kernel parameter as it was."""
    dead = {(kill[0], kill[2], kill[1]) for kill in kills}
    rows = {(row["type"], row["variant"]): row for row in expected}
    assert len(rows) == len(expected) and set(rows) == {(r["type"], r["variant"]) for r in alive}
    for row in alive:
        mine = rows[(row["type"], row["variant"])]
        assert list(mine["layouts"]) == list(row["layouts"]) == list(mine["reasons"])
        for layout, status in row["layouts"].items():
            died = (row["type"], row["variant"], layout) in dead
            assert mine["layouts"][layout] == ("unresolved" if died else status)
            assert mine["reasons"][layout] == (coverage._DIED if died else row["reasons"][layout])
            pins = None if died else row.get("pins", {}).get(layout)
            assert mine.get("pins", {}).get(layout) == pins
        assert mine["status"] == next(
            s for s in coverage.VARIANT_STATUSES if s in mine["layouts"].values()
        )
    reasons = [reason for row in expected for reason in row["reasons"].values()]
    assert reasons.count(coverage._DIED) == len(dead)


@pytest.mark.parametrize("deaths", sorted(DEATHS))
def test_a_probe_process_that_dies_leaves_the_rows_of_one_process_per_type(
    faked, monkeypatch, deaths
):
    """When a probe ends its process, the rows are those of one process per type, as before
    the forms were cut, whatever the piece size and the worker count: the pool is given up
    and every type is probed whole in a process of its own."""
    faked.kills = DEATHS[deaths]
    expected = one_isolated_process_per_type()
    if not any(kill[1:] == (BESIDE,) for kill in faked.kills):
        check_what_died(expected, one_process_per_type(), faked.kills)
    whole = {row["type"]: (ARCH, row, forms, unowned(), True) for row, forms in typed()}
    for size in SIZES:
        monkeypatch.setattr(coverage, "PIECE_PROBES", size)
        cut = {name for name, count in PROBES.items() if count > size}
        dies = any(faked.deadly(whole[name]) for name in cut)
        for workers in WORKERS:
            faked.asked.clear()
            assert same(coverage.variants(ARCH, ROWS, workers), expected), (size, workers)
            pooled = [(asked, calls) for asked, calls in faked.asked if len(calls) > 1]
            assert [asked for asked, _ in pooled] == [workers] * bool(cut)
            # The types probed whole, each first as one call: every type after a death in
            # the pool, else those that were not cut.
            first = {}
            for _, calls in faked.asked[len(pooled) :]:
                first.setdefault(calls[0][1]["type"], calls)
            alone = set(PROBES) if dies else set(PROBES) - cut
            assert {name: [whole[name]] for name in alone} == first


def test_after_a_death_the_rows_beside_the_forms_follow_the_first_half(faked, monkeypatch):
    """The rows of a type whose process died, written out: as before the forms were cut, the
    halves are probed apart and the first carries the rows beside the forms."""
    monkeypatch.setattr(axes, "api_refused", lambda *_: {"a rule": 2})
    row = next(row for row in ROWS if row["type"] == "small")
    amax, scale = FORMS[:2]
    status, reason, pins = verdict(ARCH, row, amax, "NN", [16, 16, 4, 1])
    expected = [
        {
            "type": "small",
            "variant": "OutputAmaxD",
            "class": "amax",
            "label": "small+OutputAmaxD",
            "layouts": {"NN": status},
            "reasons": {"NN": reason},
            **({"pins": {"NN": pins}} if pins else {}),
            "status": status,
        },
        {
            "type": "small",
            "variant": "DataTypeA=*+DataTypeB=*",
            "class": "conversion",
            "layouts": {"NN": "unreachable"},
            "reasons": {"NN": "2 storage pairs: a rule"},
            "count": 2,
            "status": "unreachable",
        },
        {
            "type": "small",
            "variant": "UseScaleCD",
            "class": "scale",
            "label": "small+UseScaleCD",
            "layouts": {"NN": "unresolved"},
            "reasons": {"NN": coverage._DIED},
            "status": "unresolved",
        },
    ]
    faked.kills = {("small", "NN", scale.name)}
    for size in (1, 16):
        monkeypatch.setattr(coverage, "PIECE_PROBES", size)
        for workers in (1, 4):
            assert same(coverage.variants(ARCH, [row], workers), expected), (size, workers)


@pytest.mark.parametrize("workers", [1, 3])
@pytest.mark.parametrize("deaths", sorted(DEATHS))
def test_a_pool_that_breaks_is_given_up_for_one_process_per_type(
    faked, monkeypatch, deaths, workers
):
    """The real ``discovery.each`` and ``discovery.Probes`` over an executor whose processes
    run here: a probe of ``DEATHS`` breaks the pool, as when TensileLite ends the process."""

    class Executor:
        def __init__(self, **_):
            pass

        def submit(self, run, function, args):
            assert run is discovery._probe and function is coverage._variants_of
            future = concurrent.futures.Future()
            if faked.deadly(args):
                future.set_exception(BrokenProcessPool("died"))
            else:
                audit = {"pid": os.getpid(), "events": 0, "paths": [], "violations": []}
                future.set_result((function(*args), None, audit))
            return future

        def shutdown(self, wait=True, cancel_futures=False):
            pass

    monkeypatch.setattr(discovery, "each", EACH)
    monkeypatch.setattr(discovery, "ProcessPoolExecutor", Executor)
    faked.kills = DEATHS[deaths]
    expected = one_isolated_process_per_type()
    assert same(coverage.variants(ARCH, ROWS, workers), expected)
    monkeypatch.setattr(coverage, "PIECE_PROBES", 3)
    assert same(coverage.variants(ARCH, ROWS, workers), expected)
    faked.kills = set()
    assert same(coverage.variants(ARCH, ROWS, workers), one_process_per_type())


@pytest.mark.parametrize("workers", WORKERS)
def test_no_more_probe_processes_than_workers_run_at_once(faked, monkeypatch, workers):
    """The pool is asked for ``workers`` processes and has ended before the processes of
    their own start, ``workers`` of them at a time."""
    threads = []

    class Threads(concurrent.futures.ThreadPoolExecutor):
        def __init__(self, max_workers=None, **options):
            assert faked.running == 0  # the pool's processes are gone
            threads.append(max_workers)
            super().__init__(max_workers=max_workers, **options)

    monkeypatch.setattr(concurrent.futures, "ThreadPoolExecutor", Threads)
    faked.together = min(workers, WHOLE)
    assert same(coverage.variants(ARCH, ROWS, workers), one_process_per_type())
    assert threads == [min(workers, WHOLE)]
    assert [asked for asked, _ in faked.asked] == [workers] + [1] * WHOLE
    assert faked.most == min(workers, POOLED) and faked.most_alone == min(workers, WHOLE)
    # After a death in the pool every type is probed whole in a process of its own, as many
    # at a time, and again only once the pool's processes are gone.
    faked.asked.clear()
    faked.kills = {("complex", "NN", "OutputAmaxD")}
    faked.most = faked.most_alone = 0
    faked.together = min(workers, SERVED)
    assert same(coverage.variants(ARCH, ROWS, workers), one_isolated_process_per_type())
    assert threads[1:] == [min(workers, SERVED)]
    assert faked.asked[0][0] == workers and all(asked == 1 for asked, _ in faked.asked[1:])
    assert faked.most == min(workers, POOLED) and faked.most_alone == min(workers, SERVED)


def test_progress_hears_of_the_pool_and_of_each_process_of_its_own(faked, monkeypatch):
    messages = []
    coverage.variants(ARCH, ROWS, 4, messages.append)
    pool = [f"probing the forms on {ARCH}: {done} of {POOLED} pieces done" for done in (0, POOLED)]
    own = [
        f"{word} the forms of {name} on {ARCH}"
        for name in ("small", "partly", "mx")
        for word in ("probing", "probed")
    ]
    assert messages[:2] == pool and sorted(messages[2:]) == sorted(own)

    # The pool's reports are a third of ``discovery.WAIT_NOTICE_S`` apart, its last aside.
    def each(workers, function, calls, setup=None, args=(), tick=None):
        for done in range(len(calls) + 1):
            tick(done, len(calls))
        return [function(*call) for call in calls]

    monkeypatch.setattr(discovery, "each", each)
    monkeypatch.setattr(coverage, "PIECE_PROBES", 4)
    heard = []
    coverage.variants(ARCH, ROWS[:1], 4, heard.append)
    assert heard == [f"probing the forms on {ARCH}: {done} of 8 pieces done" for done in (0, 8)]
    monkeypatch.setattr(discovery, "WAIT_NOTICE_S", 0.0)
    heard.clear()
    coverage.variants(ARCH, ROWS[:1], 4, heard.append)
    assert heard == [f"probing the forms on {ARCH}: {done} of 8 pieces done" for done in range(9)]


def test_a_cancelled_job_stops_the_pool_and_the_processes_of_their_own(faked):
    def cancelled(message):
        raise Cancelled("the server stopped this job")

    with pytest.raises(Cancelled):
        coverage.variants(ARCH, ROWS, 4, cancelled)
    assert len(faked.asked) == 1  # the pool's first report: nothing else was started
    faked.asked.clear()

    def later(message):
        if message.startswith("probing the forms of"):
            raise Cancelled("the server stopped this job")

    with pytest.raises(Cancelled):
        coverage.variants(ARCH, ROWS, 1, later)
    # The pool ended; the first process of its own heard of the cancelled job.
    assert [asked for asked, _ in faked.asked[:2]] == [1, 1]
    assert [len(calls) for _, calls in faked.asked[:2]] == [POOLED, 1]
    assert len(faked.asked) <= 1 + WHOLE


def gone(pids):
    """Whether none of ``pids`` is a process any more; a killed one is given the time to be
    reaped."""
    deadline = time.monotonic() + PATIENCE
    while True:
        left = []
        for pid in pids:
            try:
                os.kill(pid, 0)
                left.append(pid)
            except ProcessLookupError:
                pass
        if not left or time.monotonic() > deadline:
            return not left
        time.sleep(0.02)


def test_a_pool_that_breaks_stops_what_its_other_processes_had_started(tmp_path, monkeypatch):
    """Spawned processes with stub probes: one runs a tool (a sleep of ten minutes) when the
    other dies. The pool ends the first; its tool must be gone too before the pool is left,
    since the forms are probed again right after."""
    log = tmp_path / "probes.log"
    monkeypatch.setenv(stubs.LOG, str(log))
    monkeypatch.delenv(stubs.OPEN, raising=False)
    monkeypatch.delenv(stubs.WORKERS, raising=False)
    # The second process is slow twice before it dies: the tool has started by then.
    calls = [(ARCH, "spawns", "NT"), (ARCH, "slow-served", "NN"), (ARCH, "slow-served", "NN")]
    calls.append((ARCH, "dies", "NT"))
    with pytest.raises(coverage.ProbeDied, match="probe process died before answering"):
        discovery.each(2, stubs.probe, calls)
    logged = [json.loads(line) for line in log.read_text().splitlines()]
    tools = {entry["child"] for entry in logged if "child" in entry}
    processes = {entry["pid"] for entry in logged}
    assert len(tools) == 1 and len(processes) == 2
    assert {entry["label"] for entry in logged} == {"spawns", "slow-served", "dies"}
    assert gone(tools) and gone(processes)
    assert multiprocessing.active_children() == []


@pytest.mark.slow
@needs_generator
def test_the_real_generator_gives_the_rows_of_one_process_per_type(monkeypatch):
    """Two layouts of one real type, 24 forms each: three pieces on a pool of one, two and
    three processes give the rows of one process for the whole type."""
    label = "f16->f16/f32"
    row = {
        "type": label,
        "key": coverage.candidates()[label]["key"],
        "origami_scoreable": True,
        "seeding": {"matrix_instruction": [16, 16, 16, 1]},
        "layouts": {layout: {"status": "served"} for layout in ("NN", "TN")},
    }
    every = coverage._forms_of

    def some(row_):
        return {layout: found[:24] for layout, found in every(row_).items()}

    monkeypatch.setattr(coverage, "_forms_of", some)
    forms = some(row)
    assert [len(found) for found in forms.values()] == [24, 24]
    whole = coverage._isolated(REAL_ARCH, row, forms, "mx" not in axes.OWNERS, True)
    assert coverage._valid_variants(whole)
    assert sum(len(entry["layouts"]) for entry in whole if "label" in entry) == 48
    asked, each = [], discovery.each

    def counted(workers, function, calls, *rest):
        asked.append((workers, len(calls)))
        return each(workers, function, calls, *rest)

    monkeypatch.setattr(discovery, "each", counted)
    for workers in (1, 2, 3):
        assert same(coverage.variants(REAL_ARCH, [row], workers), whole), workers
    assert asked == [(1, 3), (2, 3), (3, 3)]
