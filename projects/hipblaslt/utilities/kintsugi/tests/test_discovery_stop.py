# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A stopped pool of probe processes. What a probe process left running keeps a slot of the
CPU budget charged until the kernel says that its group is gone, whichever thread ran the
pool; what it checked is in the session's audit though it never reported; a process killed
in the middle of a result does not keep the pool from closing; and a caller that states no
worker count probes in processes only on a Python whose broken pool can be closed. Real probe
processes, no generator. CPU only."""

import multiprocessing
import os
import signal
import sys
import threading
import types

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import budget as budget_module
from kintsugi.advisor.zeroshot import coverage, discovery, driver, guard, mx

from . import discovery_stop_cases as cases
from . import discovery_stubs as stubs
from . import zeroshot_fakes as fakes
from .test_budget import WAIT
from .test_budget_wiring import GUARDED
from .test_discovery import entries, fresh, gone, threads, until
from .test_discovery_wiring import ARCH, SERVED, probes_at_once, stub_probes

needs_groups = pytest.mark.skipif(not hasattr(os, "killpg"), reason="no process groups here")


@pytest.fixture
def machine(monkeypatch):
    """A machine with 8 usable CPUs, plenty of memory and descriptors and no operator or Slurm
    setting; quarantined slots are looked at often."""
    monkeypatch.setattr(budget_module, "_available", lambda: 8)
    monkeypatch.setattr(budget_module, "_memory_mb", lambda environ: 1 << 20)
    monkeypatch.setattr(budget_module, "_files", lambda: None)
    for name in (budget_module.LIMIT_VARIABLE, budget_module.WORKER_MEMORY_VARIABLE):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)
    monkeypatch.setattr(budget_module, "QUARANTINE_POLL_S", 0.01)


def tools(directory):
    """``{probe process: the tool it started}`` of the probes that noted one."""
    found = {}
    for name in os.listdir(directory):
        if name.endswith(".tool"):
            with open(os.path.join(directory, name)) as note:
                found[int(name.partition(".")[0])] = int(note.read())
    return found


# --- what a probe process left running --------------------------------------------------------


@needs_groups
def test_a_probe_ended_with_its_broken_pool_keeps_a_slot_while_its_tool_runs(
    tmp_path, monkeypatch, machine
):
    class Late(discovery.Probes):
        """A pool that comes to its stop once the executor has ended the processes that a
        death left: before that it would end such a process itself, with its tool."""

        def _stop(self):
            until(lambda: not any(process.is_alive() for process in self.spawned.processes))
            super()._stop()

    monkeypatch.setattr(discovery, "Probes", Late)
    monkeypatch.setattr(discovery, "STOP_WAIT_S", 0.3)
    shared, noted, end = budget_module.Budget(2), tmp_path / "noted", tmp_path / "end"
    noted.mkdir()
    try:
        # One probe process ends itself; the executor then ends the other, alone, while
        # the tool that one started goes on in its group. (A third probe waits its turn:
        # the executor looks at a process it started with a call only from the next call
        # or result on, so without one the death could go unseen until the other returns.)
        claim = discovery.held(shared.slots)
        with pytest.raises(coverage.CoverageError) as stopped, claim as count:
            assert count == 2
            calls = [(role, str(noted), str(end)) for role in ("works", "dies", "waits")]
            discovery.each(count, cases.probe, calls)
        # Not the error that has a caller probe again: it would do so beside the tool.
        assert not isinstance(stopped.value, coverage.ProbeDied)
        ((worker, tool),) = tools(noted).items()
        assert gone({worker}) and not gone({tool})
        assert multiprocessing.active_children() == []
        # The enumeration has ended and given its slots back, but for the one the tool
        # runs on: nothing else is started there.
        assert shared.quarantined == 1 and shared._used == 1
        with shared.slots() as free:
            assert free == 1
        end.touch()  # the tool ends: the kernel says its group is gone, the slot is free
        until(lambda: shared.quarantined == 0)
        assert gone({tool}) and shared._used == 0
        with shared.slots() as free:
            assert free == 2
    finally:
        end.touch()


@needs_groups
def test_a_pool_stopped_on_another_thread_charges_the_budget_that_holds_the_slots(
    tmp_path, monkeypatch, machine
):
    monkeypatch.setattr(discovery, "STOP_WAIT_S", 0.3)
    shared, noted, end = budget_module.Budget(2), tmp_path / "noted", tmp_path / "end"
    noted.mkdir()
    try:
        with shared.slots() as held:  # the enumeration's slots, held by this thread
            assert held == 2

            def one_form(_index):  # as the form probes run: a pool of one, on a thread
                return discovery.each(1, cases.probe, [("leaves", str(noted), str(end))])

            running, _, errors = threads(1, one_form)
            running[0].join(WAIT)
            assert not running[0].is_alive() and isinstance(errors[0], coverage.CoverageError)
            assert not isinstance(errors[0], coverage.ProbeDied)
            ((dead, tool),) = tools(noted).items()
            assert gone({dead}) and not gone({tool})
            # Charged at once, on top of what the enumeration holds: it may go on, and
            # whatever it gives back, this slot is not among it.
            assert shared.quarantined == 1 and shared._used == held + 1
        assert shared.quarantined == 1 and shared._used == 1
        end.touch()
        until(lambda: shared.quarantined == 0)
        assert gone({tool}) and shared._used == 0
    finally:
        end.touch()


@needs_groups
def test_a_form_probe_that_died_with_a_tool_running_is_not_probed_again_beside_it(
    tmp_path, monkeypatch, machine
):
    """The forms of a type are probed again in halves when their process dies
    (``coverage._isolated``): in its place, not beside what it left running."""
    monkeypatch.setattr(discovery, "STOP_WAIT_S", 0.3)
    monkeypatch.setattr(coverage, "_variants_of", cases.forms)
    shared, noted, end = budget_module.Budget(2), tmp_path / "noted", tmp_path / "end"
    noted.mkdir()
    row = {"type": "a type", "noted": str(noted), "end": str(end)}
    found = {"NN": [types.SimpleNamespace(name=name, cls="scale") for name in ("one", "two")]}
    try:
        with shared.slots() as held, pytest.raises(coverage.CoverageError) as stopped:
            coverage._isolated(ARCH, row, found, False)
        assert held == 2 and not isinstance(stopped.value, coverage.ProbeDied)
        # One probe process ran, and its tool still does: no half was probed beside it,
        # and the slot it runs on stays charged when the enumeration has ended.
        ((dead, tool),) = tools(noted).items()
        assert gone({dead}) and not gone({tool})
        assert shared.quarantined == 1 and shared._used == 1
        end.touch()
        until(lambda: shared.quarantined == 0)
    finally:
        end.touch()


@needs_groups
def test_a_thread_whose_pool_left_a_tool_running_starts_no_pool_beside_it(
    tmp_path, monkeypatch, machine
):
    """Types are probed on threads that take one type after another (``coverage.variants``).
    The thread whose probe process died with a tool running starts no other beside it while
    the enumeration holds its slots; other threads and later enumerations are not held up."""
    monkeypatch.setattr(discovery, "STOP_WAIT_S", 0.3)
    shared, noted, end = budget_module.Budget(2), tmp_path / "noted", tmp_path / "end"
    noted.mkdir()
    source = tmp_path / "source.s"
    source.write_text("a kernel's assembly source")

    def one_type(*call):  # as a type's forms are probed: a pool of one process
        return discovery.each(1, cases.step, [call])

    def reads(_index=None):
        return one_type("reads", str(source), str(noted), False)

    try:
        with shared.slots() as held:
            assert held == 2
            with pytest.raises(coverage.CoverageError):
                one_type("leaves", str(noted), str(end))
            ((dead, tool),) = tools(noted).items()
            assert gone({dead}) and not gone({tool}) and shared.quarantined == 1
            # The next type on this thread would be probed beside the tool: its pool is
            # refused before a process, or anything else, is made for it.
            before = set(os.listdir(noted))
            with pytest.raises(coverage.CoverageError, match="no other is started beside it"):
                reads()
            assert set(os.listdir(noted)) == before
            assert multiprocessing.active_children() == []
            # Another thread of the enumeration probes its type on its own slot.
            running, results, errors = threads(1, reads)
            running[0].join(WAIT)
            assert not running[0].is_alive() and errors == [None]
            assert results[0] != [os.getpid()] and len(results[0]) == 1
        # The enumeration has ended: a later one on this thread is not refused. The budget
        # withholds the slot the tool runs on.
        with shared.slots() as free:
            assert free == 1 and not gone({tool})
            assert len(reads()) == 1
        end.touch()  # the tool ends: this thread probes on every slot again
        until(lambda: shared.quarantined == 0)
        with shared.slots() as free:
            assert free == 2 and len(reads()) == 1
    finally:
        end.touch()


class Process:
    """Stands for a probe process its pool started: dead, alive, or never started (no pid)."""

    def __init__(self, pid, alive=False):
        self.pid, self.alive, self.joined = pid, alive, 0

    def is_alive(self):
        return self.alive

    def terminate(self):
        raise AssertionError("a process that leads a group is ended with its group")

    def join(self, timeout=None):
        self.joined += 1


class Executor:
    """Stands for the pool's executor: it only notes how it is shut down."""

    def __init__(self):
        self.shut = []

    def shutdown(self, wait=True, cancel_futures=False):
        self.shut.append((wait, cancel_futures))


