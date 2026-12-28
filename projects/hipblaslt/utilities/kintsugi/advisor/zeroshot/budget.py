# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""One CPU budget for everything a zero-shot process runs at once.

A slot is one CPU and one live worker process. A library's worker holds a slot from before it
is spawned until after it has exited; a build starts a library only when a slot is free, so
several builds in one server share the CPUs and the memory instead of each sizing a pool of
its own. The budget changes when work runs, never what it computes: a library's record does
not depend on the number of slots.
"""

from __future__ import annotations

import collections
import contextlib
import os
import tempfile
import threading
from concurrent.futures import CancelledError, Future

try:
    import fcntl
    import resource
except ImportError:  # not POSIX: no build-check turns and no descriptor limit
    fcntl = resource = None

# Operator settings, read at detection: the most CPUs to use, and the memory of one worker.
LIMIT_VARIABLE = "KINTSUGI_CPU_BUDGET"
WORKER_MEMORY_VARIABLE = "KINTSUGI_WORKER_MEMORY_MB"
# Memory one library's worker process is budgeted, in MB.
WORKER_MEMORY_MB = 512
# CPUs one TensileLite build check occupies: it starts a thread per supported ISA.
BUILD_CHECK_CPUS = 24
# Descriptors the parent holds per live worker process (its executor's pipes), and those it
# keeps for everything else.
WORKER_FILES = 8
RESERVED_FILES = 128
# Threads a worker gives each math library and the solver: a slot is one CPU.
THREADS = 1
THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)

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


def _cgroup_memory_mb():
    """The memory limit of this process's cgroup in MB, as TensileLite reads it; None without
    a limit or without the generator."""
    try:
        # TensileLite's reader has no public name, and giving it one would change the
        # generator's sources, which the recorded evidence of the space tests is bound to.
        from tensilelite.Common.Parallel import _cgroupMemoryLimit
    except ImportError:
        return None
    limit = _cgroupMemoryLimit()
    return None if limit is None else limit // 2**20


def _memory_mb(environ):
    """Memory this process may use, in MB: the smallest of the machine's, its cgroup's limit
    and what Slurm allocated."""
    found = []
    try:
        found.append(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 2**20)
    except (AttributeError, OSError, ValueError):
        pass
    found.append(_cgroup_memory_mb())
    per_node = _slurm(environ, "SLURM_MEM_PER_NODE")
    per_cpu = _slurm(environ, "SLURM_MEM_PER_CPU")
    cpus = _slurm(environ, "SLURM_CPUS_PER_TASK", "SLURM_CPUS_ON_NODE")
    found.append(per_node or (per_cpu * cpus if per_cpu and cpus else None))
    found = [value for value in found if value is not None]
    return min(found) if found else None


def _files():
    """Worker processes the parent can hold open descriptors for, None without a limit."""
    if resource is None:
        return None
    soft = resource.getrlimit(resource.RLIMIT_NOFILE)[0]
    if soft == resource.RLIM_INFINITY:
        return None
    return max(1, (soft - RESERVED_FILES) // WORKER_FILES)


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
    task, else to the job on this node; the operator's limit; the workers that fit in memory
    (see ``settings`` for both); and the workers the descriptor limit allows. ``bound_by``
    names the first of those that sets it.
    """
    environ = os.environ if environ is None else environ
    operator, worker_mb = settings(limit, environ=environ)
    memory = _memory_mb(environ)
    limits = {
        "available": _available(),
        "slurm": _slurm(environ, "SLURM_CPUS_PER_TASK", "SLURM_CPUS_ON_NODE"),
        "operator": operator,
        "memory": None if memory is None else max(1, memory // worker_mb),
        "files": _files(),
    }
    bound_by = min((name for name in limits if limits[name] is not None), key=limits.get)
    return {
        "cpus": max(1, limits[bound_by]),
        "bound_by": bound_by,
        "limits": limits,
        "worker_memory_mb": worker_mb,
        "threads_per_worker": THREADS,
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
    """Give the math libraries of this process, and of every process it starts, ``THREADS``
    threads each. Call it before they are imported: the server and the driver CLI do at
    start, a worker in its initializer."""
    for name in THREAD_VARIABLES:
        os.environ[name] = str(THREADS)


class _BuildChecks:
    """The build-check slots of a budget: byte ranges of one unnamed file.

    A worker locks a byte for the length of its check. The kernel makes the others wait and
    frees the byte when its holder exits, however it exits. The file has no name, so no guard
    rule can deny it; a worker inherits the descriptor when it is spawned.
    """

    def __init__(self, slots, inherited=None):
        self.slots = slots
        if inherited is not None:
            self._file = os.fdopen(inherited.detach(), "r+b", buffering=0)
        elif hasattr(os, "memfd_create"):
            self._file = os.fdopen(os.memfd_create("kintsugi-build-checks"), "r+b", buffering=0)
        else:
            self._file = tempfile.TemporaryFile(buffering=0)

    def __reduce__(self):
        from multiprocessing import reduction

        return _BuildChecks, (self.slots, reduction.DupFd(self._file.fileno()))

    @contextlib.contextmanager
    def slot(self):
        """Hold a slot: the first free one, else wait for one."""
        descriptor, held = self._file.fileno(), None
        for index in range(self.slots):
            try:
                fcntl.lockf(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB, 1, index)
            except OSError:
                continue
            held = index
            break
        if held is None:
            held = os.getpid() % self.slots
            fcntl.lockf(descriptor, fcntl.LOCK_EX, 1, held)
        try:
            yield
        finally:
            fcntl.lockf(descriptor, fcntl.LOCK_UN, 1, held)


def start_worker(build_checks=None):
    """Initializer of a budget's worker process (``Budget.pool_options``)."""
    limit_threads()
    _WORKER["build_checks"] = build_checks


@contextlib.contextmanager
def build_check_slot():
    """Hold one of the budget's build-check slots around a TensileLite build check, waiting
    for it as long as it takes. In a process no budget started the check runs at once."""
    slots = _WORKER["build_checks"]
    if slots is None:
        yield
        return
    with slots.slot():
        yield


class _Claim:
    """What one build or one ``Budget.slots`` block holds and waits for."""

    def __init__(self, limit=None):
        self.limit = limit
        self.held = 0
        self.served = 0  # the budget's grant count when this claim last got slots
        self.waiting = collections.deque()  # (slots, start, future)


class Budget:
    """The CPU slots of one process, shared by everything it runs at once.

    ``limit`` is the operator's (``settings``, which raises ValueError here for a bad one);
    the CPUs and the memory are detected at the first use. A free slot goes to the waiting
    build that holds the fewest; among equals, to the one served least recently.
    """

    def __init__(self, limit=None):
        settings(limit)
        self._limit = limit
        self._lock = threading.Lock()
        self._record = None
        self._build_checks = None
        self._used = 0
        self._grants = 0
        self._claims = []  # claims with a waiting request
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
        """The most of ``count`` one-slot tasks that run at once, ``limit`` at most."""
        return max(1, min(count, self.cpus, limit or count))

    def pool_options(self):
        """``ProcessPoolExecutor`` arguments for every pool of this budget's workers: each
        worker limits its threads and takes the budget's build-check slots."""
        allowed = self.record["build_checks"]
        with self._lock:
            if self._build_checks is None and fcntl is not None:
                self._build_checks = _BuildChecks(allowed)
            return {"initializer": start_worker, "initargs": (self._build_checks,)}

    def gate(self, pool, limit=None):
        """Calls behind this budget (``Gate``); ``limit`` is the most slots they may hold."""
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

    def _idle(self, claim):
        """Wait until ``claim`` holds no slot."""
        with self._lock:
            self._changed.wait_for(lambda: claim.held == 0)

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
        claim = min(ready, key=lambda found: (found.held, found.served))
        slots, start, _ = claim.waiting[0]
        if self._used + slots > self._record["cpus"]:
            return None
        claim.waiting.popleft()
        if not claim.waiting:
            self._claims.remove(claim)
        self._grants += 1
        claim.served = self._grants
        claim.held += slots
        self._used += slots
        return start

    def _grant(self):
        """Have the starter thread, and whoever waits for a claim, look again."""
        with self._lock:
            if self._claims and self._starter is None:
                self._starter = threading.Thread(
                    target=self._start_requests, name="kintsugi-budget", daemon=True
                )
                self._starter.start()
            self._changed.notify_all()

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
    """Calls that start when the budget has slots for them.

    ``pool`` is an executor, or a function that makes one. With a function every call gets
    an executor, and so a worker process, of its own, closed before the call's slots are
    free: live workers never outnumber the slots, each returns its memory when its call
    ends, and one that dies fails its own call only.

    ``submit`` takes the place of an executor's: it returns a future at once, starts the call
    when its slots are free and frees them when the call has ended. Leaving the block cancels
    the calls that have not started and, if the gate makes the executors, waits for the
    running ones.
    """

    def __init__(self, budget, pool, limit=None):
        self._budget = budget
        self._pool = pool
        self._own = callable(pool)
        self._claim = _Claim(limit)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for future in self._budget._withdraw(self._claim):
            future.cancel()
            future.set_running_or_notify_cancel()  # tells wait() and as_completed()
        if self._own:
            self._budget._idle(self._claim)
        return False

    def submit(self, function, *args, slots=1):
        """Run ``function(*args)`` while holding ``slots`` slots."""
        budget, claim, future = self._budget, self._claim, Future()
        slots = budget._fit(claim, slots)

        def report(pool, done):
            try:
                if self._own:
                    pool.__exit__(None, None, None)  # the worker has exited after this
            finally:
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

        def finish(pool, done):
            if self._own:  # an executor cannot be closed from its own callback
                threading.Thread(target=report, args=(pool, done), daemon=True).start()
            else:
                report(pool, done)

        def start():
            if not future.set_running_or_notify_cancel():
                budget._release(claim, slots)
                return
            pool = None
            try:
                pool = self._pool().__enter__() if self._own else self._pool
                inner = pool.submit(function, *args)
            except BaseException as error:  # a broken or closed pool: the caller reads it
                try:
                    if self._own and pool is not None:
                        pool.__exit__(None, None, None)
                finally:
                    future.set_exception(error)
                    budget._release(claim, slots)
                return
            inner.add_done_callback(lambda done: finish(pool, done))

        budget._request(claim, slots, start, future)
        return future
