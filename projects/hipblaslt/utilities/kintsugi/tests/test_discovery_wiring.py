# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Discovery probes on the one CPU budget: a build, the MX enumeration and the MCP tools claim
slots only while probes have to run, and a stated worker count keeps its meaning."""

import contextlib
import functools
import io
import json
import os
import threading
from concurrent.futures import Future

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import budget as budget_module
from kintsugi.advisor.zeroshot import coverage, discovery, driver, mx

from . import discovery_stubs as stubs
from . import zeroshot_fakes as fakes
from .test_budget import WAIT
from .test_budget_wiring import GUARDED
from .test_discovery import entries, fresh, threads, until

ARCH = "gfxX"  # the stub probes' target
SERVED = ["slow-served", "served", "mixed", "served-2", "served-3"]  # of the stub probes


@pytest.fixture
def machine(monkeypatch):
    """A machine with 8 usable CPUs, plenty of memory and descriptors and no operator or Slurm
    setting."""
    monkeypatch.setattr(budget_module, "_available", lambda: 8)
    monkeypatch.setattr(budget_module, "_memory_mb", lambda environ: 1 << 20)
    monkeypatch.setattr(budget_module, "_files", lambda: None)
    for name in (budget_module.LIMIT_VARIABLE, budget_module.WORKER_MEMORY_VARIABLE):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)


def test_a_server_that_stops_refuses_the_enumerations_that_wait_for_a_slot(
    tmp_path, monkeypatch, machine
):
    import io

    fakes.install(monkeypatch)
    with fakes.session(tmp_path):
        server = fakes.server(tmp_path, cpu_budget=1)
        outcome = []

        def enumerate_():
            try:
                with server.handlers._probing(), discovery.held(None) as count:
                    outcome.append(count)
            except Cancelled as error:
                outcome.append(error)

        with server.budget.slots():  # a build holds the one slot
            waiting = threading.Thread(target=enumerate_)
            waiting.start()
            until(lambda: len(server.budget._claims) == 1)  # the call waits for a slot
            server.serve(io.BytesIO(b""), io.BytesIO())  # the end of input: the server stops
            waiting.join(WAIT)
            assert not waiting.is_alive() and isinstance(outcome[0], Cancelled)
        # A call that arrives after that is refused at once, though a slot is free.
        assert server.stopping.is_set()
        with pytest.raises(Cancelled), server.handlers._probing(), discovery.held(None):
            pass


def test_a_probe_pool_that_cannot_be_made_leaves_no_journal_directory(tmp_path, monkeypatch):
    made = []

    def directory(**options):
        made.append(tmp_path / f"journals-{len(made)}")
        made[-1].mkdir()
        return str(made[-1])

    def refuse(**_options):
        raise OSError("no more processes")

    monkeypatch.setattr(discovery.tempfile, "mkdtemp", directory)
    monkeypatch.setattr(discovery, "ProcessPoolExecutor", refuse)
    with pytest.raises(OSError, match="no more processes"):
        discovery.Probes(2)
    assert len(made) == 1 and not made[0].exists()


def stub_probes(tmp_path, monkeypatch):
    """``coverage`` with the stub probes and nothing known yet; returns the stubs' call log."""
    log = tmp_path / "probes.log"
    monkeypatch.setenv(stubs.LOG, str(log))
    for name in (stubs.OPEN, stubs.OPEN_FOR, stubs.WORKERS):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(coverage, "candidates", stubs.candidates)
    monkeypatch.setattr(coverage, "layouts", stubs.layouts)
    monkeypatch.setattr(coverage, "probe", stubs.probe)
    monkeypatch.setattr(coverage, "_same_kernel", stubs.same_kernel)
    monkeypatch.setattr(coverage, "variants", stubs.variants)
    monkeypatch.setattr(coverage, "preflight", lambda arch: None)
    monkeypatch.setattr(coverage, "_SCORER", {})
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", True)
    fresh(monkeypatch)
    return log


def probes_at_once(log):
    """The most stub probes of the matrix that ran at the same time."""
    edges = [
        (entry["at"], -1 if entry.get("ended") else 1)
        for entry in entries(log) + entries(log, True)
        if entry["layout"] in stubs.LAYOUTS
    ]
    running = most = 0
    for _, step in sorted(edges):
        running += step
        most = max(most, running)
    return most


