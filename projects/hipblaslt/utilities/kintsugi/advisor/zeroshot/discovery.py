# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Share one discovery result between simultaneous callers, and probe in worker processes.

``once`` gives callers that ask for the same result at the same time one computation: the first
computes, the others wait. ``held`` settles the worker count once probes have to run.
``Probes`` runs ``coverage``'s probes in spawned processes, each probe whole in one process,
under a library-free guard with the caller's rules. ``matrix_rows`` and ``each`` place results
by position, never by completion order, so the rows are those of a serial enumeration for any
worker count.
"""

from __future__ import annotations

import collections
import contextlib
import os
import pickle  # nosec B403 - only checks that an error can cross to the parent
import threading
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool

WAIT_NOTICE_S = 30.0  # how often a waiting caller reports, which also lets a cancelled job stop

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


@contextlib.contextmanager
def held(workers):
    """The worker count of one enumeration: ``workers`` itself or, if it is callable, what the
    context manager it returns yields. A budget passes its slot claim this way, so that CPU
    slots are held only while probes run: a memoized or cached result takes none."""
    if callable(workers):
        with workers() as count:
            yield count
    else:
        yield workers


_REPORTED = {"events": 0, "paths": 0, "violations": 0}  # what this process's parent has counted


def _start(rules, setup, args):
    """A probe process's first call: CPU only, one math-library thread, guarded until it
    exits, then ``setup``."""
    os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")
    from . import budget, guard

    budget.limit_threads()

    active = guard.LibraryFree.recorded(*rules) if rules else guard.LibraryFree()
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


def _layout(same_kernel, probe, arch, label, layout, nn):
    """One non-NN layout of a type, as the serial enumeration decides it."""
    return same_kernel(arch, label, layout, nn) or probe(arch, label, layout)


class Probes:
    """Up to ``workers`` spawned processes that run probes for one enumeration.

    Each process is CPU-only and guarded from its start to its exit, with the rules of the
    guard active here (the default rules without one), and runs ``setup(*args)`` first: the
    place to hand over what the parent already found. ``result`` counts what a process's guard
    checked in the guard active here, so the session's audit covers the probe processes.
    Leaving the block waits for the processes; leaving it on an error stops them first.
    The processes are spawned: a script that probes this way needs the ``__main__`` guard.
    """

    def __init__(self, workers, setup=None, args=()):
        import multiprocessing

        from . import guard

        self.guard = guard.active()
        rules = (self.guard.denied, self.guard.allowed) if self.guard is not None else None
        self.pool = ProcessPoolExecutor(
            max_workers=max(1, int(workers)),
            mp_context=multiprocessing.get_context("spawn"),
            initializer=_start,
            initargs=(rules, setup, tuple(args)),
        )
        self.unread = set()  # futures whose audit is not counted yet

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        from . import coverage

        if kind is None:
            self.pool.shutdown(wait=True)
            return False
        self._stop()
        # What the abandoned probes that did finish checked still belongs in the audit.
        for future in list(self.unread):
            if future.done() and not future.cancelled() and future.exception() is None:
                self._count(future)
        if issubclass(kind, BrokenProcessPool):
            raise coverage.CoverageError(
                f"a discovery probe process died before answering: {error}"[:400]
            ) from None
        return False

    def _stop(self):
        """Drop the queued probes, end the running ones and wait for every process."""
        # Ending its processes breaks the pool, which then fails what is queued and joins them.
        for process in list((getattr(self.pool, "_processes", None) or {}).values()):
            process.terminate()
        self.pool.shutdown(wait=True, cancel_futures=True)

    def submit(self, function, *args):
        """Queue ``function(*args)`` as one probe; read its future with ``result``."""
        future = self.pool.submit(_probe, function, args)
        self.unread.add(future)
        return future

    def _count(self, future):
        """``(value, error, violations)`` of a finished probe, its audit counted here."""
        value, error, audit = future.result()
        self.unread.discard(future)
        if self.guard is not None:
            self.guard.absorb(**audit)
        return value, error, audit["violations"]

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


def each(workers, function, calls, setup=None, args=()):
    """``[function(*call) for call in calls]``, each call one probe in a worker process."""
    calls = list(calls)
    if not calls:
        return []
    with Probes(min(workers, len(calls)), setup, args) as pool:
        futures = [pool.submit(function, *call) for call in calls]
        return [pool.result(future) for future in futures]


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
                    future = pool.submit(
                        _layout, coverage._same_kernel, coverage.probe, arch, label, layout, nn
                    )
                running[future] = (label, layout)
            for future in wait(running, return_when=FIRST_COMPLETED).done:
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