@pytest.mark.parametrize(
    "answer, kept",
    [
        (None, 1),  # the query succeeds: something is in the group
        (PermissionError("not permitted"), 1),
        (OSError("input/output error"), 1),
        (ProcessLookupError("no such process"), 0),
    ],
    ids=["there", "refused", "failed", "none"],
)
def test_only_the_kernels_no_such_group_gives_a_stopped_pools_slot_back(
    monkeypatch, machine, answer, kept
):
    monkeypatch.setattr(discovery, "STOP_WAIT_S", 0.05)
    dead, alive, unstarted = Process(4001), Process(4002, alive=True), Process(None)
    asked, answers = [], {4001: answer, 4002: ProcessLookupError("no such process")}

    def killpg(group, signal_):
        asked.append((group, signal_))
        if signal_ == signal.SIGKILL:
            alive.alive = False  # ended with its group
        elif answers[group] is not None:
            raise answers[group]

    monkeypatch.setattr(os, "killpg", killpg, raising=False)
    pool = object.__new__(discovery.Probes)  # a pool as its error exit finds it
    pool.spawned = types.SimpleNamespace(processes=[dead, alive, unstarted])
    pool.pool = Executor()
    shared = budget_module.Budget(3)
    with shared.slots() as held:
        pool._stop()
        # One slot for the group nothing confirms empty, whatever the kernel's other answer.
        assert shared.quarantined == kept and shared._used == held + kept
    assert pool.pool.shut == [(True, True)]
    assert (dead.joined, alive.joined, unstarted.joined) == (1, 1, 0)  # collected by the pool
    # The live process was ended with its group; the dead one's group was only asked about.
    assert asked.count((4002, signal.SIGKILL)) == 1
    assert {signal_ for group, signal_ in asked if group == 4001} == {0}
    answers[4001] = ProcessLookupError("no such process")  # the group is gone
    until(lambda: shared.quarantined == 0)
    assert shared._used == 0