def test_a_build_probes_on_the_slots_of_its_budget_within_its_cap(tmp_path, monkeypatch, machine):
    fakes.install(monkeypatch, arch=ARCH)
    log = stub_probes(tmp_path, monkeypatch)
    budgets, asked = {}, []

    def enumerate_cases(arch, only=None, progress=None, workers=None):
        """In place of ``mx.matrix`` with cases to probe: it enters the claim it is given,
        and notes the count and the slots held meanwhile."""
        with discovery.held(workers) as count:
            asked.append((count, budgets["now"]._used))
        return {}

    monkeypatch.setattr(mx, "matrix", enumerate_cases)
    found = {}
    # The budget's slots, the build's cap and a stated discovery count; then the most
    # processes that probe the types and the forms, and the count the MX enumeration is
    # given with the slots held while it runs.
    for name, cpus, cap, count, types_most, forms_most, cases_asked in (
        ("three", 3, None, None, 3, 3, (3, 3)),
        ("capped", 6, 2, None, 2, 2, (2, 2)),
        ("one", 1, None, None, 1, 1, (1, 1)),
        # A count the caller states is the caller's own: no slot is held for it. With one,
        # the types are probed in this process and the forms on the job's slots.
        ("stated", 6, None, 2, 2, 2, (2, 0)),
        ("stated one", 4, None, 1, 1, 4, (1, 0)),
    ):
        fresh(monkeypatch)
        monkeypatch.setattr(coverage, "_MX", {})
        shared = budgets["now"] = budget_module.Budget(cpus)
        result = driver.build_all(
            ARCH,
            tmp_path / name,
            progress=lambda _message: None,
            budget=shared,
            workers=cap,
            discovery_workers=count,
            attestation=lambda: GUARDED,
        )
        started = entries(log)
        types = {e["pid"] for e in started if e["layout"] in stubs.LAYOUTS}
        forms = {e["pid"] for e in started if e["layout"] == "variants"}
        # In this process on one slot, else in probe processes: never more of them than the
        # slots discovery may take.
        assert types and 1 <= probes_at_once(log) <= types_most, name
        assert (types == {os.getpid()}) is (types_most == 1) and len(types) <= types_most, name
        assert (os.getpid() in types) is (types_most == 1), name
        assert forms and (forms == {os.getpid()}) is (forms_most == 1), name
        assert (os.getpid() in forms) is (forms_most == 1) and len(forms) <= forms_most, name
        # The MX cases are enumerated once.
        assert asked == [cases_asked], name
        asked.clear()
        log.unlink()
        with shared.slots() as free:  # discovery holds nothing once it is done
            assert free == cpus
        found[name] = (
            result["verdict"],
            result["scope"],
            [row["type"] for row in result["served_types"]],
            [(row["type"], row["layout"], row["outcome"]) for row in result["libraries"]],
        )
    assert all(job == found["one"] for job in found.values())
    assert found["one"][0] == {"status": "complete", "reasons": []} and found["one"][2] == SERVED


def test_the_mx_enumeration_claims_slots_only_for_labels_it_has_to_probe(monkeypatch, machine):
    shared, probed = budget_module.Budget(3), []
    found = (["a row"], {"refused": 1})

    def compute(arch, label):
        probed.append((label, shared._used))
        return found

    monkeypatch.setattr(mx, "_known", lambda only: ("x", "y", "z"))
    monkeypatch.setattr(mx, "_load", lambda arch, label: found if label == "x" else None)
    monkeypatch.setattr(mx, "_compute", compute)
    monkeypatch.setattr(mx, "_MATRIX", {ARCH: {"y": found}})
    monkeypatch.setattr(coverage, "_MX", {})
    with shared.slots(2) as held:
        # One label to probe, one slot free: probed on it, in this process.
        assert held == 2
        assert coverage.mx_matrix(ARCH, workers=shared.slots) == dict.fromkeys("xyz", found)
    assert probed == [("z", 3)]
    # Everything is memoized or in the cache: no slot is asked for, with every one held.
    monkeypatch.setattr(coverage, "_MX", {})
    answers = []

    def known():
        answers.append(mx.matrix(ARCH, workers=shared.slots))
        answers.append(coverage.mx_matrix(ARCH, workers=shared.slots))

    with shared.slots() as held:
        assert held == 3
        thread = threading.Thread(target=known)
        thread.start()
        thread.join(WAIT)
        assert not thread.is_alive()
    assert answers == [dict.fromkeys("xyz", found)] * 2 and probed == [("z", 3)]


