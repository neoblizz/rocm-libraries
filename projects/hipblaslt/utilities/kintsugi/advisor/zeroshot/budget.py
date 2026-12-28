# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""One CPU budget for everything a zero-shot process runs at once.

A slot is one CPU. A library's worker process holds one slot while it synthesizes; a build
starts a library only when a slot is free, so several builds in one server share the CPUs
instead of each sizing a pool of its own. The budget changes when work runs, never what it
computes: a library's record does not depend on the number of slots.
"""

from __future__ import annotations

import collections
import contextlib
import multiprocessing
import os
import threading
from concurrent.futures import CancelledError, Future

# Operator settings, read at detection: the most CPUs to use, and the memory of one worker.
LIMIT_VARIABLE = "KINTSUGI_CPU_BUDGET"
WORKER_MEMORY_VARIABLE = "KINTSUGI_WORKER_MEMORY_MB"
# Memory one library's worker process is budgeted, in MB.
WORKER_MEMORY_MB = 512
# CPUs one TensileLite build check occupies: it starts a thread per supported ISA.
BUILD_CHECK_CPUS = 24
# Seconds a build check waits for its turn before it runs anyway: a slot held by a worker
# that was killed never comes back.
BUILD_CHECK_WAIT_S = 600
THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)

_ENVIRONMENT = threading.RLock()
_WORKER = {"build_checks": None}


def _positive(value, name):
    """``value`` as a positive integer, None if unset; ValueError names ``name`` otherwise."""
    if value is None or value == "":
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = 0
    if number < 1 or isinstance(value, (bool, float)):
        raise ValueError(f"{name} must be a positive integer, not {value!r}")
    return number


def _available():
    """CPUs this process may use: TensileLite's count (affinity mask, cgroup quota, pod request)
    or, without the generator, the affinity mask."""
    try:
        from tensilelite.Common.Parallel import availableCPUCount
    except ImportError:
        if hasattr(os, "sched_getaffinity"):
            return max(1, len(os.sched_getaffinity(0)))
        return os.cpu_count() or 1
    return availableCPUCount()


def _slurm(environ, *names):
    """The first of Slurm's variables ``names`` that holds a positive integer, inside a job."""
    if not environ.get("SLURM_JOB_ID"):
        return None
    for name in names:
        value = environ.get(name, "")
        if value.isdigit() and int(value) > 0:
            return int(value)
    return None


def _memory_mb(environ):
    """Memory this process may use, in MB: the machine's, or less if Slurm allocated less."""
    found = []
    try:
        found.append(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 2**20)
    except (AttributeError, OSError, ValueError):
        pass
    per_node = _slurm(environ, "SLURM_MEM_PER_NODE")
    per_cpu = _slurm(environ, "SLURM_MEM_PER_CPU")
    cpus = _slurm(environ, "SLURM_CPUS_PER_TASK", "SLURM_CPUS_ON_NODE")
    if per_node:
        found.append(per_node)
    elif per_cpu and cpus:
        found.append(per_cpu * cpus)
    return min(found) if found else None


def settings(limit=None, *, environ=None):
    """The operator's settings, checked: ``(CPU limit, MB of memory per worker)``.

    The limit is the smaller of ``limit`` and ``LIMIT_VARIABLE``, None if neither is set; the
    memory is ``WORKER_MEMORY_VARIABLE``, else ``WORKER_MEMORY_MB``. ValueError names a
    setting that is not a positive integer.
    """
    environ = os.environ if environ is None else environ
    stated = [
        value
        for value in (
            _positive(limit or None, "the worker limit"),
            _positive(environ.get(LIMIT_VARIABLE), LIMIT_VARIABLE),
        )
        if value
    ]
    worker_mb = _positive(environ.get(WORKER_MEMORY_VARIABLE), WORKER_MEMORY_VARIABLE)
    return (min(stated) if stated else None), worker_mb or WORKER_MEMORY_MB