def test_a_probe_process_that_does_not_end_keeps_its_slot(monkeypatch, machine):
    class Stubborn(Process):
        def terminate(self):  # asked to end before it leads a group: it does not
            pass

    def killpg(group, signal_):
        raise ProcessLookupError("no such process")  # it leads no group

    monkeypatch.setattr(discovery, "STOP_WAIT_S", 0.05)
    monkeypatch.setattr(os, "killpg", killpg, raising=False)
    stubborn = Stubborn(4003, alive=True)
    pool = object.__new__(discovery.Probes)
    pool.spawned = types.SimpleNamespace(processes=[stubborn])
    pool.pool = Executor()
    shared = budget_module.Budget(2)
    with shared.slots() as held:
        pool._stop()
        # No group of that number exists, but the process does: its slot is not given out.
        assert pool.left == [stubborn] and shared.quarantined == 1
        assert shared._used == held + 1
    stubborn.alive = False
    until(lambda: shared.quarantined == 0)
    assert shared._used == 0


@needs_groups
def test_a_probe_process_its_executor_left_behind_is_ended_and_collected(
    tmp_path, monkeypatch, machine
):
    from concurrent.futures import process

    if not hasattr(process, "_ExecutorManagerThread"):
        pytest.skip("this executor has no manager thread to fail")
    real, failing, made = threading.Thread.start, [1], []

    def start(self):
        if failing and type(self).__name__ == "_ExecutorManagerThread":
            failing.clear()  # the probe process is spawned by now; nothing will give it work
            raise RuntimeError("can't start new thread")
        real(self)

    class Kept(discovery.Probes):
        def __init__(self, *arguments, **options):
            super().__init__(*arguments, **options)
            made.append(self)

    monkeypatch.setattr(threading.Thread, "start", start)
    monkeypatch.setattr(discovery, "Probes", Kept)
    shared, before = budget_module.Budget(1), set(multiprocessing.active_children())
    with pytest.raises(RuntimeError), discovery.held(shared.slots):
        discovery.each(1, cases.probe, [("waits", str(tmp_path), str(tmp_path / "end"))])
    assert not failing
    # The pool knows the process from its own handle, whatever became of its executor:
    # it was ended and waited for, so nothing of it is left and no slot is kept for it.
    (left,) = made[0].spawned.processes
    assert left.pid and gone({left.pid}) and not left.is_alive()
    assert shared.quarantined == 0 and shared._used == 0
    assert set(multiprocessing.active_children()) <= before