def test_a_known_result_takes_no_slot_while_every_slot_is_held(tmp_path, monkeypatch, machine):
    fakes.install(monkeypatch, arch=ARCH)
    log = stub_probes(tmp_path, monkeypatch)
    shared = budget_module.Budget(2)
    rows = coverage.matrix(ARCH, workers=shared.slots)
    forms = coverage.variant_rows(ARCH, workers=shared.slots)
    assert os.getpid() not in {entry["pid"] for entry in entries(log)}  # probed on two slots
    log.unlink()
    answers = []

    def known():
        answers.append(coverage.matrix(ARCH, workers=shared.slots))
        answers.append(coverage.variant_rows(ARCH, workers=shared.slots))
        answers.append(coverage.mx_matrix(ARCH, workers=shared.slots))
        with discovery.stated(shared.slots):
            answers.append(driver.served_types(ARCH)[0])

    with shared.slots() as held:
        assert held == 2
        thread = threading.Thread(target=known)
        thread.start()
        thread.join(WAIT)
        assert not thread.is_alive()  # none of them waited for a slot
    assert answers == [rows, forms, {}, [row for row in rows if row["served"]]]
    assert not log.exists()


def test_a_stated_worker_count_is_its_threads_and_ends_with_its_block():
    claimed = []

    @contextlib.contextmanager
    def slots():
        claimed.append(True)
        yield 5

    def count(workers=None):
        with discovery.held(workers) as found:
            return found

    assert count() is None and count(2) == 2
    with discovery.stated(slots):
        assert count() == 5 and count(3) == 3  # a count the caller names is the caller's
        elsewhere = []
        thread = threading.Thread(target=lambda: elsewhere.append(count()))
        thread.start()
        thread.join(WAIT)
        assert elsewhere == [None]  # another thread states its own
        with discovery.stated(4):
            assert count() == 4
        assert count() == 5
    assert count() is None and len(claimed) == 2


REQUEST = "an Origami library of every data type for {}"


def test_mcp_calls_enumerate_on_the_servers_budget(tmp_path, monkeypatch, machine):
    first, second = "gfx1201", "gfx1100"
    fakes.install(monkeypatch, arch=first)
    log = stub_probes(tmp_path, monkeypatch)
    monkeypatch.setattr(coverage, "_MX", {first: {}, second: {}})
    with fakes.session(tmp_path):
        server = fakes.server(tmp_path, cpu_budget=3)

        def parse(arch):
            arguments = {"description": REQUEST.format(arch), "mode": "library"}
            return server.handlers.call("kintsugi_parse_request", arguments)

        # Two calls that both have to enumerate: on the three slots of the server between
        # them.
        running, results, errors = threads(2, lambda index: parse((first, second)[index]))
        for thread in running:
            thread.join(2 * WAIT)
        assert errors == [None, None] and not any(thread.is_alive() for thread in running)
        assert [result["data_types"]["served"] for result in results] == [SERVED, SERVED]
        # Whichever call is granted first takes every free slot unless the other already
        # waits; with one slot a call probes in this process. Either way some of the probes
        # ran in probe processes, and never more than three probes at once.
        pids = {entry["pid"] for entry in entries(log)}
        assert len(pids - {os.getpid()}) >= 2 and probes_at_once(log) <= 3
        log.unlink()
        # What is known by now is answered while every slot is held, without a probe.
        with server.budget.slots() as held:
            assert held == 3
            running, results, errors = threads(1, lambda _index: parse(first))
            running[0].join(WAIT)
            assert not running[0].is_alive() and errors == [None]
        assert results[0]["data_types"]["served"] == SERVED and not log.exists()


