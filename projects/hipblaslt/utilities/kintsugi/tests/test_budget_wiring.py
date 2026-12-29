# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""One CPU budget for everything a zero-shot build runs: discovery probes on its slots, spare
slots lent to running libraries as helper processes, and the same job whatever was lent.

The budget's accounting is tested on threads, the helper pool on real helper processes with
the stub generator and scorer, and jobs on real library workers with their helpers
(``budget_wiring_cases``). No generator, scorer or GPU."""

import contextlib
import copy
import json
import multiprocessing
import os
import threading
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures import wait as wait_for
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

import numpy as np
import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import budget as budget_module
from kintsugi.advisor.zeroshot import (
    coverage,
    discovery,
    driver,
    guard,
    helpers,
    mx,
    provenance,
    score_helpers,
    scoring,
)
from kintsugi.mcp.server import Server

from . import budget_probe_cases as probe_cases
from . import budget_wiring_cases as cases
from . import discovery_stubs as stubs
from . import helper_cases
from . import parallel_harness as harness
from . import score_cases
from . import zeroshot_fakes as fakes
from .test_budget import WAIT, Calls
from .test_discovery import entries, fresh, gone, threads, until

ARCH = "gfxX"  # the stub probes' target
GUARDED = {"status": "guarded", "violations": 0}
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


@pytest.fixture(autouse=True)
def what_a_worker_is_lent_stays_in_its_test(monkeypatch):
    """A job test's pool of threads runs a worker's initializer in this process."""
    monkeypatch.setitem(budget_module._WORKER, "lent", budget_module._WORKER["lent"])


# --- the budget lends its free slots ---------------------------------------------------------


def owned(made):
    """A gate's executor factory, a thread for each call, that keeps what the budget hands
    the executor of each call: the reader of the slots it is lent, None for a call that
    takes none."""

    def make(lent=None):
        made.append(lent)
        return ThreadPoolExecutor(1)

    return make


def test_free_slots_are_lent_once_the_owner_says_so_to_the_calls_that_hold_the_fewest(machine):
    calls, shared, made = Calls(), budget_module.Budget(6), []
    with shared.gate(owned(made)) as pool:
        futures = [pool.submit(calls.run, name, most=3) for name in "ab"]
        calls.wait_started(2)
        assert [lent() for lent in made] == [0, 0]  # more may still be submitted
        pool.lend()
        assert [lent() for lent in made] == [2, 2] and shared._used == 6
        # A call submitted now waits for one to end, takes the first slot that frees, and
        # is lent the others: it holds fewer than the call that still runs.
        late = pool.submit(calls.run, "c", most=3)
        assert not late.running() and sorted(calls.started) == ["a", "b"]
        calls.release("a")
        assert futures[0].result(WAIT) == "a"
        assert calls.wait_started(3)[2] == "c"
        until(lambda: made[2]() == 2)
        assert made[1]() == 2 and shared._used == 6
        calls.release("b", "c")
        assert [future.result(WAIT) for future in (*futures, late)] == list("abc")
    with shared.slots() as free:  # every slot came back, the lent ones with their calls
        assert free == 6


def test_a_waiting_request_stops_lending_and_takes_the_slots_that_free(machine):
    calls, shared, made = Calls(), budget_module.Budget(6), []
    with shared.gate(owned(made)) as pool:
        first = [pool.submit(calls.run, name, most=3) for name in "ab"]
        calls.wait_started(2)
        wide = pool.submit(calls.run, "wide", slots=5)  # four are free: it waits
        pool.lend()
        assert [lent() for lent in made] == [0, 0]  # the free slots are the waiting call's
        calls.release("a")
        assert calls.wait_started(3)[2] == "wide"
        assert made[1]() == 0 and shared._used == 6  # b holds its one slot, wide five
        calls.release("wide")
        assert wide.result(WAIT) == "wide"
        until(lambda: made[1]() == 3)  # nothing waits any more: b is lent up to its most
        assert shared._used == 4
        calls.release("b")
        assert [future.result(WAIT) for future in first] == list("ab")
    assert made[2] is None  # a call without a most has no reader: it is lent nothing


def test_lending_stays_within_a_gates_limit_and_a_calls_most(machine):
    calls, shared, made = Calls(), budget_module.Budget(8), []
    with shared.gate(owned(made), 3) as pool:
        futures = [pool.submit(calls.run, name, most=3) for name in "ab"]
        calls.wait_started(2)
        pool.lend()
        assert [lent() for lent in made] == [1, 0]  # the gate may hold three slots
        with shared.slots() as rest:
            assert rest == 5
        calls.release("a", "b")
        assert [future.result(WAIT) for future in futures] == list("ab")
    made.clear()
    with shared.gate(owned(made)) as pool:
        alone = pool.submit(calls.run, "c", most=2)
        calls.wait_started(3)
        pool.lend()
        assert made[0]() == 2  # its most, with five slots free
        with shared.slots() as rest:
            assert rest == 5
        calls.release("c")
        assert alone.result(WAIT) == "c"


def test_lending_stops_while_the_owner_has_more_to_submit(machine):
    calls, shared, made = Calls(), budget_module.Budget(6), []
    with shared.gate(owned(made)) as pool:
        first = pool.submit(calls.run, "a", most=2)
        calls.wait_started(1)
        pool.lend()
        assert made[0]() == 2
        pool.lend(False)  # more is coming: what is free stays free for it
        second = pool.submit(calls.run, "b", most=2)
        calls.wait_started(2)
        assert [lent() for lent in made] == [2, 0] and shared._used == 4
        pool.lend()
        assert [lent() for lent in made] == [2, 2] and shared._used == 6
        calls.release("a", "b")
        assert [first.result(WAIT), second.result(WAIT)] == ["a", "b"]


def test_a_slots_request_waits_for_a_lent_call_to_end_and_takes_what_it_frees(machine):
    calls, shared, made = Calls(), budget_module.Budget(4), []
    with shared.gate(owned(made)) as pool:
        futures = [pool.submit(calls.run, name, most=3) for name in "ab"]
        calls.wait_started(2)
        pool.lend()
        assert [lent() for lent in made] == [1, 1]
        granted, leave = [], threading.Event()

        def probing():
            with shared.slots() as count:
                granted.append(count)
                leave.wait(WAIT)

        thread = threading.Thread(target=probing)
        thread.start()
        until(lambda: len(shared._claims) == 1)  # it waits: every slot is held
        calls.release("a")
        until(lambda: granted)
        # Both slots the call freed, taken together before any could be lent again.
        assert granted == [2] and made[1]() == 1 and shared._used == 4
        leave.set()
        thread.join(WAIT)
        until(lambda: made[1]() == 3)  # free again: lent to the call that still runs
        calls.release("b")
        assert [future.result(WAIT) for future in futures] == list("ab")


def test_a_cancelled_gate_and_a_failed_start_give_back_every_slot(machine):
    calls, shared, made, waiting = Calls(), budget_module.Budget(4), [], []

    def leave():
        with pytest.raises(RuntimeError, match="stop"), shared.gate(owned(made)) as pool:
            pool.submit(calls.run, "running", most=3)
            calls.wait_started(1)
            pool.lend()
            waiting.append(pool.submit(calls.run, "waiting", slots=4))
            raise RuntimeError("stop")

    thread = threading.Thread(target=leave)
    thread.start()
    until(lambda: waiting and waiting[0].cancelled())
    thread.join(0.2)
    assert thread.is_alive() and made[0]() == 3  # the block waits for the call it lent to
    calls.release("running")
    thread.join(WAIT)
    assert not thread.is_alive() and calls.started == ["running"]
    with shared.slots() as free:
        assert free == 4

    def broken(lent=None):
        raise OSError("no process")

    with shared.gate(broken) as pool:
        pool.lend()
        futures = [pool.submit(print, index, most=2) for index in range(6)]
        assert all(isinstance(future.exception(WAIT), OSError) for future in futures)
    with shared.slots() as free:
        assert free == 4
    # Every call that may be lent slots gets a reader, however many came before it.
    made.clear()
    with shared.gate(owned(made)) as pool:
        pool.lend()
        futures = [pool.submit(int, index, most=1) for index in range(40)]
        assert [future.result(WAIT) for future in futures] == list(range(40))
    assert len(made) == 40 and None not in made
    with shared.slots() as free:
        assert free == 4


def test_only_a_gate_that_makes_its_executors_lends(machine):
    shared = budget_module.Budget(2)
    with ThreadPoolExecutor(1) as executor, shared.gate(executor) as pool:
        with pytest.raises(ValueError, match="makes an executor for each call"):
            pool.submit(int, 1, most=1)
        pool.lend()  # nothing it could lend to
        assert pool.submit(int, 3).result(WAIT) == 3


def test_a_worker_process_reads_what_its_call_is_lent(machine):
    shared = budget_module.Budget(3)
    context = multiprocessing.get_context("spawn")

    def own(lent=None):
        return ProcessPoolExecutor(max_workers=1, mp_context=context, **shared.pool_options(lent))

    assert budget_module.lent() == 0  # no budget started this process
    with shared.gate(own) as pool:
        plain = pool.submit(cases.lent_at_least, 0)
        borrower = pool.submit(cases.lent_at_least, 2, most=5)
        pool.lend()
        assert plain.result(WAIT) == 0  # a call without a most is lent nothing
        assert borrower.result(WAIT) == 2  # the free slot, then the one the other call freed
    with shared.slots() as free:
        assert free == 3


def test_a_gates_limit_of_zero_is_no_limit_and_a_bad_one_is_refused(machine):
    calls, shared = Calls(), budget_module.Budget(3)
    calls.release(*"abc")
    with ThreadPoolExecutor(3) as threads_, shared.gate(threads_, 0) as pool:
        futures = [pool.submit(calls.run, name) for name in "abc"]
        assert [future.result(WAIT) for future in futures] == list("abc")
    for bad in (-1, 1.5, True, "x"):
        with pytest.raises(ValueError, match="worker limit"):
            shared.gate(ThreadPoolExecutor, bad)
        with pytest.raises(ValueError, match="worker limit"):
            with shared.slots(bad):
                pass
    assert budget_module.cap(None) is None and budget_module.cap(0) is None
    assert budget_module.cap(4) == 4
    for bad in ("", "3", False):  # a number, not text that holds one: that is the environment's
        with pytest.raises(ValueError, match="worker limit"):
            budget_module.cap(bad)
        with pytest.raises(ValueError, match="worker limit"):
            budget_module.settings(bad, environ={})
        with pytest.raises(ValueError, match="worker limit"):
            budget_module.Budget(bad)
    assert budget_module.settings(0, environ={budget_module.LIMIT_VARIABLE: "3"})[0] == 3
    with shared.gate(ThreadPoolExecutor) as pool:
        for bad in (0, 1.5, True):  # a call holds whole slots
            with pytest.raises(ValueError, match="slots must be a positive integer"):
                pool.submit(int, 1, slots=bad)
        with pytest.raises(ValueError, match="most must be a non-negative integer"):
            pool.submit(int, 1, most=1.5)
    with shared.slots() as free:
        assert free == 3


def test_a_cell_that_cannot_be_made_or_written_costs_only_the_lending(machine, monkeypatch):
    calls, shared, made = Calls(), budget_module.Budget(4), []
    real = budget_module._Lent
    fail = {"make": True, "write": False}

    class Flaky(real):
        def __init__(self, inherited=None):
            if fail["make"]:
                raise OSError("too many open files")
            super().__init__(inherited)

        def write(self, cell, slots):
            if fail["write"]:
                raise OSError("no space left")
            super().write(cell, slots)

    monkeypatch.setattr(budget_module, "_Lent", Flaky)
    with shared.gate(owned(made)) as pool:
        # No file for the cells: the call starts all the same, with nothing to be lent.
        first = pool.submit(calls.run, "a", most=3)
        calls.wait_started(1)
        pool.lend()
        assert made == [None] and shared._used == 1
        # The file exists now, and the cell of the next call cannot be written: the same.
        fail.update(make=False, write=True)
        second = pool.submit(calls.run, "b", most=3)
        calls.wait_started(2)
        assert made == [None, None] and shared._used == 2
        # A cell that was written once and cannot be written again: its call is lent no more,
        # and nothing is charged for what its worker could not read.
        fail["write"] = False
        third = pool.submit(calls.run, "c", most=3)
        calls.wait_started(3)
        until(lambda: made[2]() == 1)  # the one free slot
        fail["write"] = True
        calls.release("a", "b")
        assert [first.result(WAIT), second.result(WAIT)] == ["a", "b"]
        # A slot is charged before its call is told: the one c could not be told of stays
        # charged to it, and c is lent no more, so its worker never runs on a free slot.
        assert made[2]() == 1 and shared._used == 3
        # Its slots come back although its cell cannot be cleared.
        calls.release("c")
        assert third.result(WAIT) == "c"
    fail["write"] = False
    with shared.slots() as free:
        assert free == 4
    # The cell that could not be cleared is not handed to another call.
    made.clear()
    with shared.gate(owned(made)) as pool:
        futures = [pool.submit(calls.run, name, most=1) for name in "defg"]
        calls.wait_started(7)
        assert sum(lent is not None for lent in made) == 3
        calls.release(*"defg")
        assert [future.result(WAIT) for future in futures] == list("defg")
    with shared.slots() as free:
        assert free == 4


def test_a_request_that_fails_to_start_leaves_the_budget_running(machine):
    shared = budget_module.Budget(2)

    class Odd:
        """An executor whose futures cannot be watched."""

        def __init__(self, lent=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def submit(self, function, *arguments):
            return self

        def add_done_callback(self, callback):
            raise RuntimeError("no callbacks here")

    with shared.gate(Odd) as pool:
        futures = [pool.submit(int, index, most=1) for index in range(5)]
        assert all(isinstance(future.exception(WAIT), RuntimeError) for future in futures)
    with shared.gate(ThreadPoolExecutor) as pool:  # the budget still starts what it is given
        assert pool.submit(int, 7).result(WAIT) == 7
    with shared.slots() as free:
        assert free == 2


def test_a_calls_slots_are_free_when_its_future_is_done(machine):
    calls, shared, seen = Calls(), budget_module.Budget(1), []
    registered = threading.Event()

    def then(_future):
        with shared.slots() as free:  # on a budget of one slot: the call's own
            seen.append(free)

    def broken(lent=None):
        assert registered.wait(WAIT)
        raise OSError("no process")

    # The callback is there before the call ends: it runs where the outcome is published.
    with shared.gate(lambda: ThreadPoolExecutor(1)) as pool:
        future = pool.submit(calls.run, "a")
        future.add_done_callback(then)
        calls.wait_started(1)
        calls.release("a")
        assert future.result(WAIT) == "a"
        until(lambda: seen == [1])
    with shared.gate(broken) as pool:
        future = pool.submit(calls.run, "never")
        future.add_done_callback(then)
        registered.set()
        assert isinstance(future.exception(WAIT), OSError)
        until(lambda: seen == [1, 1])

    # One executor with one thread for every call: the callback of a call that ended must
    # not hold that thread while it waits for the slot the next call runs on.
    def after_the_next(_future):
        calls.wait_started(3)  # "c" holds the slot, on the executor's one thread
        then(_future)

    with ThreadPoolExecutor(1) as executor, shared.gate(executor) as pool:
        first = pool.submit(calls.run, "b")
        first.add_done_callback(after_the_next)
        second = pool.submit(calls.run, "c")
        calls.wait_started(2)
        calls.release("b")
        assert first.result(WAIT) == "b"
        assert calls.wait_started(3)[2] == "c"
        calls.release("c")
        assert second.result(WAIT) == "c"
        until(lambda: seen == [1, 1, 1])


# --- what a call leaves behind, and threads or a line that fail ------------------------------


@pytest.mark.parametrize("report", ["read", "unreadable"])
def test_what_a_dead_worker_left_running_keeps_its_slots_until_it_is_gone(
    tmp_path, monkeypatch, machine, report
):
    if not hasattr(os, "killpg"):
        pytest.skip("no process groups here")
    if report == "unreadable":  # the group is the worker's own number: known from its handle

        def unreadable(self, cell):
            raise OSError("input/output error")

        monkeypatch.setattr(budget_module._Lent, "read", unreadable)
    monkeypatch.setattr(driver, "GROUP_WAIT_S", 0.2)
    monkeypatch.setattr(budget_module, "QUARANTINE_POLL_S", 0.05)
    monkeypatch.setattr(driver, "_worker", cases.leave_a_tool)
    (tmp_path / "tools").mkdir()
    shared, cancel = budget_module.Budget(1), threading.Event()
    try:
        with driver.library_pool(shared) as submit:
            dead = submit(ARCH, "dies", "NN", tmp_path, (), {})
            assert isinstance(dead.exception(WAIT), BrokenProcessPool)
        # The build has the library's outcome and its block has ended, while the tool its
        # worker started still runs: on the library's slot, which stays charged.
        (tool,) = [int(pid) for pid in os.listdir(tmp_path / "tools")]
        assert not gone([tool]) and shared.quarantined == 1 and shared._used == 1
        # A build that is cancelled meanwhile is not held up by that slot: the library it
        # could not start is withdrawn.
        cancelled = driver.library_pool(shared, cancelled=cancel.is_set)
        with pytest.raises(Cancelled), cancelled as submit:
            held_up = submit(ARCH, "next", "NN", tmp_path, (), {})
            cancel.set()
            assert wait_for([held_up], WAIT).done and held_up.cancelled()
        assert not gone([tool]) and shared.quarantined == 1
        with driver.library_pool(shared) as submit:
            waiting = submit(ARCH, "next", "NN", tmp_path, (), {})
            assert not wait_for([waiting], 0.5).done and not waiting.running()
            assert not gone([tool]) and shared.quarantined == 1
            (tmp_path / "end").touch()  # the tool ends: the slot is free, the library starts
            assert waiting.result(WAIT) == "next"
        assert shared.quarantined == 0
        until(lambda: gone([tool]))
    finally:
        (tmp_path / "end").touch()
    with shared.slots() as free:
        assert free == 1


def test_a_worker_its_executor_left_behind_is_ended_and_its_slot_comes_back(
    tmp_path, monkeypatch, machine
):
    from concurrent.futures import process

    if not hasattr(process, "_ExecutorManagerThread"):
        pytest.skip("this executor has no manager thread to fail")
    monkeypatch.setattr(driver, "_worker", cases.leave_a_tool)
    real, failing = threading.Thread.start, [1]

    def start(self):
        if failing and type(self).__name__ == "_ExecutorManagerThread":
            failing.clear()  # the worker is spawned by now; nothing will give it work
            raise RuntimeError("can't start new thread")
        real(self)

    monkeypatch.setattr(threading.Thread, "start", start)
    shared, before = budget_module.Budget(1), set(multiprocessing.active_children())
    with driver.library_pool(shared) as submit:
        stranded = submit(ARCH, "next", "NN", tmp_path, (), {})
        assert "can't start new thread" in str(stranded.exception(WAIT))
        # Its worker was ended and waited for through its own handle, so its exit is
        # confirmed and the slot is free: the next library runs on it.
        assert submit(ARCH, "next", "NN", tmp_path, (), {}).result(WAIT) == "next"
    assert not failing and shared.quarantined == 0
    # No worker is left to hold up the end of this process.
    assert set(multiprocessing.active_children()) <= before
    with shared.slots() as free:
        assert free == 1


def test_a_refused_group_query_confirms_nothing(monkeypatch):
    group = (1 << 22) + 1  # no process has this number

    def refuse(_group, _signal):
        raise PermissionError("not permitted")

    def none(_group, _signal):
        raise ProcessLookupError("no such process")

    monkeypatch.setattr(os, "killpg", refuse, raising=False)
    monkeypatch.setattr(driver, "_listed", lambda: False)
    assert driver._occupied(group)  # nowhere to look: not confirmed empty
    monkeypatch.setattr(driver, "_listed", lambda: True)
    monkeypatch.setattr(driver, "_running", lambda _group: True)
    assert driver._occupied(group)
    monkeypatch.setattr(driver, "_running", lambda _group: False)
    assert not driver._occupied(group)  # /proc lists no process of the group that runs
    monkeypatch.setattr(driver, "_running", lambda _group: True)
    monkeypatch.setattr(os, "killpg", none)
    assert not driver._occupied(group)  # the kernel's word needs nothing else
    monkeypatch.undo()
    # A process that has ended and waits to be collected runs nothing; this one runs.
    assert driver._listed() is os.path.exists("/proc/self")
    if driver._listed():
        assert driver._running(os.getpgid(0)) and not driver._running(group)


@pytest.mark.parametrize("fate", ["gone", "lost"])
def test_a_callback_that_waits_for_slots_cannot_hold_a_quarantined_slot(machine, monkeypatch, fate):
    monkeypatch.setattr(budget_module, "QUARANTINE_POLL_S", 0.01)
    monkeypatch.setattr(budget_module, "QUARANTINE_S", 1000.0 if fate == "gone" else 1.0)
    calls, shared, ended, seen = Calls(), budget_module.Budget(1), threading.Event(), []

    class Leaves(ThreadPoolExecutor):
        """An executor whose call leaves something running until ``ended`` is set."""

        def __init__(self):
            super().__init__(1)

        def left(self):
            return ended.is_set

    def then(_future):  # on the call's thread, as its outcome is published
        try:
            with shared.slots() as free:  # the one slot, which is quarantined
                seen.append(free)
        except RuntimeError as error:
            seen.append(str(error))

    with shared.gate(Leaves) as pool:
        future = pool.submit(calls.run, "a")
        future.add_done_callback(then)
        calls.wait_started(1)
        calls.release("a")
        assert future.result(WAIT) == "a"
    if fate == "gone":
        until(lambda: len(shared._claims) == 1)  # the callback waits for the slot
        assert seen == [] and shared.quarantined == 1
        ended.set()  # what the call left is gone: the slot is free, the callback has it
        until(lambda: seen == [1])
        assert shared.quarantined == 0
    else:  # nothing confirms it: the slot is lost, and the callback's request fails
        until(lambda: seen)
        assert "could not be confirmed" in seen[0] and shared.quarantined == 1


def test_a_callback_of_one_withdrawn_call_cannot_keep_another_from_being_cancelled(machine):
    calls, shared, seen = Calls(), budget_module.Budget(1), []
    with shared.gate(lambda: ThreadPoolExecutor(1)) as pool:
        running = pool.submit(calls.run, "running")
        calls.wait_started(1)
        first = pool.submit(calls.run, "first")
        second = pool.submit(calls.run, "second")
        # Once the first is cancelled its callback waits for the second, withdrawn with it.
        first.add_done_callback(lambda _future: seen.append(wait_for([second], WAIT).done))
        pool.withdraw()
        assert first.cancelled() and second.cancelled() and seen == [{second}]
        # The gate takes no more: a call submitted after that is cancelled too.
        late = pool.submit(calls.run, "late")
        assert wait_for([late], WAIT).done and late.cancelled()
        calls.release("running")
        assert running.result(WAIT) == "running"
    assert calls.started == ["running"]
    with shared.slots() as free:
        assert free == 1


def test_a_probe_answers_through_a_file_and_leaves_no_half_message(machine):
    size = 1 << 20
    with pytest.raises(coverage.ProbeDied), discovery.Probes(2) as pool:
        # Its process would end between the two parts of a large message: the answer goes
        # through the pool's journal directory, and what the executor carries is small.
        assert pool.result(pool.submit(probe_cases.answers, size)) == "x" * size
        assert sorted(name.rpartition(".")[2] for name in os.listdir(pool.journals)) == [
            "jsonl",
            "results",
        ]
        # A process that ends while it writes its answer: the pool stops, and returns.
        pool.result(pool.submit(probe_cases.dies_answering, size))
    assert not os.path.exists(pool.journals)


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


def test_a_library_worker_that_cannot_lead_or_report_its_group_fails_at_start(monkeypatch):
    led, reported, ran = [], [], []
    monkeypatch.setattr(os, "setpgid", lambda pid, group: led.append((pid, group)), raising=False)
    # In this process, as a test's pool of threads runs it: no group is asked for.
    driver._start_worker(None, ran.append, ("first",), reported.append)
    assert (led, reported, ran) == ([], [], ["first"])
    # In a worker process: it leads a group and reports it before anything else.
    monkeypatch.setattr(multiprocessing, "parent_process", lambda: object())
    driver._start_worker(None, ran.append, ("second",), reported.append)
    assert (led, reported, ran) == ([(0, 0)], [os.getpid()], ["first", "second"])
    driver._start_worker(None, ran.append, ("third",))  # not a library pool's: none either
    assert len(led) == 1 and ran == ["first", "second", "third"]

    def refuse(pid, group):
        raise PermissionError("not allowed")

    monkeypatch.setattr(os, "setpgid", refuse)
    with pytest.raises(PermissionError):
        driver._start_worker(None, ran.append, ("never",), reported.append)
    monkeypatch.setattr(os, "setpgid", lambda pid, group: None)
    with pytest.raises(OSError, match="no file to report"):
        driver._start_worker(None, ran.append, ("never",), driver._unreported)
    # Nothing of the library ran in a worker that failed there.
    assert reported == [os.getpid()] and ran == ["first", "second", "third"]


def test_slots_nothing_confirms_free_are_lost_after_a_bound(machine, monkeypatch):
    monkeypatch.setattr(budget_module, "QUARANTINE_POLL_S", 0.01)
    monkeypatch.setattr(budget_module, "QUARANTINE_S", 2.0)
    calls, shared, asked = Calls(), budget_module.Budget(1), []

    class Leaves(ThreadPoolExecutor):
        """An executor whose call leaves something running that never ends."""

        def __init__(self):
            super().__init__(1)

        def left(self):
            def nothing_left():
                asked.append(1)
                return False

            return nothing_left

    with shared.gate(Leaves) as pool:
        assert pool.submit(int, 7).result(WAIT) == 7  # published, and its block ends
    assert shared.quarantined == 1
    with shared.gate(lambda: ThreadPoolExecutor(1)) as pool:
        waiting = pool.submit(calls.run, "next")
        # The slot is asked about and not given out. After the bound it is lost, and the
        # request that can then never start fails instead of waiting for ever.
        assert "could not be confirmed" in str(waiting.exception(WAIT))
    assert asked and calls.started == [] and shared.quarantined == 1


def test_a_call_whose_executor_does_not_close_fails_and_keeps_its_slots(machine):
    calls, shared = Calls(), budget_module.Budget(3)

    class Stuck(ThreadPoolExecutor):
        def __init__(self):
            super().__init__(1)

        def __exit__(self, *details):
            super().__exit__(*details)
            raise OSError("the worker did not end")

    class Unstarted(Stuck):
        """An executor that has a worker but no thread to manage it: nothing closes it."""

        def submit(self, function, *arguments):
            raise RuntimeError("can't start new thread")

    with shared.gate(Stuck) as pool:
        future = pool.submit(calls.run, "a")
        calls.wait_started(1)
        wide = pool.submit(int, 1, slots=3)  # waits for every slot
        calls.release("a")
        # Not its result: nothing confirms that what it ran has ended.
        assert isinstance(future.exception(WAIT), OSError)
        # The request that could never start now fails instead of waiting for ever.
        assert "could not be confirmed" in str(wide.exception(WAIT))
        # A call that failed by itself fails with its own error; the close comes second.
        own = pool.submit(calls.run, "b", ValueError("its own"))
        calls.release("b")
        error = own.exception(WAIT)
        assert isinstance(error, ValueError) and isinstance(error.__context__, OSError)
    with shared.gate(Unstarted) as pool:  # the first error is the one read here too
        assert "can't start new thread" in str(pool.submit(int, 7).exception(WAIT))
    # None of the three slots is given out again, and a request that cannot fit is refused.
    until(lambda: shared._lost == 3)
    assert shared.quarantined == 3
    with pytest.raises(RuntimeError, match="could not be confirmed"), shared.slots():
        pass
    with shared.gate(lambda: ThreadPoolExecutor(1)) as pool:
        with pytest.raises(RuntimeError, match="could not be confirmed"):
            pool.submit(int, 1)


def test_a_call_nothing_watches_holds_its_slot_until_it_has_ended(machine):
    calls, shared = Calls(), budget_module.Budget(1)

    def refuse(_callback):
        raise RuntimeError("no callbacks here")

    class Unwatched(ThreadPoolExecutor):
        def submit(self, function, *arguments):
            inner = super().submit(function, *arguments)
            inner.add_done_callback = refuse
            return inner

    with Unwatched(1) as executor, shared.gate(executor) as pool:
        future = pool.submit(calls.run, "a")
        calls.wait_started(1)
        # It was submitted all the same: while it runs its slot is held and it has no outcome.
        assert not wait_for([future], 0.3).done and shared._used == 1
        calls.release("a")
        assert isinstance(future.exception(WAIT), RuntimeError)
    with shared.slots() as free:
        assert free == 1


@pytest.mark.parametrize("thread", ["kintsugi-budget", "kintsugi-budget-call"])
def test_a_request_whose_threads_cannot_start_is_not_made(machine, monkeypatch, thread):
    calls, shared, real, failing = Calls(), budget_module.Budget(1), threading.Thread.start, [1]

    def start(self):
        if failing and self.name == thread:
            failing.clear()
            raise RuntimeError("can't start new thread")
        real(self)

    monkeypatch.setattr(threading.Thread, "start", start)
    with shared.gate(lambda: ThreadPoolExecutor(1)) as pool:
        with pytest.raises(RuntimeError, match="can't start new thread"):
            pool.submit(calls.run, "refused")  # its own thread, or the starter's
        made = pool.submit(calls.run, "made")  # the refused one is gone: one call starts
        calls.wait_started(1)
        calls.release("made", "refused")
        assert made.result(WAIT) == "made"
    assert calls.started == ["made"]
    with shared.slots() as free:
        assert free == 1


def test_a_request_is_refused_in_one_step_while_another_arrives(machine, monkeypatch):
    calls, shared, real = Calls(), budget_module.Budget(1), threading.Thread.start
    failing, arrive, arrived, seen, made = [1], threading.Event(), threading.Event(), {}, []

    def start(self):
        if failing and self.name == "kintsugi-budget":
            failing.clear()
            # The request that is about to be refused is in the line. Another arrives now:
            # it is not made, and finds no line to start, before this one is out again.
            arrive.set()
            seen["line held"] = shared._lock.locked()
            seen["made meanwhile"] = arrived.wait(0.5)
            raise RuntimeError("can't start new thread")
        real(self)

    monkeypatch.setattr(threading.Thread, "start", start)
    with shared.gate(lambda: ThreadPoolExecutor(1)) as pool:

        def another():
            assert arrive.wait(WAIT)
            made.append(pool.submit(calls.run, "made"))
            arrived.set()

        other = threading.Thread(target=another)
        other.start()
        with pytest.raises(RuntimeError, match="can't start new thread"):
            pool.submit(calls.run, "refused")
        other.join(WAIT)
        assert seen == {"line held": True, "made meanwhile": False} and len(made) == 1
        calls.wait_started(1)
        calls.release("made", "refused")
        assert made[0].result(WAIT) == "made"
    assert calls.started == ["made"]  # the refused request never ran
    with shared.slots() as free:
        assert free == 1


def test_a_line_that_cannot_be_read_fails_what_waits_and_the_next_request_starts(machine):
    calls, shared = Calls(), budget_module.Budget(1)
    real, failing = shared._next, []

    def flaky():
        if failing:
            raise failing.pop()
        return real()

    shared._next = flaky
    with shared.gate(lambda: ThreadPoolExecutor(1)) as pool:
        first = pool.submit(calls.run, "a")
        calls.wait_started(1)
        until(lambda: shared._starter is None)  # nothing waits: the starter has ended
        failing.append(RuntimeError("the line cannot be read"))
        waiting = pool.submit(calls.run, "b")
        assert isinstance(waiting.exception(WAIT), RuntimeError)  # not left waiting
        assert shared._used == 1  # nothing was charged for it
        later = pool.submit(calls.run, "c")  # the next request gets a starter
        calls.release("a", "c")
        assert first.result(WAIT) == "a" and later.result(WAIT) == "c"
    assert calls.started == ["a", "c"]
    with shared.slots() as free:
        assert free == 1


def test_a_call_ends_on_its_own_thread_and_a_waiting_callback_holds_up_no_other(
    machine, monkeypatch
):
    calls, shared, seen, real = Calls(), budget_module.Budget(1), [], threading.Thread.start
    started = []

    def start(self):
        started.append(self.name)
        real(self)

    def then(_future):
        calls.wait_started(2)  # "b" holds the one slot by now
        seen.append(threading.current_thread())
        with shared.slots() as free:  # waits for the slot "b" frees when it ends
            seen.append(free)

    monkeypatch.setattr(threading.Thread, "start", start)
    with ThreadPoolExecutor(2) as executor, shared.gate(executor) as pool:
        first = pool.submit(calls.run, "a")
        first.add_done_callback(then)
        second = pool.submit(calls.run, "b")
        second.add_done_callback(lambda _future: seen.append(threading.current_thread()))
        calls.wait_started(1)
        assert started.count("kintsugi-budget-call") == 2  # each call has its thread already
        del started[:]
        calls.release("a")
        assert first.result(WAIT) == "a" and calls.wait_started(2)[1] == "b"
        calls.release("b")
        # The end of "b" is not held up by the callback of "a", which waits for its slot.
        assert second.result(WAIT) == "b"
        until(lambda: len(seen) == 3)
    ended = [found for found in seen if isinstance(found, threading.Thread)]
    assert len(ended) == 2 and ended[0] is not ended[1] and 1 in seen
    assert {found.name for found in ended} == {"kintsugi-budget-call"}
    # No call needed a thread when it ended: at most a starter for the callback's request
    # and a thread of the executor's.
    assert "kintsugi-budget-call" not in started
    assert all(name.startswith(("kintsugi-budget", "ThreadPoolExecutor")) for name in started)
    with shared.slots() as free:
        assert free == 1


def test_a_wait_for_a_slot_can_be_cancelled(machine):
    shared, stop, outcome = budget_module.Budget(2), threading.Event(), []

    def probing():
        try:
            with shared.slots(cancelled=stop.is_set):
                outcome.append("held")
        except Cancelled:
            outcome.append("cancelled")

    with shared.slots() as held:
        assert held == 2
        thread = threading.Thread(target=probing)
        thread.start()
        until(lambda: len(shared._claims) == 1)  # it waits
        stop.set()
        thread.join(WAIT)
        assert outcome == ["cancelled"] and shared._claims == []
    # Cancelled already: nothing is asked for, although every slot is free.
    with pytest.raises(Cancelled):
        with shared.slots(cancelled=stop.is_set):
            outcome.append("held")
    assert outcome == ["cancelled"] and shared._used == 0
    with shared.slots(cancelled=threading.Event().is_set) as free:
        assert free == 2


def test_the_entry_points_raise_the_descriptor_limit_to_what_the_cpus_need(monkeypatch):
    resource = pytest.importorskip("resource")
    limits, raised = {}, []
    monkeypatch.setattr(resource, "getrlimit", lambda _which: limits["now"])
    monkeypatch.setattr(resource, "setrlimit", lambda _which, value: raised.append(value))
    monkeypatch.setattr(budget_module, "_available", lambda: 512)
    needed = budget_module.RESERVED_FILES + 512 * budget_module.WORKER_FILES
    unlimited = resource.RLIM_INFINITY
    for now, expected in (
        ((1024, 1 << 20), [(needed, 1 << 20)]),  # what a worker on each of 512 CPUs holds open
        ((1024, 4096), [(4096, 4096)]),  # the hard limit at most
        ((1024, unlimited), [(needed, unlimited)]),
        ((needed, 1 << 20), []),  # enough already
        ((unlimited, unlimited), []),
    ):
        limits["now"] = now
        raised.clear()
        budget_module.raise_file_limit()
        assert raised == expected, now
    # The rule is the same: under the raised limit the descriptors allow every CPU a worker.
    limits["now"] = (needed, 1 << 20)
    assert budget_module._files() == 512
    limits["now"] = (1024, 1 << 20)
    assert budget_module._files() == 112

    def refused(_which, _value):
        raise ValueError("not allowed")

    monkeypatch.setattr(resource, "setrlimit", refused)
    budget_module.raise_file_limit()  # a limit that cannot be raised stays as it is


# --- a helper pool that grows ----------------------------------------------------------------


def view(certificates):
    return [(c.legal, c.reasons, c.state, c.digest, c.genome) for c in certificates]


def test_a_pool_that_grows_derives_what_a_library_without_helpers_derives():
    batches = [
        [{"x": x, "sleep": 0.01 if x < 6 else 0.0} for x in range(1, 25)],
        [{"x": x} for x in range(20, 45)] + [{"x": 4}, {"x": 9}],
        [{"x": x} for x in range(40, 70)] + [{"x": 11, "twin": True}],
    ]
    plain = helper_cases.stub_oracle()
    expected = [view(plain.derive_many(batch)) for batch in batches]
    lent = {"now": 0}
    pool = helpers.HelperPool(4, allowed=lambda: lent["now"])
    try:
        shared = helper_cases.stub_oracle()
        shared.use_helpers(pool)
        found = [view(shared.derive_many(batches[0]))]
        assert pool.report()["helpers"] == []  # lent nothing yet: derived in this process
        lent["now"] = 2
        found.append(view(shared.derive_many(batches[1])))
        assert len(pool.report()["helpers"]) == 2
        lent["now"] = 9  # more than the pool may ever run
        found.append(view(shared.derive_many(batches[2])))
        assert len(pool.report()["helpers"]) == 4
        lent["now"] = 0
        assert pool.grow() == 4  # none stops before the pool closes
    finally:
        report = pool.close()
    assert found == expected
    assert (shared.derived, shared.codegens) == (plain.derived, plain.codegens)
    assert list(shared.cache) == list(plain.cache)
    # The late helpers were set up from the library's toolchain and ISA data (the stub
    # refuses to derive otherwise), and helpers derived: such a certificate has no Solution.
    assert any(c.legal and c.solution is None for c in shared.cache.values())
    assert report["clean"] and report["expected"] == 4 and report["failed"] is None
    assert [row["exit"] for row in report["helpers"]] == [0, 0, 0, 0]


def test_the_stub_harness_derives_the_same_record_on_a_pool_that_grows():
    batches = harness.stub_batches()
    expected = harness.derivation_record(harness.StubOracle("stub", {"x": 1}), batches)
    grows = iter([0, 1, 1, 3])
    pool = helpers.HelperPool(3, allowed=lambda: next(grows, 3))
    try:
        shared = cases.Oracle("stub", {"x": 1})
        shared.use_helpers(pool)
        assert harness.derivation_record(shared, batches) == expected
    finally:
        report = pool.close()
    assert report["clean"] and report["expected"] == len(report["helpers"]) == 3


def test_a_late_helper_is_given_the_latest_install_of_each_name():
    lent = {"now": 1}
    with helpers.HelperPool(3, allowed=lambda: lent["now"]) as pool:
        pool.install("echo", helper_cases.echo, 2)
        pool.install("other", helper_cases.echo, 10)
        assert pool.report()["helpers"] == []  # a pool that grows starts none by itself
        assert pool.grow() == 1
        first = pool.map("echo", range(6))
        pool.install("echo", helper_cases.echo, 5)  # again: only this one counts from now
        lent["now"] = 3
        assert pool.grow() == 3
        echoed = pool.map("echo", range(30))
        other = pool.map("other", range(30))
        pids = {row["pid"] for row in pool.report()["helpers"]}
    assert [value for value, _ in first] == [2 * value for value in range(6)]
    assert [value for value, _ in echoed] == [5 * value for value in range(30)]
    assert [value for value, _ in other] == [10 * value for value in range(30)]
    # every helper took part, the two that started after the installs included
    assert len(pids) == 3 and {pid for _, pid in echoed} == {pid for _, pid in other} == pids


def test_helpers_outlive_the_thread_that_started_them():
    pool, started = helpers.HelperPool(2), []

    def start():
        pool.install("divide", cases.divide, 12)  # a pool of a fixed size starts its helpers
        started.append(len(pool.report()["helpers"]))

    thread = threading.Thread(target=start)
    thread.start()
    thread.join(WAIT)
    try:
        assert not thread.is_alive() and started == [2]
        # A helper watches its owner process, not the thread that started it: both are
        # alive after that thread has ended, and compute.
        assert pool.map("divide", [1, 2, 3, 4, 6, 12]) == [12, 6, 4, 3, 2, 1]
    finally:
        report = pool.close()
    assert report["clean"] and [row["exit"] for row in report["helpers"]] == [0, 0]


def test_a_pool_without_a_helper_computes_in_its_owner_or_refuses():
    pool = helpers.HelperPool(2, allowed=lambda: 0)
    pool.install("echo", helper_cases.echo, 3)
    assert pool.grow() == 0
    assert pool.map("echo", range(5), local=lambda value: 3 * value) == [0, 3, 6, 9, 12]
    with pytest.raises(helpers.HelperError, match="no helper is running"):
        pool.map("echo", range(5))
    assert pool.map("echo", [7], local=lambda value: 3 * value) == [21]  # still usable
    assert pool.close() == {"expected": 0, "helpers": [], "failed": None, "clean": True}


def test_the_audit_of_a_pool_that_grew_lists_the_helpers_that_started(tmp_path):
    owner = guard.LibraryFree(allowed_roots=[tmp_path], log_path=tmp_path / "audit" / "a_NN.json")
    summary = {"file": str(owner.log_path), "violations": 0, "library_free": True}
    note = tmp_path / "note.txt"
    note.write_text("abc")

    def size(path):
        return len(Path(path).read_bytes())

    lent = {"now": 0}
    pool = helpers.HelperPool(3, guard=owner, allowed=lambda: lent["now"])
    pool.install("size", helper_cases.reader)
    assert pool.map("size", [str(note)] * 3, local=size) == [3, 3, 3]
    assert not (tmp_path / "audit").exists()
    lent["now"] = 2
    assert pool.grow() == 2
    assert pool.map("size", [str(note)] * 8, local=size) == [3] * 8
    report = pool.close()
    assert report["expected"] == 2 and report["clean"] and report["failed"] is None
    names = sorted(path.name for path in (tmp_path / "audit").iterdir())
    assert names == ["a_NN.helper-1.json", "a_NN.helper-2.json"]
    audit = helpers.fold(dict(summary), report)
    assert audit["helpers_expected"] == 2 and helpers.unaccounted(audit) is None


@pytest.mark.parametrize("what", ["process", "pipe"])
def test_a_helper_that_does_not_start_fails_the_pool_which_is_not_clean(monkeypatch, what):
    spawn, made = multiprocessing.get_context("spawn"), []

    class Context:
        @staticmethod
        def Pipe():
            if what == "pipe" and made:
                raise OSError("no more descriptors")
            return spawn.Pipe()

        @staticmethod
        def Process(**options):
            process = spawn.Process(**options)
            if what == "process" and made:  # the second helper

                def refuse():
                    raise OSError("no more processes")

                process.start = refuse
            made.append(process)
            return process

    monkeypatch.setattr(multiprocessing, "get_context", lambda _method: Context)
    lent = {"now": 1}
    pool = helpers.HelperPool(4, allowed=lambda: lent["now"])
    pool.install("echo", helper_cases.echo, 2)
    assert pool.grow() == 1
    lent["now"] = 3
    with pytest.raises(helpers.HelperError, match="helper 2 did not start: no more "):
        pool.grow()
    with pytest.raises(helpers.HelperError, match="takes no more work"):
        pool.map("echo", [1, 2], local=lambda value: value)
    report = pool.close()
    # Two were tried, the third was not, the fourth was never allowed: the one that started
    # is audited, and the pool is not clean.
    assert report["expected"] == 2 and [row["exit"] for row in report["helpers"]] == [0]
    assert "helper 2 did not start" in report["failed"] and report["clean"] is False
    audit = helpers.fold({"violations": 0, "library_free": True}, report)
    assert audit["library_free"] is False and audit["helpers_expected"] == 2
    # The process object of a helper that was joined is closed; its pid is kept.
    with pytest.raises(ValueError, match="closed"):
        pool._helpers[0].process.is_alive()
    assert report["helpers"][0]["pid"] == pool._helpers[0].pid
    # A pool of a fixed size whose helpers cannot start, before anything is installed.
    fixed = helpers.HelperPool(2)
    with pytest.raises(helpers.HelperError, match="helper 1 did not start"):
        fixed.grow()
    assert fixed.close() == {
        "expected": 2,
        "helpers": [],
        "failed": fixed.report()["failed"],
        "clean": False,
    }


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


def test_a_call_that_fails_everywhere_fails_with_the_owners_own_error():
    with helpers.HelperPool(2) as pool:
        pool.install("divide", cases.divide, 12)
        # The first argument goes to a helper, where it raises; the owner then computes it
        # itself and fails as it does without helpers: no helper is named in its error.
        with pytest.raises(ZeroDivisionError) as failure:
            pool.map("divide", [0, 1, 2, 3, 4, 6], local=lambda divisor: 12 // divisor)
        assert "helper" not in str(failure.value)
        with pytest.raises(helpers.HelperError, match="takes no more work"):
            pool.map("divide", [1, 2], local=lambda divisor: 12 // divisor)
    report = pool.report()
    # The helper that reported it is in the pool's report, and ended cleanly.
    assert "failed: ZeroDivisionError" in report["failed"] and report["clean"]
    assert report["failed"].startswith("helper ")
    # Two arguments fail, each in its own way: the error is the first one's, as when one
    # process computes them in order, although the owner starts with the last.
    with helpers.HelperPool(2) as pool:
        pool.install("divide", cases.divide, 12)
        with pytest.raises(ZeroDivisionError):
            pool.map("divide", [1, 0, 2, 3, 4, 6, "x"], local=lambda divisor: 12 // divisor)
    with helpers.HelperPool(1, allowed=lambda: 0) as pool:
        pool.install("divide", cases.divide, 12)
        with pytest.raises(ZeroDivisionError):
            pool.map("divide", [1, 0, 2, "x"], local=lambda divisor: 12 // divisor)
    # Without a function of its own the owner has only the helper's word.
    with helpers.HelperPool(1) as pool:
        pool.install("divide", cases.divide, 12)
        with pytest.raises(helpers.HelperError, match="helper 1 .* failed: ZeroDivisionError"):
            pool.map("divide", [0, 1])


def test_a_derivation_batch_that_fails_leaves_what_it_leaves_without_helpers():
    good = [{"a": 1, "b": b, "pad": 0} for b in range(1, 7)]
    poisons = ((harness.RAISE, RuntimeError), (cases.EXIT, SystemExit))
    # Two helpers, and a pool that may start two and has been lent none.
    for (poison, error), lent in ((p, n) for p in poisons for n in (None, 0)):
        bad = {"a": poison, "b": 1, "pad": 0}
        for batch in ([bad] + good, good + [bad], good[:3] + [bad] + good[3:]):
            alone = cases.Oracle(ARCH, {"label": "a", "layout": "NN"})
            with pytest.raises(error) as serial:
                alone.derive_many(batch)
            allowed = None if lent is None else (lambda: lent)
            with helpers.HelperPool(2, allowed=allowed) as pool:
                shared = cases.Oracle(ARCH, {"label": "a", "layout": "NN"})
                shared.use_helpers(pool)
                with pytest.raises(error) as failure:
                    shared.derive_many(batch)
            # The generator's own error, whoever was given the candidate, with the count of
            # the derivations up to it and the certificates before it: those of one process.
            assert type(failure.value) is type(serial.value) is error, (poison, batch)
            assert str(failure.value) == str(serial.value)
            assert (shared.derived, shared.codegens) == (alone.derived, alone.codegens)
            assert alone.derived == batch.index(bad) + 1 and list(shared.cache) == list(alone.cache)


# --- scoring on a pool that grows ------------------------------------------------------------

TILES = [1, 9, 2, 14, 3, 6, 20, 5, 11, 4, 8, 17, 0, 13, 7, 12, 10, 15, 16, 19, 18, 21, 22]


@pytest.fixture
def every_request(monkeypatch):
    """Split every request, in blocks of about forty pairs."""
    monkeypatch.setattr(score_helpers, "SPLIT_PAIRS", 0)
    monkeypatch.setattr(score_helpers, "SPLIT_SIZES", 0)
    monkeypatch.setattr(score_helpers, "MIN_BLOCK_PAIRS", 40)


def scored(synthesis, between=lambda: None):
    """What scoring four successive requests leaves behind: each one's arrays and launchable
    pairs, then the refusal counts in the order their reasons first appeared, the launch
    counts, the sizes seen in their order and the scorer's call count. ``between`` runs
    after each request."""
    kernels = score_cases.kernels(TILES)
    requests = [
        (kernels, score_cases.sizes(37)),
        (kernels[5:], score_cases.sizes(11, offset=4)),
        (kernels[::-1], score_cases.sizes(37)),
        (kernels[3:], score_cases.sizes(50, offset=2)),
    ]
    arrays = []
    for chosen, sizes in requests:
        found = synthesis._utility(chosen, sizes)
        arrays.append((*found, synthesis._launchable(found[1])))
        between()
    kept = (
        list(synthesis.refusals.items()),
        dict(synthesis.launch["kernel_sizes"]),
        list(synthesis.observed),
        synthesis.scorer.calls,
    )
    return arrays, kept


def same_arrays(left, right):
    return len(left) == len(right) and all(
        a.dtype == b.dtype and a.shape == b.shape and np.array_equal(a, b)
        for a, b in zip(left, right)
    )


def test_scoring_is_the_same_on_a_pool_that_grows_between_requests(every_request):
    expected, kept = scored(score_cases.StubSynthesis())
    lent = {"now": 0}
    pool = helpers.HelperPool(4, allowed=lambda: lent["now"])
    started = []

    def lend_more():
        started.append(len(pool.report()["helpers"]))
        lent["now"] += 2

    try:
        found, found_kept = scored(score_cases.StubSynthesis(pool), lend_more)
    finally:
        report = pool.close()
    assert all(same_arrays(a, b) for a, b in zip(found, expected))
    assert found_kept == kept  # counts, and the order reasons and sizes first appeared in
    # in this process first, then on two helpers, then on four: the blocks follow the pool
    assert started == [0, 2, 4, 4]
    assert report["clean"] and report["expected"] == 4 and report["failed"] is None


def test_a_scoring_request_that_fails_fails_as_it_does_in_one_piece(every_request):
    kernels = score_cases.kernels(TILES[:9] + [cases.FAIL] + TILES[9:])
    sizes = score_cases.sizes(37)

    def failed(pool):
        synthesis = score_cases.StubSynthesis(pool, cases.FailingScorer)
        with pytest.raises(RuntimeError, match="the ranking failed") as failure:
            synthesis._utility(kernels, sizes)
        kept = dict(synthesis.refusals), dict(synthesis.launch["kernel_sizes"])
        return type(failure.value), str(failure.value), synthesis.scorer.calls, kept

    alone = failed(None)
    with helpers.HelperPool(2) as pool:
        # The scorer's own error and the calls of the kernels ranked before it, whichever
        # process was given the block: no helper is named, and no count of a block is kept.
        assert failed(pool) == alone
    assert alone[0] is RuntimeError and alone[2] == 9 * len(sizes)


def test_a_selection_step_that_fails_fails_as_its_trials_do_in_one_process(every_request):
    kernels = score_cases.kernels(TILES[:9] + [cases.FAIL] + TILES[9:])
    sizes = score_cases.sizes(40)
    rng = np.random.default_rng(3)
    admitted = rng.random((len(kernels), len(sizes))) < 0.5
    order = ([dict(kernel.state) for kernel in kernels], sizes, admitted)
    efficiency = rng.random(admitted.shape)
    candidates = list(range(1, len(kernels)))

    def failed(pool):
        scorer = cases.FailingScorer("stub", {"Type": "stub"})
        trials = score_helpers.Trials(pool, scorer, order, efficiency)
        with pytest.raises(RuntimeError, match="the ranking failed") as failure:
            list(trials.served([0], candidates))
        return type(failure.value), str(failure.value), scorer.calls

    alone = failed(None)
    with helpers.HelperPool(2) as pool:
        assert failed(pool) == alone
    assert alone[0] is RuntimeError and alone[2] == 9 * len(sizes)  # the ninth trial fails


def fallback(pool):
    """A fallback selection over kernels Origami rejects: several greedy steps."""
    rng = np.random.default_rng(7)
    stub = score_cases.StubSynthesis(pool)
    stub.kernels = score_cases.kernels(TILES)
    stub.train = score_cases.sizes(60)
    shape = (len(stub.kernels), len(stub.train))
    stub.lat = np.full(shape, np.inf)
    stub.lat[:, :6] = rng.random((shape[0], 6))  # the sizes Origami does score
    stub.adm = rng.random(shape) < 0.4
    efficiency = np.where(stub.adm, rng.random(shape), 0.0)
    chosen, _, trace, served = stub.choose_fallback(list(range(shape[0])), efficiency)
    return chosen, trace, served


def test_the_fallback_selection_is_the_same_on_a_pool_that_grows_between_steps(every_request):
    chosen, trace, served = fallback(None)
    assert len(chosen) > 3
    # A step of the selection asks once how many helpers may run: none for the first, then
    # one, then three. The trial function is installed once, at the first step with a helper.
    grows = iter([0, 1])
    pool = helpers.HelperPool(3, allowed=lambda: next(grows, 3))
    try:
        found = fallback(pool)
    finally:
        report = pool.close()
    assert found[0] == chosen and found[1] == trace and np.array_equal(found[2], served)
    assert report["clean"] and report["expected"] == 3 and report["failed"] is None


# --- a library's worker ----------------------------------------------------------------------


def stub_synthesis(monkeypatch, seen):
    """Replace ``synth.synthesize`` with one that derives a stub batch through its helpers."""
    from kintsugi.advisor.zeroshot import synth

    def synthesize(arch, label, layout, out_dir, *, progress, **options):
        seen.append(options)
        shared = helper_cases.stub_oracle()
        if "helpers" in options:
            shared.use_helpers(options["helpers"])
        found = shared.derive_many([{"x": x} for x in range(1, 30)])
        progress("derived")
        return {"type": label, "layout": layout, "outcome": "accepted", "digests": view(found)}

    monkeypatch.setattr(synth, "synthesize", synthesize)


def test_a_spare_library_runs_the_helpers_it_is_lent_and_has_the_plain_audit_with_none(
    tmp_path, monkeypatch
):
    seen = []
    stub_synthesis(monkeypatch, seen)
    out = tmp_path / "job"
    plain = driver._worker("stub", "a->a/a", "NN", str(out), [], {})
    assert "helpers" not in seen[0]
    # Lent nothing: a pool without a helper, the record and the audit of a library alone.
    monkeypatch.setitem(budget_module._WORKER, "lent", lambda: 0)
    alone = driver._worker("stub", "a->a/a", "NT", str(out), [], {"helpers": driver.SPARE})
    assert isinstance(seen[1]["helpers"], helpers.HelperPool)
    assert alone["outcome"] == "accepted" and alone["digests"] == plain["digests"]
    assert sorted(alone["library_free_audit"]) == sorted(plain["library_free_audit"])
    assert sorted(alone["written"]) == sorted(n.replace("NN", "NT") for n in plain["written"])
    names = sorted(path.name for path in (out / "audit").iterdir())
    assert names == ["a_a_a_NN.json", "a_a_a_NT.json"]
    # Lent two: they derive beside the worker and are in its audit.
    monkeypatch.setitem(budget_module._WORKER, "lent", lambda: 2)
    record = driver._worker("stub", "a->a/a", "TN", str(out), [], {"helpers": driver.SPARE})
    audit = record["library_free_audit"]
    assert record["outcome"] == "accepted" and record["digests"] == plain["digests"]
    assert audit["helpers_expected"] == 2 and audit["helpers_failed"] is None
    assert [row["exit"] for row in audit["helpers"]] == [0, 0] and audit["library_free"] is True
    assert helpers.unaccounted(audit) is None
    assert sum(".helper-" in name for name in record["written"]) == 2
    # Lent more than a library can use: it runs the most a library is lent.
    monkeypatch.setitem(budget_module._WORKER, "lent", lambda: 99)
    record = driver._worker("stub", "a->a/a", "TT", str(out), [], {"helpers": driver.SPARE})
    assert record["library_free_audit"]["helpers_expected"] == driver.SPARE_MOST
    assert record["digests"] == plain["digests"]


# --- jobs on real library workers and helpers ------------------------------------------------

LABELS = ("a", "b")  # eight libraries


def job(tmp_path, monkeypatch, name, shared, mode=0, steering=None, labels=LABELS, **options):
    """A job of the stub libraries of ``labels`` on the budget ``shared``, each library in a
    worker process of its own with the helpers of ``mode`` (``build_all``'s ``helpers``)."""
    harness.install(monkeypatch, labels)
    monkeypatch.setattr(driver, "_worker", cases.worker)
    monkeypatch.setenv(cases.STUB, json.dumps(steering or {}))
    return driver.build_all(
        harness.ARCH,
        tmp_path / name / "job",
        helpers=mode,
        budget=shared,
        progress=lambda _message: None,
        attestation=lambda: GUARDED,
        **options,
    )


def without_helpers(found):
    """``harness.comparable`` of a job without what says how many helpers each library ran:
    the helper rows of its audits, and the helper audit files among the files written and
    frozen. Returns it with those rows, by record."""
    found, rows = copy.deepcopy(found), {}
    for name, document in found.items():
        audit = document.get("library_free_audit") if isinstance(document, dict) else None
        if audit and "helpers" in audit:
            rows[name] = [audit.pop(key) for key in ("helpers_expected", "helpers")]
            rows[name].append(audit.pop("helpers_failed"))
    for name, part in (
        ("result", "written"),
        ("zero-shot-job.json", "written"),
        ("freeze.json", "records"),
    ):
        if part in found.get(name, {}):
            kept = {key: value for key, value in found[name][part].items() if ".helper-" not in key}
            found[name][part] = kept
    found["audits"] = [name for name in found["audits"] if ".helper-" not in name]
    return found, rows


def spans(root, helper=None):
    """When each process of a job was under its guard, from the audit it wrote: ``(started,
    stopped)`` of every library worker and every helper, or of the one kind."""
    return [
        (audit["started"], audit["stopped"])
        for path, audit in (
            (path, json.loads(path.read_text())) for path in sorted((root / "audit").glob("*.json"))
        )
        if helper is None or (".helper-" in path.name) is helper
    ]


def most_alive(intervals):
    """The most of ``intervals`` that overlap."""
    edges = [(start, 1) for start, _ in intervals] + [(stop, -1) for _, stop in intervals]
    alive = most = 0
    for _, step in sorted(edges):
        alive += step
        most = max(most, alive)
    return most


def test_a_job_is_the_same_for_any_helper_mode_and_budget(tmp_path, monkeypatch, machine):
    builds = {
        "alone": (0, 3),
        "two each": (2, 6),
        "spare, two slots": (driver.SPARE, 2),
        "spare, eight slots": (driver.SPARE, 8),
    }
    # One derivation of one library raises, in whichever process is given it.
    harness.steer(monkeypatch, failures={"b NT": "derive-raise"})
    results = {
        name: job(tmp_path, monkeypatch, name, budget_module.Budget(cpus), mode)
        for name, (mode, cpus) in builds.items()
    }
    assert results["alone"]["verdict"]["status"] == "incomplete"
    rows = {(row["type"], row["layout"]): row for row in results["alone"]["libraries"]}
    assert len(rows) == 8 and [r["outcome"] for r in rows.values()].count("accepted") == 7
    # The library fails with the generator's error, whoever derived: no helper is named.
    assert rows["b", "NT"]["error"] == "RuntimeError: stub: the derivation failed"
    # Its record is the partial one of a real synthesis: the stages it reached, with what
    # each derived, which the comparison below holds every build to.
    record = json.loads((Path(results["alone"]["out_dir"]) / "b/record_NT.json").read_text())
    stages = {stage["stage"]: stage for stage in record["timing"]["stages"]}
    assert stages["search"]["derivations"] > 0 and "sizes" in record
    # The budgets differ: the worker count and the budget are left out, nothing else is
    # (the stages of the job and of every library, with what each derived, are compared).
    reference, none = without_helpers(harness.comparable(results["alone"], across_workers=True))
    assert none == {}
    for name, (mode, cpus) in builds.items():
        found, rows = without_helpers(harness.comparable(results[name], across_workers=True))
        assert found == reference, name
        # The helper rows, compared apart: every helper a library lists ended cleanly, a
        # count gave every library that many, and no library was lent more than its most.
        # Only the library whose derivation raised may say that a helper reported it.
        for record, (expected, listed, failed) in rows.items():
            assert expected == len(listed), name
            assert [row["exit"] for row in listed] == [0] * expected, name
            assert 1 <= expected <= driver.SPARE_MOST, name
            if record == "b/record_NT.json" and failed is not None:
                assert failed.startswith("helper ") and "the derivation failed" in failed, name
            else:
                assert failed is None, (name, record)
        if mode == 2:
            assert len(rows) == 8 and all(expected == 2 for expected, _, _ in rows.values())
        # live processes, libraries and helpers together, never outnumbered the slots
        assert most_alive(spans(Path(results[name]["out_dir"]))) <= cpus, name
        assert results[name]["options"] == results["alone"]["options"]


@pytest.mark.parametrize("where", ["first", "last"])
def test_a_generator_exit_fails_its_library_alike_with_and_without_helpers(
    tmp_path, monkeypatch, machine, where
):
    steering = {"exit": ["b NT", where]}
    builds = {"alone": (0, 4), "one each": (1, 8), "spare": (driver.SPARE, 8)}
    results = {
        name: job(
            tmp_path, monkeypatch, name, budget_module.Budget(cpus), mode, steering, labels=("b",)
        )
        for name, (mode, cpus) in builds.items()
    }
    # The exit is a failed library with the record of one: the job goes on to its verdict.
    rows = {row["layout"]: row for row in results["alone"]["libraries"]}
    assert rows["NT"]["error"] == "RuntimeError: SystemExit: stub: the generator exited"
    assert results["alone"]["verdict"]["status"] == "incomplete"
    assert [rows[layout]["outcome"] for layout in ("NN", "TN", "TT")] == ["accepted"] * 3
    record = json.loads((Path(results["alone"]["out_dir"]) / "b/record_NT.json").read_text())
    stages = {stage["stage"]: stage for stage in record["timing"]["stages"]}
    assert stages["seeds"]["derivations"] == (1 if where == "first" else 9) and "sizes" in record
    reference, none = without_helpers(harness.comparable(results["alone"], across_workers=True))
    assert none == {}
    for name in builds:
        found, listed = without_helpers(harness.comparable(results[name], across_workers=True))
        assert found == reference, name
        assert (name == "alone") is (listed == {}), name


def test_spare_slots_become_helpers_and_every_slot_is_used(tmp_path, monkeypatch, machine):
    meet = tmp_path / "meet"
    meet.mkdir()
    shared = budget_module.Budget(8)
    steering = {"meet": [str(meet), 8]}
    result = job(tmp_path, monkeypatch, "few", shared, driver.SPARE, steering, labels=("b",))
    root = Path(result["out_dir"])
    assert result["verdict"]["status"] == "complete" and len(result["libraries"]) == 4
    # Four libraries on eight slots: each was lent one, and the eight processes were alive
    # together, by the time each was under its guard. A library that outlives another is
    # lent the slots that one frees: never more than eight processes for all that.
    assert len(os.listdir(meet)) >= 8
    assert len(spans(root, helper=False)) == 4 and len(spans(root, helper=True)) >= 4
    assert most_alive(spans(root)) == 8
    records = [json.loads(path.read_text()) for path in sorted(root.glob("*/record_*.json"))]
    lent = [record["library_free_audit"]["helpers_expected"] for record in records]
    assert all(1 <= count <= driver.SPARE_MOST for count in lent)
    with shared.slots() as free:  # every slot is back
        assert free == 8
    # The job is the one that libraries without helpers give, helper rows apart.
    alone = job(tmp_path, monkeypatch, "alone", budget_module.Budget(4), 0, labels=("b",))
    view = without_helpers(harness.comparable(result, across_workers=True))[0]
    assert view == harness.comparable(alone, across_workers=True)
    # More libraries than slots: a library is lent a slot only when none waits for it.
    result = job(tmp_path, monkeypatch, "many", budget_module.Budget(3), driver.SPARE)
    root = Path(result["out_dir"])
    assert result["verdict"]["status"] == "complete" and len(result["libraries"]) == 8
    assert most_alive(spans(root)) <= 3 and len(spans(root, helper=False)) == 8


def test_an_exact_helper_count_holds_its_slots_as_far_as_the_budget_has_them(
    tmp_path, monkeypatch, machine
):
    result = job(tmp_path, monkeypatch, "pairs", budget_module.Budget(4), 1, labels=("a",))
    root = Path(result["out_dir"])
    assert result["verdict"]["status"] == "complete"
    # Each library holds two slots, for itself and its helper: two libraries at a time.
    assert len(spans(root, helper=True)) == len(spans(root, helper=False)) == 4
    assert most_alive(spans(root, helper=False)) <= 2 and most_alive(spans(root)) <= 4
    # A count the budget cannot hold keeps its meaning: every library has its three helpers.
    # It holds every slot there is, so it runs alone, on more processes than slots.
    result = job(tmp_path, monkeypatch, "wide", budget_module.Budget(2), 3, labels=("b",))
    root = Path(result["out_dir"])
    assert result["verdict"]["status"] == "complete" and len(result["libraries"]) == 4
    assert len(spans(root, helper=True)) == 12 and most_alive(spans(root, helper=False)) == 1
    with pytest.raises(ValueError, match="helpers must be"):
        job(tmp_path, monkeypatch, "word", budget_module.Budget(4), "all")
    assert not (tmp_path / "word").exists()
    assert driver.helper_slots(3) == 4 and driver.helper_slots(driver.SPARE) == 1


def test_a_worker_that_dies_takes_its_helpers_with_it_before_its_slots_are_free(
    tmp_path, monkeypatch, machine
):
    for name, mode in (("exact", 1), ("spare", driver.SPARE)):
        lingering = tmp_path / f"lingering-{name}"
        lingering.mkdir()
        shared = budget_module.Budget(8)
        steering = {"orphan": ["b NT", str(lingering)]}
        result = job(tmp_path, monkeypatch, name, shared, mode, steering, labels=("b",))
        # The worker ended itself while its helpers were computing something that never
        # ends. They are gone by the time the build has the library's outcome.
        pids = [int(pid) for pid in os.listdir(lingering)]
        assert pids, name
        until(lambda: gone(pids))
        rows = {row["layout"]: row for row in result["libraries"]}
        assert rows["NT"]["error"].startswith("worker: "), name
        assert result["library_free"]["all_library_free"] is False, name
        assert result["library_free"]["worker_audits"] == 3, name  # the audits that exist
        saved = sorted(path.name for path in Path(result["out_dir"]).glob("b/record_*.json"))
        assert saved == ["record_NN.json", "record_TN.json", "record_TT.json"], name
        with shared.slots() as free:
            assert free == 8, name


def test_the_pool_decides_the_helpers_of_a_library_whatever_its_options_say(
    tmp_path, monkeypatch, machine
):
    fakes.install(monkeypatch)
    seen, real = [], fakes.Pool.worker

    def spy(arch, label, layout, out_dir, deny, options):
        seen.append(options.get("helpers", "none"))
        return real(arch, label, layout, out_dir, deny, options)

    monkeypatch.setattr(fakes.Pool, "worker", spy)
    shared = budget_module.Budget(4)
    for mode in (0, 2, driver.SPARE):
        with driver.library_pool(shared, helpers=mode) as submit:
            options = {"helpers": 4, "seed": 1}  # a caller's own count is not the pool's
            record = submit(harness.ARCH, "a", "NN", tmp_path / f"job-{mode}", [], options)
            assert record.result(WAIT)["outcome"] == "accepted"
            submit.lend()
    assert seen == ["none", 2, driver.SPARE]  # without helpers a worker is given no count
    with shared.slots() as free:
        assert free == 4


def test_a_build_without_a_cap_takes_zero_for_none_and_refuses_a_bad_one(
    tmp_path, monkeypatch, machine
):
    fakes.install(monkeypatch)
    result = driver.build_all(
        harness.ARCH,
        tmp_path / "job",
        workers=0,
        helpers=driver.SPARE,
        progress=lambda _message: None,
        attestation=lambda: GUARDED,
    )
    assert result["verdict"]["status"] == "complete" and result["workers"] == 4
    for bad in (-1, 1.5):  # also with a budget of the caller's
        with pytest.raises(ValueError, match="positive integer"):
            driver.build_all(
                harness.ARCH, tmp_path / "bad", workers=bad, budget=budget_module.Budget(4)
            )
    assert not (tmp_path / "bad").exists()


def test_a_late_helper_that_dies_fails_its_library_as_one_of_an_exact_count_does(
    tmp_path, monkeypatch, machine
):
    outcomes = {}
    for name, mode in (("exact", 1), ("spare", driver.SPARE)):
        shared = budget_module.Budget(8)
        result = job(tmp_path, monkeypatch, name, shared, mode, {"die": "a NT"}, labels=("a",))
        root = Path(result["out_dir"])
        records = {
            path.name: json.loads(path.read_text()) for path in sorted(root.glob("a/record_*.json"))
        }
        failed = records.pop("record_NT.json")
        assert failed["outcome"] == "failed", name
        assert failed["error"].startswith("HelperError: helper 1"), name
        audit = failed["library_free_audit"]
        # "died while computing", or "is gone" if it died before the next call was sent
        assert "helper 1 (pid" in audit["helpers_failed"], name
        assert audit["library_free"] is False and audit["helpers"][0]["exit"] == 70, name
        # Its own library only: the others ended as they do beside a library that fails.
        for record in records.values():
            assert record["outcome"] == "accepted", name
            assert record["library_free_audit"]["library_free"] is True, name
            assert record["library_free_audit"]["helpers_failed"] is None, name
        # A helper that left no clean audit withdraws the job, as it always has.
        assert result["library_free"]["all_library_free"] is False, name
        assert result["verdict"]["status"] == "failed", name
        outcomes[name] = sorted((row["layout"], row["outcome"]) for row in result["libraries"])
        with shared.slots() as free:
            assert free == 8, name
    assert outcomes["spare"] == outcomes["exact"]


# --- discovery on the budget -----------------------------------------------------------------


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


# --- the entry points ------------------------------------------------------------------------


def test_the_cli_and_the_mcp_build_lend_spare_slots_by_default(
    tmp_path, monkeypatch, capsys, machine
):
    seen = []

    def build_all(arch, out_dir, **options):
        seen.append(options)
        return {"arch": arch, "outcome": "accepted", "always_on": {}}

    def stop(arch, out_dir, **options):
        seen.append(options)
        raise SystemExit(7)

    raised = []
    monkeypatch.setattr(driver, "build_all", stop)
    monkeypatch.setattr(budget_module, "raise_file_limit", lambda: raised.append(True))
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    for index, (arguments, mode) in enumerate(
        (
            ([], driver.SPARE),
            (["--helpers", "spare"], driver.SPARE),
            (["--helpers", "3", "--workers", "5"], 3),
            (["--helpers", "0", "--workers", "0"], 0),
            (["--helpers", "9"], 9),  # more than the CPUs hold: the caller's own count
        )
    ):
        with pytest.raises(SystemExit) as stopped:
            driver.main(["--arch", ARCH, "--out", str(tmp_path / f"job{index}"), *arguments])
        assert stopped.value.code == 7 and seen[-1]["helpers"] == mode
        assert "discovery_workers" not in seen[-1]  # probes draw on the budget
    assert [options["workers"] for options in seen] == [None, None, 5, 0, None]
    assert len(raised) == 5  # the descriptor limit, before the budget is detected
    for arguments, words in (
        (["--helpers", "some"], "a count or spare"),
        (["--helpers", "-2"], "--helpers must not be negative"),
        (["--workers", "-1"], "worker limit"),
    ):
        with pytest.raises(SystemExit):
            driver.main(["--arch", ARCH, "--out", str(tmp_path / "refused"), *arguments])
        assert words in capsys.readouterr().err
        assert not (tmp_path / "refused").exists() and len(seen) == 5
    monkeypatch.setenv(budget_module.LIMIT_VARIABLE, "many")  # a bad setting of the operator's
    with pytest.raises(SystemExit):
        driver.main(["--arch", ARCH, "--out", str(tmp_path / "refused")])
    assert budget_module.LIMIT_VARIABLE in capsys.readouterr().err
    assert not (tmp_path / "refused").exists() and len(seen) == 5
    monkeypatch.delenv(budget_module.LIMIT_VARIABLE)

    monkeypatch.setattr(driver, "build_all", build_all)
    monkeypatch.setattr(scoring, "probe_native", fakes.probe(True))
    (tmp_path / "work").mkdir()
    server = Server(tmp_path / "work", library_free=True)
    monkeypatch.setattr(
        server.handlers, "_zero_shot_types", lambda *_a, **_k: ([{"type": "f16->f16/f32"}], [])
    )
    request = {"description": "an Origami library of fp16 for gfx1201", "wait_seconds": 30}
    built = server.handlers.call("kintsugi_build_library", request)
    assert built["state"] == "succeeded", built
    assert seen[-1]["helpers"] == driver.SPARE and seen[-1]["budget"] is server.budget