def test_quarantine_charges_the_budgets_that_hold_slots_for_a_count(machine):
    first, second, idle = (budget_module.Budget(cpus) for cpus in (2, 3, 2))
    ended = threading.Event()
    # No budget holds slots for a count: nothing is charged, and nothing is kept.
    assert budget_module.quarantine(1, ended.is_set) is False
    assert (first.quarantined, first._used) == (0, 0)
    with first.slots() as one, second.slots(1) as two:
        assert (one, two) == (2, 1)
        assert budget_module.quarantine(2, ended.is_set) is True
        # On top of what the blocks hold, in each budget that has one open, and no other.
        assert (first._used, first.quarantined) == (4, 2)
        assert (second._used, second.quarantined) == (3, 2)
        assert (idle._used, idle.quarantined) == (0, 0)
        for wrong in (0, -1, True, 1.5, "1", None):
            with pytest.raises(ValueError, match="positive integer"):
                budget_module.quarantine(wrong, ended.is_set)
    assert (first._used, second._used) == (2, 2)

    # Every slot of the first budget is charged: a request waits, and runs once they are free.
    def every_slot(_index):
        with first.slots() as free:
            return free

    running, results, errors = threads(1, every_slot)
    until(lambda: len(first._claims) == 1)
    assert running[0].is_alive() and first._used == 2
    ended.set()
    running[0].join(WAIT)
    assert not running[0].is_alive() and (results, errors) == ([2], [None])
    until(lambda: second.quarantined == 0)
    assert (first.quarantined, first._used, second._used) == (0, 0, 0)


def test_quarantined_slots_that_nothing_confirms_free_are_lost(monkeypatch, machine):
    monkeypatch.setattr(budget_module, "QUARANTINE_S", 0.2)
    shared, asked = budget_module.Budget(2), []

    def refuses():
        asked.append(threading.current_thread().name)
        raise SystemExit("no answer")

    with shared.slots():
        budget_module.quarantine(1, lambda: False)  # never confirmed
    until(lambda: shared._lost == 1)
    with shared.slots() as free:
        assert free == 1 and shared.quarantined == 1
        budget_module.quarantine(1, refuses)  # cannot be asked: lost at once, and once
    until(lambda: shared._lost == 2)
    assert asked == ["kintsugi-budget-quarantine"] and shared.quarantined == 2
    with pytest.raises(RuntimeError, match="2 CPU slots stay held"), shared.slots():
        pass