def test_the_base_plan_of_a_narrow_type_is_read_from_the_discovered_cases(monkeypatch):
    label, layout = "f4->f32/f32", "TN"
    case = mx.plain_case(label, layout)
    kernel = {"pins": {"DepthU": 8}, "instruction": [16, 16, 4, 1], "probe": {}, "lattice": {}}

    def row(status, found=kernel, name=mx.case_id(case)):
        return {"case": name, "status": status, "stages": {"generation": {"kernel": found}}}

    monkeypatch.setattr(mx, "plan", lambda arch, wanted: ("probed again", arch, wanted))
    other = mx.case_id(mx.plain_case(label, "NN"))
    known = {label: ([row("served", name=other), row("served")], {})}
    plan = driver._narrow_plan(ARCH, known, label, layout)
    assert plan == mx._plan(case, kernel) and plan["base"] and plan["case"] == mx.case_id(case)
    # Without a served row of the case, the generator is asked, as it was before.
    for cases_ in (
        {},
        {label: ([row("served", name=other)], {})},
        {label: ([row("gap")], {})},
        {label: ([row("served", found=None)], {})},
        {label: ([{"case": mx.case_id(case), "status": "served"}], {})},
    ):
        assert driver._narrow_plan(ARCH, cases_, label, layout) == ("probed again", ARCH, case)


@pytest.mark.parametrize(
    "setting, cpus, free, caller, pools, serial",
    [
        # A tool call of a server and a build without a cap: no wider than without a budget.
        ("1", 64, 8, "a tool call", [], 8),  # the operator's setting stays effective
        (None, 4, 8, "a tool call", [], 8),  # a third of four CPUs is one process: this one
        ("3", 64, 8, "a tool call", [3], 0),  # as wide as the setting
        (None, 64, 2, "a tool call", [2], 0),  # and no wider than the slots that were free
        ("1", 64, 8, "a build", [], 8),
        ("3", 64, 8, "a build", [3], 0),
        # A build that states its cap, here 6: its count wins over the setting, as it did,
        # on the slots that are granted.
        ("1", 64, 8, 6, [6], 0),
        ("1", 64, 2, 6, [2], 0),
        # A discovery worker count the caller states is the caller's own: so many processes.
        ("1", 64, 8, "a count of 5", [5], 0),
    ],
)
def test_the_mx_enumeration_is_as_wide_on_a_budget_as_it_was_without_one(
    monkeypatch, machine, setting, cpus, free, caller, pools, serial
):
    shared, made, probed = budget_module.Budget(8), [], []
    found = (["a row"], {"refused": 0})
    labels = tuple("stuvwxyz")

    class Pool:
        """Stands for the process pool: how wide it is made, each label answered at once."""

        def __init__(self, max_workers, mp_context=None):
            made.append(max_workers)

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def submit(self, function, arch, label, cache_dir, rules):
            answer = Future()
            answer.set_result((found, None))
            return answer

    monkeypatch.setattr(mx, "ProcessPoolExecutor", Pool)
    monkeypatch.setattr(mx, "_known", lambda only: labels)
    monkeypatch.setattr(mx, "_load", lambda arch, label: None)
    monkeypatch.setattr(mx, "_compute", lambda arch, label: probed.append(label) or found)
    monkeypatch.setattr(mx, "_MATRIX", {ARCH: {}})
    monkeypatch.setattr(coverage, "_MX", {})
    monkeypatch.setattr(coverage, "_cache_dir", lambda: None)
    monkeypatch.setattr(os, "cpu_count", lambda: cpus)
    if setting is None:
        monkeypatch.delenv(mx.WORKERS_ENV, raising=False)
    else:
        monkeypatch.setenv(mx.WORKERS_ENV, setting)
    # Another build holds the rest (asking for no slot would be asking for every one).
    with shared.slots(8 - free) if free < 8 else contextlib.nullcontext():
        if caller == "a tool call":
            with discovery.stated(shared.slots):
                rows = coverage.mx_matrix(ARCH)
        elif caller == "a count of 5":
            rows = coverage.mx_matrix(ARCH, workers=driver._mx_probes(5, None))
        else:  # what ``build_all`` hands the enumeration: its claim, with its cap if it has one
            limit = None if caller == "a build" else caller
            claim = functools.partial(shared.slots, limit)
            rows = coverage.mx_matrix(ARCH, workers=driver._mx_probes(claim, limit))
    assert rows == dict.fromkeys(labels, found)
    assert (made, len(probed)) == (pools, serial) and shared._used == 0