def detect(limit=None, *, environ=None):
    """The CPU budget of this process and what bounds it.

    ``cpus`` is the smallest of: the CPUs the process may use; the CPUs Slurm allocated to its
    task, else to the job on this node; the operator's limit; and the workers that fit in
    memory (see ``settings`` for both). ``bound_by`` names the first of those that sets it.
    """
    environ = os.environ if environ is None else environ
    operator, worker_mb = settings(limit, environ=environ)
    memory = _memory_mb(environ)
    limits = {
        "available": _available(),
        "slurm": _slurm(environ, "SLURM_CPUS_PER_TASK", "SLURM_CPUS_ON_NODE"),
        "operator": operator,
        "memory": None if memory is None else max(1, memory // worker_mb),
    }
    bound_by = min((name for name in limits if limits[name] is not None), key=limits.get)
    return {
        "cpus": max(1, limits[bound_by]),
        "bound_by": bound_by,
        "limits": limits,
        "worker_memory_mb": worker_mb,
        "threads_per_worker": 1,
    }


def cpus(limit=None):
    """The number of CPU slots ``detect`` finds."""
    return detect(limit)["cpus"]


def shares(cpus, count):
    """Slots for each of ``count`` tasks, the task's own process included.

    With at least as many tasks as slots every task gets one. Otherwise the slots are split
    evenly and the first tasks get the remainder, so pass the tasks longest first.
    """
    if count < 1 or count >= cpus:
        return [1] * max(0, count)
    base, extra = divmod(cpus, count)
    return [base + (index < extra) for index in range(count)]


def longest_first(tasks, cost):
    """``tasks`` by descending ``cost(task)``; equal costs keep their order."""
    return sorted(tasks, key=cost, reverse=True)


def limit_threads():
    """Give this process's math libraries one thread each. Call it before they are imported."""
    for name in THREAD_VARIABLES:
        os.environ[name] = "1"


@contextlib.contextmanager
def thread_limits():
    """Start child processes with one math-library thread each: they inherit ``limit_threads``
    from this block, and the caller's environment is restored after it."""
    with _ENVIRONMENT:
        saved = {name: os.environ.get(name) for name in THREAD_VARIABLES}
        limit_threads()
        try:
            yield
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


def start_worker(build_checks=None):
    """Initializer of a budget's worker process (``Budget.pool_options``)."""
    limit_threads()
    _WORKER["build_checks"] = build_checks


@contextlib.contextmanager
def build_check_slot():
    """Hold one of the budget's build-check slots around a TensileLite build check.

    The check always runs: at once in a process no budget started, and after
    ``BUILD_CHECK_WAIT_S`` if no slot came free.
    """
    slots = _WORKER["build_checks"]
    held = slots is not None and slots.acquire(timeout=BUILD_CHECK_WAIT_S)
    try:
        yield
    finally:
        if held:
            slots.release()


class _Claim:
    """What one build or one ``Budget.slots`` block holds and waits for."""

    def __init__(self, limit=None):
        self.limit = limit
        self.held = 0
        self.waiting = collections.deque()  # (slots, start, future)


class Budget:
    """The CPU slots of one process, shared by everything it runs at once.

    ``limit`` is the operator's (``settings``, which raises ValueError here for a bad one);
    the CPUs and the memory are detected at the first use. A free slot goes to the waiting
    build that holds the fewest; among equals, to the one that asked first.
    """

    def __init__(self, limit=None):
        settings(limit)
        self._limit = limit
        self._lock = threading.Lock()
        self._record = None
        self._build_checks = None
        self._used = 0
        self._claims = []  # claims with a waiting request, in arrival order
        self._changed = threading.Condition(self._lock)
        self._starter = None  # the thread that starts requests, while any waits

    @property
    def record(self):
        """``detect``'s result and ``build_checks``, the build checks that may run at once."""
        with self._lock:
            if self._record is None:
                found = detect(self._limit)
                found["build_checks"] = max(1, found["cpus"] // BUILD_CHECK_CPUS)
                self._record = found
            return {**self._record, "limits": dict(self._record["limits"])}

    @property
    def cpus(self):
        return self.record["cpus"]

    def workers(self, count, limit=None):
        """Size of a pool for ``count`` tasks of one slot each, ``limit`` at most."""
        return max(1, min(count, self.cpus, limit or count))

    def pool_options(self):
        """``ProcessPoolExecutor`` arguments for every pool of this budget's workers: each
        worker limits its threads and takes the budget's build-check slots."""
        allowed = self.record["build_checks"]
        with self._lock:
            if self._build_checks is None:
                context = multiprocessing.get_context("spawn")
                self._build_checks = context.BoundedSemaphore(allowed)
            return {"initializer": start_worker, "initargs": (self._build_checks,)}

    def gate(self, pool, limit=None):
        """``pool`` behind this budget (``Gate``); ``limit`` is the most slots it may hold."""
        return Gate(self, pool, limit)

    @contextlib.contextmanager
    def slots(self, wanted=None):
        """Hold slots for code that takes a plain worker count; yields how many.

        Waits for one slot, then takes the free ones up to ``wanted`` (every slot by default)
        unless another build is waiting.
        """
        claim, granted = _Claim(), threading.Event()
        total = self.cpus
        try:
            self._request(claim, 1, granted.set)
            granted.wait()
            with self._lock:
                spare = min((wanted or total) - 1, total - self._used)
                spare = 0 if self._ready() else max(0, spare)
                claim.held += spare
                self._used += spare
            yield claim.held
        finally:
            self._withdraw(claim)
            self._release(claim, claim.held)

    def _fit(self, claim, slots):
        """``slots`` cut to what the budget, and the claim's limit, can ever grant."""
        return max(1, min(slots, self.cpus, claim.limit or slots))

    def _request(self, claim, slots, start, future=None):
        """Call ``start()`` once ``slots`` slots are held for ``claim``."""
        slots = self._fit(claim, slots)
        with self._lock:
            claim.waiting.append((slots, start, future))
            if claim not in self._claims:
                self._claims.append(claim)
        self._grant()

    def _release(self, claim, slots):
        with self._lock:
            claim.held -= slots
            self._used -= slots
        self._grant()

    def _withdraw(self, claim):
        """Drop the requests of ``claim`` that have not started; return their futures."""
        with self._lock:
            dropped = [future for _, _, future in claim.waiting if future is not None]
            claim.waiting.clear()
            if claim in self._claims:
                self._claims.remove(claim)
        self._grant()
        return dropped

    def _ready(self):
        """Under the lock: the waiting claims whose own limit allows their next request."""
        return [
            claim
            for claim in self._claims
            if claim.limit is None or claim.held + claim.waiting[0][0] <= claim.limit
        ]

    def _next(self):
        """Under the lock: take the slots of the next request and return its ``start``.

        While the first request in line does not fit, nothing behind it starts.
        """
        ready = self._ready()
        if not ready:
            return None
        claim = min(ready, key=lambda found: found.held)
        slots, start, _ = claim.waiting[0]
        if self._used + slots > self._record["cpus"]:
            return None
        claim.waiting.popleft()
        if not claim.waiting:
            self._claims.remove(claim)
        claim.held += slots
        self._used += slots
        return start

    def _grant(self):
        """Have the starter thread look at the requests again."""
        with self._lock:
            if self._claims and self._starter is None:
                self._starter = threading.Thread(
                    target=self._start_requests, name="kintsugi-budget", daemon=True
                )
                self._starter.start()
            self._changed.notify()

    def _start_requests(self):
        """Start each request when it fits, until none waits.

        Requests start on this thread only. A pool runs a future's callbacks under its own
        lock when a worker dies, so a callback that submitted to a pool could wait forever.
        """
        while True:
            with self._lock:
                start = self._next()
                while start is None:
                    if not self._claims:
                        self._starter = None
                        return
                    self._changed.wait()
                    start = self._next()
            start()


class Gate:
    """A pool whose calls start when the budget has slots for them.

    ``submit`` takes the place of the pool's: it returns a future at once, starts the call on
    the pool when its slots are free and frees them when the call ends. Leaving the block
    cancels the calls that have not started; running ones keep their slots until they end.
    """

    def __init__(self, budget, pool, limit=None):
        self._budget = budget
        self._pool = pool
        self._claim = _Claim(limit)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for future in self._budget._withdraw(self._claim):
            future.cancel()
        return False

    def submit(self, function, *args, slots=1):
        """Run ``function(*args)`` on the pool while holding ``slots`` slots."""
        budget, claim, future = self._budget, self._claim, Future()
        slots = budget._fit(claim, slots)

        def finish(done):
            try:
                try:
                    error = done.exception()
                except CancelledError as cancelled:
                    error = cancelled
                if error is None:
                    future.set_result(done.result())
                else:
                    future.set_exception(error)
            finally:
                budget._release(claim, slots)

        def start():
            if not future.set_running_or_notify_cancel():
                budget._release(claim, slots)
                return
            try:
                with thread_limits():
                    inner = self._pool.submit(function, *args)
            except BaseException as error:  # a broken or closed pool: the caller reads it
                future.set_exception(error)
                budget._release(claim, slots)
                return
            inner.add_done_callback(finish)

        budget._request(claim, slots, start, future)
        return future