def test_a_request_that_waits_for_a_charged_slot_does_not_wait_for_ever(monkeypatch, machine):
    monkeypatch.setattr(budget_module, "QUARANTINE_S", 0.3)
    shared = budget_module.Budget(1)
    with shared.slots() as held:
        assert held == 1 and budget_module.quarantine(1, lambda: False)  # never confirmed
        assert shared._used == 2  # more than the budget has, while the block lasts

    def every_slot(_index):
        with shared.slots() as free:
            return free

    # The one slot is charged for what nothing confirms gone. A request waits for it until
    # the budget gives it up, QUARANTINE_S at most, and then fails: no slot is left.
    running, results, errors = threads(1, every_slot)
    running[0].join(WAIT)
    assert not running[0].is_alive() and results == [None]
    assert isinstance(errors[0], RuntimeError) and "1 CPU slots stay held" in str(errors[0])
    assert (shared._lost, shared._used, shared.quarantined) == (1, 1, 1)


def test_a_charge_that_nothing_can_watch_is_lost_at_once(monkeypatch, machine):
    real = budget_module.Budget._thread

    def no_watcher(target, name, *arguments):
        if name == "kintsugi-budget-quarantine":
            raise RuntimeError("can't start new thread")
        return real(target, name, *arguments)

    monkeypatch.setattr(budget_module.Budget, "_thread", staticmethod(no_watcher))
    shared = budget_module.Budget(2)
    with shared.slots():
        assert budget_module.quarantine(1, lambda: True) is True
        # Nothing would ever free it: it is lost now, and no request waits for it.
        assert (shared._lost, shared.quarantined) == (1, 1)
    with shared.slots() as free:
        assert free == 1 and shared._used == 2


# --- what a probe process checked and never reported -------------------------------------------


def noted_reads(directory):
    """``{file name: probe process}`` of the reads the probes noted."""
    found = {}
    for name in os.listdir(directory):
        if name.endswith(".read"):
            pid, _, rest = name.partition(".")
            found[rest[: -len(".read")]] = int(pid)
    return found


def test_what_a_stopped_probe_process_checked_is_in_the_audit_once(tmp_path, monkeypatch):
    monkeypatch.setattr(discovery, "WAIT_NOTICE_S", 0.05)
    work, noted = tmp_path / "work", tmp_path / "noted"
    for directory in (work, noted):
        directory.mkdir()
    first, second = work / "first.s", work / "second.s"
    for source in (first, second):
        source.write_text("a kernel's assembly source")

    def tick(_done, _total):
        if "second.s" in noted_reads(noted):  # the second probe has read its file
            raise Cancelled("the server stopped this job")

    # One process: its first probe reads a file and reports; its second reads another and
    # is stopped with the enumeration before it reports.
    calls = [("reads", str(source), str(noted), source is second) for source in (first, second)]
    with guard.LibraryFree(allowed_roots=[work]) as active, pytest.raises(Cancelled):
        discovery.each(1, cases.step, calls, tick=tick)
    (pid,) = set(noted_reads(noted).values())
    child = active.children[pid]
    # Both files are in the audit, as when the probes run in this process: the first as
    # its probe reported it, the second from the journal the process kept; each once.
    assert active.accessed.get(str(first)) == 1 and active.accessed.get(str(second)) == 1
    assert child["complete"] is False and child["events_checked"] >= 2
    # The read and the note of the unfinished probe, apart from what the process reported.
    assert child["journalled"] == {"events_checked": 2, "distinct_paths": 2}
    assert active.events >= child["events_checked"] + 2
    assert active.violations == [] and gone({pid})