def test_a_form_enumeration_one_slot_wide_still_hears_its_progress(monkeypatch):
    said = []

    def probe(arch, row, forms, unowned, isolated, watch):
        watch(row, True)  # as a probe process that has ended is reported
        return [f"the forms of {row}"]

    monkeypatch.setattr(coverage, "matrix", lambda arch, progress=None, workers=None: ["a type"])
    monkeypatch.setattr(coverage, "_forms_of", lambda row: ["a form"])
    monkeypatch.setattr(coverage, "_isolated", probe)
    monkeypatch.setattr(coverage, "_cached", lambda kind, arch, clean, extra: clean())
    monkeypatch.setattr(coverage, "_VARIANTS", {})
    monkeypatch.setattr(coverage, "_VARIANT_OWNERS", {})
    assert coverage.variant_rows(ARCH, said.append, 1) == ["the forms of a type"]
    # The callback is where a cancelled caller is heard: one process wide gets it too.
    assert said[-1] == f"probed the forms of a type on {ARCH}"
    # A call that states no callback after it hears nothing of this one.
    monkeypatch.setattr(coverage, "_VARIANTS", {})
    assert coverage.variant_rows(ARCH, None, 1) == ["the forms of a type"] and len(said) == 2


def test_a_job_claimed_as_the_server_stops_starts_nothing(tmp_path, monkeypatch, machine):
    fakes.install(monkeypatch)
    with fakes.session(tmp_path):
        server = fakes.server(tmp_path, cpu_budget=1)
        ran = []
        # Before the server stops a job runs.
        first = server.handlers._job(
            "probe", {"wait_seconds": WAIT}, lambda job: ran.append(1), None
        )
        assert first["state"] == "succeeded" and ran == [1]
        server.serve(io.BytesIO(b""), io.BytesIO())  # the end of input: the server stops
        assert server.stopping.is_set()
        # A call whose enumeration ended after that claims its job: the job is registered
        # after the server cancelled the jobs it had, and ends before its function runs.
        late = server.handlers._job(
            "probe", {"wait_seconds": WAIT}, lambda job: ran.append(2), None
        )
        assert late["state"] == "failed" and ran == [1]
        assert "the server is stopping" in json.dumps(late["error"])


def test_a_cold_enumeration_waits_for_a_slot_and_a_second_caller_of_it_claims_none(
    monkeypatch, machine
):
    shared, probed, claims = budget_module.Budget(2), [], []
    found = (["a row"], {"refused": 0})

    def claim():
        claims.append(threading.get_ident())
        return shared.slots()

    monkeypatch.setattr(mx, "_known", lambda only: ("x",))
    monkeypatch.setattr(mx, "_load", lambda arch, label: None)
    monkeypatch.setattr(mx, "_compute", lambda arch, label: probed.append(shared._used) or found)
    monkeypatch.setattr(mx, "_MATRIX", {ARCH: {}})
    monkeypatch.setattr(coverage, "_MX", {})
    answers = []

    def ask():
        with discovery.stated(claim):  # as a tool call of a server states its budget
            answers.append(coverage.mx_matrix(ARCH))

    callers = [threading.Thread(target=ask) for _ in range(2)]
    with shared.slots() as held:  # synthesis holds every CPU
        assert held == 2
        callers[0].start()
        until(lambda: len(shared._claims) == 1)  # the cold enumeration waits for a slot
        callers[1].start()  # the same enumeration, asked for again meanwhile
        until(lambda: callers[1].ident is not None)
        assert probed == [] and len(claims) == 1  # nothing was probed beside the synthesis
    for caller in callers:
        caller.join(WAIT)
        assert not caller.is_alive()
    # The slots were claimed where the cases are probed, by the caller that probes them: the
    # one that waited for the other's answer asked the budget for nothing.
    assert answers == [{"x": found}] * 2 and len(claims) == 1
    assert len(probed) == 1 and probed[0] >= 1 and shared._used == 0
