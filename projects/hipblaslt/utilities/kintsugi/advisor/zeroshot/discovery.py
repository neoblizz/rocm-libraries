# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Share one discovery result between simultaneous callers, and probe in worker processes.

``once`` gives callers that ask for the same result at the same time one computation: the first
computes, the others wait. ``held`` settles the worker count once probes have to run
(``stated`` gives it to the enumerations whose caller names none), and ``unrefused`` discards
an enumeration during which the guard refused a read.
``Probes`` runs ``coverage``'s probes in spawned processes, each probe whole in one process,
under a library-free guard with the caller's rules. ``matrix_rows`` and ``each`` place results
by position, never by completion order, so the rows are those of a serial enumeration for any
worker count.
"""

from __future__ import annotations

import collections
import contextlib
import functools
import json
import os
import pickle  # nosec B403 - only checks that an error can cross to the parent
import shutil
import signal
import sys
import tempfile
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool

# How often a caller that waits (for another caller's result, or for a probe) reports to its
# progress callback, which is also where a cancelled job stops.
WAIT_NOTICE_S = 30.0
STOP_WAIT_S = 10.0  # the most a stopped pool waits for what its probes had started to be gone

_FLIGHTS = {}  # (kind, key) -> the computation running for it
_FLIGHTS_LOCK = threading.Lock()


class _Flight:
    def __init__(self):
        self.owner = threading.get_ident()
        self.done = threading.Event()
        self.error = None


def once(kind, memo, key, compute, progress=None, shared=()):
    """``memo[key]``, computed once for every caller that asks while it is being computed.

    The first caller runs ``compute`` and stores its value; callers that arrive meanwhile wait
    for it and report to ``progress`` every ``WAIT_NOTICE_S``. An error of a ``shared`` type
    is the answer of every waiter too; after any other failure (a cancelled job, say) a waiter
    computes for itself. ``kind`` names the result in the flight table and in the messages.
    """
    name = (kind, key)
    while True:
        with _FLIGHTS_LOCK:
            if key in memo:
                return memo[key]
            flight = _FLIGHTS.get(name)
            first = flight is None
            if first:
                flight = _FLIGHTS[name] = _Flight()
        if first:
            try:
                value = compute()
                with _FLIGHTS_LOCK:
                    memo[key] = value
                return value
            except BaseException as error:
                flight.error = error
                raise
            finally:
                with _FLIGHTS_LOCK:
                    del _FLIGHTS[name]
                flight.done.set()
        if flight.owner == threading.get_ident():
            return compute()  # a nested call by the producer must not wait for itself
        waited = 0
        while True:
            if progress:
                progress(
                    f"waiting for the {kind} discovery of {key} that another request started"
                    + (f" ({waited:.0f} s)" if waited else "")
                )
            if flight.done.wait(WAIT_NOTICE_S):
                break
            waited += WAIT_NOTICE_S
        if shared and isinstance(flight.error, shared):
            raise type(flight.error)(*flight.error.args)


_STATED = threading.local()  # the worker count of this thread's enumerations that name none


@contextlib.contextmanager
def stated(workers):
    """Within the block, on this thread: the worker count of every enumeration whose caller
    names none (``held(None)``). A server states its budget's ``slots`` around a tool call, so
    that whatever the call has to enumerate draws on the budget."""
    before = getattr(_STATED, "workers", None)
    _STATED.workers = workers
    try:
        yield
    finally:
        _STATED.workers = before


def named(workers):
    """``workers``, or for None the count ``stated`` around the call, if any."""
    return getattr(_STATED, "workers", None) if workers is None else workers


def budgeted(claim):
    """The worker count of the enumerations of a caller that states none and has a CPU
    budget: ``claim`` (the budget's ``slots``, for ``held``) where a pool of probe processes
    can be stopped whatever state it is in, else 1, which probes in the caller's process."""
    # Before 3.11.5 a process pool whose workers were killed keeps the reading end of its
    # call queue open: the thread that feeds the queue can then block for ever on a full
    # pipe that nobody reads, and the pool never closes (CPython gh-94777).
    return claim if sys.version_info >= (3, 11, 5) else 1


@contextlib.contextmanager
def held(workers):
    """The worker count of one enumeration: ``workers`` itself or, if it is callable, what the
    context manager it returns yields. A budget passes its slot claim this way, so that CPU
    slots are held only while probes run: a memoized or cached result takes none. None is the
    count ``stated`` around the call, if any."""
    workers = named(workers)
    if callable(workers):
        with workers() as count:
            yield count
    else:
        yield workers


def unrefused(compute, what):
    """``compute()``, or CoverageError if the guard active here refused a read meanwhile.

    A probe turns a refused read into a verdict like any other failure of its own, so the rows
    of such an enumeration are not TensileLite's answer. The refusal may be another thread's:
    the session's audit is no longer clean either way."""
    from . import coverage, guard

    active = guard.active()
    before = len(active.violations) if active is not None else 0
    value = compute()
    if active is not None and len(active.violations) > before:
        refused = active.violations[before].get("path")
        raise coverage.CoverageError(
            f"the library-free guard refused a read while the {what} was enumerated: {refused}"
        )
    return value


_REPORTED = {"events": 0, "paths": 0, "violations": 0}  # what this process's parent has counted


class _Refusals(list):
    """A probe process's refused reads, also written to its journal as they happen: they
    outlive a process that dies or is stopped before it reports them."""

    def __init__(self, journal):
        super().__init__()
        self.journal = journal

    def append(self, refusal):
        super().append(refusal)
        self.journal.write(json.dumps(refusal, default=str) + "\n")
        self.journal.flush()


class _Checks(dict):
    """A probe process's checked paths, each check also written to its journal as it
    happens: like its refusals, they outlive a process that dies or is stopped before it
    reports them."""

    def __init__(self, journal):
        super().__init__()
        self.journal = journal

    def __setitem__(self, path, count):
        super().__setitem__(path, count)
        self.journal.write(json.dumps({"checked": path}) + "\n")
        self.journal.flush()


def _start(rules, journals, setup, args):
    """A probe process's first call: CPU only, the leader of its own process group, guarded
    until it exits with its checks and refusals journalled under ``journals``, then
    ``setup``."""
    from . import budget

    budget.limit_threads()  # a probe is one CPU: before any math library is loaded
    os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")
    if hasattr(os, "setpgid"):
        os.setpgid(0, 0)  # whatever a probe starts joins the group, and is stopped with it
    from . import guard

    # Opened before the guard starts, and written through the handle: no audited open later.
    journal = open(os.path.join(journals, f"{os.getpid()}.jsonl"), "a", encoding="utf-8")
    journal.write(json.dumps({"started": os.getpid()}) + "\n")
    journal.flush()
    active = guard.LibraryFree.recorded(*rules) if rules else guard.LibraryFree()
    active.violations = _Refusals(journal)
    active.accessed = _Checks(journal)
    active.__enter__()
    if setup is not None:
        setup(*args)


def _probe(function, args):
    """In a probe process: ``(value, error, audit)`` of one probe, where ``audit`` is what the
    process's guard checked since its previous probe."""
    from . import guard

    value = error = None
    try:
        value = function(*args)
    except (Exception, SystemExit) as caught:  # raised again in the parent, after the audit
        error = caught
        try:
            pickle.loads(pickle.dumps(caught))  # nosec B301 - bytes made on this line
        except Exception:  # noqa: BLE001 - an error that cannot cross is described instead
            error = RuntimeError(f"{type(caught).__name__}: {caught}"[:2000])
    active = guard.active()
    paths = list(active.accessed)  # insertion order: the new ones are the tail
    audit = {
        "pid": os.getpid(),
        "events": active.events - _REPORTED["events"],
        "paths": paths[_REPORTED["paths"] :],
        "violations": active.violations[_REPORTED["violations"] :],
    }
    _REPORTED.update(events=active.events, paths=len(paths), violations=len(active.violations))
    return value, error, audit


def adopt_preflight(arch, scorer):
    """In a probe process: the scorer answer of the parent's ``coverage.preflight``. A probe
    reads a missing answer as "scorer available", which a new process must not assume."""
    from . import coverage

    if scorer is not None:
        coverage._SCORER[arch] = scorer


_LEFT = threading.local()  # what the pools this thread stopped left, with the blocks open then


def _beside():
    """What pools this thread stopped earlier left running (``Probes.left``) and is still
    there, while a ``Budget.slots`` block that held slots then still does: a pool this
    thread started now would run beside it, on the slot it still uses. Types are probed on
    threads that take one after another (``coverage.variants``): the thread whose probe
    process left a tool running must not start the next type's beside it. Once the block
    has ended, the budget's charge keeps the slot from being given out."""
    from . import budget

    found, now = getattr(_LEFT, "found", []), budget.holding()
    found[:] = [
        (process, blocks)
        for process, blocks in found
        if any(block is mark for block in blocks for mark in now) and not _gone(process)
    ]
    return [process for process, _ in found]


def _gone(process):
    """Whether a probe process a pool started has ended, by the pool's own handle of it,
    and the process group it led is gone, by the kernel's word (``budget.occupied``)."""
    from . import budget

    return not process.is_alive() and not budget.occupied(process.pid)


class Probes:
    """Up to ``workers`` spawned processes that run probes for one enumeration.

    Each process is CPU-only and guarded from its start to its exit, with the rules of the
    guard active here (the default rules without one), and runs ``setup(*args)`` first: the
    place to hand over what the parent already found. ``result`` counts what a process's guard
    checked in the guard active here, so the session's audit covers the probe processes;
    every path a process checks, and every read it was refused, is journalled as it happens
    and counted even if the process never reports. Leaving the block waits for the
    processes; leaving it on an error first kills each one with everything it started.
    What a process that had already died left running is not signalled (its group's number
    may be another's by then). Either way the pool waits ``STOP_WAIT_S`` for each group to
    be gone, by the kernel's word alone (``budget.occupied``), and for each that is not it
    has a CPU budget that holds slots for a worker count charge one slot until it is
    (``budget.quarantine``). A pool whose process died and left something running fails
    with a ``CoverageError`` that is no ``ProbeDied``: nothing probes again beside it. And
    the thread that stopped it starts no other pool, with the same error, while that is
    still there and the enumeration still holds its slots (``_beside``).
    The processes are spawned: a script that probes this way needs the ``__main__`` guard.
    """

    def __init__(self, workers, setup=None, args=()):
        import multiprocessing

        from . import budget, coverage, guard

        if _beside():  # before anything is made: no directory, no process
            raise coverage.CoverageError(
                "a discovery probe process left something running when its pool stopped: "
                "no other is started beside it"
            )
        # The processes this pool starts, whatever its executor still knows of them.
        self.spawned = budget.Spawned(multiprocessing.get_context("spawn"))
        self.guard = guard.active()
        rules = (self.guard.denied, self.guard.allowed) if self.guard is not None else None
        self.journals = tempfile.mkdtemp(prefix="kintsugi-probes-")
        try:
            self.pool = ProcessPoolExecutor(
                max_workers=max(1, int(workers)),
                mp_context=self.spawned,
                initializer=_start,
                initargs=(rules, self.journals, setup, tuple(args)),
            )
        except BaseException:
            shutil.rmtree(self.journals, ignore_errors=True)
            raise
        self.unread = set()  # futures whose audit is not counted yet
        self.counted = {}  # pid -> refusals of the process counted from its results
        self.reported = {}  # pid -> [events, paths] of the process counted from its results
        self.left = []  # after a stop: the processes that, or whose groups, are not gone

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        from . import coverage

        if kind is None:
            try:
                self.pool.shutdown(wait=True)
            except BaseException:
                self._close(complete=False)  # the journals go however the pool closes
                raise
            self._close(complete=True)
            return False
        try:
            self._stop()
            # What the abandoned probes that did finish checked still belongs in the audit.
            for future in list(self.unread):
                if future.done() and not future.cancelled() and future.exception() is None:
                    self._count(future)
        finally:
            self._close(complete=False)
        if issubclass(kind, BrokenProcessPool):
            if self.left:  # not ProbeDied: a caller that probes again would do it beside that
                raise coverage.CoverageError(
                    "a discovery probe process died before answering, and what its pool had "
                    f"started is still running: {error}"[:400]
                ) from None
            raise coverage.ProbeDied(
                f"a discovery probe process died before answering: {error}"[:400]
            ) from None
        return False

    def _stop(self):
        """Drop the queued probes, kill each process with everything it started, and wait
        for each process and the group it led to be gone: also a process that is already
        dead, whose group is not signalled. One that is still there after ``STOP_WAIT_S``
        (``left``) keeps a slot of the CPU budget charged until it is gone
        (``budget.quarantine``)."""
        from . import budget

        started = [process for process in list(self.spawned.processes) if process.pid]
        for process in started:
            if process.is_alive():
                try:
                    os.killpg(process.pid, signal.SIGKILL)  # it leads its own group (``_start``)
                except (AttributeError, OSError):  # no process groups, or not a leader yet
                    process.terminate()
        # A process killed while it sends a result leaves the executor's thread reading the
        # rest of a message that never comes, for as long as a process holds the writing
        # end of that pipe, and this one does. Given up here, the read ends with the last
        # of the pool's processes, and the pool can close.
        with contextlib.suppress(AttributeError, OSError):
            self.pool._result_queue._writer.close()
        try:
            # Its processes gone, the pool is broken: it fails what is queued and joins them.
            self.pool.shutdown(wait=True, cancel_futures=True)
        finally:
            deadline = time.monotonic() + STOP_WAIT_S
            for process in started:  # collected here too, whatever became of the executor
                process.join(max(0.0, deadline - time.monotonic()))
            if hasattr(os, "killpg"):  # each led its own group, if it got that far
                while not all(map(_gone, started)) and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.left = [process for process in started if not _gone(process)]
                for process in self.left:
                    budget.quarantine(1, functools.partial(_gone, process))
                if self.left:  # for this thread's next pool (``_beside``)
                    blocks = budget.holding()
                    _LEFT.found = getattr(_LEFT, "found", [])
                    _LEFT.found += [(process, blocks) for process in self.left]

    def _close(self, complete):
        """Count what the journals hold that no result reported: the refusals, and the
        checks of a process that died, was stopped or was given no probe (``recover``). Note
        for each process that started whether its audit is ``complete``, and remove the
        journals. A journal that cannot be read counts as a refusal unless every result was
        read."""
        unreadable = {"event": "journal", "path": None, "reason": "an unreadable journal entry"}
        try:
            for name in sorted(os.listdir(self.journals)):
                pid, refusals, checks = int(name.partition(".")[0]), [], []
                with open(os.path.join(self.journals, name), encoding="utf-8") as journal:
                    for line in journal.read().splitlines()[1:]:
                        try:
                            entry = dict(json.loads(line))
                        except (ValueError, TypeError):  # cut off while it was written
                            entry = dict(unreadable)
                        if set(entry) == {"checked"} and isinstance(entry["checked"], str):
                            checks.append(entry["checked"])
                        else:
                            refusals.append(entry)
                if self.guard is not None:
                    late = refusals[self.counted.get(pid, 0) :]
                    self.guard.absorb(pid, 0, [], late, complete=complete)
                    # The journal has every check; the results had those up to their probes.
                    events, paths = self.reported.get(pid, (0, ()))
                    unreported = [path for path in dict.fromkeys(checks) if path not in paths]
                    if len(checks) > events or unreported:
                        self.guard.recover(pid, max(0, len(checks) - events), unreported)
        except OSError:
            if self.guard is not None and not complete:
                self.guard.absorb(0, 0, [], [dict(unreadable, path=self.journals)])
        finally:
            shutil.rmtree(self.journals, ignore_errors=True)

    def submit(self, function, *args):
        """Queue ``function(*args)`` as one probe; read its future with ``result``."""
        future = self.pool.submit(_probe, function, args)
        self.unread.add(future)
        return future

    def _count(self, future):
        """``(value, error, violations)`` of a finished probe, its audit counted here."""
        value, error, audit = future.result()
        self.unread.discard(future)
        pid, refused = audit["pid"], audit["violations"]
        self.counted[pid] = self.counted.get(pid, 0) + len(refused)
        reported = self.reported.setdefault(pid, [0, set()])
        reported[0] += audit["events"]
        reported[1].update(audit["paths"])
        if self.guard is not None:
            self.guard.absorb(**audit)
        return value, error, refused

    def result(self, future):
        """The value of a probe (its error raised here), once its process's audit is counted.
        CoverageError if the process's guard refused a path: the probe read a kernel library."""
        from . import coverage

        value, error, violations = self._count(future)
        if violations:
            refused = "; ".join(str(v.get("path")) for v in violations[:2])
            raise coverage.CoverageError(
                f"a discovery probe process tried to read an existing kernel library: {refused}"
            )
        if error is not None:
            raise error
        return value


def each(workers, function, calls, setup=None, args=(), tick=None):
    """``[function(*call) for call in calls]``, each call one probe in a worker process.

    ``tick(done, total)`` is called as each call ends and every ``WAIT_NOTICE_S`` while none
    does; an error it raises (a cancelled job) stops the processes."""
    calls = list(calls)
    if not calls:
        return []
    with Probes(min(workers, len(calls)), setup, args) as pool:
        futures = [pool.submit(function, *call) for call in calls]
        values, pending = {}, set(futures)
        while pending:
            for future in wait(pending, WAIT_NOTICE_S, return_when=FIRST_COMPLETED).done:
                pending.discard(future)
                values[future] = pool.result(future)
            if tick is not None:
                tick(len(futures) - len(pending), len(futures))
        return [values[future] for future in futures]


def matrix_rows(arch, workers, scorer, progress=None):
    """``coverage``'s matrix rows of ``arch`` after its preflight, probed in ``workers``
    processes. ``scorer`` is the preflight's scorer answer, handed to each of them.

    At most ``workers`` probes are out at once. A type's other layouts go out as soon as its
    NN verdict is in, ahead of the NN probes not yet started; a layout-independent verdict
    needs none. Rows are assembled in table order, each from its verdicts in layout order.
    """
    from . import coverage

    labels = list(coverage.candidates())
    verdicts = {label: {} for label in labels}
    left = dict.fromkeys(labels, 1)  # probes of the label not yet answered
    ready = collections.deque((label, "NN", None) for label in labels)
    running, finished = {}, 0
    with Probes(workers, adopt_preflight, (arch, scorer)) as pool:
        while ready or running:
            while ready and len(running) < workers:
                label, layout, nn = ready.popleft()
                if nn is None:
                    if progress:
                        progress(f"probing {label} on {arch}")
                    future = pool.submit(coverage.probe, arch, label, layout)
                else:
                    # The serial enumeration's rule, with what it would call here.
                    future = pool.submit(
                        coverage._other_layout,
                        coverage._inherited(label),
                        coverage.probe,
                        arch,
                        label,
                        layout,
                        nn,
                    )
                running[future] = (label, layout)
            done = wait(running, WAIT_NOTICE_S, return_when=FIRST_COMPLETED).done
            if not done and progress:  # also where a cancelled job stops the probes
                progress(f"probing {arch}: {finished} of {len(labels)} types done")
            for future in done:
                label, layout = running.pop(future)
                verdict = verdicts[label][layout] = pool.result(future)
                left[label] -= 1
                if layout == "NN":
                    others = coverage.layouts(label)[1:]
                    if verdict.get("layout_independent"):
                        verdicts[label].update({o: dict(verdict, layout=o) for o in others})
                    else:
                        left[label] += len(others)
                        ready.extendleft((label, o, verdict) for o in reversed(others))
                if not left[label]:
                    finished += 1
                    if progress:
                        progress(f"probed {label} on {arch} ({finished} of {len(labels)})")
    return [
        coverage._row(
            label, {layout: verdicts[label][layout] for layout in coverage.layouts(label)}
        )
        for label in labels
    ]