def test_what_a_probe_ended_with_its_broken_pool_checked_is_in_the_audit(tmp_path):
    work, noted = tmp_path / "work", tmp_path / "noted"
    for directory in (work, noted):
        directory.mkdir()
    source = work / "first.s"
    source.write_text("a kernel's assembly source")
    # One probe process reads a file and goes on; the other ends itself, and the executor
    # ends the first, which never reports. (The third probe waits its turn: with it the
    # executor looks at both processes.)
    calls = [("reads", str(source), str(noted), True), ("dies", str(noted), "")]
    calls.append(("waits", str(noted), str(tmp_path / "end")))
    with guard.LibraryFree(allowed_roots=[work]) as active, pytest.raises(coverage.ProbeDied):
        discovery.each(2, cases.step, calls)
    reader = noted_reads(noted)["first.s"]
    assert active.accessed.get(str(source)) == 1
    assert all(child["complete"] is False for child in active.children.values())
    assert len(active.children) == 2 and active.children[reader]["events_checked"] == 0
    kept = active.children[reader]["journalled"]
    assert kept["events_checked"] >= 2 and kept["distinct_paths"] >= 2
    assert active.events >= kept["events_checked"] and active.violations == []
    assert gone(set(active.children)) and multiprocessing.active_children() == []


# --- a pool that can be stopped ----------------------------------------------------------------


def test_a_pool_stopped_while_a_result_is_half_sent_comes_back(tmp_path):
    """A probe process is killed in the middle of a result: the executor's thread reads the
    rest of the message, which never comes, for as long as a process holds the pipe's
    writing end."""
    from concurrent.futures import process

    if not hasattr(process, "_process_worker"):
        pytest.skip("this executor's worker loop is not the one the probe looks for")
    noted, made = tmp_path / "noted", []
    noted.mkdir()

    class Stop(Exception):
        pass

    def scenario(_index):
        with discovery.Probes(1) as pool:
            made.append(pool)
            pool.submit(cases.sends_half, str(noted))
            until(lambda: os.listdir(noted))  # the start of the message is in the pipe
            raise Stop("the enumeration is cancelled")

    running, _, errors = threads(1, scenario)
    try:
        running[0].join(WAIT)
        assert not running[0].is_alive() and isinstance(errors[0], Stop)
        assert gone({int(name) for name in os.listdir(noted)})
        assert multiprocessing.active_children() == []
    finally:
        if running[0].is_alive():  # a pool that did hang is let go, so that the test can fail
            made[0].pool._result_queue._writer.close()
            running[0].join(WAIT)


@pytest.mark.parametrize(
    "version, pooled",
    [
        ((3, 10, 20), False),
        ((3, 11, 4), False),
        ((3, 11, 5), True),
        ((3, 12, 3), True),
        ((3, 14, 0), True),
    ],
)
def test_a_caller_that_states_no_count_probes_in_processes_only_on_a_python_that_can_stop_them(
    monkeypatch, version, pooled
):
    def claim():
        raise AssertionError("the claim is entered only when probes have to run")

    monkeypatch.setattr(discovery, "sys", types.SimpleNamespace(version_info=version))
    found = discovery.budgeted(claim)
    assert (found is claim) if pooled else (found == 1 and not callable(found))


def test_below_python_3_11_5_a_build_that_states_no_count_probes_the_types_in_its_own_process(
    tmp_path, monkeypatch, machine
):
    fakes.install(monkeypatch, arch=ARCH)
    log = stub_probes(tmp_path, monkeypatch)
    asked = []

    def enumerate_cases(arch, only=None, progress=None, workers=None):
        asked.append(workers)  # in place of ``mx.matrix``: what it is given to probe with
        return {}

    monkeypatch.setattr(mx, "matrix", enumerate_cases)

    def build(name, version, count):
        """A build on a Python of ``version`` that states ``count`` discovery workers: the
        processes that probed the types, the most at once, what the MX enumeration was
        given, and the job."""
        fresh(monkeypatch)
        monkeypatch.setattr(coverage, "_MX", {})
        monkeypatch.setattr(discovery, "sys", types.SimpleNamespace(version_info=version))
        shared = budget_module.Budget(3)

        def run(_index):
            return driver.build_all(
                ARCH,
                tmp_path / name,
                progress=lambda _message: None,
                budget=shared,
                discovery_workers=count,
                attestation=lambda: GUARDED,
            )

        running, results, errors = threads(1, run)
        running[0].join(4 * WAIT)  # a pool that cannot be stopped would never come back
        assert not running[0].is_alive() and errors == [None], name
        result = results[0]
        probed = {e["pid"] for e in entries(log) if e["layout"] in stubs.LAYOUTS}
        most = probes_at_once(log)
        log.unlink()
        with shared.slots() as free:
            assert free == 3, name
        job = (
            result["verdict"],
            result["scope"],
            [row["type"] for row in result["served_types"]],
            [(row["type"], row["layout"], row["outcome"]) for row in result["libraries"]],
        )
        return probed, most, asked.pop(), job

    here = os.getpid()
    # No count stated, on a Python whose broken pool cannot be closed: the types are probed
    # one at a time in this process, as on the integration branch, and the MX cases too.
    probed, most, cases_asked, old = build("old", (3, 10, 20), None)
    assert probed == {here} and most == 1 and cases_asked == 1 and not asked
    # A stated count keeps its meaning there: that many probe processes.
    probed, most, cases_asked, stated = build("stated", (3, 10, 20), 2)
    assert here not in probed and 1 <= len(probed) <= 2 and most <= 2 and cases_asked == 2
    # Where the pool can be stopped, the probes of such a caller run on the budget's slots.
    probed, most, cases_asked, new = build("new", (3, 11, 5), None)
    assert here not in probed and 1 <= len(probed) <= 3 and most <= 3 and callable(cases_asked)
    assert old == stated == new and old[0] == {"status": "complete", "reasons": []}
    assert old[2] == SERVED


def test_below_python_3_11_5_a_servers_enumerations_hold_no_slot(tmp_path, monkeypatch, machine):
    fakes.install(monkeypatch)
    with fakes.session(tmp_path):
        server = fakes.server(tmp_path, cpu_budget=3)
        monkeypatch.setattr(discovery, "sys", types.SimpleNamespace(version_info=(3, 11, 4)))
        with server.handlers._probing(), discovery.held(None) as count:
            assert count == 1 and server.budget._used == 0  # in the calling thread's process
        monkeypatch.setattr(discovery, "sys", types.SimpleNamespace(version_info=(3, 11, 5)))
        with server.handlers._probing(), discovery.held(None) as count:
            assert count == 3 and server.budget._used == 3


@needs_groups
@pytest.mark.skipif(
    sys.version_info < (3, 11, 5),
    reason="this Python's broken pool keeps its call queue open: discovery.budgeted gives 1",
)
def test_a_pool_stopped_with_its_call_queue_full_comes_back(tmp_path):
    """The premise of the default on this Python: every probe process is killed while calls
    larger than a pipe wait to be written, and the pool still closes."""
    end, made = tmp_path / "end", []

    class Stop(Exception):
        pass

    def scenario(_index):
        with discovery.Probes(2) as pool:
            made.append(pool)
            futures = [pool.submit(cases.takes, bytes(1 << 20), str(end)) for _ in range(8)]
            # The executor has handed out as many calls as its queue takes: more than the
            # two processes can have read, each a megabyte, in a pipe that holds far less.
            until(lambda: sum(future.running() for future in futures) >= 3)
            raise Stop("the enumeration is cancelled")

    running, _, errors = threads(1, scenario)
    try:
        running[0].join(WAIT)
        assert not running[0].is_alive() and isinstance(errors[0], Stop)
        assert gone({process.pid for process in made[0].spawned.processes if process.pid})
    finally:
        end.touch()
        if running[0].is_alive():  # a pool that did hang is let go, so that the test can fail
            made[0].pool._call_queue._reader.close()
            running[0].join(WAIT)
